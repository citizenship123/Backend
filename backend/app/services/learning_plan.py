"""
Learning Plan service for generating personalized study plans.
"""

import json
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from ..config import settings
from ..database import get_db
from ..models.document import Document, DocumentChunk
from ..models.learning import KnowledgeGap, LearningGoal, LearningPlan, LearningPlanDay
from ..models.quiz import QuizAttempt, QuizDifficulty
from ..models.user import User
from .embedding import EmbeddingService, get_embedding_service


class LearningPlanService:
    """Service for generating and managing learning plans."""

    def __init__(self, db: Session, embedding_service: EmbeddingService):
        self.db = db
        self.embedding_service = embedding_service
        self.provider = settings.ai_provider
        self.model = settings.openrouter_model if self.provider == "openrouter" else settings.openai_model
        self.api_key = settings.openrouter_api_key if self.provider == "openrouter" else settings.openai_api_key
        
        if self.provider == "openrouter":
            self.api_base = "https://openrouter.ai/api/v1"
        else:
            self.api_base = "https://api.openai.com/v1"

    def generate_learning_plan(
        self,
        user_id: int,
        goal_id: Optional[int] = None,
        document_ids: Optional[List[int]] = None,
        total_days: int = 30,
        hours_per_day: float = 2.0,
        title: Optional[str] = None,
        description: Optional[str] = None,
    ) -> LearningPlan:
        """
        Generate a personalized learning plan.

        Args:
            user_id: User ID
            goal_id: Optional learning goal ID
            document_ids: Documents to base plan on
            total_days: Duration of plan in days
            hours_per_day: Study hours per day
            title: Plan title
            description: Plan description

        Returns:
            Generated LearningPlan
        """
        # Get user
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Get goal if provided
        goal = None
        if goal_id:
            goal = (
                self.db.query(LearningGoal)
                .filter(LearningGoal.id == goal_id, LearningGoal.user_id == user_id)
                .first()
            )
            if not goal:
                raise HTTPException(status_code=404, detail="Learning goal not found")

        # Get documents
        documents = []
        if document_ids:
            documents = (
                self.db.query(Document)
                .filter(
                    Document.id.in_(document_ids),
                    Document.user_id == user_id,
                )
                .all()
            )

        # Calculate dates
        start_date = date.today()
        end_date = start_date + timedelta(days=total_days)

        # Get knowledge gaps
        knowledge_gaps = self.get_user_knowledge_gaps(user_id)

        # Get quiz performance
        quiz_performance = self.get_quiz_performance_summary(user_id)

        # Generate plan using AI
        plan_days = self._generate_plan_with_ai(
            user=user,
            goal=goal,
            documents=documents,
            total_days=total_days,
            hours_per_day=hours_per_day,
            knowledge_gaps=knowledge_gaps,
            quiz_performance=quiz_performance,
            language=user.preferred_language,
        )

        # Create plan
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
            ai_model=settings.openai_model,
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
                estimated_minutes=int(hours_per_day * 60),
            )
            self.db.add(plan_day)

        self.db.commit()
        self.db.refresh(plan)

        return plan

    def _generate_plan_with_ai(
        self,
        user: User,
        total_days: int,
        hours_per_day: float,
        goal: Optional[LearningGoal] = None,
        documents: Optional[List[Document]] = None,
        knowledge_gaps: Optional[List[Dict]] = None,
        quiz_performance: Optional[Dict] = None,
        language: str = "en",
    ) -> List[Dict[str, Any]]:
        """Generate learning plan days using AI."""

        # Build context from documents
        document_context = ""
        if documents:
            for doc in documents[:5]:  # Limit to 5 documents
                doc_chunks = (
                    self.db.query(DocumentChunk)
                    .filter(DocumentChunk.document_id == doc.id)
                    .limit(3)
                    .all()
                )
                if doc_chunks:
                    content_preview = doc_chunks[0].content[:500]
                    document_context += f"- {doc.original_filename}: {content_preview}...\n\n"

        # Build prompt
        prompt = self._build_plan_generation_prompt(
            goal=goal,
            document_context=document_context,
            total_days=total_days,
            hours_per_day=hours_per_day,
            knowledge_gaps=knowledge_gaps,
            quiz_performance=quiz_performance,
            language=language,
        )

        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            if self.provider == "openrouter":
                headers.update({
                    "HTTP-Referer": "https://ilm-ai.com",
                    "X-Title": "Ilm AI"
                })

            payload = {
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are an expert educational planner. Create detailed, realistic, and adaptive day-by-day learning plans.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.7,
                "max_tokens": 4000,
            }

            with httpx.Client() as client:
                response = client.post(
                    f"{self.api_base}/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=120.0
                )
                response.raise_for_status()
                response_data = response.json()
                
            plan_json = response_data["choices"][0]["message"]["content"]
            plan_days = json.loads(plan_json)

            # Validate plan days
            validated_days = []
            for i, day in enumerate(plan_days[:total_days], 1):
                validated_day = self._validate_plan_day(day, i)
                if validated_day:
                    validated_days.append(validated_day)

            # Fill in missing days if needed
            while len(validated_days) < total_days:
                day_num = len(validated_days) + 1
                validated_days.append(
                    {
                        "day_number": day_num,
                        "title": f"Day {day_num}: Review and Practice",
                        "description": "Review previous material and practice key concepts.",
                        "activities": [
                            {"type": "review", "duration": 30, "description": "Review notes from previous days"},
                            {"type": "practice", "duration": int(hours_per_day * 60 - 30), "description": "Practice exercises"},
                        ],
                        "document_sections": {},
                    }
                )

            return validated_days

        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to generate learning plan: {str(e)}",
            )

    def _build_plan_generation_prompt(
        self,
        total_days: int,
        hours_per_day: float,
        goal: Optional[LearningGoal] = None,
        document_context: str = "",
        knowledge_gaps: Optional[List[Dict]] = None,
        quiz_performance: Optional[Dict] = None,
        language: str = "en",
    ) -> str:
        """Build the prompt for plan generation."""

        goal_info = ""
        if goal:
            goal_info = f"""
Learning Goal: {goal.title}
Description: {goal.description}
Target Date: {goal.target_date}
"""

        gaps_info = ""
        if knowledge_gaps:
            gaps_info = "\nDetected Knowledge Gaps (focus on these):\n"
            for gap in knowledge_gaps[:5]:
                gaps_info += f"- {gap['topic']}: {gap['description']}\n"

        performance_info = ""
        if quiz_performance:
            performance_info = f"""
Quiz Performance:
- Average Score: {quiz_performance.get('average_score', 0):.1f}%
- Total Attempts: {quiz_performance.get('total_attempts', 0)}
- Weak Areas: {', '.join(quiz_performance.get('weak_areas', []))}
"""

        language_instruction = ""
        if language == "uz":
            language_instruction = "Rejalarni o'zbek tilida tuzing."
        elif language == "ru":
            language_instruction = "Составьте план на русском языке."

        prompt = f"""Create a detailed {total_days}-day learning plan.

{goal_info}
{performance_info}
{gaps_info}

Requirements:
- {hours_per_day} hours of study per day
- Include variety: reading, practice, review, quizzes
- Build on previous days progressively
- Include rest days every 6-7 days
- Focus on weak areas identified above
- Reference actual document content when possible
{language_instruction}

Available Materials:
{document_context}

Output format (JSON array):
[
  {{
    "day_number": 1,
    "title": "Introduction to [Topic]",
    "description": "Brief description of what will be covered",
    "activities": [
      {{"type": "read", "duration": 30, "description": "Read chapter 1"}},
      {{"type": "practice", "duration": 30, "description": "Complete exercises"}},
      {{"type": "quiz", "duration": 15, "description": "Take a short quiz"}}
    ],
    "document_sections": {{"document_id": 1, "sections": ["Chapter 1", "Section 1.1"]}}
  }}
]

Activity types: read, practice, review, quiz, video, project, rest

Make the plan realistic and achievable. Each day should have clear, actionable activities.
"""
        return prompt

    def _validate_plan_day(self, day: Dict, day_number: int) -> Optional[Dict[str, Any]]:
        """Validate and enrich a plan day."""
        try:
            if "title" not in day:
                return None

            return {
                "day_number": day_number,
                "title": day["title"],
                "description": day.get("description", ""),
                "activities": day.get("activities", []),
                "document_sections": day.get("document_sections", {}),
            }
        except Exception:
            return None

    def get_user_knowledge_gaps(self, user_id: int) -> List[Dict]:
        """Get user's knowledge gaps."""
        gaps = (
            self.db.query(KnowledgeGap)
            .filter(
                KnowledgeGap.user_id == user_id,
                KnowledgeGap.is_resolved == False,
            )
            .order_by(
                KnowledgeGap.severity.desc(),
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

    def get_quiz_performance_summary(self, user_id: int) -> Optional[Dict]:
        """Get summary of user's quiz performance."""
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

        # Find weak areas (topics with lowest scores)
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
        self, user_id: int, plan_id: int, day_number: int
    ) -> LearningPlanDay:
        """Mark a plan day as completed."""
        plan = (
            self.db.query(LearningPlan)
            .filter(LearningPlan.id == plan_id, LearningPlan.user_id == user_id)
            .first()
        )
        if not plan:
            raise HTTPException(status_code=404, detail="Plan not found")

        plan_day = (
            self.db.query(LearningPlanDay)
            .filter(
                LearningPlanDay.plan_id == plan_id,
                LearningPlanDay.day_number == day_number,
            )
            .first()
        )
        if not plan_day:
            raise HTTPException(status_code=404, detail="Day not found")

        plan_day.is_completed = True
        plan_day.completed_at = datetime.now(timezone.utc)

        # Update plan progress
        self._update_plan_progress(plan)

        self.db.commit()
        self.db.refresh(plan_day)

        return plan_day

    def _update_plan_progress(self, plan: LearningPlan) -> None:
        """Update plan completion percentage."""
        total_days = plan.total_days
        completed_days = (
            self.db.query(LearningPlanDay)
            .filter(
                LearningPlanDay.plan_id == plan.id,
                LearningPlanDay.is_completed == True,
            )
            .count()
        )

        plan.completion_percentage = (completed_days / total_days) * 100.0
        plan.current_day = completed_days + 1

        if completed_days >= total_days:
            plan.is_completed = True
            plan.completed_at = datetime.now(timezone.utc)
            plan.is_active = False

    def adapt_plan(
        self,
        user_id: int,
        plan_id: int,
        feedback: Optional[str] = None,
        performance_data: Optional[Dict] = None,
    ) -> LearningPlan:
        """
        Adapt an existing plan based on performance and feedback.
        """
        plan = (
            self.db.query(LearningPlan)
            .filter(LearningPlan.id == plan_id, LearningPlan.user_id == user_id)
            .first()
        )
        if not plan:
            raise HTTPException(status_code=404, detail="Plan not found")

        # Get remaining days
        remaining_days = plan.total_days - plan.current_day + 1
        if remaining_days <= 0:
            raise HTTPException(status_code=400, detail="Plan already completed")

        # Generate adapted plan for remaining days
        # This is a simplified version - in production, you'd regenerate
        # the remaining days based on performance

        return plan

    def get_active_plan(self, user_id: int) -> Optional[LearningPlan]:
        """Get user's active learning plan."""
        return (
            self.db.query(LearningPlan)
            .filter(
                LearningPlan.user_id == user_id,
                LearningPlan.is_active == True,
                LearningPlan.is_completed == False,
            )
            .order_by(LearningPlan.created_at.desc())
            .first()
        )

    def detect_knowledge_gaps_from_quiz(
        self,
        user_id: int,
        attempt: QuizAttempt,
    ) -> List[KnowledgeGap]:
        """Detect knowledge gaps from quiz performance."""
        gaps = []

        # Get questions user got wrong
        wrong_answers = (
            self.db.query(QuizAnswer)
            .filter(
                QuizAnswer.attempt_id == attempt.id,
                QuizAnswer.is_correct == False,
            )
            .all()
        )

        if not wrong_answers:
            return gaps

        # Group by topic/concept
        topics = {}
        for answer in wrong_answers:
            question = answer.question
            # Extract topic from source or question
            topic = question.source_text[:100] if question.source_text else "General"

            if topic not in topics:
                topics[topic] = []
            topics[topic].append(answer)

        # Create knowledge gaps for topics with multiple wrong answers
        for topic, answers in topics.items():
            if len(answers) >= 2:  # At least 2 wrong answers on same topic
                gap = KnowledgeGap(
                    user_id=user_id,
                    topic=topic[:255],
                    description=f"Struggled with {len(answers)} questions on this topic",
                    severity="high" if len(answers) >= 3 else "medium",
                    evidence=json.dumps({
                        "quiz_id": attempt.quiz_id,
                        "question_ids": [a.question_id for a in answers],
                        "score": attempt.score,
                    }),
                )
                self.db.add(gap)
                gaps.append(gap)

        self.db.commit()
        return gaps


def get_learning_plan_service(
    db = Depends(get_db),
    embedding_service: EmbeddingService = Depends(get_embedding_service),
) -> LearningPlanService:
    """Dependency for getting LearningPlanService."""
    return LearningPlanService(db, embedding_service)