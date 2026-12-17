"""
Knowledge gap detection from quiz performance.

Runs whenever a quiz attempt completes: wrong answers are grouped by topic,
compared against the user's history on that topic, and persisted as
KnowledgeGap rows with evidence and pointers back to the source material.
Gaps update on every session — repeated struggling raises severity,
strong performance resolves the gap.
"""

import json
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..models.learning import KnowledgeGap
from ..models.quiz import Quiz, QuizAnswer, QuizAttempt, QuizQuestion

logger = logging.getLogger(__name__)

# A topic becomes a gap below this accuracy, resolves above the upper bound.
GAP_THRESHOLD = 0.6
RESOLVE_THRESHOLD = 0.8


def _severity(accuracy: float, sessions: int) -> str:
    if accuracy < 0.25 and sessions >= 2:
        return "critical"
    if accuracy < 0.4:
        return "high"
    if accuracy < 0.55:
        return "medium"
    return "low"


GENERATED_TITLE_PREFIX = "Quiz: "


def gap_topic(quiz: Quiz) -> str:
    """The subject a quiz's results count towards.

    A quiz made without an explicit topic is titled "Quiz: <document title>";
    the gap is about the material, so the generated prefix is dropped.
    """
    if quiz.topic:
        return quiz.topic
    title = quiz.title or ""
    if title.startswith(GENERATED_TITLE_PREFIX):
        title = title[len(GENERATED_TITLE_PREFIX) :]
    return title.strip() or "General"


def analyze_completed_attempt(db: Session, attempt: QuizAttempt) -> None:
    """Update the user's knowledge gaps from a just-completed attempt."""
    try:
        quiz = db.query(Quiz).filter(Quiz.id == attempt.quiz_id).first()
        if not quiz:
            return
        topic = gap_topic(quiz)

        # Accuracy on this topic across ALL of the user's completed attempts,
        # so the gap reflects consistent struggling, not one bad quiz.
        rows = (
            db.query(QuizAnswer, QuizQuestion, Quiz)
            .join(QuizAttempt, QuizAnswer.attempt_id == QuizAttempt.id)
            .join(QuizQuestion, QuizAnswer.question_id == QuizQuestion.id)
            .join(Quiz, QuizAttempt.quiz_id == Quiz.id)
            .filter(
                QuizAttempt.user_id == attempt.user_id,
                QuizAttempt.completed_at.isnot(None),
            )
            .all()
        )
        topic_rows = [(answer, question) for answer, question, q in rows if gap_topic(q) == topic]
        if not topic_rows:
            return

        total = len(topic_rows)
        correct = sum(1 for answer, _ in topic_rows if answer.is_correct)
        accuracy = correct / total
        sessions = len({answer.attempt_id for answer, _ in topic_rows})

        gap = (
            db.query(KnowledgeGap)
            .filter(KnowledgeGap.user_id == attempt.user_id, KnowledgeGap.topic == topic)
            .first()
        )

        if accuracy >= RESOLVE_THRESHOLD:
            if gap and not gap.is_resolved:
                gap.is_resolved = True
                gap.resolved_at = datetime.now(timezone.utc).replace(tzinfo=None)
                db.commit()
                logger.info("Knowledge gap resolved: user=%s topic=%s", attempt.user_id, topic)
            return

        if accuracy >= GAP_THRESHOLD:
            return  # neither struggling nor mastered — leave state as is

        # Struggling: create or refresh the gap with evidence and source pointers
        missed = [
            {
                "question": question.question_text[:200],
                "page": question.source_page,
                "chunk_id": question.source_chunk_id,
            }
            for answer, question in topic_rows
            if not answer.is_correct
        ][:10]
        sections = [
            {
                "document_ids": quiz.document_ids,
                "page": m["page"],
                "chunk_id": m["chunk_id"],
            }
            for m in missed
            if m["page"] is not None or m["chunk_id"] is not None
        ]
        evidence = {
            "accuracy": round(accuracy, 2),
            "sessions": sessions,
            "questions_seen": total,
            "last_attempt_id": attempt.id,
            "last_score": attempt.score,
            "missed_questions": missed,
        }

        if gap:
            gap.severity = _severity(accuracy, sessions)
            gap.evidence = json.dumps(evidence, ensure_ascii=False)
            gap.recommended_sections = json.dumps(sections, ensure_ascii=False)
            gap.is_resolved = False
            gap.resolved_at = None
            gap.description = (
                f"Answering {round(accuracy * 100)}% correctly on '{topic}' "
                f"across {sessions} session(s)."
            )
        else:
            db.add(
                KnowledgeGap(
                    user_id=attempt.user_id,
                    topic=topic,
                    description=(
                        f"Answering {round(accuracy * 100)}% correctly on '{topic}' "
                        f"across {sessions} session(s)."
                    ),
                    severity=_severity(accuracy, sessions),
                    evidence=json.dumps(evidence, ensure_ascii=False),
                    recommended_sections=json.dumps(sections, ensure_ascii=False),
                )
            )
        db.commit()
        logger.info(
            "Knowledge gap recorded: user=%s topic=%s accuracy=%.0f%%",
            attempt.user_id,
            topic,
            accuracy * 100,
        )
    except Exception:
        # Gap detection must never break quiz completion
        db.rollback()
        logger.exception("Gap detection failed for attempt %s", attempt.id)
