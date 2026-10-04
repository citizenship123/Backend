"""
Quiz API routes for quiz generation, attempts, and management.

All routes require authentication via JWT token.

Endpoints:
- POST /quizzes/generate - Generate a new quiz from documents
- GET /quizzes - List user's quizzes
- GET /quizzes/{quiz_id} - Get quiz details with questions
- DELETE /quizzes/{quiz_id} - Delete a quiz
- GET /quizzes/{quiz_id}/statistics - Get quiz statistics
- POST /quizzes/{quiz_id}/attempts - Start a new quiz attempt
- GET /quizzes/attempts/{attempt_id} - Get attempt details
- POST /quizzes/attempts/{attempt_id}/answers - Submit an answer
- GET /quizzes/history - Get user's quiz history
- POST /quizzes/adaptive/start - Explicitly unavailable until sessions persist
- POST /quizzes/adaptive/{session_id}/answer - Explicitly unavailable
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from ..models.user import User
from ..schemas.quiz import (
    AnswerResultResponse,
    AttemptReviewResponse,
    AttemptStartedResponse,
    BatchAnswerResponse,
    QuizGenerateRequest,
    QuizListResponse,
    QuizResponse,
    QuizStatisticsResponse,
    UserQuizHistoryResponse,
)
from ..services.auth import get_current_user_required
from ..services.quiz import QuizService, get_quiz_service
from ..services.rate_limit import limit_ai_requests

router = APIRouter(prefix="/quizzes", tags=["Quizzes"])
logger = logging.getLogger(__name__)


# === Quiz Generation ===


# Handlers that reach the AI model are plain `def`: the client is synchronous,
# so FastAPI must run them in its threadpool instead of on the event loop.
@router.post("/generate", response_model=QuizResponse, dependencies=[Depends(limit_ai_requests)])
def generate_quiz(
    request: QuizGenerateRequest,
    current_user: User = Depends(get_current_user_required),
    quiz_service: QuizService = Depends(get_quiz_service),
):
    """
    Generate a new quiz from uploaded documents.

    - **document_ids**: List of document IDs to base quiz on
    - **num_questions**: Number of questions to generate (1-20)
    - **difficulty**: Quiz difficulty level (easy, medium, hard)
    - **question_types**: Types of questions (mcq, short_answer, true_false, fill_blank)
    - **topic**: Optional specific topic to focus on
    - **language**: Language code (en, uz, ru)
    - **adaptive_difficulty**: Enable adaptive difficulty scaling
    """
    try:
        quiz = quiz_service.generate_quiz(
            user_id=current_user.id,
            document_ids=request.document_ids,
            num_questions=request.num_questions,
            difficulty=request.difficulty,
            question_types=request.question_types,
            topic=request.topic,
            language=request.language,
            adaptive=request.adaptive_difficulty,
        )

        return quiz
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Quiz generation failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The quiz could not be generated.",
        ) from e


# === Quiz Management ===


@router.get("", response_model=QuizListResponse)
async def list_quizzes(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    difficulty: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user_required),
    quiz_service: QuizService = Depends(get_quiz_service),
):
    """List user's quizzes with pagination and filtering."""
    from ..models.quiz import QuizDifficulty

    difficulty_enum = None
    if difficulty:
        try:
            difficulty_enum = QuizDifficulty(difficulty.lower())
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid difficulty: {difficulty}. Must be one of: easy, medium, hard",
            )

    result = quiz_service.list_user_quizzes(
        user_id=current_user.id,
        page=page,
        page_size=page_size,
        difficulty=difficulty_enum,
    )

    return QuizListResponse(
        quizzes=[QuizResponse.model_validate(q) for q in result["quizzes"]],
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
        has_more=result["has_more"],
    )


@router.get("/{quiz_id:int}", response_model=QuizResponse)
async def get_quiz(
    quiz_id: int,
    current_user: User = Depends(get_current_user_required),
    quiz_service: QuizService = Depends(get_quiz_service),
):
    """Get quiz details with all questions."""
    quiz = quiz_service.get_quiz_with_questions(quiz_id, current_user.id)
    if not quiz:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quiz not found",
        )

    return quiz


@router.delete("/{quiz_id:int}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_quiz(
    quiz_id: int,
    current_user: User = Depends(get_current_user_required),
    quiz_service: QuizService = Depends(get_quiz_service),
):
    """Delete a quiz."""
    success = quiz_service.delete_quiz(quiz_id, current_user.id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quiz not found",
        )


@router.get("/{quiz_id:int}/statistics", response_model=QuizStatisticsResponse)
async def get_quiz_statistics(
    quiz_id: int,
    current_user: User = Depends(get_current_user_required),
    quiz_service: QuizService = Depends(get_quiz_service),
):
    """Get detailed statistics for a quiz."""
    stats = quiz_service.get_quiz_statistics(quiz_id, current_user.id)
    return stats


# === Quiz Attempts ===


@router.post("/{quiz_id:int}/attempts", response_model=AttemptStartedResponse)
def start_attempt(
    quiz_id: int,
    current_user: User = Depends(get_current_user_required),
    quiz_service: QuizService = Depends(get_quiz_service),
):
    """Start a quiz attempt, or resume the one already in progress."""
    try:
        attempt = quiz_service.start_attempt(current_user.id, quiz_id)
        return {
            "id": attempt.id,
            "user_id": attempt.user_id,
            "quiz_id": attempt.quiz_id,
            "status": attempt.status,
            "started_at": attempt.started_at,
            "time_limit_minutes": attempt.quiz.time_limit_minutes if attempt.quiz else None,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Starting an attempt failed for quiz %s", quiz_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The quiz attempt could not be started.",
        ) from e


@router.get("/attempts/{attempt_id:int}", response_model=AttemptReviewResponse)
async def get_attempt(
    attempt_id: int,
    current_user: User = Depends(get_current_user_required),
    quiz_service: QuizService = Depends(get_quiz_service),
):
    """Get detailed attempt information with all answers and explanations."""
    try:
        attempt = quiz_service.get_attempt_with_details(attempt_id, current_user.id)

        # Format response
        questions = []
        for answer in attempt.answers:
            question = answer.question
            questions.append(
                {
                    "id": question.id,
                    "question_text": question.question_text,
                    "question_type": question.question_type.value,
                    "options": question.options,
                    "user_answer": answer.answer_text,
                    "correct_answer": question.correct_answer,
                    "is_correct": answer.is_correct,
                    "points_earned": answer.points_earned,
                    "max_points": question.points,
                    "explanation": question.explanation,
                    "ai_feedback": answer.ai_feedback,
                    "ai_confidence": answer.ai_confidence,
                    "source_citation": (
                        {
                            "chunk_id": question.source_chunk_id,
                            "page": question.source_page,
                            "text": question.source_text,
                        }
                        if question.source_chunk_id
                        else None
                    ),
                }
            )

        return {
            "attempt": {
                "id": attempt.id,
                "quiz_id": attempt.quiz_id,
                "quiz_title": attempt.quiz.title,
                "status": attempt.status,
                "score": attempt.score,
                "total_points": attempt.total_points,
                "earned_points": attempt.earned_points,
                "passed": attempt.passed,
                "started_at": attempt.started_at,
                "completed_at": attempt.completed_at,
                "time_spent_seconds": attempt.time_spent_seconds,
            },
            "questions": questions,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Loading attempt %s failed", attempt_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The quiz attempt could not be loaded.",
        ) from e


class SubmitAnswerRequest(BaseModel):
    """Request to submit an answer."""

    question_id: int
    answer: str = Field(..., min_length=1, max_length=500)


@router.post(
    "/attempts/{attempt_id:int}/answers",
    response_model=AnswerResultResponse,
    dependencies=[Depends(limit_ai_requests)],
)
def submit_answer(
    attempt_id: int,
    request: SubmitAnswerRequest,
    current_user: User = Depends(get_current_user_required),
    quiz_service: QuizService = Depends(get_quiz_service),
):
    """Submit an answer for a quiz question."""
    try:
        result = quiz_service.submit_answer(
            user_id=current_user.id,
            attempt_id=attempt_id,
            question_id=request.question_id,
            answer_text=request.answer,
        )

        return {
            "question_id": request.question_id,
            "is_correct": result["is_correct"],
            "answer": result["answer"].answer_text,
            "correct_answer": (
                result["answer"].question.correct_answer if result["answer"].question else None
            ),
            "explanation": result["explanation"],
            "source_citation": (
                {
                    "page": result["answer"].question.source_page,
                    "text": result["answer"].question.source_text,
                }
                if result["answer"].question and result["answer"].question.source_text
                else None
            ),
            "points_earned": result["answer"].points_earned,
            "ai_feedback": result["answer"].ai_feedback,
            "ai_confidence": result["answer"].ai_confidence,
            "attempt_completed": result["attempt_completed"],
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Submitting an answer failed for attempt %s", attempt_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The answer could not be submitted.",
        ) from e


# === Quiz History ===


@router.get("/history", response_model=UserQuizHistoryResponse)
async def get_quiz_history(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user_required),
    quiz_service: QuizService = Depends(get_quiz_service),
):
    """Get user's quiz history with statistics."""
    history = quiz_service.get_user_quiz_history(
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )

    return UserQuizHistoryResponse(
        user_id=current_user.id,
        total_quizzes_taken=history["total"],
        total_questions_answered=history["total_questions_answered"],
        average_score=history["average_score"] or 0.0,
        best_score=history["best_score"] or 0.0,
        quizzes_by_difficulty=history["quizzes_by_difficulty"],
        recent_attempts=history["attempts"][:10],
        performance_trend=history["performance_trend"],
    )


# === Adaptive Quiz ===


@router.post("/adaptive/start")
async def start_adaptive_quiz(_user: User = Depends(get_current_user_required)):
    """Adaptive sessions are unavailable until questions and state persist."""
    raise HTTPException(status_code=501, detail="Adaptive quiz sessions are unavailable.")


@router.post("/adaptive/{session_id:int}/answer")
async def submit_adaptive_answer(session_id: int, _user: User = Depends(get_current_user_required)):
    raise HTTPException(status_code=501, detail="Adaptive quiz sessions are unavailable.")


# === Batch Operations ===


class BatchAnswerRequest(BaseModel):
    """Request to submit multiple answers at once."""

    answers: List[SubmitAnswerRequest] = Field(..., min_length=1, max_length=20)


@router.post(
    "/attempts/{attempt_id:int}/answers/batch",
    response_model=BatchAnswerResponse,
    # Each result carries either a grade or an error; omit the half that is unset.
    response_model_exclude_unset=True,
    dependencies=[Depends(limit_ai_requests)],
)
def submit_batch_answers(
    attempt_id: int,
    request: BatchAnswerRequest,
    current_user: User = Depends(get_current_user_required),
    quiz_service: QuizService = Depends(get_quiz_service),
):
    """
    Submit multiple answers at once (useful for offline quizzes).

    All answers are evaluated and the attempt is completed.
    """
    results = []
    for answer_data in request.answers:
        try:
            result = quiz_service.submit_answer(
                user_id=current_user.id,
                attempt_id=attempt_id,
                question_id=answer_data.question_id,
                answer_text=answer_data.answer,
            )
            results.append(
                {
                    "question_id": answer_data.question_id,
                    "is_correct": result["is_correct"],
                    "explanation": result["explanation"],
                }
            )
        except HTTPException as e:
            results.append(
                {
                    "question_id": answer_data.question_id,
                    "error": str(e.detail),
                }
            )
        except Exception:
            logger.exception("Batch answer failed for question %s", answer_data.question_id)
            results.append({"question_id": answer_data.question_id, "error": "Answer failed"})

    # Get final attempt state
    attempt = quiz_service.get_attempt_with_details(attempt_id, current_user.id)

    return {
        "results": results,
        "attempt": {
            "id": attempt.id,
            "score": attempt.score,
            "passed": attempt.passed,
            "total_points": attempt.total_points,
            "earned_points": attempt.earned_points,
            "completed_at": attempt.completed_at,
        },
    }
