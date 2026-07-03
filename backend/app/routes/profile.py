"""
Profile statistics routes.

Aggregates the learner's activity into the profile page numbers:
sessions completed, topics covered, knowledge score trend, gaps, streak.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..models.conversation import Conversation
from ..models.document import Document
from ..models.learning import KnowledgeGap, LearningGoal, LearningPlan
from ..models.quiz import Quiz, QuizAttempt
from ..models.telegram import TelegramStreak, TelegramUser
from ..models.user import User
from ..services import tiers
from ..services.auth import get_current_user_required

router = APIRouter(prefix="/profile", tags=["Profile"])


class ScoreTrendPoint(BaseModel):
    date: str
    average_score: float
    attempts: int


class ProfileStatsResponse(BaseModel):
    # Identity
    email: str
    full_name: Optional[str] = None
    member_since: Optional[datetime] = None
    plan: str
    # Learning stats
    sessions_completed: int
    average_score: Optional[float] = None
    best_score: Optional[float] = None
    pass_rate: Optional[float] = None
    topics_covered: List[str]
    documents_count: int
    conversations_count: int
    active_plans: int
    # Trend (last 30 days of completed quiz sessions)
    score_trend: List[ScoreTrendPoint]
    # Gaps
    knowledge_gaps_open: int
    knowledge_gaps_resolved: int
    # Goal
    active_goal: Optional[Dict[str, Any]] = None
    # Telegram streak
    current_streak: Optional[int] = None
    best_streak: Optional[int] = None
    # Usage vs plan limits
    usage: Dict[str, Any]


@router.get("/stats", response_model=ProfileStatsResponse)
async def profile_stats(
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Learning statistics for the profile page."""
    user_id = current_user.id

    completed = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user_id, QuizAttempt.completed_at.isnot(None))
        .all()
    )
    sessions_completed = len(completed)
    average_score = (
        round(sum(a.score for a in completed) / sessions_completed, 1) if completed else None
    )
    best_score = round(max(a.score for a in completed), 1) if completed else None
    passed = sum(1 for a in completed if a.passed)
    pass_rate = round(100.0 * passed / sessions_completed, 1) if completed else None

    # Topics: quiz topics the user has practised + document titles as fallback context
    topic_rows = (
        db.query(Quiz.topic)
        .join(QuizAttempt, QuizAttempt.quiz_id == Quiz.id)
        .filter(QuizAttempt.user_id == user_id, Quiz.topic.isnot(None))
        .distinct()
        .all()
    )
    topics = sorted({row[0] for row in topic_rows if row[0]})

    # Score trend over the last 30 days
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=30)
    trend_map: Dict[str, List[float]] = {}
    for attempt in completed:
        if attempt.completed_at and attempt.completed_at >= cutoff:
            key = attempt.completed_at.date().isoformat()
            trend_map.setdefault(key, []).append(attempt.score)
    score_trend = [
        ScoreTrendPoint(
            date=day,
            average_score=round(sum(scores) / len(scores), 1),
            attempts=len(scores),
        )
        for day, scores in sorted(trend_map.items())
    ]

    documents_count = (
        db.query(func.count(Document.id)).filter(Document.user_id == user_id).scalar() or 0
    )
    conversations_count = (
        db.query(func.count(Conversation.id)).filter(Conversation.user_id == user_id).scalar() or 0
    )
    active_plans = (
        db.query(func.count(LearningPlan.id))
        .filter(LearningPlan.user_id == user_id, LearningPlan.is_active.is_(True))
        .scalar()
        or 0
    )

    gaps_open = (
        db.query(func.count(KnowledgeGap.id))
        .filter(KnowledgeGap.user_id == user_id, KnowledgeGap.is_resolved.is_(False))
        .scalar()
        or 0
    )
    gaps_resolved = (
        db.query(func.count(KnowledgeGap.id))
        .filter(KnowledgeGap.user_id == user_id, KnowledgeGap.is_resolved.is_(True))
        .scalar()
        or 0
    )

    goal = (
        db.query(LearningGoal)
        .filter(LearningGoal.user_id == user_id, LearningGoal.is_active.is_(True))
        .order_by(LearningGoal.created_at.desc())
        .first()
    )
    active_goal = None
    if goal:
        days_remaining = None
        if goal.target_date:
            days_remaining = (goal.target_date - datetime.now(timezone.utc).date()).days
        active_goal = {
            "id": goal.id,
            "title": goal.title,
            "description": goal.description,
            "target_date": goal.target_date.isoformat() if goal.target_date else None,
            "days_remaining": days_remaining,
            "progress_percentage": goal.progress_percentage,
        }

    streak = (
        db.query(TelegramStreak)
        .join(TelegramUser, TelegramStreak.telegram_user_id == TelegramUser.id)
        .filter(TelegramUser.user_id == user_id)
        .order_by(TelegramStreak.updated_at.desc())
        .first()
    )

    return ProfileStatsResponse(
        email=current_user.email,
        full_name=current_user.full_name,
        member_since=current_user.created_at,
        plan="premium" if current_user.is_premium else "free",
        sessions_completed=sessions_completed,
        average_score=average_score,
        best_score=best_score,
        pass_rate=pass_rate,
        topics_covered=topics,
        documents_count=documents_count,
        conversations_count=conversations_count,
        active_plans=active_plans,
        score_trend=score_trend,
        knowledge_gaps_open=gaps_open,
        knowledge_gaps_resolved=gaps_resolved,
        active_goal=active_goal,
        current_streak=streak.current_streak if streak else None,
        best_streak=streak.best_streak if streak else None,
        usage=tiers.usage_summary(db, current_user),
    )
