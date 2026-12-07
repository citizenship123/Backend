"""
Agentic Learning Planner Service.

This service implements an intelligent, adaptive learning plan generator with:
- Workload balancing across days
- Document-specific task generation
- Adaptive updates based on performance
- Retry/error handling with exponential backoff
- Explainability for all plan decisions
"""

import json
import logging
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import case
from sqlalchemy.orm import Session

from ..ai import EmbeddingService, chat_completion
from ..config import settings
from ..models.document import Document, DocumentChunk, DocumentStatus
from ..models.learning import KnowledgeGap, LearningGoal, LearningPlan, LearningPlanDay
from ..models.quiz import QuizAttempt
from ..models.user import User
from .access import readable_documents

logger = logging.getLogger(__name__)


class LearningPlanError(ValueError):
    """A request the planner refuses, with a message that is safe to show.

    Subclasses ValueError for existing callers; routes catch this type only, so
    an unrelated ValueError is never echoed to the client.
    """


class WorkloadBalancer:
    """Manages workload distribution across learning plan days."""

    def __init__(
        self,
        total_days: int,
        hours_per_day: float,
        available_days: Optional[List[str]] = None,
        preferred_break_frequency: int = 7,
    ):
        self.total_days = total_days
        self.base_minutes_per_day = hours_per_day * 60
        self.available_days = available_days  # e.g., ["monday", "tuesday", ...]
        self.break_frequency = preferred_break_frequency
        self.day_weights: Dict[int, float] = {}
        self._initialize_weights()

    def _initialize_weights(self):
        """Initialize day weights for workload distribution."""
        for day in range(1, self.total_days + 1):
            # Default weight is 1.0
            weight = 1.0

            # Reduce weight for rest days (every break_frequency days)
            if day % self.break_frequency == 0:
                weight = 0.3  # Light review only

            # Gradually increase difficulty (slight ramp-up)
            ramp_factor = min(1.0, 0.7 + (day / self.total_days) * 0.3)
            weight *= ramp_factor

            self.day_weights[day] = weight

        # Normalize weights so total matches target
        total_weight = sum(self.day_weights.values())
        target_total_minutes = self.total_days * self.base_minutes_per_day
        normalization = target_total_minutes / total_weight if total_weight > 0 else 1.0

        for day in self.day_weights:
            self.day_weights[day] *= normalization

    def get_day_minutes(self, day_number: int) -> int:
        """Get recommended minutes for a specific day."""
        return int(self.day_weights.get(day_number, self.base_minutes_per_day))

    def get_workload_metrics(self, plan_days: List[Dict]) -> Dict[str, Any]:
        """Calculate workload balance metrics."""
        if not plan_days:
            return {
                "average_daily_load": 0,
                "peak_daily_load": 0,
                "load_variance": 0,
                "rest_day_frequency": self.break_frequency,
                "difficulty_progression": "gradual",
            }

        minutes_list = [d.get("estimated_minutes", 60) for d in plan_days]
        avg_load = sum(minutes_list) / len(minutes_list)
        peak_load = max(minutes_list)
        variance = sum((m - avg_load) ** 2 for m in minutes_list) / len(minutes_list)

        # Determine difficulty progression
        if len(minutes_list) >= 3:
            first_third = sum(minutes_list[: len(minutes_list) // 3]) / (len(minutes_list) // 3)
            last_third = sum(minutes_list[-(len(minutes_list) // 3) :]) / (len(minutes_list) // 3)
            if last_third > first_third * 1.5:
                progression = "intensive"
            elif last_third > first_third * 1.15:
                progression = "moderate"
            else:
                progression = "gradual"
        else:
            progression = "gradual"

        return {
            "average_daily_load": round(avg_load, 1),
            "peak_daily_load": peak_load,
            "load_variance": round(variance, 1),
            "rest_day_frequency": self.break_frequency,
            "difficulty_progression": progression,
        }


class DocumentTaskGenerator:
    """Generates document-specific learning tasks."""

    def __init__(self, db: Session, embedding_service: EmbeddingService):
        self.db = db
        self.embedding_service = embedding_service

    def get_document_structure(self, document_id: int, max_chunks: int = 50) -> Dict[str, Any]:
        """Extract document structure from chunks."""
        chunks = (
            self.db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index)
            .limit(max_chunks)
            .all()
        )

        if not chunks:
            return {"document_id": document_id, "sections": [], "total_chunks": 0}

        # Extract section structure
        sections = []
        current_section = None
        section_chunks = []

        for chunk in chunks:
            section_title = chunk.section_title or "Introduction"

            if section_title != current_section:
                if current_section:
                    sections.append(
                        {
                            "title": current_section,
                            "start_chunk": section_chunks[0].chunk_index,
                            "end_chunk": section_chunks[-1].chunk_index,
                            "chunk_count": len(section_chunks),
                            "estimated_reading_minutes": len(section_chunks) * 3,
                        }
                    )
                current_section = section_title
                section_chunks = [chunk]
            else:
                section_chunks.append(chunk)

        # Add last section
        if section_chunks:
            sections.append(
                {
                    "title": current_section,
                    "start_chunk": section_chunks[0].chunk_index,
                    "end_chunk": section_chunks[-1].chunk_index,
                    "chunk_count": len(section_chunks),
                    "estimated_reading_minutes": len(section_chunks) * 3,
                }
            )

        return {
            "document_id": document_id,
            "sections": sections,
            "total_chunks": len(chunks),
        }

    def generate_section_tasks(
        self,
        document_id: int,
        section: Dict[str, Any],
        learning_objectives: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """Generate learning tasks for a document section."""
        tasks = []

        # Reading task
        tasks.append(
            {
                "type": "read",
                "duration": section["estimated_reading_minutes"],
                "description": f"Read {section['title']} (chunks {section['start_chunk']}-{section['end_chunk']})",
                "document_references": [
                    {
                        "document_id": document_id,
                        "section": section["title"],
                        "start_chunk": section["start_chunk"],
                        "end_chunk": section["end_chunk"],
                    }
                ],
            }
        )

        # Review task
        tasks.append(
            {
                "type": "review",
                "duration": 15,
                "description": f"Review key concepts from {section['title']}",
                "document_references": [
                    {
                        "document_id": document_id,
                        "section": section["title"],
                    }
                ],
            }
        )

        # Practice task if learning objectives provided
        if learning_objectives:
            tasks.append(
                {
                    "type": "practice",
                    "duration": 20,
                    "description": f"Practice: {learning_objectives[0]}",
                    "document_references": [
                        {
                            "document_id": document_id,
                            "section": section["title"],
                        }
                    ],
                }
            )

        return tasks


class RetryManager:
    """Handles retry logic with exponential backoff."""

    def __init__(
        self,
        max_retries: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 30.0,
        exponential_base: float = 2.0,
    ):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base

    def calculate_delay(self, attempt: int) -> float:
        """Calculate delay for a given attempt number."""
        delay = self.base_delay * (self.exponential_base**attempt)
        return min(delay, self.max_delay)

    def execute_with_retry(self, func, *args, **kwargs) -> Tuple[Any, int, Optional[str]]:
        """
        Execute a function with retry logic.
        Returns: (result, attempt_count, error_message)
        """
        last_error = None

        for attempt in range(self.max_retries + 1):
            try:
                result = func(*args, **kwargs)
                return result, attempt, None
            except Exception as e:
                last_error = str(e)
                logger.warning(
                    "Attempt %d/%d failed: %s", attempt + 1, self.max_retries + 1, last_error
                )

                if attempt < self.max_retries:
                    delay = self.calculate_delay(attempt)
                    logger.info("Retrying in %.1f seconds...", delay)
                    time.sleep(delay)

        return None, self.max_retries + 1, last_error


class ExplainabilityEngine:
    """Generates explanations for learning plan decisions."""

    def __init__(self):
        pass

    def generate_plan_explanation(
        self,
        plan_context: Dict[str, Any],
        plan_days: List[Dict],
        workload_metrics: Dict[str, Any],
        knowledge_gaps: List[Dict],
        documents: List[Document],
    ) -> Dict[str, Any]:
        """Generate comprehensive explanation for the plan."""

        # Rationale for overall structure
        total_days = plan_context.get("total_days", 30)
        hours_per_day = plan_context.get("hours_per_day", 2.0)
        target_date = plan_context.get("target_date")

        rationale = f"This {total_days}-day learning plan is designed for {hours_per_day} hours of daily study. "
        if target_date:
            rationale += (
                f"The plan is structured to meet your target completion date of {target_date}. "
            )

        rationale += (
            "The plan follows a progressive difficulty curve, starting with foundational concepts "
            "and gradually building to more advanced topics."
        )

        # Daily structure reasoning
        daily_reasoning = (
            "Each day is structured with varied activities to maintain engagement and optimize retention. "
            "Reading sessions are followed by practice exercises to reinforce learning. "
            "Review periods are strategically placed to combat the forgetting curve. "
            "Rest days are included every 7 days to prevent burnout and allow for knowledge consolidation."
        )

        # Document usage explanation
        document_usage = []
        for doc in documents[:5]:
            doc_info = {
                "document": doc.original_filename,
                "usage": f"Primary source for content coverage and reference material",
            }
            document_usage.append(doc_info)

        # Knowledge gap addressing
        gap_addressing = []
        for gap in knowledge_gaps[:5]:
            gap_info = {
                "gap": gap.get("topic", "Unknown"),
                "strategy": f"Additional focus and practice exercises dedicated to this topic",
            }
            gap_addressing.append(gap_info)

        # Workload balance explanation
        workload_explanation = (
            f"Workload is balanced with an average of {workload_metrics['average_daily_load']:.0f} minutes per day. "
            f"Peak load days reach {workload_metrics['peak_daily_load']:.0f} minutes. "
            f"The difficulty progression is {workload_metrics['difficulty_progression']}, "
            "ensuring a sustainable learning curve."
        )

        # Adaptive considerations
        adaptive_considerations = (
            "This plan is designed to be adaptive. As you complete days and take quizzes, "
            "the system will track your performance and adjust future content. "
            "If you're struggling with certain topics, additional practice will be incorporated. "
            "If you're excelling, the plan can be accelerated or enriched with advanced material."
        )

        return {
            "rationale": rationale,
            "daily_structure_reasoning": daily_reasoning,
            "document_usage": document_usage,
            "knowledge_gap_addressing": gap_addressing,
            "workload_balance": workload_explanation,
            "adaptive_considerations": adaptive_considerations,
        }


class AgenticLearningPlanner:
    """
    Main agentic learning planner service.

    Orchestrates plan generation, adaptation, and management with:
    - AI-powered content generation
    - Workload balancing
    - Document-specific task generation
    - Adaptive updates
    - Retry/error handling
    - Explainability
    """

    def __init__(self, db: Session, embedding_service: EmbeddingService):
        self.db = db
        self.embedding_service = embedding_service
        self.provider = settings.ai_provider
        self.model = settings.ai_chat_model
        self.api_key = settings.ai_api_key
        self.api_base = settings.ai_api_base

        # Components
        self.workload_balancer: Optional[WorkloadBalancer] = None
        self.document_task_generator = DocumentTaskGenerator(db, embedding_service)
        self.retry_manager = RetryManager()
        self.explainability_engine = ExplainabilityEngine()

    def generate_plan(
        self,
        user_id: int,
        goal_id: Optional[int] = None,
        document_ids: Optional[List[int]] = None,
        target_date: Optional[date] = None,
        total_days: int = 30,
        hours_per_day: float = 2.0,
        title: Optional[str] = None,
        description: Optional[str] = None,
        focus_areas: Optional[List[str]] = None,
        learning_style: Optional[str] = None,
    ) -> Tuple[LearningPlan, Dict[str, Any]]:
        """
        Generate a comprehensive learning plan.

        Returns:
            Tuple of (LearningPlan, metadata_dict)
        """
        # Validate user
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            raise LearningPlanError("User not found")

        # Calculate total_days from target_date if provided
        if target_date and not total_days:
            total_days = max(1, (target_date - date.today()).days)

        # Get learning goal if provided
        goal = None
        if goal_id:
            goal = (
                self.db.query(LearningGoal)
                .filter(LearningGoal.id == goal_id, LearningGoal.user_id == user_id)
                .first()
            )

        # Get documents
        documents = []
        if document_ids:
            documents = (
                self.db.query(Document)
                .filter(
                    Document.id.in_(document_ids),
                    readable_documents(user_id),
                    Document.status == DocumentStatus.COMPLETED,
                )
                .all()
            )

        # Get knowledge gaps
        knowledge_gaps = self._get_knowledge_gaps(user_id)

        # Get quiz performance
        quiz_performance = self._get_quiz_performance(user_id)

        # Initialize workload balancer
        self.workload_balancer = WorkloadBalancer(
            total_days=total_days,
            hours_per_day=hours_per_day,
        )

        # Generate plan days
        plan_context = {
            "user_id": user_id,
            "goal": goal,
            "documents": documents,
            "total_days": total_days,
            "hours_per_day": hours_per_day,
            "target_date": target_date,
            "focus_areas": focus_areas,
            "learning_style": learning_style,
            "title": title,
            "description": description,
            "knowledge_gaps": knowledge_gaps,
            "quiz_performance": quiz_performance,
        }

        plan_days, generation_metadata = self._generate_plan_days(plan_context)

        # Generate explanation
        workload_metrics = self.workload_balancer.get_workload_metrics(plan_days)
        explanation = self.explainability_engine.generate_plan_explanation(
            plan_context=plan_context,
            plan_days=plan_days,
            workload_metrics=workload_metrics,
            knowledge_gaps=knowledge_gaps,
            documents=documents,
        )

        # Create the plan
        start_date = date.today()
        end_date = start_date + timedelta(days=total_days)

        plan = LearningPlan(
            user_id=user_id,
            goal_id=goal_id if goal else None,
            title=title or (goal.title if goal else f"Learning Plan - {start_date}"),
            description=description,
            total_days=total_days,
            start_date=start_date,
            end_date=end_date,
            hours_per_day=hours_per_day,
            document_ids=",".join(map(str, document_ids)) if document_ids else None,
            ai_model=(
                settings.ai_chat_model
                if generation_metadata.get("method") == "ai_generation"
                else None
            ),
            learning_style=learning_style,
            difficulty_progression=workload_metrics.get("difficulty_progression", "gradual"),
            workload_balance_score=1.0 - min(1.0, workload_metrics.get("load_variance", 0) / 1000),
            plan_explanation=json.dumps(explanation),
            is_active=True,
        )

        self.db.add(plan)
        self.db.flush()

        # Create plan days
        for day_data in plan_days:
            plan_day = LearningPlanDay(
                plan_id=plan.id,
                day_number=day_data["day_number"],
                scheduled_date=start_date + timedelta(days=day_data["day_number"] - 1),
                title=day_data["title"],
                description=day_data.get("description"),
                activities=json.dumps(day_data.get("activities", [])),
                document_sections=json.dumps(day_data.get("document_sections", {})),
                estimated_minutes=day_data.get("estimated_minutes", int(hours_per_day * 60)),
            )
            self.db.add(plan_day)

        self.db.commit()
        self.db.refresh(plan)

        metadata = {
            "explanation": explanation,
            "workload_metrics": workload_metrics,
            "generation_metadata": generation_metadata,
        }

        return plan, metadata

    def _generate_plan_days(self, context: Dict[str, Any]) -> Tuple[List[Dict], Dict]:
        """Generate plan days using AI with fallback to template-based generation."""

        documents = context.get("documents", [])

        # Build document context
        document_context = self._build_document_context(documents)

        # Try AI generation first
        try:
            plan_days = self._generate_with_ai(
                context=context,
                document_context=document_context,
            )
            return plan_days, {"method": "ai_generation", "model": self.model}
        except Exception:
            # Deliberate boundary: any provider or parsing failure degrades to
            # the deterministic template plan rather than failing the request.
            logger.warning(
                "AI plan generation failed; using template-based generation", exc_info=True
            )

        # Fallback to template-based generation
        plan_days = self._generate_with_template(
            context=context,
            document_context=document_context,
        )
        return plan_days, {"method": "template_generation", "fallback": True}

    def _generate_with_ai(self, context: Dict[str, Any], document_context: str) -> List[Dict]:
        """Generate plan using AI API."""

        if not self.api_key:
            raise RuntimeError(f"No API key configured for provider '{self.provider}'")

        plan_days = []
        total_days = context["total_days"]
        for start_day in range(1, total_days + 1, 15):
            batch_size = min(15, total_days - start_day + 1)
            batch_context = {
                **context,
                "generation_start_day": start_day,
                "generation_days": batch_size,
            }
            prompt = self._build_ai_prompt(batch_context, document_context)

            def api_call():
                return chat_completion(
                    [
                        {
                            "role": "system",
                            "content": (
                                "You are an expert learning coach who designs realistic, motivating, "
                                "day-by-day study plans. Sequence topics so each day builds on the last, "
                                "prioritise the learner's weak areas, and tie activities to their actual "
                                "materials when provided. Each day's activity durations must add up to the "
                                "day's time budget. Respond with ONLY a valid JSON array."
                            ),
                        },
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.7,
                    max_tokens=4000,
                    timeout=120.0,
                )

            result, attempts, error = self.retry_manager.execute_with_retry(api_call)
            if error:
                raise RuntimeError(f"AI plan generation failed after {attempts} attempts: {error}")
            try:
                batch = self._coerce_plan_days(result)
            except (json.JSONDecodeError, ValueError) as e:
                raise ValueError(f"Failed to parse AI plan response: {e}") from e
            if len(batch) != batch_size:
                raise ValueError(f"AI returned {len(batch)} of {batch_size} requested days")
            plan_days.extend(
                self._validate_plan_day(day, start_day + i, context) for i, day in enumerate(batch)
            )
        return plan_days

    @staticmethod
    def _coerce_plan_days(result: str) -> List[Dict]:
        """Parse the model's plan output into a list of day dicts.

        Robust to the two things models do even when told not to: wrapping the
        JSON in ```json fences, and returning an object like {"days": [...]}
        instead of a bare array.
        """
        text = (result or "").strip()
        if text.startswith("```"):
            # Drop the opening fence (``` or ```json) and the closing fence.
            text = text.split("\n", 1)[-1] if "\n" in text else text
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()

        data = json.loads(text)
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            # Bare array is preferred, but accept the common object wrappers.
            for key in ("days", "plan", "plan_days", "schedule", "learning_plan"):
                if isinstance(data.get(key), list):
                    return data[key]
        raise ValueError("expected a JSON array of days")

    def _generate_with_template(self, context: Dict[str, Any], document_context: str) -> List[Dict]:
        """Generate plan using template-based approach (fallback)."""

        total_days = context["total_days"]
        goal = context.get("goal")
        documents = context.get("documents", [])
        knowledge_gaps = context.get("knowledge_gaps", [])
        focus_areas = context.get("focus_areas") or []

        plan_days = []
        goal_title = (
            goal.title if goal else context.get("title") or ", ".join(focus_areas) or "the subject"
        )

        # Phase 1: Foundation (first 30%)
        foundation_days = max(1, int(total_days * 0.3))
        for day in range(1, foundation_days + 1):
            minutes = self.workload_balancer.get_day_minutes(day)
            activities = self._create_foundation_day_activities(
                day=day,
                goal_title=goal_title,
                documents=documents,
                minutes=minutes,
            )
            plan_days.append(
                self._validate_plan_day(
                    {
                        "title": f"Day {day}: Foundations of {goal_title}",
                        "description": f"Introduction to core concepts",
                        "activities": activities,
                        "estimated_minutes": minutes,
                    },
                    day,
                    context,
                )
            )

        # Phase 2: Core learning (next 50%)
        core_days = max(1, int(total_days * 0.5))
        for day in range(foundation_days + 1, foundation_days + core_days + 1):
            minutes = self.workload_balancer.get_day_minutes(day)
            day_in_phase = day - foundation_days

            # Rotate through documents if available
            doc_index = (day_in_phase - 1) % max(1, len(documents)) if documents else 0
            current_doc = documents[doc_index] if documents else None

            # Focus on knowledge gaps periodically
            gap_index = (day_in_phase - 1) % max(1, len(knowledge_gaps)) if knowledge_gaps else 0
            current_gap = knowledge_gaps[gap_index] if knowledge_gaps else None

            activities = self._create_core_learning_activities(
                day=day,
                documents=documents,
                current_doc=current_doc,
                knowledge_gap=current_gap,
                focus_areas=focus_areas,
                minutes=minutes,
            )

            plan_days.append(
                self._validate_plan_day(
                    {
                        "title": f"Day {day}: Deep Dive - {focus_areas[(day_in_phase - 1) % len(focus_areas)] if focus_areas else 'Core Concepts'}",
                        "description": f"Building on foundational knowledge",
                        "activities": activities,
                        "estimated_minutes": minutes,
                    },
                    day,
                    context,
                )
            )

        # Phase 3: Advanced & Review (remaining 20%)
        for day in range(foundation_days + core_days + 1, total_days + 1):
            minutes = self.workload_balancer.get_day_minutes(day)
            day_in_phase = day - foundation_days - core_days

            # Every 7th day is a rest/review day
            if day % 7 == 0:
                activities = self._create_rest_day_activities(minutes)
                title = f"Day {day}: Review & Rest"
            else:
                activities = self._create_advanced_learning_activities(
                    day=day,
                    documents=documents,
                    knowledge_gaps=knowledge_gaps,
                    minutes=minutes,
                )
                title = f"Day {day}: Advanced Topics & Integration"

            plan_days.append(
                self._validate_plan_day(
                    {
                        "title": title,
                        "description": "Advanced concepts and comprehensive review",
                        "activities": activities,
                        "estimated_minutes": minutes,
                    },
                    day,
                    context,
                )
            )

        return plan_days

    def _create_foundation_day_activities(
        self, day: int, goal_title: str, documents: List[Document], minutes: int
    ) -> List[Dict]:
        """Create activities for foundation phase days."""
        activities = [
            {
                "type": "read",
                "duration": min(30, int(minutes * 0.3)),
                "description": f"Read introduction to {goal_title}",
            },
            {
                "type": "video",
                "duration": min(20, int(minutes * 0.2)),
                "description": "Watch introductory video on core concepts",
            },
            {
                "type": "practice",
                "duration": min(20, int(minutes * 0.2)),
                "description": "Complete basic exercises",
            },
            {
                "type": "review",
                "duration": min(10, int(minutes * 0.1)),
                "description": "Review key terms and concepts",
            },
        ]
        return activities

    def _create_core_learning_activities(
        self,
        day: int,
        documents: List[Document],
        current_doc: Optional[Document],
        knowledge_gap: Optional[Dict],
        focus_areas: List[str],
        minutes: int,
    ) -> List[Dict]:
        """Create activities for core learning phase."""
        activities = []

        # Main reading/study activity
        if current_doc:
            activities.append(
                {
                    "type": "read",
                    "duration": int(minutes * 0.35),
                    "description": f"Study {current_doc.original_filename}",
                    "document_references": [{"document_id": current_doc.id}],
                }
            )
        else:
            topic = focus_areas[(day - 1) % len(focus_areas)] if focus_areas else "core concepts"
            activities.append(
                {
                    "type": "read",
                    "duration": int(minutes * 0.35),
                    "description": f"Study {topic}",
                }
            )

        # Practice activity
        if knowledge_gap:
            activities.append(
                {
                    "type": "practice",
                    "duration": int(minutes * 0.3),
                    "description": f"Focused practice on: {knowledge_gap.get('topic', 'weak area')}",
                }
            )
        else:
            activities.append(
                {
                    "type": "practice",
                    "duration": int(minutes * 0.25),
                    "description": "Complete practice exercises",
                }
            )

        # Quiz activity
        activities.append(
            {
                "type": "quiz",
                "duration": min(15, int(minutes * 0.15)),
                "description": "Take a short quiz to test understanding",
            }
        )

        # Review
        activities.append(
            {
                "type": "review",
                "duration": min(10, int(minutes * 0.15)),
                "description": "Review and summarize key learnings",
            }
        )

        return activities

    def _create_advanced_learning_activities(
        self,
        day: int,
        documents: List[Document],
        knowledge_gaps: List[Dict],
        minutes: int,
    ) -> List[Dict]:
        """Create activities for advanced learning phase."""
        activities = [
            {
                "type": "project",
                "duration": int(minutes * 0.4),
                "description": "Work on integrative project applying multiple concepts",
            },
            {
                "type": "practice",
                "duration": int(minutes * 0.25),
                "description": "Advanced practice problems",
            },
            {
                "type": "review",
                "duration": int(minutes * 0.2),
                "description": "Review connections between concepts",
            },
            {
                "type": "quiz",
                "duration": min(15, int(minutes * 0.15)),
                "description": "Comprehensive quiz",
            },
        ]
        return activities

    def _create_rest_day_activities(self, minutes: int) -> List[Dict]:
        """Create activities for rest/light review days."""
        return [
            {
                "type": "review",
                "duration": min(30, int(minutes * 0.5)),
                "description": "Light review of the past week's material",
            },
            {
                "type": "read",
                "duration": min(20, int(minutes * 0.3)),
                "description": "Casual reading of supplementary material",
            },
            {
                "type": "rest",
                "duration": int(minutes * 0.2),
                "description": "Rest and let knowledge consolidate",
            },
        ]

    def _validate_plan_day(self, day: Dict, day_number: int, context: Dict) -> Dict[str, Any]:
        """Validate and enrich a plan day."""
        hours_per_day = context.get("hours_per_day", 2.0)
        default_minutes = int(hours_per_day * 60)

        validated = {
            "day_number": day_number,
            "title": day.get("title", f"Day {day_number}"),
            "description": day.get("description", ""),
            "activities": day.get("activities", []),
            "document_sections": day.get("document_sections", {}),
            "estimated_minutes": day.get("estimated_minutes", default_minutes),
        }

        # Ensure activities sum close to estimated minutes
        activity_total = sum(a.get("duration", 0) for a in validated["activities"])
        if activity_total == 0:
            # Add default activities if none provided
            validated["activities"] = [
                {
                    "type": "read",
                    "duration": int(default_minutes * 0.4),
                    "description": "Study assigned material",
                },
                {
                    "type": "practice",
                    "duration": int(default_minutes * 0.3),
                    "description": "Complete practice exercises",
                },
                {
                    "type": "review",
                    "duration": int(default_minutes * 0.2),
                    "description": "Review key concepts",
                },
                {
                    "type": "quiz",
                    "duration": min(10, int(default_minutes * 0.1)),
                    "description": "Quick knowledge check",
                },
            ]

        return validated

    def _build_document_context(self, documents: List[Document]) -> str:
        """Build context string from documents."""
        if not documents:
            return "No documents provided."

        context_parts = []
        for doc in documents[:5]:
            # Get document structure
            doc_structure = self.document_task_generator.get_document_structure(doc.id)
            sections = doc_structure.get("sections", [])
            section_titles = [s["title"] for s in sections[:5]]

            context_parts.append(
                f"Document: {doc.original_filename}\n"
                f"  Sections: {', '.join(section_titles) if section_titles else 'No sections identified'}\n"
                f"  Total chunks: {doc_structure.get('total_chunks', 0)}"
            )

        return "\n\n".join(context_parts)

    def _build_ai_prompt(self, context: Dict[str, Any], document_context: str) -> str:
        """Build prompt for AI plan generation."""
        goal = context.get("goal")
        title = context.get("title")
        description = context.get("description")
        knowledge_gaps = context.get("knowledge_gaps", [])
        quiz_performance = context.get("quiz_performance", {})
        focus_areas = context.get("focus_areas") or []
        learning_style = context.get("learning_style", "mixed")
        total_days = context["total_days"]
        generation_start_day = context.get("generation_start_day", 1)
        generation_days = context.get("generation_days", total_days)
        generation_end_day = generation_start_day + generation_days - 1
        hours_per_day = context["hours_per_day"]
        language = context.get("language", "en")

        goal_info = (
            f"Learning Goal: {goal.title}\nDescription: {goal.description or ''}\n"
            if goal
            else f"Learning Goal: {title}\nDescription: {description or ''}\n" if title else ""
        )

        gaps_info = ""
        if knowledge_gaps:
            gaps_info = "\nKnowledge Gaps to Address:\n"
            for gap in knowledge_gaps[:5]:
                gaps_info += f"- {gap['topic']}: {gap.get('description', 'Needs improvement')}\n"

        performance_info = ""
        if quiz_performance:
            performance_info = (
                f"\nQuiz Performance:\n"
                f"- Average Score: {quiz_performance.get('average_score', 0):.1f}%\n"
                f"- Weak Areas: {', '.join(quiz_performance.get('weak_areas', []))}\n"
            )

        focus_info = f"\nFocus Areas: {', '.join(focus_areas)}\n" if focus_areas else ""
        style_info = f"\nLearning Style: {learning_style}\n"

        language_instruction = ""
        if language == "uz":
            language_instruction = "Rejalarni o'zbek tilida tuzing."
        elif language == "ru":
            language_instruction = "Составьте план на русском языке."

        daily_minutes = int(round(hours_per_day * 60))

        prompt = f"""Create days {generation_start_day}–{generation_end_day} of a {total_days}-day learning plan. Return exactly {generation_days} day objects, numbered {generation_start_day} through {generation_end_day}.

{goal_info}
{performance_info}
{gaps_info}
{focus_info}
{style_info}

Requirements:
- About {daily_minutes} minutes of study per day. Each day's activity durations must add up to roughly this budget.
- Mix activity types (reading, practice, review, quizzes) and give each activity a specific, actionable description tied to a real topic or section — not "study the material".
- Build progressively from fundamentals to advanced, so each day depends on earlier ones.
- Prioritise the weak areas and knowledge gaps listed above.
- Reference the actual materials below (by title/section) whenever relevant.
- Include a lighter "rest"/review day roughly every 6–7 days.
{language_instruction}

Available Materials:
{document_context}

Return ONLY a JSON array of day objects in exactly this shape (no prose, no code fences):
[
  {{
    "day_number": 1,
    "title": "Short title for the day",
    "description": "One sentence on the day's focus",
    "activities": [
      {{"type": "read", "duration": 30, "description": "Read section 1.2 on X"}},
      {{"type": "practice", "duration": 20, "description": "Work through 5 problems on X"}},
      {{"type": "quiz", "duration": 10, "description": "Short self-check quiz on X"}}
    ],
    "document_sections": {{"document_id": 1, "sections": ["Chapter 1"]}}
  }}
]

Valid activity "type" values: read, practice, review, quiz, video, project, rest."""

        return prompt

    def adapt_plan(
        self,
        user_id: int,
        plan_id: int,
        feedback: Optional[str] = None,
        performance_data: Optional[Dict[str, Any]] = None,
        new_constraints: Optional[Dict[str, Any]] = None,
    ) -> Tuple[LearningPlan, Dict[str, Any]]:
        """
        Adapt an existing plan based on performance and feedback.
        """
        plan = (
            self.db.query(LearningPlan)
            .filter(LearningPlan.id == plan_id, LearningPlan.user_id == user_id)
            .first()
        )
        if not plan:
            raise LearningPlanError("Plan not found")

        if plan.is_completed:
            raise LearningPlanError("Cannot adapt a completed plan")

        # Get current progress
        completed_days = (
            self.db.query(LearningPlanDay)
            .filter(LearningPlanDay.plan_id == plan_id, LearningPlanDay.is_completed.is_(True))
            .count()
        )

        remaining_days = plan.total_days - completed_days
        if remaining_days <= 0:
            raise LearningPlanError("No remaining days to adapt")

        # Get current day's plan days that are not completed
        future_days = (
            self.db.query(LearningPlanDay)
            .filter(
                LearningPlanDay.plan_id == plan_id,
                LearningPlanDay.is_completed.is_(False),
            )
            .order_by(LearningPlanDay.day_number)
            .all()
        )

        # Analyze performance data
        adaptation_reasons = []
        if performance_data:
            avg_score = performance_data.get("average_quiz_score", 0)
            if avg_score < 60:
                adaptation_reasons.append("Low quiz scores detected - adding more practice")
            elif avg_score > 90:
                adaptation_reasons.append("High quiz scores detected - accelerating pace")

            struggling_topics = performance_data.get("struggling_topics", [])
            if struggling_topics:
                adaptation_reasons.append(f"Focusing on: {', '.join(struggling_topics[:3])}")

        if feedback:
            adaptation_reasons.append(f"User feedback: {feedback}")

        if new_constraints:
            new_hours = new_constraints.get("hours_per_day")
            if new_hours:
                plan.hours_per_day = new_hours
                adaptation_reasons.append(f"Adjusted daily hours to {new_hours}")

        # Update workload balancer with new parameters
        self.workload_balancer = WorkloadBalancer(
            total_days=remaining_days,
            hours_per_day=plan.hours_per_day,
        )

        # Regenerate future days
        new_day_plans = self._regenerate_remaining_days(
            plan=plan,
            future_days=future_days,
            performance_data=performance_data,
            feedback=feedback,
        )

        # Update the plan
        plan.adaptation_count += 1
        plan.last_adapted_at = datetime.now(timezone.utc)

        # Update future day records
        for i, day_plan in enumerate(new_day_plans):
            if i < len(future_days):
                future_day = future_days[i]
                future_day.title = day_plan["title"]
                future_day.description = day_plan.get("description")
                future_day.activities = json.dumps(day_plan.get("activities", []))
                future_day.estimated_minutes = day_plan.get("estimated_minutes", 60)
            else:
                # Create new day if needed
                new_day = LearningPlanDay(
                    plan_id=plan.id,
                    day_number=completed_days + i + 1,
                    scheduled_date=plan.start_date + timedelta(days=completed_days + i),
                    title=day_plan["title"],
                    description=day_plan.get("description"),
                    activities=json.dumps(day_plan.get("activities", [])),
                    estimated_minutes=day_plan.get("estimated_minutes", 60),
                )
                self.db.add(new_day)

        self.db.commit()
        self.db.refresh(plan)

        metadata = {
            "adaptation_reasons": adaptation_reasons,
            "days_adapted": len(new_day_plans),
            "remaining_days": remaining_days,
        }

        return plan, metadata

    def _regenerate_remaining_days(
        self,
        plan: LearningPlan,
        future_days: List[LearningPlanDay],
        performance_data: Optional[Dict],
        feedback: Optional[str],
    ) -> List[Dict]:
        """Regenerate plan days for remaining duration."""
        remaining = len(future_days)

        # Adjust based on performance
        if performance_data:
            avg_score = performance_data.get("average_quiz_score", 70)
            if avg_score < 60:
                # Need more practice - adjust activity mix
                practice_boost = 1.3
            elif avg_score > 90:
                # Can move faster - reduce redundancy
                practice_boost = 0.8
            else:
                practice_boost = 1.0
        else:
            practice_boost = 1.0

        new_plans = []
        for i in range(remaining):
            day_num = i + 1
            minutes = self.workload_balancer.get_day_minutes(day_num)

            # Every 7th day is rest
            if (day_num + future_days[0].day_number - 1) % 7 == 0:
                activities = self._create_rest_day_activities(minutes)
                title = f"Day {future_days[0].day_number + i}: Review & Rest"
            else:
                activities = [
                    {
                        "type": "read",
                        "duration": int(minutes * 0.3 * practice_boost),
                        "description": "Study new material",
                    },
                    {
                        "type": "practice",
                        "duration": int(minutes * 0.35 * practice_boost),
                        "description": "Practice exercises with focus on weak areas",
                    },
                    {
                        "type": "quiz",
                        "duration": min(15, int(minutes * 0.15)),
                        "description": "Knowledge check",
                    },
                    {
                        "type": "review",
                        "duration": max(5, int(minutes * 0.2)),
                        "description": "Review and consolidate",
                    },
                ]
                title = f"Day {future_days[0].day_number + i}: Continued Learning"

            new_plans.append(
                {
                    "day_number": future_days[0].day_number + i,
                    "title": title,
                    "description": f"Adapted based on performance",
                    "activities": activities,
                    "estimated_minutes": minutes,
                }
            )

        return new_plans

    def _get_knowledge_gaps(self, user_id: int) -> List[Dict]:
        """Get user's knowledge gaps."""
        gaps = (
            self.db.query(KnowledgeGap)
            .filter(
                KnowledgeGap.user_id == user_id,
                KnowledgeGap.is_resolved.is_(False),
            )
            .order_by(
                # severity is stored as text; rank it explicitly so "high"
                # sorts above "medium" (lexicographic order would not).
                case(
                    (KnowledgeGap.severity == "critical", 4),
                    (KnowledgeGap.severity == "high", 3),
                    (KnowledgeGap.severity == "medium", 2),
                    else_=1,
                ).desc(),
                KnowledgeGap.detected_at.desc(),
            )
            .limit(10)
            .all()
        )

        return [
            {
                "id": gap.id,
                "topic": gap.topic,
                "description": gap.description,
                "severity": gap.severity,
            }
            for gap in gaps
        ]

    def _get_quiz_performance(self, user_id: int) -> Optional[Dict]:
        """Get user's quiz performance summary."""
        attempts = (
            self.db.query(QuizAttempt)
            .filter(
                QuizAttempt.user_id == user_id,
                QuizAttempt.status == "completed",
            )
            .all()
        )

        if not attempts:
            return None

        total_attempts = len(attempts)
        average_score = sum(a.score for a in attempts) / total_attempts

        # Find weak areas
        weak_areas = []
        for attempt in attempts:
            if attempt.score < 70:
                quiz = attempt.quiz
                if quiz.topic and quiz.topic not in weak_areas:
                    weak_areas.append(quiz.topic)

        return {
            "total_attempts": total_attempts,
            "average_score": average_score,
            "weak_areas": weak_areas[:5],
        }

    def mark_day_completed(
        self, user_id: int, plan_id: int, day_number: int, time_spent: Optional[int] = None
    ) -> LearningPlanDay:
        """Mark a plan day as completed."""
        plan = (
            self.db.query(LearningPlan)
            .filter(LearningPlan.id == plan_id, LearningPlan.user_id == user_id)
            .first()
        )
        if not plan:
            raise LearningPlanError("Plan not found")

        plan_day = (
            self.db.query(LearningPlanDay)
            .filter(
                LearningPlanDay.plan_id == plan_id,
                LearningPlanDay.day_number == day_number,
            )
            .first()
        )
        if not plan_day:
            raise LearningPlanError("Day not found")

        previous_incomplete = (
            self.db.query(LearningPlanDay)
            .filter(
                LearningPlanDay.plan_id == plan_id,
                LearningPlanDay.day_number < day_number,
                LearningPlanDay.is_completed.is_(False),
            )
            .first()
        )
        if previous_incomplete:
            raise LearningPlanError(f"Complete day {previous_incomplete.day_number} first")

        plan_day.is_completed = True
        plan_day.completed_at = datetime.now(timezone.utc)
        if time_spent:
            plan_day.user_notes = f"Time spent: {time_spent} minutes"

        # Update plan progress
        self._update_plan_progress(plan)

        self.db.commit()
        self.db.refresh(plan_day)

        return plan_day

    def mark_day_incomplete(self, user_id: int, plan_id: int, day_number: int) -> LearningPlanDay:
        """Undo a completion.

        Mirrors the ordering rule in `mark_day_completed`: days are completed in
        order, so only the latest completed day can be undone. Undoing the last
        day of a finished plan reopens the plan, and makes it active again only
        when the user has no other active plan.
        """
        plan = (
            self.db.query(LearningPlan)
            .filter(LearningPlan.id == plan_id, LearningPlan.user_id == user_id)
            .first()
        )
        if not plan:
            raise LearningPlanError("Plan not found")

        plan_day = (
            self.db.query(LearningPlanDay)
            .filter(
                LearningPlanDay.plan_id == plan_id,
                LearningPlanDay.day_number == day_number,
            )
            .first()
        )
        if not plan_day:
            raise LearningPlanError("Day not found")
        if not plan_day.is_completed:
            return plan_day

        later_completed = (
            self.db.query(LearningPlanDay)
            .filter(
                LearningPlanDay.plan_id == plan_id,
                LearningPlanDay.day_number > day_number,
                LearningPlanDay.is_completed.is_(True),
            )
            .order_by(LearningPlanDay.day_number.desc())
            .first()
        )
        if later_completed:
            raise LearningPlanError(f"Undo day {later_completed.day_number} first")

        plan_day.is_completed = False
        plan_day.completed_at = None

        if plan.is_completed:
            plan.is_completed = False
            plan.completed_at = None
            other_active = (
                self.db.query(LearningPlan.id)
                .filter(
                    LearningPlan.user_id == user_id,
                    LearningPlan.id != plan.id,
                    LearningPlan.is_active.is_(True),
                    LearningPlan.is_completed.is_(False),
                )
                .first()
            )
            plan.is_active = other_active is None

        self._update_plan_progress(plan)

        self.db.commit()
        self.db.refresh(plan_day)

        return plan_day

    def _update_plan_progress(self, plan: LearningPlan) -> None:
        """Update plan completion percentage."""
        # Sessions run with autoflush=False, so pending day updates must be
        # flushed before the completed-day count query can see them.
        self.db.flush()
        total_days = plan.total_days
        completed_days = (
            self.db.query(LearningPlanDay)
            .filter(LearningPlanDay.plan_id == plan.id, LearningPlanDay.is_completed.is_(True))
            .count()
        )

        plan.completion_percentage = (completed_days / total_days) * 100.0
        plan.current_day = completed_days + 1

        if completed_days >= total_days:
            plan.is_completed = True
            plan.completed_at = datetime.now(timezone.utc)
            plan.is_active = False

    def get_plan_progress(self, user_id: int, plan_id: int) -> Dict[str, Any]:
        """Get detailed progress for a plan."""
        plan = (
            self.db.query(LearningPlan)
            .filter(LearningPlan.id == plan_id, LearningPlan.user_id == user_id)
            .first()
        )
        if not plan:
            raise LearningPlanError("Plan not found")

        days_completed = (
            self.db.query(LearningPlanDay)
            .filter(LearningPlanDay.plan_id == plan_id, LearningPlanDay.is_completed.is_(True))
            .count()
        )

        days_remaining = plan.total_days - days_completed
        expected_completion = (date.today() - plan.start_date).days + 1
        on_track = days_completed >= expected_completion * (days_completed / plan.total_days)

        return {
            "plan_id": plan.id,
            "total_days": plan.total_days,
            "current_day": plan.current_day,
            "days_completed": days_completed,
            "days_remaining": days_remaining,
            "completion_percentage": plan.completion_percentage,
            "on_track": on_track,
            "projected_completion_date": plan.end_date if on_track else None,
        }


def get_agentic_planner() -> AgenticLearningPlanner:
    """Dependency for getting AgenticLearningPlanner."""
    from ..ai import get_embedding_service
    from ..database import get_db

    db = next(get_db())
    embedding_service = get_embedding_service()

    return AgenticLearningPlanner(db, embedding_service)
