"""
Document management routes.
All routes require authentication via JWT token.

Endpoints:
- POST /documents/upload - Upload a new document
- GET /documents - List user's documents
- GET /documents/{document_id} - Get document details
- DELETE /documents/{document_id} - Delete a document
- GET /documents/{document_id}/chunks - Get document chunks
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models.document import DocumentStatus
from ..models.user import User
from ..schemas.document import DocumentResponse, DocumentListResponse
from ..services.document import DocumentService, get_document_service
from ..services.auth import get_current_user_required

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(..., description="The file to upload"),
    title: Optional[str] = Form(None, description="Optional document title"),
    description: Optional[str] = Form(None, description="Optional document description"),
    current_user: User = Depends(get_current_user_required),
    document_service: DocumentService = Depends(get_document_service),
):
    """
    Upload and process a new document.

    Supported file types: PDF, DOCX, TXT, MD
    Maximum file size: 50MB (configurable)

    The document will be processed automatically:
    1. Text extraction
    2. Chunking
    3. Embedding generation

    Returns the processed document with metadata.
    """
    try:
        document = document_service.upload_document(
            file=file,
            user_id=current_user.id,
            title=title,
            description=description,
        )
        return document
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to upload document: {str(e)}",
        )


@router.get("", response_model=list[DocumentResponse])
async def list_documents(
    status: Optional[DocumentStatus] = Query(None, description="Filter by status"),
    limit: int = Query(20, ge=1, le=100, description="Maximum number of results"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    current_user: User = Depends(get_current_user_required),
    document_service: DocumentService = Depends(get_document_service),
):
    """
    List the authenticated user's documents.

    Can filter by status (processing, completed, failed).
    Results are paginated with limit and offset.
    """
    return document_service.list_documents(
        user_id=current_user.id,
        status=status,
        limit=limit,
        offset=offset,
    )


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: int,
    current_user: User = Depends(get_current_user_required),
    document_service: DocumentService = Depends(get_document_service),
):
    """
    Get details of a specific document.

    Returns 404 if the document doesn't exist or doesn't belong to the user.
    """
    document = document_service.get_document(document_id, current_user.id)
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )
    return document


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user_required),
    document_service: DocumentService = Depends(get_document_service),
):
    """
    Delete a document and all its associated chunks.

    This will also remove the file from storage.
    Returns 204 on success, 404 if not found.
    """
    success = document_service.delete_document(document_id, current_user.id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )


@router.get("/{document_id}/chunks")
async def get_document_chunks(
    document_id: int,
    limit: int = Query(100, ge=1, le=500, description="Maximum number of chunks"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    current_user: User = Depends(get_current_user_required),
    document_service: DocumentService = Depends(get_document_service),
):
    """
    Get the chunks for a specific document.

    Returns the text chunks that were extracted from the document,
    along with their metadata (page numbers, section titles, etc.).
    """
    document = document_service.get_document(document_id, current_user.id)
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    chunks = document_service.get_document_chunks(
        document_id=document_id,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )

    return {
        "document_id": document_id,
        "total_chunks": document.total_chunks or 0,
        "chunks": chunks,
        "limit": limit,
        "offset": offset,
    }