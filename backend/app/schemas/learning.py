"""
Learning plan schemas for request/response validation.
"""

import json
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

# === Activity Types ===


class ActivityBase(BaseModel):
    """Base schema for learning activities."""

    type: str = Field(
        ..., description="Activity type: read, practice, review, quiz, video, project, rest"
    )
    duration: int = Field(..., ge=1, description="Duration in minutes")
    description: str = Field(..., description="Description of the activity")


class ActivityCreate(ActivityBase):
    """Schema for creating an activity."""

    pass


class ActivityResponse(ActivityBase):
    """Schema for activity response."""

    document_references: Optional[List[Dict[str, Any]]] = Field(
        default=None, description="References to specific document sections"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "type": "read",
                "duration": 45,
                "description": "Read Chapter 1: Introduction to Machine Learning",
                "document_references": [{"document_id": 1, "section": "Chapter 1", "page": 5}],
            }
        }
    )


# === Learning Plan Day Schemas ===


class LearningPlanDayBase(BaseModel):
    """Base schema for learning plan days."""

    title: str = Field(..., description="Title for the day's learning")
    description: Optional[str] = Field(None, description="Detailed description")
    estimated_minutes: int = Field(60, ge=10, le=480, description="Estimated study time in minutes")


class LearningPlanDayCreate(LearningPlanDayBase):
    """Schema for creating a learning plan day."""

    activities: List[ActivityCreate] = Field(..., description="List of activities for the day")
    document_sections: Optional[Dict[str, Any]] = Field(
        default=None, description="Document sections to cover"
    )


class LearningPlanDayResponse(LearningPlanDayBase):
    """Schema for learning plan day response."""

    id: int
    plan_id: int
    day_number: int
    scheduled_date: Optional[date]
    activities: Optional[List[ActivityResponse]] = None
    document_sections: Optional[Dict[str, Any]] = None
    is_completed: bool
    completed_at: Optional[datetime] = None
    user_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    @field_validator("activities", "document_sections", mode="before")
    @classmethod
    def parse_json_text(cls, value):
        """The ORM stores these fields as JSON text — decode before validation."""
        if isinstance(value, str):
            if not value.strip():
                return None
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return None
        return value

    model_config = ConfigDict(from_attributes=True)


# === Knowledge Gap Schemas ===


class KnowledgeGapBase(BaseModel):
    """Base schema for knowledge gaps."""

    topic: str = Field(..., description="Topic of the knowledge gap")
    description: Optional[str] = Field(None, description="Description of the gap")
    severity: str = Field("medium", description="Severity: low, medium, high, critical")

    @field_validator("severity")
    @classmethod
    def validate_severity(cls, v):
        valid_severities = ["low", "medium", "high", "critical"]
        if v not in valid_severities:
            raise ValueError(f"Severity must be one of {valid_severities}")
        return v


class KnowledgeGapCreate(KnowledgeGapBase):
    """Schema for creating a knowledge gap."""

    evidence: Optional[str] = None
    recommended_sections: Optional[str] = None


class KnowledgeGapResponse(KnowledgeGapBase):
    """Schema for knowledge gap response."""

    id: int
    user_id: int
    evidence: Optional[str] = None
    recommended_sections: Optional[str] = None
    is_resolved: bool
    resolved_at: Optional[datetime] = None
    detected_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# === Learning Goal Schemas ===


class LearningGoalBase(BaseModel):
    """Base schema for learning goals."""

    title: str = Field(..., min_length=1, max_length=255, description="Goal title")
    description: Optional[str] = Field(None, description="Goal description")
    target_date: Optional[date] = Field(None, description="Target completion date")


class LearningGoalCreate(LearningGoalBase):
    """Schema for creating a learning goal."""

    pass


class LearningGoalUpdate(BaseModel):
    """Partial update of a learning goal; omitted fields are left unchanged."""

    title: Optional[str] = Field(None, min_length=1, max_length=255, description="Goal title")
    description: Optional[str] = Field(None, description="Goal description")
    target_date: Optional[date] = Field(None, description="Target completion date")
    is_active: Optional[bool] = Field(None, description="Whether the goal is still pursued")


class PlanDayNotesUpdate(BaseModel):
    """The learner's own notes for one plan day."""

    user_notes: str = Field(..., max_length=10_000)


class LearningGoalResponse(LearningGoalBase):
    """Schema for learning goal response."""

    id: int
    user_id: int
    is_active: bool
    progress_percentage: float
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# === Learning Plan Schemas ===


class LearningPlanBase(BaseModel):
    """Base schema for learning plans."""

    title: str = Field(..., min_length=1, max_length=255, description="Plan title")
    description: Optional[str] = Field(None, description="Plan description")
    total_days: int = Field(30, ge=1, le=365, description="Duration in days")
    hours_per_day: float = Field(2.0, ge=0.5, le=8.0, description="Study hours per day")


class LearningPlanCreate(LearningPlanBase):
    """Schema for creating a learning plan."""

    goal_id: Optional[int] = Field(None, description="Associated learning goal ID")
    document_ids: Optional[List[int]] = Field(None, description="Document IDs to base plan on")
    start_date: Optional[date] = Field(None, description="Start date (defaults to today)")


class LearningPlanUpdate(BaseModel):
    """Schema for updating a learning plan."""

    title: Optional[str] = Field(None, description="Plan title")
    description: Optional[str] = Field(None, description="Plan description")
    hours_per_day: Optional[float] = Field(None, ge=0.5, le=8.0)
    is_active: Optional[bool] = None


class PlanPerformanceData(BaseModel):
    """How the learner is doing; drives how the remaining days are rebuilt."""

    average_quiz_score: Optional[float] = Field(None, ge=0, le=100)
    average_completion_rate: Optional[float] = Field(None, ge=0, le=1)
    struggling_topics: List[str] = Field(default_factory=list, max_length=20)


class PlanConstraints(BaseModel):
    """Changed availability for the remaining days of a plan."""

    hours_per_day: Optional[float] = Field(None, gt=0, le=12)
    available_days: Optional[List[str]] = Field(None, max_length=7)


class LearningPlanAdaptRequest(BaseModel):
    """Schema for adapting a learning plan."""

    feedback: Optional[str] = Field(
        None, max_length=2000, description="User feedback on current plan"
    )
    performance_data: Optional[PlanPerformanceData] = Field(
        None, description="Performance metrics (scores, completion rates, etc.)"
    )
    new_constraints: Optional[PlanConstraints] = Field(
        None, description="New constraints like changed availability"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "feedback": "The plan is too intense, I need more breaks",
                "performance_data": {
                    "average_completion_rate": 0.7,
                    "average_quiz_score": 65.0,
                    "struggling_topics": ["neural networks", "backpropagation"],
                },
                "new_constraints": {
                    "hours_per_day": 1.5,
                    "available_days": ["monday", "wednesday", "friday", "saturday"],
                },
            }
        }
    )


class LearningPlanGenerateRequest(BaseModel):
    """Schema for generating a learning plan with all inputs."""

    goal_id: Optional[int] = Field(None, description="Learning goal ID")
    document_ids: Optional[List[int]] = Field(None, description="Document IDs")
    target_date: Optional[date] = Field(None, description="Target completion date")
    total_days: Optional[int] = Field(None, ge=1, le=365, description="Plan duration")
    hours_per_day: float = Field(2.0, ge=0.5, le=8.0, description="Study hours per day")
    title: Optional[str] = Field(None, description="Plan title")
    description: Optional[str] = Field(None, description="Plan description")
    focus_areas: Optional[List[str]] = Field(None, description="Specific topics to focus on")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "document_ids": [1, 2, 3],
                "target_date": "2026-07-25",
                "hours_per_day": 2.5,
                "title": "Machine Learning Fundamentals",
                "description": "Learn ML from scratch using the uploaded materials",
                "focus_areas": ["supervised learning", "model evaluation"],
            }
        }
    )


class LearningPlanDayProgress(BaseModel):
    """Schema for tracking day progress."""

    day_number: int
    is_completed: bool
    completed_at: Optional[datetime] = None
    time_spent_minutes: Optional[int] = None
    user_notes: Optional[str] = None


class LearningPlanProgressResponse(BaseModel):
    """Schema for learning plan progress."""

    plan_id: int
    total_days: int
    current_day: int
    days_completed: int
    days_remaining: int
    completion_percentage: float
    on_track: bool
    projected_completion_date: Optional[date] = None


class LearningPlanResponse(LearningPlanBase):
    """Schema for learning plan response."""

    id: int
    user_id: int
    goal_id: Optional[int] = None
    total_days: int
    start_date: date
    end_date: date
    current_day: int
    completion_percentage: float
    document_ids: Optional[str] = None
    ai_model: Optional[str] = None
    is_active: bool
    is_completed: bool
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None
    days: Optional[List[LearningPlanDayResponse]] = None
    progress: Optional[LearningPlanProgressResponse] = None

    model_config = ConfigDict(from_attributes=True)


# === Agentic Planner Schemas ===


class PlanGenerationContext(BaseModel):
    """Context for AI-powered plan generation."""

    user_profile: Optional[Dict[str, Any]] = Field(None, description="User learning profile")
    learning_style: Optional[str] = Field(
        None, description="Learning style: visual, auditory, reading, kinesthetic"
    )
    prior_knowledge: Optional[List[str]] = Field(None, description="Topics user already knows")
    constraints: Optional[Dict[str, Any]] = Field(None, description="Scheduling constraints")
    preferences: Optional[Dict[str, Any]] = Field(None, description="Learning preferences")


class WorkloadBalanceMetrics(BaseModel):
    """Metrics for workload balancing."""

    average_daily_load: float
    peak_daily_load: float
    load_variance: float
    rest_day_frequency: int
    difficulty_progression: str  # "gradual", "moderate", "intensive"


class PlanExplanation(BaseModel):
    """Explanation for plan decisions."""

    rationale: str = Field(..., description="Overall rationale for the plan structure")
    daily_structure_reasoning: str = Field(
        ..., description="Why activities are structured this way"
    )
    document_usage: List[Dict[str, str]] = Field(..., description="How documents are utilized")
    knowledge_gap_addressing: List[Dict[str, str]] = Field(
        ..., description="How knowledge gaps are addressed"
    )
    workload_balance: str = Field(..., description="How workload is balanced")
    adaptive_considerations: str = Field(..., description="Considerations for future adaptation")


class AgenticPlanResponse(BaseModel):
    """Response from the agentic learning planner."""

    plan: LearningPlanResponse
    explanation: PlanExplanation
    workload_metrics: WorkloadBalanceMetrics
    recommendations: List[str] = Field(..., description="Recommendations for the learner")
    alternative_scenarios: Optional[List[Dict[str, Any]]] = Field(
        None, description="Alternative plan scenarios"
    )


# === Retry/Error Handling Schemas ===


class RetryConfig(BaseModel):
    """Configuration for retry behavior."""

    max_retries: int = Field(3, ge=1, le=10)
    base_delay: float = Field(1.0, ge=0.1, le=10.0)
    max_delay: float = Field(30.0, ge=1.0, le=120.0)
    exponential_base: float = Field(2.0, ge=1.0, le=5.0)


class PlanGenerationStatus(BaseModel):
    """Status of plan generation."""

    status: str = Field(..., description="Status: pending, processing, completed, failed, retrying")
    progress: float = Field(0.0, ge=0.0, le=100.0)
    current_step: Optional[str] = None
    error_message: Optional[str] = None
    retry_count: int = Field(0, ge=0)
    estimated_completion: Optional[datetime] = None
