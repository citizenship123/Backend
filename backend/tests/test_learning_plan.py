"""
Tests for the Agentic Learning Planner.
Uses shared test_user fixture from conftest.py.
"""

import json
from datetime import date, datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy.orm import Session

from app.models.learning import (
    KnowledgeGap,
    LearningGoal,
    LearningPlan,
    LearningPlanDay,
)
from app.models.quiz import Quiz, QuizAttempt, QuizDifficulty
from app.models.user import User
from app.schemas.learning import (
    LearningPlanAdaptRequest,
    LearningPlanGenerateRequest,
)
from app.services.agentic_planner import (
    AgenticLearningPlanner,
    DocumentTaskGenerator,
    ExplainabilityEngine,
    RetryManager,
    WorkloadBalancer,
)

# === Fixtures ===


@pytest.fixture
def test_goal(db_session, test_user):
    """Create a test learning goal (uses shared test_user from conftest)."""
    goal = LearningGoal(
        user_id=test_user.id,
        title="Learn Machine Learning",
        description="Master ML fundamentals in 30 days",
        target_date=date.today() + timedelta(days=30),
        is_active=True,
    )
    db_session.add(goal)
    db_session.commit()
    db_session.refresh(goal)
    return goal


@pytest.fixture
def test_knowledge_gaps(db_session, test_user):
    """Create test knowledge gaps."""
    gaps = [
        KnowledgeGap(
            user_id=test_user.id,
            topic="Neural Networks",
            description="Struggles with backpropagation concepts",
            severity="high",
            is_resolved=False,
        ),
        KnowledgeGap(
            user_id=test_user.id,
            topic="Linear Algebra",
            description="Needs improvement in matrix operations",
            severity="medium",
            is_resolved=False,
        ),
    ]
    db_session.add_all(gaps)
    db_session.commit()
    return gaps


@pytest.fixture
def test_quiz_and_attempts(db_session, test_user):
    """Create test quiz with attempts."""
    quiz = Quiz(
        title="ML Fundamentals Quiz",
        description="Test your ML knowledge",
        difficulty=QuizDifficulty.MEDIUM,
        topic="Machine Learning",
        passing_score=70.0,
    )
    db_session.add(quiz)
    db_session.commit()
    db_session.refresh(quiz)

    # Create attempts with varying scores
    attempts = [
        QuizAttempt(
            user_id=test_user.id,
            quiz_id=quiz.id,
            status="completed",
            score=65.0,
            started_at=datetime.now(timezone.utc) - timedelta(days=2),
            completed_at=datetime.now(timezone.utc) - timedelta(days=2),
        ),
        QuizAttempt(
            user_id=test_user.id,
            quiz_id=quiz.id,
            status="completed",
            score=75.0,
            started_at=datetime.now(timezone.utc) - timedelta(days=1),
            completed_at=datetime.now(timezone.utc) - timedelta(days=1),
        ),
    ]
    db_session.add_all(attempts)
    db_session.commit()
    return quiz, attempts


# === WorkloadBalancer Tests ===


class TestWorkloadBalancer:
    """Tests for the WorkloadBalancer class."""

    def test_initialization(self):
        """Test WorkloadBalancer initializes correctly."""
        balancer = WorkloadBalancer(total_days=30, hours_per_day=2.0)
        assert balancer.total_days == 30
        assert balancer.base_minutes_per_day == 120
        assert balancer.break_frequency == 7
        assert len(balancer.day_weights) == 30

    def test_get_day_minutes(self):
        """Test day minutes calculation."""
        balancer = WorkloadBalancer(total_days=14, hours_per_day=2.0)

        # Day 7 should be a rest day (lower minutes)
        day_7_minutes = balancer.get_day_minutes(7)
        # Day 1 should be regular
        day_1_minutes = balancer.get_day_minutes(1)

        assert day_7_minutes < day_1_minutes  # Rest day has less load

    def test_rest_day_frequency(self):
        """Test that rest days occur every 7 days."""
        balancer = WorkloadBalancer(total_days=21, hours_per_day=2.0)

        # Days 7, 14, 21 should have lower weights
        rest_day_minutes = [
            balancer.get_day_minutes(7),
            balancer.get_day_minutes(14),
            balancer.get_day_minutes(21),
        ]
        regular_minutes = [
            balancer.get_day_minutes(6),
            balancer.get_day_minutes(13),
            balancer.get_day_minutes(20),
        ]

        for rest, regular in zip(rest_day_minutes, regular_minutes):
            assert rest < regular

    def test_workload_metrics(self):
        """Test workload metrics calculation."""
        balancer = WorkloadBalancer(total_days=7, hours_per_day=2.0)

        plan_days = [
            {"estimated_minutes": 120},
            {"estimated_minutes": 130},
            {"estimated_minutes": 110},
            {"estimated_minutes": 120},
            {"estimated_minutes": 140},
            {"estimated_minutes": 100},
            {"estimated_minutes": 60},  # Rest day
        ]

        metrics = balancer.get_workload_metrics(plan_days)

        assert metrics["average_daily_load"] > 0
        assert metrics["peak_daily_load"] == 140
        assert metrics["load_variance"] > 0
        assert metrics["rest_day_frequency"] == 7

    def test_difficulty_progression_gradual(self):
        """Test gradual difficulty progression detection."""
        balancer = WorkloadBalancer(total_days=6, hours_per_day=2.0)

        plan_days = [
            {"estimated_minutes": 100},
            {"estimated_minutes": 105},
            {"estimated_minutes": 110},
            {"estimated_minutes": 108},
            {"estimated_minutes": 112},
            {"estimated_minutes": 115},
        ]

        metrics = balancer.get_workload_metrics(plan_days)
        assert metrics["difficulty_progression"] == "gradual"

    def test_difficulty_progression_intensive(self):
        """Test intensive difficulty progression detection."""
        balancer = WorkloadBalancer(total_days=6, hours_per_day=2.0)

        plan_days = [
            {"estimated_minutes": 60},
            {"estimated_minutes": 70},
            {"estimated_minutes": 80},
            {"estimated_minutes": 120},
            {"estimated_minutes": 140},
            {"estimated_minutes": 160},
        ]

        metrics = balancer.get_workload_metrics(plan_days)
        assert metrics["difficulty_progression"] == "intensive"


# === RetryManager Tests ===


class TestRetryManager:
    """Tests for the RetryManager class."""

    def test_calculate_delay(self):
        """Test exponential backoff delay calculation."""
        manager = RetryManager(
            base_delay=1.0,
            exponential_base=2.0,
            max_delay=30.0,
        )

        assert manager.calculate_delay(0) == 1.0
        assert manager.calculate_delay(1) == 2.0
        assert manager.calculate_delay(2) == 4.0
        assert manager.calculate_delay(3) == 8.0

    def test_calculate_delay_respects_max(self):
        """Test that delay respects maximum."""
        manager = RetryManager(
            base_delay=1.0,
            exponential_base=2.0,
            max_delay=10.0,
        )

        # 2^4 = 16, but should be capped at 10
        assert manager.calculate_delay(4) == 10.0

    def test_execute_with_retry_success(self):
        """Test successful execution on first attempt."""
        manager = RetryManager(max_retries=3)

        def success_func():
            return "success"

        result, attempts, error = manager.execute_with_retry(success_func)

        assert result == "success"
        assert attempts == 0
        assert error is None

    def test_execute_with_retry_after_failures(self):
        """Test success after initial failures."""
        manager = RetryManager(max_retries=3, base_delay=0.01)

        call_count = 0

        def fail_then_succeed():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("Simulated failure")
            return "success"

        result, attempts, error = manager.execute_with_retry(fail_then_succeed)

        assert result == "success"
        assert attempts == 2
        assert error is None

    def test_execute_with_retry_all_failures(self):
        """Test all retries failing."""
        manager = RetryManager(max_retries=3, base_delay=0.01)

        def always_fail():
            raise ValueError("Always fails")

        result, attempts, error = manager.execute_with_retry(always_fail)

        assert result is None
        assert attempts == 4  # Initial + 3 retries
        assert error == "Always fails"


# === DocumentTaskGenerator Tests ===


class TestDocumentTaskGenerator:
    """Tests for the DocumentTaskGenerator class."""

    def test_get_document_structure_empty(self, db_session, embedding_service_mock):
        """Test document structure for document with no chunks."""
        generator = DocumentTaskGenerator(db_session, embedding_service_mock)

        result = generator.get_document_structure(document_id=999)

        assert result["document_id"] == 999
        assert result["sections"] == []
        assert result["total_chunks"] == 0

    def test_generate_section_tasks(self, db_session, embedding_service_mock):
        """Test task generation for a section."""
        generator = DocumentTaskGenerator(db_session, embedding_service_mock)

        section = {
            "title": "Introduction to ML",
            "start_chunk": 0,
            "end_chunk": 5,
            "chunk_count": 6,
            "estimated_reading_minutes": 18,
        }

        tasks = generator.generate_section_tasks(
            document_id=1,
            section=section,
            learning_objectives=["Understand basic concepts"],
        )

        assert len(tasks) == 3  # read, review, practice

        # Check task types
        task_types = [t["type"] for t in tasks]
        assert "read" in task_types
        assert "review" in task_types
        assert "practice" in task_types


# === ExplainabilityEngine Tests ===


class TestExplainabilityEngine:
    """Tests for the ExplainabilityEngine class."""

    def test_generate_plan_explanation(self):
        """Test explanation generation."""
        engine = ExplainabilityEngine()

        plan_context = {
            "total_days": 30,
            "hours_per_day": 2.0,
            "target_date": date.today() + timedelta(days=30),
        }

        plan_days = [{"estimated_minutes": 120} for _ in range(30)]

        workload_metrics = {
            "average_daily_load": 120,
            "peak_daily_load": 140,
            "load_variance": 100,
            "rest_day_frequency": 7,
            "difficulty_progression": "gradual",
        }

        knowledge_gaps = [
            {"topic": "Neural Networks", "description": "Needs work"},
        ]

        explanation = engine.generate_plan_explanation(
            plan_context=plan_context,
            plan_days=plan_days,
            workload_metrics=workload_metrics,
            knowledge_gaps=knowledge_gaps,
            documents=[],
        )

        # Check all required fields are present
        assert "rationale" in explanation
        assert "daily_structure_reasoning" in explanation
        assert "document_usage" in explanation
        assert "knowledge_gap_addressing" in explanation
        assert "workload_balance" in explanation
        assert "adaptive_considerations" in explanation

    def test_explanation_contains_target_date(self):
        """Test that explanation mentions target date when provided."""
        engine = ExplainabilityEngine()

        target_date = date.today() + timedelta(days=30)
        plan_context = {
            "total_days": 30,
            "hours_per_day": 2.0,
            "target_date": target_date,
        }

        explanation = engine.generate_plan_explanation(
            plan_context=plan_context,
            plan_days=[],
            workload_metrics={
                "average_daily_load": 0,
                "peak_daily_load": 0,
                "load_variance": 0,
                "rest_day_frequency": 7,
                "difficulty_progression": "gradual",
            },
            knowledge_gaps=[],
            documents=[],
        )

        assert str(target_date) in explanation["rationale"]


# === AgenticLearningPlanner Tests ===


class TestAgenticLearningPlanner:
    """Tests for the main AgenticLearningPlanner class."""

    @patch("app.ai.client.httpx.Client")
    def test_generate_plan_with_ai(
        self,
        mock_httpx_client,
        db_session,
        test_user,
        test_goal,
        test_knowledge_gaps,
        embedding_service_mock,
    ):
        """Test plan generation with AI."""
        # Mock the chat-completions HTTP response
        ai_content = json.dumps(
            [
                {
                    "day_number": 1,
                    "title": "Day 1: Introduction",
                    "description": "Get started",
                    "activities": [
                        {"type": "read", "duration": 30, "description": "Read intro"},
                        {"type": "practice", "duration": 30, "description": "Practice"},
                    ],
                }
            ]
        )
        mock_response = MagicMock()
        mock_response.json.return_value = {"choices": [{"message": {"content": ai_content}}]}
        mock_response.raise_for_status.return_value = None

        mock_client = MagicMock()
        mock_client.post.return_value = mock_response
        mock_httpx_client.return_value.__enter__.return_value = mock_client

        planner = AgenticLearningPlanner(db_session, embedding_service_mock)
        planner.api_key = planner.api_key or "test-key"

        plan, metadata = planner.generate_plan(
            user_id=test_user.id,
            goal_id=test_goal.id,
            total_days=1,
            hours_per_day=1.0,
        )

        assert plan is not None
        assert plan.user_id == test_user.id
        assert plan.goal_id == test_goal.id
        assert plan.total_days == 1
        assert plan.is_active == True

        # Verify metadata
        assert "explanation" in metadata
        assert "workload_metrics" in metadata

    def test_generate_plan_template_fallback(
        self,
        db_session,
        test_user,
        test_goal,
        embedding_service_mock,
    ):
        """Test template-based plan generation (fallback)."""
        planner = AgenticLearningPlanner(db_session, embedding_service_mock)

        # Force template generation by providing no AI mock
        plan, metadata = planner.generate_plan(
            user_id=test_user.id,
            goal_id=test_goal.id,
            total_days=7,
            hours_per_day=2.0,
        )

        assert plan is not None
        assert plan.total_days == 7
        assert plan.hours_per_day == 2.0

        # Verify days were created
        days = db_session.query(LearningPlanDay).filter(LearningPlanDay.plan_id == plan.id).all()
        assert len(days) == 7

    def test_adapt_plan(
        self,
        db_session,
        test_user,
        test_goal,
        embedding_service_mock,
    ):
        """Test plan adaptation."""
        planner = AgenticLearningPlanner(db_session, embedding_service_mock)

        # First generate a plan
        plan, _ = planner.generate_plan(
            user_id=test_user.id,
            goal_id=test_goal.id,
            total_days=10,
            hours_per_day=2.0,
        )

        # Adapt with feedback
        adapted_plan, metadata = planner.adapt_plan(
            user_id=test_user.id,
            plan_id=plan.id,
            feedback="Too intense, need more breaks",
            performance_data={
                "average_quiz_score": 55.0,
                "struggling_topics": ["Neural Networks"],
            },
        )

        assert adapted_plan is not None
        assert adapted_plan.adaptation_count == 1
        assert adapted_plan.last_adapted_at is not None
        assert "adaptation_reasons" in metadata

    def test_mark_day_completed(
        self,
        db_session,
        test_user,
        embedding_service_mock,
    ):
        """Test marking a day as completed."""
        planner = AgenticLearningPlanner(db_session, embedding_service_mock)

        # Generate a plan
        plan, _ = planner.generate_plan(
            user_id=test_user.id,
            total_days=5,
            hours_per_day=1.0,
        )

        with pytest.raises(ValueError, match="Complete day 1 first"):
            planner.mark_day_completed(
                user_id=test_user.id,
                plan_id=plan.id,
                day_number=2,
            )

        # Mark day 1 as completed
        day = planner.mark_day_completed(
            user_id=test_user.id,
            plan_id=plan.id,
            day_number=1,
            time_spent=65,
        )

        assert day.is_completed == True
        assert day.completed_at is not None

        # Verify plan progress updated
        db_session.refresh(plan)
        assert plan.completion_percentage == 20.0  # 1/5 = 20%
        assert plan.current_day == 2

    def test_mark_day_incomplete_undoes_only_the_latest_day(
        self,
        db_session,
        test_user,
        embedding_service_mock,
    ):
        """Days are undone in reverse order, and progress follows."""
        from app.services.agentic_planner import LearningPlanError

        planner = AgenticLearningPlanner(db_session, embedding_service_mock)
        plan, _ = planner.generate_plan(user_id=test_user.id, total_days=5, hours_per_day=1.0)
        planner.mark_day_completed(user_id=test_user.id, plan_id=plan.id, day_number=1)
        planner.mark_day_completed(user_id=test_user.id, plan_id=plan.id, day_number=2)

        with pytest.raises(LearningPlanError, match="Undo day 2 first"):
            planner.mark_day_incomplete(user_id=test_user.id, plan_id=plan.id, day_number=1)

        day = planner.mark_day_incomplete(user_id=test_user.id, plan_id=plan.id, day_number=2)
        assert day.is_completed is False
        assert day.completed_at is None
        db_session.refresh(plan)
        assert plan.completion_percentage == 20.0
        assert plan.current_day == 2

        # Undoing a day that is not completed is a no-op, not an error.
        again = planner.mark_day_incomplete(user_id=test_user.id, plan_id=plan.id, day_number=2)
        assert again.is_completed is False

    def test_mark_day_incomplete_reopens_a_finished_plan(
        self,
        db_session,
        test_user,
        embedding_service_mock,
    ):
        planner = AgenticLearningPlanner(db_session, embedding_service_mock)
        plan, _ = planner.generate_plan(user_id=test_user.id, total_days=2, hours_per_day=1.0)
        planner.mark_day_completed(user_id=test_user.id, plan_id=plan.id, day_number=1)
        planner.mark_day_completed(user_id=test_user.id, plan_id=plan.id, day_number=2)
        db_session.refresh(plan)
        assert plan.is_completed is True and plan.is_active is False

        planner.mark_day_incomplete(user_id=test_user.id, plan_id=plan.id, day_number=2)
        db_session.refresh(plan)
        assert plan.is_completed is False
        assert plan.completed_at is None
        assert plan.is_active is True
        assert plan.completion_percentage == 50.0

    def test_mark_day_incomplete_rejects_other_users_plans(
        self,
        db_session,
        test_user,
        embedding_service_mock,
    ):
        from app.services.agentic_planner import LearningPlanError

        planner = AgenticLearningPlanner(db_session, embedding_service_mock)
        plan, _ = planner.generate_plan(user_id=test_user.id, total_days=2, hours_per_day=1.0)
        planner.mark_day_completed(user_id=test_user.id, plan_id=plan.id, day_number=1)
        with pytest.raises(LearningPlanError, match="Plan not found"):
            planner.mark_day_incomplete(user_id=test_user.id + 999, plan_id=plan.id, day_number=1)

    def test_get_plan_progress(
        self,
        db_session,
        test_user,
        embedding_service_mock,
    ):
        """Test getting plan progress."""
        planner = AgenticLearningPlanner(db_session, embedding_service_mock)

        # Generate a plan
        plan, _ = planner.generate_plan(
            user_id=test_user.id,
            total_days=10,
            hours_per_day=1.0,
        )

        # Mark some days as completed
        planner.mark_day_completed(test_user.id, plan.id, 1)
        planner.mark_day_completed(test_user.id, plan.id, 2)
        planner.mark_day_completed(test_user.id, plan.id, 3)

        progress = planner.get_plan_progress(
            user_id=test_user.id,
            plan_id=plan.id,
        )

        assert progress["plan_id"] == plan.id
        assert progress["total_days"] == 10
        assert progress["days_completed"] == 3
        assert progress["days_remaining"] == 7
        assert progress["completion_percentage"] == 30.0

    def test_get_knowledge_gaps(
        self,
        db_session,
        test_user,
        test_knowledge_gaps,
        embedding_service_mock,
    ):
        """Test retrieving knowledge gaps."""
        planner = AgenticLearningPlanner(db_session, embedding_service_mock)

        gaps = planner._get_knowledge_gaps(test_user.id)

        assert len(gaps) == 2
        assert gaps[0]["topic"] == "Neural Networks"
        assert gaps[0]["severity"] == "high"

    def test_get_quiz_performance(
        self,
        db_session,
        test_user,
        test_quiz_and_attempts,
        embedding_service_mock,
    ):
        """Test quiz performance summary."""
        planner = AgenticLearningPlanner(db_session, embedding_service_mock)

        performance = planner._get_quiz_performance(test_user.id)

        assert performance is not None
        assert performance["total_attempts"] == 2
        assert performance["average_score"] == 70.0  # (65 + 75) / 2


# === Integration Tests ===


class TestLearningPlanIntegration:
    """Integration tests for the learning plan system."""

    @patch("app.ai.client.httpx.Client")
    def test_full_plan_lifecycle(
        self,
        mock_httpx_client,
        db_session,
        test_user,
        embedding_service_mock,
    ):
        """Test complete plan lifecycle: create, adapt, complete."""
        # Mock the chat-completions HTTP response
        ai_content = json.dumps(
            [
                {
                    "day_number": i,
                    "title": f"Day {i}: Learning",
                    "description": "Learn something new",
                    "activities": [
                        {"type": "read", "duration": 30, "description": "Read"},
                        {"type": "practice", "duration": 30, "description": "Practice"},
                    ],
                }
                for i in range(1, 6)
            ]
        )
        mock_response = MagicMock()
        mock_response.json.return_value = {"choices": [{"message": {"content": ai_content}}]}
        mock_response.raise_for_status.return_value = None

        mock_client = MagicMock()
        mock_client.post.return_value = mock_response
        mock_httpx_client.return_value.__enter__.return_value = mock_client

        planner = AgenticLearningPlanner(db_session, embedding_service_mock)
        planner.api_key = planner.api_key or "test-key"

        # 1. Generate plan
        plan, metadata = planner.generate_plan(
            user_id=test_user.id,
            title="Test Learning Plan",
            total_days=5,
            hours_per_day=1.0,
        )

        assert plan.id is not None
        assert len(plan.days) == 5

        # 2. Complete first 2 days
        planner.mark_day_completed(test_user.id, plan.id, 1)
        planner.mark_day_completed(test_user.id, plan.id, 2)

        db_session.refresh(plan)
        assert plan.completion_percentage == 40.0

        # 3. Adapt plan
        adapted_plan, _ = planner.adapt_plan(
            user_id=test_user.id,
            plan_id=plan.id,
            feedback="Going well, can handle more",
            new_constraints={"hours_per_day": 1.5},
        )

        assert adapted_plan.hours_per_day == 1.5
        assert adapted_plan.adaptation_count == 1

        # 4. Complete remaining days
        for day_num in range(3, 6):
            planner.mark_day_completed(test_user.id, plan.id, day_num)

        db_session.refresh(plan)
        assert plan.is_completed == True
        assert plan.completion_percentage == 100.0
        assert plan.is_active == False


class TestCoercePlanDays:
    """The planner tolerates the model wrapping / fencing its JSON output."""

    def test_bare_array(self):
        out = AgenticLearningPlanner._coerce_plan_days('[{"day_number": 1}]')
        assert out == [{"day_number": 1}]

    def test_markdown_fenced_array(self):
        raw = '```json\n[{"day_number": 1}, {"day_number": 2}]\n```'
        out = AgenticLearningPlanner._coerce_plan_days(raw)
        assert [d["day_number"] for d in out] == [1, 2]

    def test_object_wrapped_array(self):
        out = AgenticLearningPlanner._coerce_plan_days('{"days": [{"day_number": 1}]}')
        assert out == [{"day_number": 1}]

    def test_alternate_wrapper_key(self):
        out = AgenticLearningPlanner._coerce_plan_days('{"plan": [{"day_number": 3}]}')
        assert out == [{"day_number": 3}]

    def test_non_array_object_raises(self):
        with pytest.raises(ValueError):
            AgenticLearningPlanner._coerce_plan_days('{"title": "no days here"}')

    def test_invalid_json_raises(self):
        with pytest.raises(json.JSONDecodeError):
            AgenticLearningPlanner._coerce_plan_days("not json at all")


def test_long_ai_plan_is_generated_in_bounded_batches(db_session, embedding_service_mock):
    planner = AgenticLearningPlanner(db_session, embedding_service_mock)
    planner.api_key = "test-key"
    planner.retry_manager.execute_with_retry = MagicMock(
        side_effect=[
            (json.dumps([{"title": f"Day {day}"} for day in range(1, 16)]), 1, None),
            (json.dumps([{"title": "Day 16"}]), 1, None),
        ]
    )

    days = planner._generate_with_ai(
        {
            "total_days": 16,
            "hours_per_day": 1,
            "documents": [],
            "knowledge_gaps": [],
            "quiz_performance": {},
            "focus_areas": ["Operating systems"],
        },
        "No documents provided.",
    )

    assert [day["day_number"] for day in days] == list(range(1, 17))
    assert planner.retry_manager.execute_with_retry.call_count == 2
