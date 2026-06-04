"""
Advanced Quiz Service for generating and managing quizzes with GPT-4o.

Features:
- MCQ + Short Answer question types
- Grounded in retrieved chunks (RAG-based)
- Difficulty scaling (adaptive and manual)
- Duplicate prevention
- Answer explanations with source citations
- Quiz history persistence
"""

import hashlib
import json
import random
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx
from fastapi import Depends, HTTPException, status
from sqlalchemy import and_, desc, func, or_
from sqlalchemy.orm import Session, joinedload

from ..config import settings
from ..database import get_db
from ..models.document import Document, DocumentChunk, DocumentStatus
from ..models.quiz import (
    Quiz,
    QuizAnswer,
    QuizAttempt,
    QuizDifficulty,
    QuizQuestion,
    QuestionType,
)
from ..models.user import User
from ..schemas.quiz import (
    AdaptiveQuizConfig,
    AdaptiveQuizState,
    QuizDifficulty as QuizDifficultySchema,
)
from .citations import Citation, CitationManager, citation_manager
from .embedding import EmbeddingService, get_embedding_service
from .retrieval import RetrievalService, get_retrieval_service


@dataclass
class GeneratedQuestion:
    """Represents a generated quiz question with metadata."""

    question_text: str
    question_type: QuestionType
    correct_answer: str
    explanation: str
    options: Optional[Dict[str, str]] = None
    difficulty: QuizDifficulty = QuizDifficulty.MEDIUM
    source_chunk_id: Optional[int] = None
    source_page: Optional[int] = None
    source_text: Optional[str] = None
    citation: Optional[Citation] = None
    points: int = 1
    semantic_hash: Optional[str] = None  # For duplicate detection


@dataclass
class QuizGenerationContext:
    """Context for quiz generation tracking."""

    used_chunk_ids: Set[int] = field(default_factory=set)
    used_question_hashes: Set[str] = field(default_factory=set)
    difficulty_progression: List[QuizDifficulty] = field(default_factory=list)
    question_type_counts: Dict[QuestionType, int] = field(default_factory=dict)
    generated_questions: List[GeneratedQuestion] = field(default_factory=list)


class QuizService:
    """
    Advanced quiz service with GPT-4o integration.
    
    Features:
    - RAG-based question generation (grounded in retrieved chunks)
    - Adaptive difficulty scaling
    - Duplicate question prevention
    - Detailed answer explanations with citations
    - Quiz history and analytics
    """

    def __init__(
        self,
        db: Session,
        embedding_service: EmbeddingService,
        retrieval_service: Optional[RetrievalService] = None,
    ):
        self.db = db
        self.embedding_service = embedding_service
        self.retrieval_service = retrieval_service or RetrievalService(
            db, embedding_service
        )
        self.provider = settings.ai_provider
        self.model = settings.openrouter_model if self.provider == "openrouter" else settings.openai_model
        self.api_key = settings.openrouter_api_key if self.provider == "openrouter" else settings.openai_api_key
        
        if self.provider == "openrouter":
            self.api_base = "https://openrouter.ai/api/v1"
        else:
            self.api_base = "https://api.openai.com/v1"
            
        self.citation_manager = citation_manager

        # Difficulty scaling parameters
        self.difficulty_scores = {
            QuizDifficulty.EASY: 1.0,
            QuizDifficulty.MEDIUM: 2.0,
            QuizDifficulty.HARD: 3.0,
        }

        # Duplicate detection threshold
        self.duplicate_similarity_threshold = 0.85

    def generate_quiz(
        self,
        user_id: int,
        document_ids: List[int],
        num_questions: int = 5,
        difficulty: QuizDifficulty = QuizDifficulty.MEDIUM,
        question_types: Optional[List[QuestionType]] = None,
        topic: Optional[str] = None,
        language: str = "en",
        adaptive: bool = False,
    ) -> Quiz:
        """
        Generate a quiz from documents using RAG-based approach.

        Args:
            user_id: User ID
            document_ids: List of document IDs to base quiz on
            num_questions: Number of questions to generate
            difficulty: Base difficulty level
            question_types: Types of questions to include
            topic: Optional specific topic to focus on
            language: Language for questions (en, uz, ru)
            adaptive: Whether to use adaptive difficulty scaling

        Returns:
            Generated Quiz object
        """
        # Validate documents exist and are processed
        documents = self._validate_documents(user_id, document_ids)

        # Default question types
        if question_types is None:
            question_types = [QuestionType.MCQ, QuestionType.SHORT_ANSWER]

        # Retrieve relevant chunks using RAG
        retrieved_chunks = self._retrieve_chunks_for_quiz(
            user_id=user_id,
            document_ids=document_ids,
            topic=topic,
            language=language,
            num_chunks=num_questions * 3,  # Get more chunks for variety
        )

        if not retrieved_chunks:
            raise HTTPException(
                status_code=400,
                detail="No relevant content found for quiz generation",
            )

        # Generate quiz title
        title = self._generate_quiz_title(documents, topic)

        # Create quiz record
        quiz = Quiz(
            title=title,
            description=f"Generated quiz with {num_questions} questions",
            difficulty=difficulty,
            time_limit_minutes=settings.quiz_time_limit_minutes,
            passing_score=70.0,
            document_ids=",".join(map(str, document_ids)),
            total_questions=num_questions,
            language=language,
            topic=topic,
        )
        self.db.add(quiz)
        self.db.flush()

        # Initialize generation context
        context = QuizGenerationContext()

        # Generate questions using AI with RAG grounding
        try:
            questions = self._generate_questions_with_ai(
                chunks=retrieved_chunks,
                documents=documents,
                num_questions=num_questions,
                difficulty=difficulty,
                question_types=question_types,
                topic=topic,
                language=language,
                adaptive=adaptive,
                context=context,
            )
        except HTTPException:
            questions = []

        if not questions:
            questions = self._generate_questions_locally(
                chunks=retrieved_chunks,
                num_questions=num_questions,
                difficulty=difficulty,
                question_types=question_types,
                topic=topic,
                language=language,
            )

        # Save questions
        for i, question in enumerate(questions):
            quiz_question = QuizQuestion(
                quiz_id=quiz.id,
                question_text=question.question_text,
                question_type=question.question_type,
                option_a=question.options.get("A") if question.options else None,
                option_b=question.options.get("B") if question.options else None,
                option_c=question.options.get("C") if question.options else None,
                option_d=question.options.get("D") if question.options else None,
                correct_answer=question.correct_answer,
                explanation=question.explanation,
                source_chunk_id=question.source_chunk_id,
                source_page=question.source_page,
                source_text=question.source_text[:500] if question.source_text else None,
                difficulty=question.difficulty,
                points=question.points,
                order_index=i,
            )
            self.db.add(quiz_question)

        self.db.commit()
        self.db.refresh(quiz)

        return quiz

    def _generate_questions_locally(
        self,
        chunks: List[Dict[str, Any]],
        num_questions: int,
        difficulty: QuizDifficulty,
        question_types: List[QuestionType],
        topic: Optional[str],
        language: str,
    ) -> List[GeneratedQuestion]:
        """Generate source-grounded questions without an external LLM."""
        if not chunks:
            return []

        templates = {
            "en": {
                "mcq": "Which statement is directly supported by the source material?",
                "short": "Explain the main idea from this source section.",
                "tf": "True or false: {claim}",
                "blank": "Fill in the missing idea from this source section: {blanked}",
                "explain": "This is based on source [{index}]. Review the cited section for the full context.",
            },
            "uz": {
                "mcq": "Manba materialiga bevosita mos keladigan javobni tanlang.",
                "short": "Ushbu manba bo'limidagi asosiy fikrni tushuntiring.",
                "tf": "To'g'ri yoki noto'g'ri: {claim}",
                "blank": "Ushbu manba bo'limidagi yetishmayotgan fikrni to'ldiring: {blanked}",
                "explain": "Bu [{index}]-manbaga asoslangan. To'liq kontekst uchun ko'rsatilgan bo'limni qayta o'qing.",
            },
            "ru": {
                "mcq": "Какое утверждение напрямую подтверждается материалом источника?",
                "short": "Объясните основную мысль этого раздела источника.",
                "tf": "Верно или неверно: {claim}",
                "blank": "Заполните пропущенную мысль из этого раздела источника: {blanked}",
                "explain": "Основано на источнике [{index}]. Перечитайте указанный раздел для полного контекста.",
            },
        }
        text = templates.get(language, templates["en"])

        selected_types = question_types or [QuestionType.MCQ, QuestionType.SHORT_ANSWER]
        questions: List[GeneratedQuestion] = []

        for i in range(num_questions):
            chunk = chunks[i % len(chunks)]
            content = self._clean_source_text(chunk.get("content", ""))
            if not content:
                continue

            q_type = selected_types[i % len(selected_types)]
            answer_sentence = self._pick_answer_sentence(content)
            citation_index = (i % len(chunks)) + 1
            explanation = text["explain"].format(index=citation_index)

            if q_type == QuestionType.MCQ:
                options = self._build_local_options(answer_sentence, chunks, i)
                correct_answer = "A"
                question_text = text["mcq"]
            elif q_type == QuestionType.TRUE_FALSE:
                options = {"A": "True", "B": "False", "C": None, "D": None}
                correct_answer = "true"
                question_text = text["tf"].format(claim=answer_sentence)
            elif q_type == QuestionType.FILL_BLANK:
                blanked, correct_answer = self._blank_key_phrase(answer_sentence)
                options = None
                question_text = text["blank"].format(blanked=blanked)
            else:
                options = None
                correct_answer = answer_sentence
                question_text = f"{text['short']}\n\nSource excerpt: {content[:500]}"

            questions.append(
                GeneratedQuestion(
                    question_text=question_text,
                    question_type=q_type,
                    correct_answer=correct_answer,
                    explanation=explanation,
                    options=options,
                    difficulty=difficulty,
                    source_chunk_id=chunk.get("chunk_id") or chunk.get("id"),
                    source_page=chunk.get("page_number"),
                    source_text=content,
                    points=self._calculate_points(difficulty),
                    semantic_hash=self._generate_semantic_hash(question_text),
                )
            )

        return questions

    def _clean_source_text(self, value: str) -> str:
        """Normalize source text for local quiz generation."""
        value = re.sub(r"\s+", " ", value or "").strip()
        return value

    def _pick_answer_sentence(self, content: str) -> str:
        """Pick a concise sentence that can serve as an answer."""
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", content) if len(s.strip()) > 25]
        if not sentences:
            return content[:240].strip()
        return max(sentences[:5], key=lambda s: min(len(s), 180))[:280].strip()

    def _build_local_options(
        self, correct: str, chunks: List[Dict[str, Any]], seed_index: int
    ) -> Dict[str, Optional[str]]:
        """Build MCQ options from neighboring source chunks."""
        distractors: List[str] = []
        for offset in range(1, len(chunks) + 1):
            candidate = self._pick_answer_sentence(
                self._clean_source_text(chunks[(seed_index + offset) % len(chunks)].get("content", ""))
            )
            if candidate and candidate != correct and candidate not in distractors:
                distractors.append(candidate[:220])
            if len(distractors) == 3:
                break

        while len(distractors) < 3:
            distractors.append("This statement is not supported by the cited source section.")

        return {
            "A": correct[:220],
            "B": distractors[0],
            "C": distractors[1],
            "D": distractors[2],
        }

    def _blank_key_phrase(self, sentence: str) -> Tuple[str, str]:
        """Create a fill-in-the-blank question from a sentence."""
        words = sentence.split()
        candidates = [w.strip(".,;:()[]") for w in words if len(w.strip(".,;:()[]")) >= 7]
        answer = candidates[0] if candidates else (words[min(2, len(words) - 1)] if words else "")
        blanked = sentence.replace(answer, "_____", 1) if answer else sentence
        return blanked, answer

    def _validate_documents(
        self, user_id: int, document_ids: List[int]
    ) -> List[Document]:
        """Validate that documents exist and are processed."""
        documents = (
            self.db.query(Document)
            .filter(
                Document.id.in_(document_ids),
                Document.user_id == user_id,
                Document.status == DocumentStatus.COMPLETED,
            )
            .all()
        )

        if not documents:
            raise HTTPException(
                status_code=400,
                detail="No processed documents found for quiz generation",
            )

        return documents

    def _retrieve_chunks_for_quiz(
        self,
        user_id: int,
        document_ids: List[int],
        topic: Optional[str],
        language: str,
        num_chunks: int = 15,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve relevant chunks for quiz generation using semantic search.
        
        This ensures questions are grounded in actual document content.
        """
        # If topic provided, use it as query; otherwise generate a general query
        if topic:
            query = f"Generate quiz questions about: {topic}"
        else:
            query = "Generate comprehensive quiz questions covering key concepts"

        # Use retrieval service for semantic search
        try:
            results, _ = self.retrieval_service.retrieve(
                query=query,
                user_id=user_id,
                k=num_chunks,
                document_ids=document_ids,
                languages=[language] if language else None,
            )

            # Convert to dictionary format
            chunks = []
            for result in results:
                chunks.append(
                    {
                        "chunk_id": result.chunk_id,
                        "document_id": result.document_id,
                        "content": result.content,
                        "score": result.score,
                        "page_number": result.page_number,
                        "section_title": result.section_title,
                        "language": result.language,
                        "metadata": result.metadata,
                        "document_title": result.metadata.get("document_title", ""),
                    }
                )

            return chunks

        except Exception as e:
            # Fallback to direct chunk retrieval
            chunks = (
                self.db.query(DocumentChunk)
                .filter(DocumentChunk.document_id.in_(document_ids))
                .order_by(DocumentChunk.chunk_index)
                .limit(num_chunks * 2)
                .all()
            )

            return [
                {
                    "chunk_id": chunk.id,
                    "document_id": chunk.document_id,
                    "content": chunk.content,
                    "score": 1.0,
                    "page_number": chunk.page_number,
                    "section_title": chunk.section_title,
                    "language": "en",
                    "metadata": {},
                    "document_title": "",
                }
                for chunk in chunks
            ]

    def _generate_quiz_title(
        self, documents: List[Document], topic: Optional[str]
    ) -> str:
        """Generate a descriptive quiz title."""
        if topic:
            return f"Quiz: {topic}"

        title = f"Quiz: {documents[0].title or 'Untitled'}"
        if len(documents) > 1:
            title += f" +{len(documents) - 1} more"

        return title

    def _generate_questions_with_ai(
        self,
        chunks: List[Dict[str, Any]],
        documents: List[Document],
        num_questions: int,
        difficulty: QuizDifficulty,
        question_types: List[QuestionType],
        topic: Optional[str],
        language: str,
        adaptive: bool,
        context: QuizGenerationContext,
    ) -> List[GeneratedQuestion]:
        """
        Generate quiz questions using GPT-4o with RAG grounding.
        
        Key features:
        - Questions grounded ONLY in retrieved chunks
        - Duplicate prevention via semantic hashing
        - Difficulty scaling
        - Source citations
        """
        # Format chunks with citation markers
        formatted_context = self.citation_manager.format_citations_for_prompt(
            chunks, include_full_content=True
        )

        # Build prompt
        prompt = self._build_quiz_generation_prompt(
            context=formatted_context,
            documents=documents,
            num_questions=num_questions,
            difficulty=difficulty,
            question_types=question_types,
            topic=topic,
            language=language,
            adaptive=adaptive,
        )

        # Call AI API
        try:
            if not self.api_key:
                raise HTTPException(status_code=503, detail="AI API key is not configured")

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
                        "content": self._get_system_prompt(),
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.7,
                "max_tokens": 4000,
                "response_format": {"type": "json_object"},
            }

            with httpx.Client() as client:
                response = client.post(
                    f"{self.api_base}/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=25.0
                )
                response.raise_for_status()
                response_data = response.json()

            # Parse response
            response_content = response_data["choices"][0]["message"]["content"]
            questions_data = json.loads(response_content)

            # Process and validate questions
            generated_questions = []
            for q_data in questions_data.get("questions", []):
                question = self._parse_generated_question(
                    q_data, chunks, documents, context
                )
                if question:
                    # Check for duplicates
                    if not self._is_duplicate_question(question, context):
                        generated_questions.append(question)
                        context.generated_questions.append(question)

                # Stop if we have enough questions
                if len(generated_questions) >= num_questions:
                    break

            # Apply difficulty scaling if adaptive
            if adaptive:
                generated_questions = self._apply_adaptive_difficulty(
                    generated_questions, difficulty
                )

            return generated_questions[:num_questions]

        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to generate quiz questions: {str(e)}",
            )

    def _get_system_prompt(self) -> str:
        """Get the system prompt for quiz generation."""
        return """You are an expert educational content creator specializing in generating high-quality quiz questions.

IMPORTANT RULES:
1. Generate questions GROUNDED ONLY in the provided source text
2. Each question MUST reference specific content from the source chunks
3. Include proper citations [1], [2], etc. for each question
4. Provide detailed explanations for correct answers
5. For MCQ questions, create plausible distractors (wrong answers)
6. Ensure questions vary in cognitive level (recall, understanding, application)
7. Avoid generating duplicate or very similar questions
8. Match the requested difficulty level

Output format must be valid JSON:
{
  "questions": [
    {
      "question_text": "The question text",
      "question_type": "multiple_choice|true_false|short_answer",
      "options": {"A": "Option A", "B": "Option B", "C": "Option C", "D": "Option D"},
      "correct_answer": "A|B|C|D|true|false|answer text",
      "explanation": "Detailed explanation with citation like 'According to [1]...'",
      "difficulty": "easy|medium|hard",
      "citation_index": 1
    }
  ]
}"""

    def _build_quiz_generation_prompt(
        self,
        context: str,
        documents: List[Document],
        num_questions: int,
        difficulty: QuizDifficulty,
        question_types: List[QuestionType],
        topic: Optional[str],
        language: str,
        adaptive: bool,
    ) -> str:
        """Build the prompt for quiz generation."""
        type_mapping = {
            QuestionType.MCQ: "multiple_choice",
            QuestionType.TRUE_FALSE: "true_false",
            QuestionType.SHORT_ANSWER: "short_answer",
            QuestionType.FILL_BLANK: "fill_in_blank",
        }

        types_str = ", ".join([type_mapping[t] for t in question_types])

        # Language instruction
        language_instruction = ""
        if language == "uz":
            language_instruction = "Savollarni o'zbek tilida tuzing."
        elif language == "ru":
            language_instruction = "Составьте вопросы на русском языке."

        # Document info
        doc_info = ", ".join([d.title or f"Document {d.id}" for d in documents])

        prompt = f"""Generate {num_questions} quiz questions based on the following source material.

REQUIREMENTS:
- Question types: {types_str}
- Difficulty: {difficulty.value}
- Language: {language}
- Source documents: {doc_info}
{f'- Focus topic: {topic}' if topic else ''}
{language_instruction}

{'- Use adaptive difficulty: start with easier questions and adjust based on cognitive complexity' if adaptive else ''}

IMPORTANT:
- ALL questions must be answerable using ONLY the provided source text
- Include citation numbers [1], [2], etc. in explanations
- Provide detailed explanations referencing specific source sections

SOURCE MATERIAL:
{context}

Generate the questions in JSON format as specified."""
        return prompt

    def _parse_generated_question(
        self,
        q_data: Dict[str, Any],
        chunks: List[Dict[str, Any]],
        documents: List[Document],
        context: QuizGenerationContext,
    ) -> Optional[GeneratedQuestion]:
        """Parse and validate a generated question."""
        try:
            # Validate required fields
            required_fields = ["question_text", "question_type", "correct_answer"]
            if not all(k in q_data for k in required_fields):
                return None

            # Map question type
            type_mapping = {
                "multiple_choice": QuestionType.MCQ,
                "mcq": QuestionType.MCQ,
                "true_false": QuestionType.TRUE_FALSE,
                "short_answer": QuestionType.SHORT_ANSWER,
                "fill_in_blank": QuestionType.FILL_BLANK,
                "fill_blank": QuestionType.FILL_BLANK,
            }

            q_type = type_mapping.get(q_data["question_type"].lower())
            if not q_type:
                return None

            # Get options for MCQ
            options = q_data.get("options")
            if q_type == QuestionType.MCQ and not options:
                # Try alternative field names
                options = {
                    "A": q_data.get("option_a"),
                    "B": q_data.get("option_b"),
                    "C": q_data.get("option_c"),
                    "D": q_data.get("option_d"),
                }
                if not all(v for v in options.values() if v):
                    return None

            # Get difficulty
            difficulty_str = q_data.get("difficulty", "medium").lower()
            difficulty_mapping = {
                "easy": QuizDifficulty.EASY,
                "medium": QuizDifficulty.MEDIUM,
                "hard": QuizDifficulty.HARD,
            }
            difficulty = difficulty_mapping.get(difficulty_str, QuizDifficulty.MEDIUM)

            # Find source chunk
            citation_index = q_data.get("citation_index")
            source_chunk = None
            source_text = None
            if citation_index and 1 <= citation_index <= len(chunks):
                source_chunk = chunks[citation_index - 1]
                source_text = source_chunk.get("content", "")

            # Create citation
            citation = None
            if source_chunk:
                citation = Citation(
                    index=citation_index,
                    document_id=source_chunk.get("document_id"),
                    chunk_id=source_chunk.get("chunk_id"),
                    page_number=source_chunk.get("page_number"),
                    content_preview=source_text[:200] if source_text else None,
                    confidence=source_chunk.get("score", 1.0),
                )

            # Generate semantic hash for duplicate detection
            semantic_hash = self._generate_semantic_hash(q_data["question_text"])

            # Track used chunks
            if source_chunk:
                context.used_chunk_ids.add(source_chunk.get("chunk_id", 0))

            return GeneratedQuestion(
                question_text=q_data["question_text"],
                question_type=q_type,
                correct_answer=q_data["correct_answer"],
                explanation=q_data.get("explanation", ""),
                options=options,
                difficulty=difficulty,
                source_chunk_id=source_chunk.get("chunk_id") if source_chunk else None,
                source_page=source_chunk.get("page_number") if source_chunk else None,
                source_text=source_text,
                citation=citation,
                points=self._calculate_points(difficulty),
                semantic_hash=semantic_hash,
            )

        except Exception as e:
            return None

    def _generate_semantic_hash(self, text: str) -> str:
        """
        Generate a semantic hash for duplicate detection.
        
        Uses normalized text hashing for quick comparison.
        For more accurate duplicate detection, semantic similarity
        should be used during generation.
        """
        # Normalize text
        normalized = text.lower().strip()
        normalized = re.sub(r"[^a-zA-Z0-9\s]", "", normalized)
        normalized = re.sub(r"\s+", " ", normalized)

        # Generate hash
        return hashlib.md5(normalized.encode()).hexdigest()

    def _is_duplicate_question(
        self,
        question: GeneratedQuestion,
        context: QuizGenerationContext,
    ) -> bool:
        """
        Check if a question is a duplicate of an existing one.
        
        Uses both semantic hash and similarity checking.
        """
        # Check hash-based duplicates
        if question.semantic_hash in context.used_question_hashes:
            return True

        # Check similarity with existing questions
        for existing in context.generated_questions:
            similarity = self._calculate_text_similarity(
                question.question_text, existing.question_text
            )
            if similarity >= self.duplicate_similarity_threshold:
                return True

        # Add to used hashes
        context.used_question_hashes.add(question.semantic_hash)
        return False

    def _calculate_text_similarity(self, text1: str, text2: str) -> float:
        """
        Calculate similarity between two texts using Jaccard similarity.
        
        For production, consider using embedding-based similarity.
        """
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())

        intersection = words1 & words2
        union = words1 | words2

        if not union:
            return 0.0

        return len(intersection) / len(union)

    def _calculate_points(self, difficulty: QuizDifficulty) -> int:
        """Calculate points based on difficulty."""
        points_map = {
            QuizDifficulty.EASY: 1,
            QuizDifficulty.MEDIUM: 2,
            QuizDifficulty.HARD: 3,
        }
        return points_map.get(difficulty, 1)

    def _apply_adaptive_difficulty(
        self,
        questions: List[GeneratedQuestion],
        base_difficulty: QuizDifficulty,
    ) -> List[GeneratedQuestion]:
        """
        Apply adaptive difficulty scaling to questions.
        
        Distributes questions across difficulty levels for better assessment.
        """
        if len(questions) <= 1:
            return questions

        # Calculate difficulty distribution
        easy_count = max(1, len(questions) // 3)
        medium_count = len(questions) // 3
        hard_count = len(questions) - easy_count - medium_count

        # Sort questions by complexity indicators
        questions_by_complexity = self._sort_by_complexity(questions)

        # Assign difficulties
        adapted = []
        for i, question in enumerate(questions_by_complexity):
            if i < easy_count:
                question.difficulty = QuizDifficulty.EASY
            elif i < easy_count + medium_count:
                question.difficulty = QuizDifficulty.MEDIUM
            else:
                question.difficulty = QuizDifficulty.HARD
            adapted.append(question)

        return adapted

    def _sort_by_complexity(
        self, questions: List[GeneratedQuestion]
    ) -> List[GeneratedQuestion]:
        """Sort questions by estimated complexity."""
        def complexity_score(q: GeneratedQuestion) -> float:
            score = 0.0

            # Longer questions tend to be more complex
            score += len(q.question_text) * 0.01

            # Short answer questions are typically harder
            if q.question_type == QuestionType.SHORT_ANSWER:
                score += 1.0
            elif q.question_type == QuestionType.MCQ:
                score += 0.5

            # Questions with longer explanations might be more complex
            if q.explanation:
                score += len(q.explanation) * 0.005

            return score

        return sorted(questions, key=complexity_score)

    # === Quiz Attempt Management ===

    def start_attempt(self, user_id: int, quiz_id: int) -> QuizAttempt:
        """Start a new quiz attempt."""
        # Check if quiz exists
        quiz = self.db.query(Quiz).filter(Quiz.id == quiz_id).first()
        if not quiz:
            raise HTTPException(status_code=404, detail="Quiz not found")

        # Check if user has access to the quiz documents
        document_ids = [
            int(id.strip())
            for id in (quiz.document_ids or "").split(",")
            if id.strip()
        ]
        if document_ids:
            accessible_docs = (
                self.db.query(Document)
                .filter(
                    Document.id.in_(document_ids),
                    Document.user_id == user_id,
                )
                .count()
            )
            if accessible_docs != len(document_ids):
                raise HTTPException(
                    status_code=403,
                    detail="You don't have access to this quiz",
                )

        # Check for existing in-progress attempts
        existing_attempt = (
            self.db.query(QuizAttempt)
            .filter(
                QuizAttempt.user_id == user_id,
                QuizAttempt.quiz_id == quiz_id,
                QuizAttempt.status == "in_progress",
            )
            .first()
        )
        if existing_attempt:
            return existing_attempt

        # Create attempt
        attempt = QuizAttempt(
            user_id=user_id,
            quiz_id=quiz_id,
            status="in_progress",
            total_points=sum(question.points for question in quiz.questions) or quiz.total_questions,
        )
        self.db.add(attempt)
        self.db.commit()
        self.db.refresh(attempt)

        return attempt

    def submit_answer(
        self,
        user_id: int,
        attempt_id: int,
        question_id: int,
        answer_data: Any,
    ) -> Dict[str, Any]:
        """Submit an answer for a quiz question with detailed feedback."""

        # Verify attempt belongs to user
        attempt = (
            self.db.query(QuizAttempt)
            .filter(
                QuizAttempt.id == attempt_id,
                QuizAttempt.user_id == user_id,
                QuizAttempt.status == "in_progress",
            )
            .first()
        )
        if not attempt:
            raise HTTPException(
                status_code=404, detail="Active attempt not found"
            )

        # Get question
        question = (
            self.db.query(QuizQuestion)
            .filter(
                QuizQuestion.id == question_id,
                QuizQuestion.quiz_id == attempt.quiz_id,
            )
            .first()
        )
        if not question:
            raise HTTPException(status_code=404, detail="Question not found")

        # Get answer text
        answer_text = (
            answer_data.answer
            if hasattr(answer_data, "answer")
            else str(answer_data)
        )

        # Check if already answered
        existing_answer = (
            self.db.query(QuizAnswer)
            .filter(
                QuizAnswer.attempt_id == attempt_id,
                QuizAnswer.question_id == question_id,
            )
            .first()
        )

        # Evaluate answer
        is_correct, feedback, confidence = self._evaluate_answer(
            question=question,
            user_answer=answer_text,
        )

        if existing_answer:
            # Update existing answer
            existing_answer.answer_text = answer_text
            existing_answer.is_correct = is_correct
            existing_answer.ai_feedback = feedback
            existing_answer.ai_confidence = confidence
            existing_answer.points_earned = question.points if is_correct else 0
            existing_answer.answered_at = datetime.now(timezone.utc)
            answer = existing_answer
        else:
            # Create new answer
            answer = QuizAnswer(
                attempt_id=attempt_id,
                question_id=question_id,
                answer_text=answer_text,
                is_correct=is_correct,
                ai_feedback=feedback,
                ai_confidence=confidence,
                points_earned=question.points if is_correct else 0,
            )
            self.db.add(answer)

        self.db.commit()
        self.db.refresh(answer)

        # Check if all questions answered
        attempt_completed = self._check_attempt_completion(attempt)

        return {
            "answer": answer,
            "is_correct": is_correct,
            "explanation": question.explanation,
            "attempt_completed": attempt_completed,
        }

    def _evaluate_answer(
        self,
        question: QuizQuestion,
        user_answer: str,
    ) -> Tuple[bool, Optional[str], Optional[float]]:
        """Evaluate if an answer is correct with detailed feedback."""

        if question.question_type == QuestionType.MCQ:
            # Exact match for MCQ
            is_correct = (
                user_answer.strip().upper()
                == question.correct_answer.strip().upper()
            )
            feedback = None
            confidence = 1.0 if is_correct else 0.95
            return is_correct, feedback, confidence

        elif question.question_type == QuestionType.TRUE_FALSE:
            is_correct = (
                user_answer.strip().lower()
                == question.correct_answer.strip().lower()
            )
            feedback = None
            confidence = 1.0 if is_correct else 0.95
            return is_correct, feedback, confidence

        else:
            # Use AI for short answer evaluation
            return self._evaluate_short_answer(question, user_answer)

    def _evaluate_short_answer(
        self,
        question: QuizQuestion,
        user_answer: str,
    ) -> Tuple[bool, Optional[str], Optional[float]]:
        """Evaluate short answer using AI."""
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
                        "content": "You are an expert evaluator. Assess if the user's answer demonstrates understanding of the correct answer. Be fair and consider partial credit scenarios.",
                    },
                    {
                        "role": "user",
                        "content": f"""Question: {question.question_text}
Correct Answer: {question.correct_answer}
User Answer: {user_answer}

Evaluate if the user's answer is correct or demonstrates sufficient understanding. Consider:
1. Semantic similarity (not just exact match)
2. Key concepts present
3. Factual accuracy

Respond with JSON:
{{
  "is_correct": true/false,
  "confidence": 0.0-1.0,
  "feedback": "Detailed explanation of why the answer is correct or incorrect, referencing key concepts"
}}""",
                    },
                ],
                "temperature": 0.1,
                "max_tokens": 300,
                "response_format": {"type": "json_object"},
            }

            with httpx.Client() as client:
                response = client.post(
                    f"{self.api_base}/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=60.0
                )
                response.raise_for_status()
                response_data = response.json()
                
            eval_result = json.loads(response_data["choices"][0]["message"]["content"])
            return (
                eval_result.get("is_correct", False),
                eval_result.get("feedback"),
                eval_result.get("confidence", 0.5),
            )

        except Exception:
            # Fallback to simple text matching
            is_correct = (
                user_answer.strip().lower()
                in question.correct_answer.strip().lower()
            )
            return is_correct, None, 0.7 if is_correct else 0.5

    def _check_attempt_completion(self, attempt: QuizAttempt) -> bool:
        """Check if all questions have been answered and complete the attempt."""
        quiz = self.db.query(Quiz).filter(Quiz.id == attempt.quiz_id).first()
        total_questions = (
            self.db.query(QuizQuestion)
            .filter(QuizQuestion.quiz_id == quiz.id)
            .count()
        )

        answered = (
            self.db.query(QuizAnswer)
            .filter(QuizAnswer.attempt_id == attempt.id)
            .count()
        )

        if answered >= total_questions:
            answers = (
                self.db.query(QuizAnswer)
                .filter(QuizAnswer.attempt_id == attempt.id)
                .all()
            )
            total_points = sum(q.points for q in quiz.questions) or total_questions
            earned_points = sum(answer.points_earned for answer in answers)

            attempt.status = "completed"
            attempt.completed_at = datetime.now(timezone.utc)
            attempt.total_points = total_points
            attempt.earned_points = earned_points
            attempt.score = (earned_points / total_points) * 100.0 if total_points else 0.0

            self.db.commit()
            return True

        return False

    # === Quiz History and Analytics ===

    def get_user_quiz_history(
        self,
        user_id: int,
        limit: int = 20,
        offset: int = 0,
    ) -> Dict[str, Any]:
        """Get user's quiz history with statistics."""
        # Get attempts
        attempts = (
            self.db.query(QuizAttempt)
            .options(joinedload(QuizAttempt.quiz))
            .filter(QuizAttempt.user_id == user_id)
            .order_by(desc(QuizAttempt.started_at))
            .offset(offset)
            .limit(limit)
            .all()
        )

        total = (
            self.db.query(QuizAttempt)
            .filter(QuizAttempt.user_id == user_id)
            .count()
        )

        # Calculate statistics
        completed_attempts = [a for a in attempts if a.completed_at]
        best_score = (
            max((a.score for a in completed_attempts), default=None)
            if completed_attempts
            else None
        )
        average_score = (
            sum(a.score for a in completed_attempts) / len(completed_attempts)
            if completed_attempts
            else None
        )

        # Difficulty distribution
        difficulty_counts = {}
        for attempt in completed_attempts:
            diff = attempt.quiz.difficulty.value
            difficulty_counts[diff] = difficulty_counts.get(diff, 0) + 1

        return {
            "attempts": attempts,
            "total": total,
            "best_score": best_score,
            "average_score": average_score,
            "total_attempts": len(completed_attempts),
            "passed_attempts": len([a for a in completed_attempts if a.passed]),
            "quizzes_by_difficulty": difficulty_counts,
        }

    def get_quiz_statistics(self, quiz_id: int, user_id: Optional[int] = None) -> Dict[str, Any]:
        """Get detailed statistics for a quiz."""
        quiz = self.db.query(Quiz).filter(Quiz.id == quiz_id).first()
        if not quiz:
            raise HTTPException(status_code=404, detail="Quiz not found")
        if user_id is not None and not self._user_can_access_quiz(quiz, user_id):
            raise HTTPException(status_code=404, detail="Quiz not found")

        # Get all attempts
        attempts = (
            self.db.query(QuizAttempt)
            .filter(QuizAttempt.quiz_id == quiz_id)
            .all()
        )

        completed_attempts = [a for a in attempts if a.completed_at]

        # Basic stats
        total_attempts = len(attempts)
        average_score = (
            sum(a.score for a in completed_attempts) / len(completed_attempts)
            if completed_attempts
            else 0.0
        )
        pass_rate = (
            len([a for a in completed_attempts if a.passed])
            / len(completed_attempts)
            if completed_attempts
            else 0.0
        )
        average_time = (
            sum(a.time_spent_seconds for a in completed_attempts if a.time_spent_seconds)
            / len([a for a in completed_attempts if a.time_spent_seconds])
            if completed_attempts
            else 0.0
        )

        # Question-level statistics
        questions = (
            self.db.query(QuizQuestion)
            .filter(QuizQuestion.quiz_id == quiz_id)
            .all()
        )

        question_stats = []
        for q in questions:
            total_answers = (
                self.db.query(QuizAnswer)
                .filter(QuizAnswer.question_id == q.id)
                .count()
            )
            correct_answers = (
                self.db.query(QuizAnswer)
                .filter(
                    QuizAnswer.question_id == q.id,
                    QuizAnswer.is_correct == True,
                )
                .count()
            )

            question_stats.append(
                {
                    "question_id": q.id,
                    "question_text": q.question_text[:100],
                    "difficulty": q.difficulty.value,
                    "type": q.question_type.value,
                    "total_attempts": total_answers,
                    "correct_attempts": correct_answers,
                    "success_rate": (
                        correct_answers / total_answers if total_answers > 0 else 0.0
                    ),
                }
            )

        # Difficulty distribution
        difficulty_dist = {}
        for q in questions:
            diff = q.difficulty.value
            difficulty_dist[diff] = difficulty_dist.get(diff, 0) + 1

        return {
            "quiz_id": quiz_id,
            "title": quiz.title,
            "total_attempts": total_attempts,
            "average_score": average_score,
            "pass_rate": pass_rate * 100,
            "average_time_seconds": average_time,
            "difficulty_distribution": difficulty_dist,
            "question_statistics": question_stats,
        }

    def get_attempt_with_details(self, attempt_id: int, user_id: int) -> Dict[str, Any]:
        """Get detailed attempt information with all answers and explanations."""
        attempt = (
            self.db.query(QuizAttempt)
            .options(
                joinedload(QuizAttempt.quiz).joinedload(Quiz.questions),
                joinedload(QuizAttempt.answers).joinedload(QuizAnswer.question),
            )
            .filter(
                QuizAttempt.id == attempt_id,
                QuizAttempt.user_id == user_id,
            )
            .first()
        )

        if not attempt:
            raise HTTPException(status_code=404, detail="Attempt not found")

        return attempt

    # === Adaptive Quiz Features ===

    def create_adaptive_quiz_session(
        self,
        user_id: int,
        document_ids: List[int],
        config: Optional[AdaptiveQuizConfig] = None,
        language: str = "en",
    ) -> Dict[str, Any]:
        """
        Create an adaptive quiz session that adjusts difficulty based on performance.
        
        Returns a session ID and initial question.
        """
        if config is None:
            config = AdaptiveQuizConfig()

        # Validate documents
        documents = self._validate_documents(user_id, document_ids)

        # Create a quiz for the adaptive session
        quiz = Quiz(
            title=f"Adaptive Quiz: {documents[0].title or 'Untitled'}",
            description="Adaptive difficulty quiz session",
            difficulty=config.initial_difficulty,
            time_limit_minutes=None,  # No time limit for adaptive
            passing_score=70.0,
            document_ids=",".join(map(str, document_ids)),
            total_questions=0,  # Will be determined dynamically
            language=language,
            topic="Adaptive Assessment",
        )
        self.db.add(quiz)
        self.db.flush()

        # Initialize adaptive state
        adaptive_state = AdaptiveQuizState(
            current_difficulty=config.initial_difficulty,
        )

        # Store state in quiz metadata (or use Redis in production)
        # For now, we'll track it in the session

        # Generate initial question
        initial_question = self._generate_adaptive_question(
            user_id=user_id,
            document_ids=document_ids,
            difficulty=config.initial_difficulty,
            language=language,
            exclude_chunk_ids=set(),
        )

        if not initial_question:
            raise HTTPException(
                status_code=500,
                detail="Failed to generate initial question",
            )

        # Create attempt
        attempt = QuizAttempt(
            user_id=user_id,
            quiz_id=quiz.id,
            status="in_progress",
            total_points=0,
        )
        self.db.add(attempt)
        self.db.commit()
        self.db.refresh(attempt)

        return {
            "session_id": attempt.id,
            "quiz_id": quiz.id,
            "current_difficulty": config.initial_difficulty.value,
            "question": initial_question,
            "state": adaptive_state.model_dump(),
        }

    def submit_adaptive_answer(
        self,
        user_id: int,
        session_id: int,
        question_id: int,
        answer: str,
        state: AdaptiveQuizState,
        config: AdaptiveQuizConfig,
        language: str = "en",
    ) -> Dict[str, Any]:
        """
        Submit an answer in an adaptive quiz and get the next question.
        """
        # Submit the answer
        result = self.submit_answer(
            user_id=user_id,
            attempt_id=session_id,
            question_id=question_id,
            answer_data=type("obj", (object,), {"answer": answer})(),
        )

        # Update state
        state.questions_answered += 1
        state.correct_answers += 1 if result["is_correct"] else 0

        if result["is_correct"]:
            state.consecutive_correct += 1
            state.consecutive_incorrect = 0
        else:
            state.consecutive_incorrect += 1
            state.consecutive_correct = 0

        state.question_results.append(result["is_correct"])

        # Adjust difficulty
        new_difficulty = self._adjust_difficulty(state, config)
        state.current_difficulty = new_difficulty
        state.difficulty_changes += 1

        # Generate next question or complete
        attempt = self.db.query(QuizAttempt).filter(QuizAttempt.id == session_id).first()
        quiz = self.db.query(Quiz).filter(Quiz.id == attempt.quiz_id).first()
        document_ids = [
            int(id.strip())
            for id in (quiz.document_ids or "").split(",")
            if id.strip()
        ]

        # Check if we should continue
        total_questions = (
            self.db.query(QuizQuestion)
            .filter(QuizQuestion.quiz_id == quiz.id)
            .count()
        )

        if state.questions_answered >= total_questions:
            # Complete the attempt
            self._check_attempt_completion(attempt)
            return {
                "completed": True,
                "result": result,
                "final_state": state.model_dump(),
                "score": attempt.score,
                "passed": attempt.passed,
            }

        # Generate next question
        exclude_ids = set()  # Could track used chunk IDs
        next_question = self._generate_adaptive_question(
            user_id=user_id,
            document_ids=document_ids,
            difficulty=new_difficulty,
            language=language,
            exclude_chunk_ids=exclude_ids,
        )

        return {
            "completed": False,
            "result": result,
            "next_question": next_question,
            "current_difficulty": new_difficulty.value,
            "state": state.model_dump(),
        }

    def _adjust_difficulty(
        self,
        state: AdaptiveQuizState,
        config: AdaptiveQuizConfig,
    ) -> QuizDifficulty:
        """Adjust difficulty based on performance."""
        current = state.current_difficulty

        # Check if we should increase difficulty
        if (
            state.consecutive_correct >= 3
            and state.correct_answers / max(state.questions_answered, 1)
            >= config.performance_threshold_high
        ):
            # Increase difficulty
            if current == QuizDifficulty.EASY:
                return QuizDifficulty.MEDIUM
            elif current == QuizDifficulty.MEDIUM:
                return QuizDifficulty.HARD

        # Check if we should decrease difficulty
        elif (
            state.consecutive_incorrect >= 2
            and state.correct_answers / max(state.questions_answered, 1)
            <= config.performance_threshold_low
        ):
            # Decrease difficulty
            if current == QuizDifficulty.HARD:
                return QuizDifficulty.MEDIUM
            elif current == QuizDifficulty.MEDIUM:
                return QuizDifficulty.EASY

        return current

    def _generate_adaptive_question(
        self,
        user_id: int,
        document_ids: List[int],
        difficulty: QuizDifficulty,
        language: str,
        exclude_chunk_ids: Set[int],
    ) -> Optional[Dict[str, Any]]:
        """Generate a single question for adaptive quiz."""
        # Retrieve chunks
        chunks = self._retrieve_chunks_for_quiz(
            user_id=user_id,
            document_ids=document_ids,
            topic=None,
            language=language,
            num_chunks=5,
        )

        # Filter out excluded chunks
        chunks = [c for c in chunks if c["chunk_id"] not in exclude_chunk_ids]

        if not chunks:
            return None

        # Generate single question
        context = QuizGenerationContext()
        documents = self._validate_documents(user_id, document_ids)

        formatted_context = self.citation_manager.format_citations_for_prompt(
            chunks, include_full_content=True
        )

        prompt = self._build_single_question_prompt(
            context=formatted_context,
            difficulty=difficulty,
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
                    {"role": "system", "content": self._get_system_prompt()},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.7,
                "max_tokens": 2000,
                "response_format": {"type": "json_object"},
            }

            with httpx.Client() as client:
                response = client.post(
                    f"{self.api_base}/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=60.0
                )
                response.raise_for_status()
                response_data = response.json()
                
            question_data = json.loads(response_data["choices"][0]["message"]["content"])

            # Parse the question
            question = self._parse_generated_question(
                question_data, chunks, documents, context
            )

            if question:
                # Save question to quiz
                # (In adaptive mode, we'd need to find or create the quiz)
                return {
                    "question_text": question.question_text,
                    "question_type": question.question_type.value,
                    "options": question.options,
                    "correct_answer": question.correct_answer,
                    "explanation": question.explanation,
                    "difficulty": question.difficulty.value,
                    "points": question.points,
                }

        except Exception:
            pass

        return None

    def _build_single_question_prompt(
        self,
        context: str,
        difficulty: QuizDifficulty,
        language: str,
    ) -> str:
        """Build prompt for generating a single question."""
        language_instruction = ""
        if language == "uz":
            language_instruction = "Savolni o'zbek tilida tuzing."
        elif language == "ru":
            language_instruction = "Составьте вопрос на русском языке."

        return f"""Generate ONE quiz question based on the source material.

REQUIREMENTS:
- Difficulty: {difficulty.value}
- Language: {language}
- Include citation [1], [2], etc.
- Provide detailed explanation

{language_instruction}

SOURCE MATERIAL:
{context}

Output JSON format:
{{
  "question_text": "...",
  "question_type": "multiple_choice|short_answer",
  "options": {{"A": "...", "B": "...", "C": "...", "D": "..."}},
  "correct_answer": "...",
  "explanation": "...",
  "citation_index": 1
}}"""

    # === Utility Methods ===

    def get_quiz_with_questions(self, quiz_id: int, user_id: Optional[int] = None) -> Optional[Quiz]:
        """Get quiz with all questions."""
        quiz = (
            self.db.query(Quiz)
            .options(joinedload(Quiz.questions))
            .filter(Quiz.id == quiz_id)
            .first()
        )
        if quiz and user_id is not None and not self._user_can_access_quiz(quiz, user_id):
            return None
        return quiz

    def _user_can_access_quiz(self, quiz: Quiz, user_id: int) -> bool:
        """Check quiz access by validating ownership of its source documents."""
        document_ids = [
            int(id.strip())
            for id in (quiz.document_ids or "").split(",")
            if id.strip()
        ]
        if not document_ids:
            return False

        accessible_docs = (
            self.db.query(Document)
            .filter(Document.id.in_(document_ids), Document.user_id == user_id)
            .count()
        )
        return accessible_docs == len(document_ids)

    def list_user_quizzes(
        self,
        user_id: int,
        page: int = 1,
        page_size: int = 20,
        difficulty: Optional[QuizDifficulty] = None,
    ) -> Dict[str, Any]:
        """List quizzes for a user with pagination and filtering."""
        # Get all quiz IDs that have document_ids referencing user's documents
        user_docs = (
            self.db.query(Document.id)
            .filter(Document.user_id == user_id)
            .all()
        )
        user_doc_ids = set(d[0] for d in user_docs)

        # Find quizzes that reference any of the user's documents
        all_quizzes = self.db.query(Quiz).all()
        user_quiz_ids = []
        for quiz in all_quizzes:
            quiz_doc_ids = set()
            if quiz.document_ids:
                for id_str in quiz.document_ids.split(","):
                    try:
                        quiz_doc_ids.add(int(id_str.strip()))
                    except ValueError:
                        continue
            if quiz_doc_ids & user_doc_ids:
                user_quiz_ids.append(quiz.id)

        query = self.db.query(Quiz).filter(Quiz.id.in_(user_quiz_ids))

        if difficulty:
            query = query.filter(Quiz.difficulty == difficulty)

        total = query.count()
        quizzes = (
            query.order_by(desc(Quiz.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        return {
            "quizzes": quizzes,
            "total": total,
            "page": page,
            "page_size": page_size,
            "has_more": (page * page_size) < total,
        }

    def delete_quiz(self, quiz_id: int, user_id: int) -> bool:
        """Delete a quiz (soft delete by checking ownership)."""
        quiz = self.db.query(Quiz).filter(Quiz.id == quiz_id).first()
        if not quiz:
            return False

        # Check ownership via documents
        document_ids = [
            int(id.strip())
            for id in (quiz.document_ids or "").split(",")
            if id.strip()
        ]
        if document_ids:
            owned = (
                self.db.query(Document)
                .filter(
                    Document.id.in_(document_ids),
                    Document.user_id == user_id,
                )
                .count()
            )
            if owned == 0:
                raise HTTPException(
                    status_code=403,
                    detail="You don't have permission to delete this quiz",
                )

        self.db.delete(quiz)
        self.db.commit()
        return True


def get_quiz_service(
    db = Depends(get_db),
    embedding_service: EmbeddingService = Depends(get_embedding_service),
    retrieval_service: RetrievalService = Depends(get_retrieval_service),
) -> QuizService:
    """Dependency for getting QuizService."""
    return QuizService(db, embedding_service, retrieval_service)
