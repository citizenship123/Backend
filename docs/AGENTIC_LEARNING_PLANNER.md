# Ilm AI - Agentic Learning Planner Architecture

## Overview

The Agentic Learning Planner is an intelligent system that generates personalized, adaptive day-by-day learning schedules based on user goals, uploaded materials, knowledge gaps, and quiz history. It features workload balancing, document-specific task generation, retry/error handling, and full explainability.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         Agentic Learning Planner                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐                  │
│  │    User      │───▶│   Learning   │───▶│   Agentic    │                  │
│  │    Input     │    │    Goal      │    │   Planner    │                  │
│  │  (goal,      │    │   Definition │    │   Service    │                  │
│  │  date, docs) │    │              │    │              │                  │
│  └──────────────┘    └──────────────┘    └──────────────┘                  │
│         │                   │                   │                           │
│         ▼                   ▼                   ▼                           │
│  ┌─────────────────────────────────────────────────────────────┐           │
│  │                    Data Collection Layer                     │           │
│  │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐           │           │
│  │  │  Knowledge  │ │    Quiz     │ │  Document   │           │           │
│  │  │    Gaps     │ │ Performance │ │  Structure  │           │           │
│  │  └─────────────┘ └─────────────┘ └─────────────┘           │           │
│  └─────────────────────────────────────────────────────────────┘           │
│                              │                                              │
│                              ▼                                              │
│  ┌─────────────────────────────────────────────────────────────┐           │
│  │                     Planning Engine                          │           │
│  │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐           │           │
│  │  │    Workload │ │   Document  │ │     AI      │           │           │
│  │  │  Balancer   │ │   Task      │ │  Generator  │           │           │
│  │  │             │ │  Generator  │ │  (OpenAI)   │           │           │
│  │  └─────────────┘ └─────────────┘ └─────────────┘           │           │
│  └─────────────────────────────────────────────────────────────┘           │
│                              │                                              │
│                              ▼                                              │
│  ┌─────────────────────────────────────────────────────────────┐           │
│  │                   Quality & Safety Layer                     │           │
│  │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐           │           │
│  │  │    Retry    │ │   Validate  │ │ Explain-    │           │           │
│  │  │   Manager   │ │   Engine    │ │ ability     │           │           │
│  │  │ (Backoff)   │ │             │ │   Engine    │           │           │
│  │  └─────────────┘ └─────────────┘ └─────────────┘           │           │
│  └─────────────────────────────────────────────────────────────┘           │
│                              │                                              │
│                              ▼                                              │
│  ┌─────────────────────────────────────────────────────────────┐           │
│  │                    Output: Learning Plan                     │           │
│  │  - Day-by-day schedule                                       │           │
│  │  - Workload metrics                                          │           │
│  │  - Explanation & rationale                                   │           │
│  │  - Recommendations                                           │           │
│  └─────────────────────────────────────────────────────────────┘           │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Core Components

### 1. WorkloadBalancer

Manages workload distribution across learning plan days to prevent burnout and ensure optimal learning.

```python
class WorkloadBalancer:
    def __init__(self, total_days: int, hours_per_day: float, 
                 available_days: Optional[List[str]] = None,
                 preferred_break_frequency: int = 7):
        # Initialize day weights for workload distribution
        
    def get_day_minutes(self, day_number: int) -> int:
        # Get recommended minutes for a specific day
        
    def get_workload_metrics(self, plan_days: List[Dict]) -> Dict:
        # Calculate workload balance metrics
        # Returns: average_daily_load, peak_daily_load, load_variance,
        #          rest_day_frequency, difficulty_progression
```

**Key Features:**
- Automatic rest day insertion (every 7 days by default)
- Gradual difficulty progression
- Load normalization to match target hours

### 2. DocumentTaskGenerator

Generates document-specific learning tasks based on document structure.

```python
class DocumentTaskGenerator:
    def get_document_structure(self, document_id: int, 
                                max_chunks: int = 50) -> Dict:
        # Extract document structure from chunks
        # Returns: sections with titles, chunk ranges, reading time estimates
        
    def generate_section_tasks(self, document_id: int, 
                                section: Dict, 
                                learning_objectives: List[str]) -> List[Dict]:
        # Generate learning tasks for a document section
        # Returns: read, review, practice tasks with document references
```

**Activity Types:**
- `read` - Reading/studying content
- `practice` - Exercises and problems
- `review` - Revision of learned material
- `quiz` - Knowledge assessment
- `video` - Video content consumption
- `project` - Hands-on projects
- `rest` - Rest/light review days

### 3. RetryManager

Handles retry logic with exponential backoff for AI API calls.

```python
class RetryManager:
    def __init__(self, max_retries: int = 3, base_delay: float = 1.0,
                 max_delay: float = 30.0, exponential_base: float = 2.0):
        pass
        
    def calculate_delay(self, attempt: int) -> float:
        # Calculate delay with exponential backoff
        
    def execute_with_retry(self, func, *args, **kwargs) -> Tuple[Any, int, str]:
        # Execute function with retry logic
        # Returns: (result, attempt_count, error_message)
```

**Retry Strategy:**
- Exponential backoff: delay = base_delay × (exponential_base ^ attempt)
- Maximum delay cap to prevent excessive waiting
- Configurable retry count

### 4. ExplainabilityEngine

Generates comprehensive explanations for all plan decisions.

```python
class ExplainabilityEngine:
    def generate_plan_explanation(self, plan_context: Dict, 
                                   plan_days: List[Dict],
                                   workload_metrics: Dict,
                                   knowledge_gaps: List[Dict],
                                   documents: List[Document]) -> Dict:
        # Returns explanation with:
        # - rationale: Overall plan structure reasoning
        # - daily_structure_reasoning: Why activities are structured this way
        # - document_usage: How documents are utilized
        # - knowledge_gap_addressing: How knowledge gaps are addressed
        # - workload_balance: How workload is balanced
        # - adaptive_considerations: Future adaptation plans
```

### 5. AgenticLearningPlanner

Main orchestrator that combines all components.

```python
class AgenticLearningPlanner:
    def generate_plan(self, user_id: int, goal_id: Optional[int] = None,
                      document_ids: Optional[List[int]] = None,
                      target_date: Optional[date] = None,
                      total_days: int = 30, hours_per_day: float = 2.0,
                      title: Optional[str] = None,
                      description: Optional[str] = None,
                      focus_areas: Optional[List[str]] = None,
                      learning_style: Optional[str] = None) -> Tuple[LearningPlan, Dict]:
        # Generate comprehensive learning plan
        
    def adapt_plan(self, user_id: int, plan_id: int,
                   feedback: Optional[str] = None,
                   performance_data: Optional[Dict] = None,
                   new_constraints: Optional[Dict] = None) -> Tuple[LearningPlan, Dict]:
        # Adapt existing plan based on performance
```

## API Endpoints

### Learning Goals

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/learning/goals` | Create a new learning goal |
| GET | `/api/v1/learning/goals` | List user's learning goals |
| GET | `/api/v1/learning/goals/{goal_id}` | Get specific goal |
| PUT | `/api/v1/learning/goals/{goal_id}` | Update a goal |
| DELETE | `/api/v1/learning/goals/{goal_id}` | Delete a goal |

### Learning Plans

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/learning/plans/generate` | Generate AI-powered learning plan |
| POST | `/api/v1/learning/plans` | Create basic learning plan |
| GET | `/api/v1/learning/plans` | List user's learning plans |
| GET | `/api/v1/learning/plans/{plan_id}` | Get specific plan |
| GET | `/api/v1/learning/plans/{plan_id}/progress` | Get plan progress |
| PUT | `/api/v1/learning/plans/{plan_id}` | Update a plan |
| POST | `/api/v1/learning/plans/{plan_id}/adapt` | Adapt plan based on performance |
| DELETE | `/api/v1/learning/plans/{plan_id}` | Delete a plan |

### Plan Day Management

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/learning/plans/{plan_id}/days` | List plan days |
| GET | `/api/v1/learning/plans/{plan_id}/days/{day_number}` | Get specific day |
| POST | `/api/v1/learning/plans/{plan_id}/days/{day_number}/complete` | Mark day complete |
| PUT | `/api/v1/learning/plans/{plan_id}/days/{day_number}` | Update day notes |

### Knowledge Gaps

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/learning/knowledge-gaps` | List knowledge gaps |
| GET | `/api/v1/learning/knowledge-gaps/{gap_id}/resolve` | Mark gap resolved |

### Active Plan

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/learning/active-plan` | Get current active plan |
| GET | `/api/v1/learning/active-plan/today` | Get today's activities |

## Request/Response Examples

### Generate Learning Plan

**Request:**
```json
POST /api/v1/learning/plans/generate
{
  "document_ids": [1, 2, 3],
  "target_date": "2026-07-25",
  "hours_per_day": 2.5,
  "title": "Machine Learning Fundamentals",
  "description": "Learn ML from scratch",
  "focus_areas": ["supervised learning", "model evaluation"]
}
```

**Response:**
```json
{
  "plan": {
    "id": 1,
    "title": "Machine Learning Fundamentals",
    "total_days": 30,
    "start_date": "2026-05-25",
    "end_date": "2026-06-24",
    "hours_per_day": 2.5,
    "days": [
      {
        "day_number": 1,
        "title": "Day 1: Introduction to ML",
        "estimated_minutes": 150,
        "activities": [
          {"type": "read", "duration": 45, "description": "Read Chapter 1"},
          {"type": "practice", "duration": 45, "description": "Exercises"},
          {"type": "quiz", "duration": 15, "description": "Knowledge check"}
        ]
      }
    ]
  },
  "explanation": {
    "rationale": "This 30-day plan is designed for 2.5 hours of daily study...",
    "workload_balance": "Workload is balanced with average 150 minutes/day...",
    "adaptive_considerations": "Plan will adapt based on quiz performance..."
  },
  "workload_metrics": {
    "average_daily_load": 150,
    "peak_daily_load": 180,
    "load_variance": 25.5,
    "rest_day_frequency": 7,
    "difficulty_progression": "gradual"
  },
  "recommendations": [
    "Complete days in order for best results",
    "Take quizzes seriously to help adaptation"
  ]
}
```

### Adapt Plan

**Request:**
```json
POST /api/v1/learning/plans/1/adapt
{
  "feedback": "The plan is too intense, I need more breaks",
  "performance_data": {
    "average_quiz_score": 65.0,
    "struggling_topics": ["neural networks", "backpropagation"]
  },
  "new_constraints": {
    "hours_per_day": 1.5
  }
}
```

## Database Schema

### learning_plans (enhanced)

```sql
CREATE TABLE learning_plans (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    goal_id INTEGER REFERENCES learning_goals(id),
    title VARCHAR(255) NOT NULL,
    description TEXT,
    total_days INTEGER NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    hours_per_day FLOAT DEFAULT 2.0,
    current_day INTEGER DEFAULT 1,
    completion_percentage FLOAT DEFAULT 0.0,
    document_ids TEXT,  -- comma-separated IDs
    
    -- AI metadata
    ai_model VARCHAR(100),
    generation_prompt TEXT,
    
    -- Agentic planner metadata
    learning_style VARCHAR(50),
    difficulty_progression VARCHAR(20),  -- gradual, moderate, intensive
    workload_balance_score FLOAT,
    
    -- Adaptation tracking
    adaptation_count INTEGER DEFAULT 0,
    last_adapted_at TIMESTAMP,
    
    -- Explanation data
    plan_explanation TEXT,  -- JSON
    
    is_active BOOLEAN DEFAULT TRUE,
    is_completed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    completed_at TIMESTAMP
);
```

## Implementation Files

| File | Description |
|------|-------------|
| `backend/app/services/agentic_planner.py` | Main agentic planner service |
| `backend/app/services/learning_plan.py` | Original learning plan service |
| `backend/app/schemas/learning.py` | Pydantic schemas |
| `backend/app/models/learning.py` | SQLAlchemy models |
| `backend/app/routes/learning.py` | FastAPI routes |
| `backend/tests/test_learning_plan.py` | Unit and integration tests |

## Testing

Run tests with:
```bash
cd backend
pytest tests/test_learning_plan.py -v
```

### Test Coverage

- **WorkloadBalancer**: Initialization, day minutes, rest days, metrics
- **RetryManager**: Delay calculation, retry logic, failure handling
- **DocumentTaskGenerator**: Document structure, task generation
- **ExplainabilityEngine**: Explanation generation, content validation
- **AgenticLearningPlanner**: Plan generation, adaptation, progress tracking
- **Integration**: Full plan lifecycle tests

## Performance Considerations

### AI Generation
- OpenAI API calls with retry and fallback
- Template-based generation as fallback
- Caching of generated plans

### Database
- Indexed queries on user_id, plan_id
- Efficient progress calculation
- Batch operations for day creation

### Scalability
- Stateless service design
- Async-capable architecture
- Connection pooling

## Future Enhancements

1. **Learning Style Adaptation**: Personalize based on visual/auditory/kinesthetic preferences
2. **Collaborative Learning**: Group learning plans with peers
3. **Gamification**: Badges, streaks, and achievements
4. **Calendar Integration**: Sync with Google Calendar, Outlook
5. **Mobile Notifications**: Push notifications for daily tasks
6. **Progress Predictions**: ML-based completion time predictions
7. **Content Recommendations**: Suggest additional learning resources