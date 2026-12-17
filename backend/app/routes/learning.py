"""
Learning plan routes for the agentic learning planner.
All routes require authentication via JWT token.
"""

import logging
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models.learning import KnowledgeGap, LearningGoal, LearningPlan, LearningPlanDay
from ..models.user import User
from ..schemas.learning import (
    AgenticPlanResponse,
    KnowledgeGapResponse,
    LearningGoalCreate,
    LearningGoalResponse,
    LearningGoalUpdate,
    LearningPlanAdaptRequest,
    LearningPlanCreate,
    LearningPlanDayResponse,
    LearningPlanGenerateRequest,
    LearningPlanProgressResponse,
    LearningPlanResponse,
    LearningPlanUpdate,
    PlanDayNotesUpdate,
    PlanExplanation,
    WorkloadBalanceMetrics,
)
from ..services.access import readable_documents
from ..services.agentic_planner import (
    AgenticLearningPlanner,
    LearningPlanError,
    get_agentic_planner,
)
from ..services.auth import get_current_user_required
from ..services.rate_limit import limit_ai_requests

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/learning", tags=["Learning Plans"])


# === Learning Goals ===


@router.post("/goals", response_model=LearningGoalResponse, status_code=status.HTTP_201_CREATED)
def create_learning_goal(
    goal: LearningGoalCreate,
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Create a new learning goal for the authenticated user."""
    learning_goal = LearningGoal(
        user_id=current_user.id,
        title=goal.title,
        description=goal.description,
        target_date=goal.target_date,
        is_active=True,
    )

    db.add(learning_goal)
    db.commit()
    db.refresh(learning_goal)

    return learning_goal


@router.get("/goals", response_model=List[LearningGoalResponse])
def list_learning_goals(
    active_only: bool = Query(True, description="Only return active goals"),
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """List the authenticated user's learning goals."""
    query = db.query(LearningGoal).filter(LearningGoal.user_id == current_user.id)
    if active_only:
        query = query.filter(LearningGoal.is_active.is_(True))

    goals = query.order_by(LearningGoal.created_at.desc()).all()
    return goals


@router.get("/goals/{goal_id}", response_model=LearningGoalResponse)
def get_learning_goal(
    goal_id: int,
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Get a specific learning goal."""
    goal = (
        db.query(LearningGoal)
        .filter(LearningGoal.id == goal_id, LearningGoal.user_id == current_user.id)
        .first()
    )

    if not goal:
        raise HTTPException(status_code=404, detail="Learning goal not found")

    return goal


@router.put("/goals/{goal_id}", response_model=LearningGoalResponse)
def update_learning_goal(
    goal_id: int,
    goal_update: LearningGoalUpdate,
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Update a learning goal. Fields left out are not changed."""
    goal = (
        db.query(LearningGoal)
        .filter(LearningGoal.id == goal_id, LearningGoal.user_id == current_user.id)
        .first()
    )

    if not goal:
        raise HTTPException(status_code=404, detail="Learning goal not found")

    changes = goal_update.model_dump(exclude_unset=True)
    # The columns behind these two are NOT NULL; null means "no change".
    for required_field in ("title", "is_active"):
        if changes.get(required_field, "") is None:
            del changes[required_field]
    for field_name, value in changes.items():
        setattr(goal, field_name, value)

    db.commit()
    db.refresh(goal)

    return goal


@router.delete("/goals/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_learning_goal(
    goal_id: int,
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Soft-delete a learning goal (sets is_active=False)."""
    goal = (
        db.query(LearningGoal)
        .filter(LearningGoal.id == goal_id, LearningGoal.user_id == current_user.id)
        .first()
    )

    if not goal:
        raise HTTPException(status_code=404, detail="Learning goal not found")

    goal.is_active = False
    db.commit()

    return None


# === Learning Plans ===


@router.post(
    "/plans/generate",
    response_model=AgenticPlanResponse,
    dependencies=[Depends(limit_ai_requests)],
)
def generate_learning_plan(
    request: LearningPlanGenerateRequest,
    current_user: User = Depends(get_current_user_required),
    planner: AgenticLearningPlanner = Depends(get_agentic_planner),
    db: Session = Depends(get_db),
):
    """
    Generate a new learning plan using the agentic planner.

    This endpoint creates a comprehensive, AI-powered learning plan with:
    - Workload balancing across days
    - Document-specific task generation
    - Knowledge gap addressing
    - Explainability for all decisions
    """
    try:
        plan, metadata = planner.generate_plan(
            user_id=current_user.id,
            goal_id=request.goal_id,
            document_ids=request.document_ids,
            target_date=request.target_date,
            total_days=request.total_days or 30,
            hours_per_day=request.hours_per_day,
            title=request.title,
            description=request.description,
            focus_areas=request.focus_areas,
        )

        # Build response with explanation
        explanation_data = metadata.get("explanation", {})
        workload_metrics_data = metadata.get("workload_metrics", {})

        # Get plan days
        plan_days = (
            db.query(LearningPlanDay)
            .filter(LearningPlanDay.plan_id == plan.id)
            .order_by(LearningPlanDay.day_number)
            .all()
        )

        response = AgenticPlanResponse(
            plan=LearningPlanResponse(
                id=plan.id,
                user_id=plan.user_id,
                goal_id=plan.goal_id,
                title=plan.title,
                description=plan.description,
                total_days=plan.total_days,
                start_date=plan.start_date,
                end_date=plan.end_date,
                hours_per_day=plan.hours_per_day,
                current_day=plan.current_day,
                completion_percentage=plan.completion_percentage,
                document_ids=plan.document_ids,
                ai_model=plan.ai_model,
                is_active=plan.is_active,
                is_completed=plan.is_completed,
                created_at=plan.created_at,
                updated_at=plan.updated_at,
                completed_at=plan.completed_at,
                days=[LearningPlanDayResponse.model_validate(day) for day in plan_days],
            ),
            explanation=PlanExplanation(
                rationale=explanation_data.get("rationale", ""),
                daily_structure_reasoning=explanation_data.get("daily_structure_reasoning", ""),
                document_usage=explanation_data.get("document_usage", []),
                knowledge_gap_addressing=explanation_data.get("knowledge_gap_addressing", []),
                workload_balance=explanation_data.get("workload_balance", ""),
                adaptive_considerations=explanation_data.get("adaptive_considerations", ""),
            ),
            workload_metrics=WorkloadBalanceMetrics(
                average_daily_load=workload_metrics_data.get("average_daily_load", 0),
                peak_daily_load=workload_metrics_data.get("peak_daily_load", 0),
                load_variance=workload_metrics_data.get("load_variance", 0),
                rest_day_frequency=workload_metrics_data.get("rest_day_frequency", 7),
                difficulty_progression=workload_metrics_data.get(
                    "difficulty_progression", "gradual"
                ),
            ),
            recommendations=[
                "Complete days in order for best results",
                "Take quizzes seriously to help the system adapt to your needs",
                "Provide feedback if the plan feels too easy or too hard",
                "Use rest days for light review only",
            ],
        )

        return response

    except LearningPlanError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("Learning plan generation failed")
        raise HTTPException(
            status_code=500, detail="The learning plan could not be generated."
        ) from e


@router.post("/plans", response_model=LearningPlanResponse, status_code=status.HTTP_201_CREATED)
def create_learning_plan(
    plan: LearningPlanCreate,
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Create a basic learning plan (without AI generation)."""
    # Validate documents exist
    if plan.document_ids:
        from ..models.document import Document

        documents = (
            db.query(Document)
            .filter(
                Document.id.in_(plan.document_ids),
                readable_documents(current_user.id),
            )
            .all()
        )
        if len(documents) != len(plan.document_ids):
            raise HTTPException(
                status_code=400,
                detail="One or more documents not found",
            )

    start_date = plan.start_date or date.today()
    end_date = start_date + timedelta(days=plan.total_days)

    learning_plan = LearningPlan(
        user_id=current_user.id,
        goal_id=plan.goal_id,
        title=plan.title,
        description=plan.description,
        total_days=plan.total_days,
        start_date=start_date,
        end_date=end_date,
        hours_per_day=plan.hours_per_day,
        document_ids=",".join(map(str, plan.document_ids)) if plan.document_ids else None,
        is_active=True,
    )

    db.add(learning_plan)
    db.commit()
    db.refresh(learning_plan)

    return learning_plan


@router.get("/plans", response_model=List[LearningPlanResponse])
def list_learning_plans(
    active_only: bool = Query(True, description="Only return active plans"),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """List the authenticated user's learning plans."""
    query = db.query(LearningPlan).filter(LearningPlan.user_id == current_user.id)
    if active_only:
        query = query.filter(
            LearningPlan.is_active.is_(True),
            LearningPlan.is_completed.is_(False),
        )

    plans = query.order_by(LearningPlan.created_at.desc()).limit(limit).all()
    return plans


@router.get("/plans/{plan_id}", response_model=LearningPlanResponse)
def get_learning_plan(
    plan_id: int,
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Get a specific learning plan with all its days."""
    plan = (
        db.query(LearningPlan)
        .filter(LearningPlan.id == plan_id, LearningPlan.user_id == current_user.id)
        .first()
    )

    if not plan:
        raise HTTPException(status_code=404, detail="Learning plan not found")

    return plan


@router.get("/plans/{plan_id}/progress", response_model=LearningPlanProgressResponse)
def get_plan_progress(
    plan_id: int,
    current_user: User = Depends(get_current_user_required),
    planner: AgenticLearningPlanner = Depends(get_agentic_planner),
    db: Session = Depends(get_db),
):
    """Get detailed progress for a learning plan."""
    try:
        progress = planner.get_plan_progress(user_id=current_user.id, plan_id=plan_id)
        return progress
    except LearningPlanError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


@router.put("/plans/{plan_id}", response_model=LearningPlanResponse)
def update_learning_plan(
    plan_id: int,
    plan_update: LearningPlanUpdate,
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Update a learning plan."""
    plan = (
        db.query(LearningPlan)
        .filter(LearningPlan.id == plan_id, LearningPlan.user_id == current_user.id)
        .first()
    )

    if not plan:
        raise HTTPException(status_code=404, detail="Learning plan not found")

    if plan_update.title:
        plan.title = plan_update.title
    if plan_update.description is not None:
        plan.description = plan_update.description
    if plan_update.hours_per_day is not None:
        plan.hours_per_day = plan_update.hours_per_day
    if plan_update.is_active is not None:
        plan.is_active = plan_update.is_active

    db.commit()
    db.refresh(plan)

    return plan


@router.post(
    "/plans/{plan_id}/adapt",
    response_model=LearningPlanResponse,
    dependencies=[Depends(limit_ai_requests)],
)
def adapt_learning_plan(
    plan_id: int,
    request: LearningPlanAdaptRequest,
    current_user: User = Depends(get_current_user_required),
    planner: AgenticLearningPlanner = Depends(get_agentic_planner),
    db: Session = Depends(get_db),
):
    """
    Adapt an existing learning plan based on performance and feedback.

    This endpoint allows the plan to be dynamically adjusted based on:
    - User feedback
    - Quiz performance data
    - New constraints (time availability, etc.)
    """
    try:
        plan, metadata = planner.adapt_plan(
            user_id=current_user.id,
            plan_id=plan_id,
            feedback=request.feedback,
            # Validated at the boundary; the planner reads plain dicts.
            performance_data=(
                request.performance_data.model_dump(exclude_none=True)
                if request.performance_data
                else None
            ),
            new_constraints=(
                request.new_constraints.model_dump(exclude_none=True)
                if request.new_constraints
                else None
            ),
        )

        logger.info("Plan %s adapted: %s", plan_id, metadata.get("adaptation_reasons", []))

        return plan

    except LearningPlanError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("Learning plan adaptation failed")
        raise HTTPException(
            status_code=500, detail="The learning plan could not be adapted."
        ) from e


@router.delete("/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_learning_plan(
    plan_id: int,
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Soft-delete a learning plan (sets is_active=False)."""
    plan = (
        db.query(LearningPlan)
        .filter(LearningPlan.id == plan_id, LearningPlan.user_id == current_user.id)
        .first()
    )

    if not plan:
        raise HTTPException(status_code=404, detail="Learning plan not found")

    plan.is_active = False
    db.commit()

    return None


# === Plan Day Management ===


@router.get("/plans/{plan_id}/days", response_model=List[LearningPlanDayResponse])
def list_plan_days(
    plan_id: int,
    current_user: User = Depends(get_current_user_required),
    completed: Optional[bool] = None,
    db: Session = Depends(get_db),
):
    """List days for a learning plan."""
    # Verify plan belongs to user
    plan = (
        db.query(LearningPlan)
        .filter(LearningPlan.id == plan_id, LearningPlan.user_id == current_user.id)
        .first()
    )

    if not plan:
        raise HTTPException(status_code=404, detail="Learning plan not found")

    query = (
        db.query(LearningPlanDay)
        .filter(LearningPlanDay.plan_id == plan_id)
        .order_by(LearningPlanDay.day_number)
    )

    if completed is not None:
        query = query.filter(LearningPlanDay.is_completed == completed)

    days = query.all()
    return days


@router.get("/plans/{plan_id}/days/{day_number}", response_model=LearningPlanDayResponse)
def get_plan_day(
    plan_id: int,
    day_number: int,
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Get a specific day from a learning plan."""
    # Verify plan belongs to user
    plan = (
        db.query(LearningPlan)
        .filter(LearningPlan.id == plan_id, LearningPlan.user_id == current_user.id)
        .first()
    )

    if not plan:
        raise HTTPException(status_code=404, detail="Learning plan not found")

    day = (
        db.query(LearningPlanDay)
        .filter(
            LearningPlanDay.plan_id == plan_id,
            LearningPlanDay.day_number == day_number,
        )
        .first()
    )

    if not day:
        raise HTTPException(status_code=404, detail="Day not found")

    return day


@router.post("/plans/{plan_id}/days/{day_number}/complete", response_model=LearningPlanDayResponse)
def complete_plan_day(
    plan_id: int,
    day_number: int,
    current_user: User = Depends(get_current_user_required),
    time_spent: Optional[int] = Query(None, description="Time spent in minutes"),
    planner: AgenticLearningPlanner = Depends(get_agentic_planner),
    db: Session = Depends(get_db),
):
    """Mark a plan day as completed."""
    try:
        day = planner.mark_day_completed(
            user_id=current_user.id,
            plan_id=plan_id,
            day_number=day_number,
            time_spent=time_spent,
        )
        return day
    except LearningPlanError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.delete(
    "/plans/{plan_id}/days/{day_number}/complete", response_model=LearningPlanDayResponse
)
def uncomplete_plan_day(
    plan_id: int,
    day_number: int,
    current_user: User = Depends(get_current_user_required),
    planner: AgenticLearningPlanner = Depends(get_agentic_planner),
):
    """Undo a day's completion. Only the latest completed day can be undone."""
    try:
        return planner.mark_day_incomplete(
            user_id=current_user.id,
            plan_id=plan_id,
            day_number=day_number,
        )
    except LearningPlanError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.put("/plans/{plan_id}/days/{day_number}", response_model=LearningPlanDayResponse)
def update_plan_day(
    plan_id: int,
    day_number: int,
    notes: PlanDayNotesUpdate,
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Update user notes for a plan day."""
    # Verify plan belongs to user
    plan = (
        db.query(LearningPlan)
        .filter(LearningPlan.id == plan_id, LearningPlan.user_id == current_user.id)
        .first()
    )

    if not plan:
        raise HTTPException(status_code=404, detail="Learning plan not found")

    day = (
        db.query(LearningPlanDay)
        .filter(
            LearningPlanDay.plan_id == plan_id,
            LearningPlanDay.day_number == day_number,
        )
        .first()
    )

    if not day:
        raise HTTPException(status_code=404, detail="Day not found")

    day.user_notes = notes.user_notes
    db.commit()
    db.refresh(day)

    return day


# === Knowledge Gaps ===


@router.get("/knowledge-gaps", response_model=List[KnowledgeGapResponse])
def list_knowledge_gaps(
    current_user: User = Depends(get_current_user_required),
    unresolved_only: bool = Query(True, description="Only return unresolved gaps"),
    db: Session = Depends(get_db),
):
    """List the authenticated user's knowledge gaps."""
    query = db.query(KnowledgeGap).filter(KnowledgeGap.user_id == current_user.id)
    if unresolved_only:
        query = query.filter(KnowledgeGap.is_resolved.is_(False))

    gaps = query.order_by(KnowledgeGap.severity.desc(), KnowledgeGap.detected_at.desc()).all()
    return gaps


@router.post("/knowledge-gaps/{gap_id}/resolve", response_model=KnowledgeGapResponse)
def resolve_knowledge_gap(
    gap_id: int,
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Mark a knowledge gap as resolved."""
    gap = (
        db.query(KnowledgeGap)
        .filter(KnowledgeGap.id == gap_id, KnowledgeGap.user_id == current_user.id)
        .first()
    )

    if not gap:
        raise HTTPException(status_code=404, detail="Knowledge gap not found")

    gap.is_resolved = True
    gap.resolved_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(gap)

    return gap


# === Active Plan ===


@router.get("/active-plan", response_model=Optional[LearningPlanResponse])
def get_active_plan(
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Get the user's currently active learning plan."""
    plan = (
        db.query(LearningPlan)
        .filter(
            LearningPlan.user_id == current_user.id,
            LearningPlan.is_active.is_(True),
            LearningPlan.is_completed.is_(False),
        )
        .order_by(LearningPlan.created_at.desc())
        .first()
    )

    return plan


@router.get("/active-plan/today", response_model=Optional[LearningPlanDayResponse])
def get_todays_plan(
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Get today's scheduled learning activities."""
    # Same clock the planner uses when it assigns scheduled_date.
    today = date.today()

    # Find active plan
    plan = (
        db.query(LearningPlan)
        .filter(
            LearningPlan.user_id == current_user.id,
            LearningPlan.is_active.is_(True),
            LearningPlan.is_completed.is_(False),
        )
        .order_by(LearningPlan.created_at.desc())
        .first()
    )

    if not plan:
        return None

    # Get today's day
    day = (
        db.query(LearningPlanDay)
        .filter(
            LearningPlanDay.plan_id == plan.id,
            LearningPlanDay.scheduled_date == today,
        )
        .first()
    )

    return day
