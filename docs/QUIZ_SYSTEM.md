# Quiz Generation System Documentation

## Overview

The Ilm AI Quiz Generation System is a production-ready, RAG-based quiz generation platform powered by GPT-4o. It generates high-quality quizzes from uploaded documents with advanced features like adaptive difficulty, duplicate prevention, and detailed citations.

## Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   User Request  │───▶│   Quiz Service   │───▶│  Retrieval API  │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                              │
                              ▼
                       ┌──────────────────┐    ┌─────────────────┐
                       │   GPT-4o Model   │◀───│  Source Chunks  │
                       └──────────────────┘    └─────────────────┘
                              │
                              ▼
                       ┌──────────────────┐    ┌─────────────────┐
                       │  Validate &      │───▶│  PostgreSQL DB  │
                       │  Deduplicate     │    └─────────────────┘
                       └──────────────────┘
```

## Key Features

### 1. RAG-Based Question Generation
- Questions are grounded ONLY in retrieved document chunks
- Semantic search ensures relevant content selection
- Source citations included in every question explanation

### 2. Multiple Question Types
- **MCQ (Multiple Choice)**: 4 options with one correct answer
- **Short Answer**: Open-ended questions evaluated by AI
- **True/False**: Binary choice questions
- **Fill-in-the-Blank**: Cloze-style questions

### 3. Difficulty Scaling

#### Manual Difficulty
- **Easy**: Basic recall and comprehension questions
- **Medium**: Application and analysis questions
- **Hard**: Synthesis and evaluation questions

#### Adaptive Difficulty
The system can automatically adjust difficulty based on user performance:
- Increase difficulty after 3+ consecutive correct answers with >80% accuracy
- Decrease difficulty after 2+ consecutive incorrect answers with <50% accuracy

### 4. Duplicate Prevention
- Semantic hashing for quick duplicate detection
- Jaccard similarity checking (threshold: 85%)
- Tracks used chunks to ensure variety

### 5. Answer Explanations & Citations
- Detailed explanations for correct answers
- Source citations with [1], [2], etc. markers
- Page numbers and section references when available
- AI-generated feedback for short answers

### 6. Quiz History Persistence
- Complete attempt history stored in PostgreSQL
- Performance analytics and statistics
- Question-level success rates
- Time tracking and completion metrics

## API Endpoints

### Quiz Generation

#### `POST /api/v1/quizzes/generate`
Generate a new quiz from documents.

**Request Body:**
```json
{
  "document_ids": [1, 2, 3],
  "num_questions": 5,
  "difficulty": "medium",
  "question_types": ["mcq", "short_answer"],
  "topic": "Machine Learning Basics",
  "language": "en",
  "adaptive_difficulty": false
}
```

**Response:**
```json
{
  "id": 1,
  "title": "Quiz: Machine Learning Basics",
  "description": "Generated quiz with 5 questions",
  "difficulty": "medium",
  "total_questions": 5,
  "language": "en",
  "topic": "Machine Learning Basics",
  "time_limit_minutes": 30,
  "passing_score": 70.0,
  "created_at": "2024-01-15T10:30:00Z",
  "questions": [...]
}
```

### Quiz Management

#### `GET /api/v1/quizzes`
List user's quizzes with pagination.

**Query Parameters:**
- `page` (int): Page number (default: 1)
- `page_size` (int): Items per page (default: 20)
- `difficulty` (str): Filter by difficulty (easy/medium/hard)

#### `GET /api/v1/quizzes/{quiz_id}`
Get quiz details with all questions.

#### `DELETE /api/v1/quizzes/{quiz_id}`
Delete a quiz.

#### `GET /api/v1/quizzes/{quiz_id}/statistics`
Get detailed statistics for a quiz.

### Quiz Attempts

#### `POST /api/v1/quizzes/{quiz_id}/attempts`
Start a new quiz attempt.

#### `GET /api/v1/quizzes/attempts/{attempt_id}`
Get detailed attempt information with answers and explanations.

#### `POST /api/v1/quizzes/attempts/{attempt_id}/answers`
Submit an answer for a question.

**Request Body:**
```json
{
  "question_id": 1,
  "answer": "A"
}
```

**Response:**
```json
{
  "question_id": 1,
  "is_correct": true,
  "answer": "A",
  "correct_answer": "A",
  "explanation": "According to [1], machine learning is a subset of AI...",
  "points_earned": 2,
  "ai_feedback": null,
  "ai_confidence": 1.0,
  "attempt_completed": false
}
```

### Quiz History

#### `GET /api/v1/quizzes/history`
Get user's quiz history with statistics.

### Adaptive Quiz

#### `POST /api/v1/quizzes/adaptive/start`
Start an adaptive quiz session.

**Request Body:**
```json
{
  "document_ids": [1, 2],
  "initial_difficulty": "medium",
  "language": "en"
}
```

#### `POST /api/v1/quizzes/adaptive/{session_id}/answer`
Submit an answer and get the next question with adjusted difficulty.

## Database Schema

### Tables

#### `quizzes`
- `id`: Primary key
- `title`: Quiz title
- `description`: Quiz description
- `difficulty`: Difficulty level (easy/medium/hard)
- `time_limit_minutes`: Time limit
- `passing_score`: Passing percentage
- `document_ids`: Comma-separated source document IDs
- `total_questions`: Number of questions
- `language`: Language code
- `topic`: Focus topic
- `created_at`, `updated_at`: Timestamps

#### `quiz_questions`
- `id`: Primary key
- `quiz_id`: Foreign key to quizzes
- `question_text`: The question
- `question_type`: Type (mcq/true_false/short_answer/fill_blank)
- `option_a`, `option_b`, `option_c`, `option_d`: MCQ options
- `correct_answer`: Correct answer
- `explanation`: Answer explanation
- `source_chunk_id`: Source chunk reference
- `source_page`: Page number
- `source_text`: Source text excerpt
- `difficulty`: Question difficulty
- `points`: Point value
- `order_index`: Question order

#### `quiz_attempts`
- `id`: Primary key
- `user_id`: Foreign key to users
- `quiz_id`: Foreign key to quizzes
- `status`: in_progress/completed/abandoned
- `total_points`: Total possible points
- `earned_points`: Points earned
- `score`: Percentage score
- `started_at`, `completed_at`: Timestamps

#### `quiz_answers`
- `id`: Primary key
- `attempt_id`: Foreign key to attempts
- `question_id`: Foreign key to questions
- `answer_text`: User's answer
- `is_correct`: Whether answer is correct
- `points_earned`: Points earned
- `ai_feedback`: AI-generated feedback
- `ai_confidence`: AI confidence score
- `answered_at`: Timestamp

## Implementation Details

### Question Generation Flow

1. **Document Validation**: Verify documents exist and are processed
2. **Chunk Retrieval**: Use semantic search to find relevant chunks
3. **Context Formatting**: Format chunks with citation markers
4. **Prompt Building**: Create detailed prompt for GPT-4o
5. **AI Generation**: Call GPT-4o with JSON output format
6. **Parsing & Validation**: Parse response and validate questions
7. **Duplicate Detection**: Check for duplicates using semantic hashing
8. **Database Storage**: Save questions with citations

### Duplicate Prevention

```python
def _is_duplicate_question(question, context):
    # Check hash-based duplicates
    if question.semantic_hash in context.used_question_hashes:
        return True
    
    # Check similarity with existing questions
    for existing in context.generated_questions:
        similarity = _calculate_text_similarity(
            question.question_text, 
            existing.question_text
        )
        if similarity >= 0.85:  # 85% similarity threshold
            return True
    
    return False
```

### Answer Evaluation

#### MCQ & True/False
- Exact match comparison
- Case-insensitive
- High confidence (95-100%)

#### Short Answer
- AI evaluation using GPT-4o
- Semantic similarity assessment
- Key concept matching
- Detailed feedback generation

### Adaptive Difficulty Algorithm

```python
def _adjust_difficulty(state, config):
    current = state.current_difficulty
    
    # Increase difficulty
    if (state.consecutive_correct >= 3 and 
        state.correct_answers / state.questions_answered >= 0.8):
        if current == "easy":
            return "medium"
        elif current == "medium":
            return "hard"
    
    # Decrease difficulty
    elif (state.consecutive_incorrect >= 2 and 
          state.correct_answers / state.questions_answered <= 0.5):
        if current == "hard":
            return "medium"
        elif current == "medium":
            return "easy"
    
    return current
```

## Configuration

### Environment Variables

```env
# OpenAI
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o
OPENAI_TEMPERATURE=0.7

# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/ilm_ai

# Quiz Settings
QUIZ_DEFAULT_DIFFICULTY=medium
QUIZ_QUESTIONS_PER_SESSION=5
QUIZ_TIME_LIMIT_MINUTES=30
```

### Quiz Service Configuration

```python
# Difficulty scores for point calculation
difficulty_scores = {
    QuizDifficulty.EASY: 1.0,
    QuizDifficulty.MEDIUM: 2.0,
    QuizDifficulty.HARD: 3.0,
}

# Duplicate detection threshold
duplicate_similarity_threshold = 0.85
```

## Best Practices

### For Quiz Generation
1. **Use specific topics** to generate more focused questions
2. **Select appropriate difficulty** based on learner level
3. **Include multiple question types** for comprehensive assessment
4. **Review generated questions** before publishing

### For Adaptive Quizzes
1. **Start with medium difficulty** for unknown skill levels
2. **Monitor performance trends** to adjust thresholds
3. **Provide feedback** after each question for learning

### For Production Deployment
1. **Use Redis** for caching retrieval results
2. **Implement rate limiting** on generation endpoints
3. **Monitor token usage** for cost control
4. **Set up proper logging** for debugging

## Testing

### Unit Tests
```python
def test_quiz_generation():
    # Test basic quiz generation
    quiz = quiz_service.generate_quiz(
        user_id=1,
        document_ids=[1, 2],
        num_questions=5,
        difficulty=QuizDifficulty.MEDIUM,
    )
    assert quiz.total_questions == 5
    assert len(quiz.questions) == 5
```

### Integration Tests
```python
def test_full_quiz_flow():
    # Generate quiz
    quiz = generate_quiz()
    
    # Start attempt
    attempt = start_attempt(quiz.id)
    
    # Submit answers
    for question in quiz.questions:
        submit_answer(attempt.id, question.id, "A")
    
    # Verify completion
    assert attempt.status == "completed"
    assert attempt.score > 0
```

## Performance Considerations

### Optimization Strategies
1. **Cache retrieval results** for common queries
2. **Batch process** multiple questions in single API call
3. **Use streaming** for large quiz generations
4. **Implement background jobs** for long-running operations

### Rate Limits
- Quiz generation: 10 per minute per user
- Answer submission: 60 per minute per user
- History retrieval: 30 per minute per user

## Future Enhancements

1. **Cross-encoder reranking** for better chunk selection
2. **Multilingual support** for non-English documents
3. **Image-based questions** from diagrams and charts
4. **Collaborative quizzes** for group learning
5. **Question banks** for reusable question pools
6. **SCORM export** for LMS integration
7. **Automated difficulty calibration** based on item response theory