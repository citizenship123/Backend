"""
Document chunking service with adaptive strategies for optimal RAG retrieval.
"""

import hashlib
import re
import zipfile
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import tiktoken

from ..config import settings


class ChunkingStrategyType(str, Enum):
    """Available chunking strategies."""

    FIXED = "fixed"
    RECURSIVE = "recursive"
    SEMANTIC = "semantic"
    AGENTIC = "agentic"


@dataclass
class ChunkMetadata:
    """Metadata for a document chunk."""

    chunk_index: int
    content: str
    start_char: int
    end_char: int
    page_number: Optional[int] = None
    section_title: Optional[str] = None
    subsection_title: Optional[str] = None
    language: str = "en"
    token_count: int = 0
    content_hash: Optional[str] = None
    extra: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.content_hash:
            self.content_hash = hashlib.sha256(self.content.encode("utf-8")).hexdigest()


class BaseChunker(ABC):
    """Abstract base class for chunking strategies."""

    def __init__(
        self,
        chunk_size: int = 256,
        chunk_overlap: int = 50,
        min_chunk_size: int = 50,
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_size = min_chunk_size
        self.tokenizer = tiktoken.get_encoding("cl100k_base")  # GPT-4 tokenizer

    def count_tokens(self, text: str) -> int:
        """Count tokens in text."""
        return len(self.tokenizer.encode(text))

    @abstractmethod
    def chunk(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[ChunkMetadata]:
        """Split text into chunks."""
        pass

    def _create_chunk_metadata(
        self,
        index: int,
        content: str,
        start_char: int,
        end_char: int,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ChunkMetadata:
        """Create a chunk metadata object."""
        extra = metadata.copy() if metadata else {}
        page_number = extra.pop("page_number", None)
        section_title = extra.pop("section_title", None)
        subsection_title = extra.pop("subsection_title", None)
        language = extra.pop("language", "en")

        return ChunkMetadata(
            chunk_index=index,
            content=content,
            start_char=start_char,
            end_char=end_char,
            page_number=page_number,
            section_title=section_title,
            subsection_title=subsection_title,
            language=language,
            token_count=self.count_tokens(content),
            extra=extra,
        )


class FixedSizeChunker(BaseChunker):
    """Fixed-size chunking with sliding window overlap."""

    def chunk(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[ChunkMetadata]:
        chunks = []
        tokens = self.tokenizer.encode(text)
        step = self.chunk_size - self.chunk_overlap

        index = 0
        for i in range(0, len(tokens), step):
            token_chunk = tokens[i : i + self.chunk_size]
            content = self.tokenizer.decode(token_chunk)

            # Calculate character positions (approximate)
            start_char = int((i / len(tokens)) * len(text))
            end_char = int(((i + len(token_chunk)) / len(tokens)) * len(text))

            chunk_meta = self._create_chunk_metadata(
                index=index,
                content=content,
                start_char=start_char,
                end_char=end_char,
                metadata=metadata,
            )
            chunks.append(chunk_meta)
            index += 1

        return chunks


class RecursiveChunker(BaseChunker):
    """Recursive chunking that respects semantic boundaries."""

    # Separators in order of preference
    SEPARATORS = [
        "\n## ",  # Markdown headers
        "\n### ",  # Subheaders
        "\n\n",  # Paragraph breaks
        "\n",  # Line breaks
        ". ",  # Sentences
        "。",  # CJK sentence endings
        " ",  # Words
        "",  # Characters
    ]

    def chunk(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[ChunkMetadata]:
        chunks = []
        self._recursive_split(text, metadata, chunks, 0)
        return chunks

    def _recursive_split(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]],
        chunks: List[ChunkMetadata],
        start_offset: int,
        separator_index: int = 0,
    ) -> None:
        if not text:
            return

        # If text fits in one chunk, add it
        if self.count_tokens(text) <= self.chunk_size:
            if len(text) >= self.min_chunk_size:
                chunk_meta = self._create_chunk_metadata(
                    index=len(chunks),
                    content=text,
                    start_char=start_offset,
                    end_char=start_offset + len(text),
                    metadata=metadata,
                )
                chunks.append(chunk_meta)
            return

        # If no more separators, force split
        if separator_index >= len(self.SEPARATORS):
            self._force_split(text, metadata, chunks, start_offset)
            return

        separator = self.SEPARATORS[separator_index]
        if not separator:
            self._force_split(text, metadata, chunks, start_offset)
            return

        # Split by separator
        parts = text.split(separator)
        if len(parts) == 1:
            # Separator not found, try next one
            self._recursive_split(text, metadata, chunks, start_offset, separator_index + 1)
            return

        # Process each part
        current_pos = start_offset
        for i, part in enumerate(parts):
            if not part:
                continue

            # Add separator back (except for last part)
            if i < len(parts) - 1:
                part_with_sep = part + separator
            else:
                part_with_sep = part

            part_tokens = self.count_tokens(part_with_sep)

            if part_tokens > self.chunk_size:
                # Recurse to next separator level
                self._recursive_split(
                    part_with_sep,
                    metadata,
                    chunks,
                    current_pos,
                    separator_index + 1,
                )
            else:
                # Part fits, add it
                if len(part_with_sep) >= self.min_chunk_size:
                    chunk_meta = self._create_chunk_metadata(
                        index=len(chunks),
                        content=part_with_sep,
                        start_char=current_pos,
                        end_char=current_pos + len(part_with_sep),
                        metadata=metadata,
                    )
                    chunks.append(chunk_meta)

            current_pos += len(part_with_sep)

    def _force_split(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]],
        chunks: List[ChunkMetadata],
        start_offset: int,
    ) -> None:
        """Force split by chunk size."""
        tokens = self.tokenizer.encode(text)
        step = self.chunk_size - self.chunk_overlap

        index = len(chunks)
        for i in range(0, len(tokens), step):
            token_chunk = tokens[i : i + self.chunk_size]
            content = self.tokenizer.decode(token_chunk)

            char_ratio = i / len(tokens)
            start_char = start_offset + int(char_ratio * len(text))
            end_char = start_offset + int(((i + len(token_chunk)) / len(tokens)) * len(text))

            chunk_meta = self._create_chunk_metadata(
                index=index,
                content=content,
                start_char=start_char,
                end_char=end_char,
                metadata=metadata,
            )
            chunks.append(chunk_meta)
            index += 1


class SemanticChunker(BaseChunker):
    """Semantic chunking that respects content structure."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Patterns for different content types
        self.section_patterns = [
            r"^#{1,3}\s+.+$",  # Markdown headers
            r"^\d+\.\s+.+$",  # Numbered lists
            r"^[A-Z][^.!?]*[.!?]$",  # Complete sentences
        ]

    def chunk(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[ChunkMetadata]:
        # First, identify semantic boundaries
        boundaries = self._find_boundaries(text)

        # Then, group sentences/paragraphs into chunks
        chunks = []
        current_chunk = []
        current_tokens = 0
        chunk_index = 0
        current_chunk_start = 0

        for boundary in boundaries:
            section_text = text[boundary["start"] : boundary["end"]]
            section_tokens = self.count_tokens(section_text)

            if current_tokens + section_tokens > self.chunk_size:
                if current_chunk:
                    content = "\n".join(current_chunk)
                    if len(content) >= self.min_chunk_size:
                        chunk_meta = self._create_chunk_metadata(
                            index=chunk_index,
                            content=content,
                            start_char=current_chunk_start,
                            end_char=boundary["start"],
                            metadata=metadata,
                        )
                        chunks.append(chunk_meta)
                        chunk_index += 1

                current_chunk = [section_text]
                current_tokens = section_tokens
                current_chunk_start = boundary["start"]
            else:
                if not current_chunk:
                    current_chunk_start = boundary["start"]
                current_chunk.append(section_text)
                current_tokens += section_tokens

        # Add remaining chunk
        if current_chunk:
            content = "\n".join(current_chunk)
            if len(content) >= self.min_chunk_size:
                chunk_meta = self._create_chunk_metadata(
                    index=chunk_index,
                    content=content,
                    start_char=current_chunk_start,
                    end_char=len(text),
                    metadata=metadata,
                )
                chunks.append(chunk_meta)

        return chunks

    def _find_boundaries(self, text: str) -> List[Dict[str, int]]:
        """Find semantic boundaries in text."""
        boundaries = []
        lines = text.split("\n")
        current_pos = 0

        for line in lines:
            if not line.strip():
                current_pos += len(line) + 1  # +1 for newline
                continue

            # Check if this is a section header
            is_header = any(re.match(pattern, line.strip()) for pattern in self.section_patterns)

            if is_header and boundaries:
                # Close previous boundary
                boundaries[-1]["end"] = current_pos

            boundaries.append(
                {
                    "start": current_pos,
                    "end": current_pos + len(line),
                    "is_header": is_header,
                }
            )

            current_pos += len(line) + 1

        return boundaries


class ChunkingService:
    """Main service for document chunking."""

    MAX_EXTRACTED_CHARS = 2_000_000
    MAX_PDF_PAGES = 300
    MAX_DOCX_ARCHIVE_BYTES = 20 * 1024 * 1024
    MAX_DOCX_ENTRIES = 2_000

    def __init__(self):
        self.chunkers = {
            ChunkingStrategyType.FIXED: FixedSizeChunker,
            ChunkingStrategyType.RECURSIVE: RecursiveChunker,
            ChunkingStrategyType.SEMANTIC: SemanticChunker,
        }

    def extract_text(self, file_path: str, file_type: str) -> str:
        """
        Extract text content from a file based on its type.

        Args:
            file_path: Path to the file
            file_type: File extension (pdf, docx, txt, md)

        Returns:
            Extracted text content
        """
        import os

        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        try:
            if file_type == "pdf":
                return self._extract_pdf_text(file_path)
            elif file_type == "docx":
                return self._extract_docx_text(file_path)
            elif file_type in ("txt", "md"):
                return self._extract_plain_text(file_path)
            else:
                raise ValueError(f"Unsupported file type: {file_type}")
        except Exception as e:
            raise ValueError(f"Failed to extract text from {file_type}: {str(e)}")

    def _extract_pdf_text(self, file_path: str) -> str:
        """Extract text from a PDF file using pypdf."""
        try:
            from pypdf import PdfReader

            reader = PdfReader(file_path)
            if len(reader.pages) > self.MAX_PDF_PAGES:
                raise ValueError("PDF has too many pages")
            text_parts = []
            text_length = 0
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text_length += len(page_text)
                    if text_length > self.MAX_EXTRACTED_CHARS:
                        raise ValueError("Extracted text is too large")
                    text_parts.append(page_text)
            return "\n\n".join(text_parts)
        except ImportError:
            raise ImportError(
                "pypdf is required for PDF extraction. Install it with: pip install pypdf"
            )

    def _extract_docx_text(self, file_path: str) -> str:
        """Extract text from DOCX file."""
        try:
            from docx import Document as DocxDocument

            with zipfile.ZipFile(file_path) as archive:
                entries = archive.infolist()
                if (
                    len(entries) > self.MAX_DOCX_ENTRIES
                    or sum(entry.file_size for entry in entries) > self.MAX_DOCX_ARCHIVE_BYTES
                ):
                    raise ValueError("DOCX archive is too large")

            doc = DocxDocument(file_path)
            text_parts = []
            text_length = 0
            for para in doc.paragraphs:
                if para.text.strip():
                    text_length += len(para.text)
                    if text_length > self.MAX_EXTRACTED_CHARS:
                        raise ValueError("Extracted text is too large")
                    text_parts.append(para.text)
            return "\n\n".join(text_parts)
        except ImportError:
            raise ImportError(
                "python-docx is required for DOCX extraction. Install it with: pip install python-docx"
            )

    def _extract_plain_text(self, file_path: str) -> str:
        """Extract text from plain text file."""
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read(self.MAX_EXTRACTED_CHARS + 1)
        if len(text) > self.MAX_EXTRACTED_CHARS:
            raise ValueError("Extracted text is too large")
        return text

    def chunk_text(
        self,
        text: str,
        document_id: int,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[Any]:
        """
        Chunk document text and return list of DocumentChunk objects.

        Args:
            text: Document text to chunk
            document_id: ID of the parent document
            metadata: Optional metadata (title, source, etc.)

        Returns:
            List of DocumentChunk entities
        """
        from datetime import datetime, timezone

        from ..models.document import DocumentChunk

        if not text or not text.strip():
            return []

        chunk_metadata = self.chunk_document(text, metadata=metadata)

        chunks = []
        for i, cm in enumerate(chunk_metadata):
            chunk = DocumentChunk(
                document_id=document_id,
                chunk_index=i,
                content=cm.content,
                content_hash=cm.content_hash,
                page_number=cm.page_number,
                section_title=cm.section_title,
                start_char=cm.start_char,
                end_char=cm.end_char,
                token_count=cm.token_count,
                created_at=datetime.now(timezone.utc),
            )
            chunks.append(chunk)

        return chunks

    def chunk_document(
        self,
        text: str,
        strategy: ChunkingStrategyType = ChunkingStrategyType.RECURSIVE,
        chunk_size: int = 256,
        chunk_overlap: int = 50,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[ChunkMetadata]:
        """
        Chunk a document using the specified strategy.

        Args:
            text: Document text to chunk
            strategy: Chunking strategy to use
            chunk_size: Target chunk size in tokens
            chunk_overlap: Overlap between chunks in tokens
            metadata: Optional metadata to attach to chunks

        Returns:
            List of ChunkMetadata objects
        """
        if not text or not text.strip():
            return []

        chunker_class = self.chunkers.get(strategy, RecursiveChunker)
        chunker = chunker_class(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )

        chunks = chunker.chunk(text, metadata)

        # Filter out very small chunks
        chunks = [c for c in chunks if c.token_count >= 10]

        if not chunks:
            # The whole text is shorter than one minimum-size chunk (a one-line
            # note, a short handout). Keep it as a single chunk: a document with
            # no chunks is invisible to chat and quizzes.
            content = text.strip()
            chunks = [
                ChunkMetadata(
                    chunk_index=0,
                    content=content,
                    start_char=0,
                    end_char=len(text),
                    token_count=chunker.count_tokens(content),
                )
            ]

        return chunks


# Singleton instance
chunking_service = ChunkingService()


def get_chunking_service() -> ChunkingService:
    """Get the chunking service instance."""
    return chunking_service
