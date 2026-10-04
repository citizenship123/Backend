# Ilm AI - Production RAG Pipeline Architecture

> Historical target architecture. The active `DocumentChunk.embedding` column
> stores JSON vectors. Retrieval currently ranks eligible vectors in application
> code; the pgvector indexes and latency targets below are not deployed.

## Overview

The Retrieval-Augmented Generation (RAG) pipeline is the core AI system that powers Ilm AI's document-based Q&A capabilities. It's designed for production scale with multilingual support, citation accuracy, and optimal performance.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           RAG Pipeline Flow                              │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐              │
│  │   Document   │───▶│   Chunking   │───▶│  Embedding   │              │
│  │   Upload     │    │   Pipeline   │    │  Generation  │              │
│  └──────────────┘    └──────────────┘    └──────────────┘              │
│         │                   │                   │                       │
│         ▼                   ▼                   ▼                       │
│  ┌──────────────────────────────────────────────────────┐              │
│  │              PostgreSQL + pgvector                    │              │
│  │  ┌────────────────────────────────────────────────┐  │              │
│  │  │           document_chunks table                │  │              │
│  │  │  - id, document_id, chunk_index                │  │              │
│  │  │  - content, embedding (vector)                 │  │              │
│  │  │  - metadata (JSON), token_count                │  │              │
│  │  └────────────────────────────────────────────────┘  │              │
│  └──────────────────────────────────────────────────────┘              │
│                              │                                          │
│                              ▼                                          │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐              │
│  │    Query     │───▶│   Semantic   │───▶│  Re-ranking  │              │
│  │  Embedding   │    │   Search     │    │  (Cross-enc) │              │
│  └──────────────┘    └──────────────┘    └──────────────┘              │
│                              │                   │                       │
│                              ▼                   ▼                       │
│  ┌──────────────────────────────────────────────────────┐              │
│  │              Context Assembly & Prompt                │              │
│  │  - Citation mapping                                   │              │
│  │  - Prompt injection defense                           │              │
│  │  - Token optimization                                 │              │
│  └──────────────────────────────────────────────────────┘              │
│                              │                                          │
│                              ▼                                          │
│  ┌──────────────────────────────────────────────────────┐              │
│  │              LLM Generation (GPT-4o)                  │              │
│  │  - Grounded responses                                 │              │
│  │  - Citation insertion                                 │              │
│  │  - Confidence scoring                                 │              │
│  └──────────────────────────────────────────────────────┘              │
│                              │                                          │
│                              ▼                                          │
│  ┌──────────────────────────────────────────────────────┐              │
│  │              Response with Citations                  │              │
│  └──────────────────────────────────────────────────────┘              │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

## Core Components

### 1. Chunking Strategy

```python
# Adaptive chunking with semantic boundaries
class ChunkingStrategy:
    - Sliding window with overlap (256 tokens, 50 token overlap)
    - Semantic boundary detection (paragraph/sentence breaks)
    - Language-aware tokenization
    - Metadata preservation (page numbers, section headers)
    - Deduplication via content hashing
```

### 2. Retrieval Flow

```
Query → Embedding → Vector Search → Re-ranking → Context Selection → LLM
```

**Multi-stage retrieval:**
1. **Dense retrieval** (pgvector cosine similarity) - top 20 candidates
2. **Metadata filtering** (document type, date, language)
3. **Re-ranking** (cross-encoder for relevance) - top 5 final
4. **Diversity selection** (MMR for variety)

### 3. Citation System

```python
# Citation mapping and validation
class CitationManager:
    - Map retrieved chunks to numbered citations [1], [2], etc.
    - Validate citations exist in retrieved context
    - Extract precise source locations (doc, page, section)
    - Generate citation metadata for UI display
```

### 4. Prompt Injection Defense

```python
# Multi-layer defense system
class SecurityLayer:
    - Input sanitization (remove suspicious patterns)
    - Context isolation (clear separation of instructions vs data)
    - Output validation (check for injection attempts)
    - Confidence thresholding (flag low-confidence responses)
```

## Database Schema Optimization

### document_chunks table
```sql
CREATE TABLE document_chunks (
    id SERIAL PRIMARY KEY,
    document_id INTEGER REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    content_hash CHAR(64) UNIQUE,  -- SHA-256 for dedup
    
    -- Metadata
    page_number INTEGER,
    section_title VARCHAR(255),
    start_char INTEGER,
    end_char INTEGER,
    language VARCHAR(10) DEFAULT 'en',
    
    -- Embedding (pgvector)
    embedding vector(1536),
    
    -- Token tracking
    token_count INTEGER DEFAULT 0,
    
    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    
    -- Indexes
    INDEX idx_document_chunk (document_id, chunk_index),
    INDEX idx_content_hash (content_hash),
    INDEX idx_language (language),
    INDEX idx_embedding_vector USING ivfflat (embedding vector_cosine_ops)
        WITH (lists = 100)
);
```

### pgvector Optimization
```sql
-- Create index after data loading for best performance
CREATE INDEX CONCURRENTLY idx_embedding_ivfflat
ON document_chunks
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 'auto');  -- Let PostgreSQL calculate optimal lists

-- For HNSW (better recall, more memory):
CREATE INDEX CONCURRENTLY idx_embedding_hnsw
ON document_chunks
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```

## Caching Strategy

### Multi-level Caching
```
L1: In-memory (Redis) - Hot queries and popular chunks
L2: Database materialized views - Pre-computed similarities
L3: Embedding cache - Reuse embeddings for identical texts
```

### Cache Keys
```python
CACHE_PATTERNS = {
    "query_embedding": f"emb:query:{hash(query)}",
    "retrieval_results": f"ret:{hash(query)}:{user_id}:{doc_filter}",
    "chunk_content": f"chunk:{chunk_id}",
    "conversation_context": f"conv:{conversation_id}:messages",
}
```

## Latency Optimization

### 1. Query Optimization
```sql
-- Optimized retrieval query
WITH relevant_docs AS (
    SELECT id FROM documents
    WHERE user_id = $1 AND status = 'completed'
    AND language IN ($2, 'en')  -- User language + English fallback
),
semantic_search AS (
    SELECT
        dc.id, dc.content, dc.metadata,
        dc.embedding <-> $3 AS distance
    FROM document_chunks dc
    JOIN relevant_docs rd ON dc.document_id = rd.id
    WHERE dc.embedding IS NOT NULL
    ORDER BY dc.embedding <-> $3
    LIMIT 20
)
SELECT * FROM semantic_search
WHERE distance < 0.7  -- Similarity threshold
ORDER BY distance;
```

### 2. Async Processing
- Background embedding generation
- Parallel chunk processing
- Streaming responses for long outputs

### 3. Token Efficiency
- Context window optimization (fit more relevant content)
- Chunk compression for long documents
- Smart truncation with sliding window

## Multilingual Support

### Language Detection & Routing
```python
class MultilingualRetriever:
    def retrieve(self, query: str, user_languages: List[str]):
        # Detect query language
        query_lang = detect_language(query)
        
        # Search in query language + English fallback
        search_languages = [query_lang, 'en'] + user_languages
        
        # Retrieve with language-aware embeddings
        results = self.vector_search(query, languages=search_languages)
        
        # Re-rank with cross-lingual model
        return self.cross_lingual_rerank(results, query)
```

### Language-Specific Processing
- Uzbek (Cyrillic/Latin script handling)
- Russian (morphological analysis)
- English (standard processing)

## Conversation Memory

### Context Management
```python
class ConversationManager:
    def get_context(self, conversation_id: str, max_tokens: int = 2000):
        """Retrieve relevant conversation history"""
        # Fetch recent messages
        messages = self.get_recent_messages(conversation_id, limit=10)
        
        # Compress if exceeds token limit
        if self.count_tokens(messages) > max_tokens:
            messages = self.compress_conversation(messages, max_tokens)
        
        return messages
    
    def compress_conversation(self, messages: List[Message], max_tokens: int):
        """Summarize older messages to fit context"""
        # Keep last 3 messages intact
        # Summarize earlier messages with LLM
        # Maintain citation integrity
```

## Implementation Files

The complete implementation is provided in:
- `backend/app/services/rag_pipeline.py` - Main RAG service
- `backend/app/services/chunking.py` - Chunking strategies
- `backend/app/services/retrieval.py` - Retrieval logic
- `backend/app/services/citations.py` - Citation management
- `backend/app/services/security.py` - Security layer

## Performance Metrics

### Target Latencies
- **Embedding generation**: < 500ms (batch)
- **Vector search**: < 100ms (pgvector with index)
- **Re-ranking**: < 200ms (cross-encoder)
- **Total retrieval**: < 800ms (p95)
- **End-to-end response**: < 3s (including LLM)

### Quality Metrics
- **Retrieval precision@5**: > 0.85
- **Citation accuracy**: > 0.95
- **Hallucination rate**: < 0.05
- **Multilingual recall**: > 0.80

## Monitoring & Observability

### Key Metrics Tracked
```python
RAG_METRICS = {
    "retrieval_latency_ms": "Time for retrieval stage",
    "retrieval_precision": "Relevance of retrieved chunks",
    "citation_accuracy": "Correctness of citations",
    "token_usage": "Tokens consumed per query",
    "cache_hit_rate": "Cache effectiveness",
    "language_distribution": "Query language breakdown",
    "error_rate": "Failure rate by stage",
}
```

### Alerting Thresholds
- Retrieval latency > 1s (warning), > 2s (critical)
- Error rate > 5% (warning), > 10% (critical)
- Cache hit rate < 50% (warning)

This architecture provides a robust, scalable foundation for the Ilm AI platform's document-based Q&A capabilities.
