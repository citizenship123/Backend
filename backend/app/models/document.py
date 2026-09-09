"""
Document models for file storage and processing.
Uses JSON-based embeddings — no pgvector dependency required.
"""

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
)
from sqlalchemy import Enum as SQLEnum
from sqlalchemy import Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..config import settings
from ..database import Base

if TYPE_CHECKING:
    from .user import User
    from .workspace import Workspace


class DocumentStatus(str, Enum):
    """Document processing status."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"


class Document(Base):
    """Main document model representing uploaded files."""

    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # File metadata
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True)
    file_type: Mapped[str] = mapped_column(String(50), nullable=False)  # pdf, docx, txt, md
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)  # bytes
    mime_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Storage
    storage_path: Mapped[Optional[str]] = mapped_column(
        String(500), nullable=True
    )  # S3 key or local path
    storage_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Public URL

    # Processing
    status: Mapped[DocumentStatus] = mapped_column(
        SQLEnum(DocumentStatus), default=DocumentStatus.PENDING, nullable=False
    )
    total_chunks: Mapped[int] = mapped_column(Integer, default=0)
    processed_chunks: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)

    # Content summary
    title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    language: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)  # en, uz, ru

    # User-named collection/topic (e.g. "Cloud Architecture", "Tax Law")
    topic: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)

    # Shared into a workspace. NULL means private to the uploader; otherwise
    # every member of that workspace can read it. The uploader stays the owner.
    workspace_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("workspaces.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Error handling
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="documents")
    workspace: Mapped[Optional["Workspace"]] = relationship("Workspace", back_populates="documents")
    chunks: Mapped[list["DocumentChunk"]] = relationship(
        "DocumentChunk", back_populates="document", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Document(id={self.id}, filename={self.original_filename})>"

    @property
    def workspace_name(self) -> Optional[str]:
        """Name of the workspace this is shared into, if any. Callers listing
        many documents should eager-load `workspace` to avoid an N+1."""
        return self.workspace.name if self.workspace else None

    @property
    def processing_progress(self) -> float:
        """Calculate processing progress as percentage."""
        if self.total_chunks == 0:
            return 0.0
        return (self.processed_chunks / self.total_chunks) * 100.0


class DocumentChunk(Base):
    """
    Document chunk model for RAG.
    Each chunk contains a portion of the document text with its embedding as JSON.
    No pgvector dependency required.
    """

    __tablename__ = "document_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Chunk content
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)  # Order in document
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True, index=True
    )  # SHA-256 for deduplication

    # Metadata
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    section_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    start_char: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    end_char: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Embedding stored as JSON array (no pgvector dependency)
    embedding: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    # Token count for cost tracking
    token_count: Mapped[int] = mapped_column(Integer, default=0)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    # Relationships
    document: Mapped["Document"] = relationship("Document", back_populates="chunks")

    def __repr__(self) -> str:
        return f"<DocumentChunk(id={self.id}, document_id={self.document_id}, index={self.chunk_index})>"

    class Config:
        """SQLAlchemy model config."""

        indexes = [
            # Composite index for efficient filtering
            ("document_id", "chunk_index"),
        ]
