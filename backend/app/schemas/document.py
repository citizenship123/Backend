"""
Document schemas for request/response validation.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class DocumentCreate(BaseModel):
    """Schema for creating a document."""

    title: str
    file_type: str
    file_size: int

    class Config:
        from_attributes = True


class DocumentResponse(BaseModel):
    """Schema for document response."""

    id: int
    title: str
    original_filename: str
    file_type: str
    file_size: int
    status: str
    topic: Optional[str] = None
    description: Optional[str] = None
    total_chunks: int = 0
    processed_chunks: int = 0
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DocumentChunkResponse(BaseModel):
    """Schema for document chunk response."""

    id: int
    document_id: int
    content: str
    chunk_index: int
    metadata: Optional[dict] = None

    class Config:
        from_attributes = True


class DocumentStatus(BaseModel):
    """Schema for document status."""

    status: str
    error_message: Optional[str] = None


class DocumentListResponse(BaseModel):
    """Schema for document list response."""

    documents: list[DocumentResponse]
    total: int
    page: int
    page_size: int
