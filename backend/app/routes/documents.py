"""
Document management routes.
All routes require authentication via JWT token.

Endpoints:
- POST /documents/upload - Upload a new document
- GET /documents - List user's documents
- GET /documents/{document_id} - Get document details
- GET /documents/{document_id}/file - Download/view the original file
- DELETE /documents/{document_id} - Delete a document
- GET /documents/{document_id}/chunks - Get document chunks
"""

import logging
import os
from typing import List, Optional
from urllib.parse import quote

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models.document import DocumentStatus
from ..models.user import User
from ..schemas.document import DocumentListResponse, DocumentResponse
from ..services.auth import get_current_user_required
from ..services.document import (
    DocumentService,
    _s3_client,
    _s3_key,
    get_document_service,
)

router = APIRouter(prefix="/documents", tags=["Documents"])
logger = logging.getLogger(__name__)


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile = File(..., description="The file to upload"),
    title: Optional[str] = Form(None, description="Optional document title"),
    description: Optional[str] = Form(None, description="Optional document description"),
    topic: Optional[str] = Form(None, description="User-named collection/topic"),
    current_user: User = Depends(get_current_user_required),
    document_service: DocumentService = Depends(get_document_service),
    db: Session = Depends(get_db),
):
    """
    Upload and process a new document.

    Supported file types: PDF, DOCX, TXT, MD
    Maximum file size: 50MB (configurable)
    Free tier: up to 5 documents.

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
            topic=topic,
        )
        return document
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Document upload failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The document could not be processed.",
        ) from e


@router.get("", response_model=list[DocumentResponse])
async def list_documents(
    status: Optional[DocumentStatus] = Query(None, description="Filter by status"),
    limit: int = Query(20, ge=1, le=100, description="Maximum number of results"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    current_user: User = Depends(get_current_user_required),
    document_service: DocumentService = Depends(get_document_service),
):
    """
    List documents the user can read: their own uploads plus anything shared
    into a workspace they belong to.

    Can filter by status (processing, completed, failed).
    Results are paginated with limit and offset.
    """
    return document_service.list_documents(
        user_id=current_user.id,
        status=status,
        limit=limit,
        offset=offset,
    )


@router.get("/topics", response_model=list[dict])
async def list_topics(
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """List the collections (distinct topics) the user can read, with counts."""
    from sqlalchemy import func

    from ..models.document import Document
    from ..services.access import readable_documents

    rows = (
        db.query(Document.topic, func.count(Document.id))
        .filter(readable_documents(current_user.id))
        .group_by(Document.topic)
        .all()
    )
    return [
        {"topic": topic or "Uncategorized", "documents": count}
        for topic, count in sorted(rows, key=lambda r: (r[0] is None, r[0] or ""))
    ]


class DocumentUpdateRequest(BaseModel):
    """Editable document metadata."""

    title: Optional[str] = None
    description: Optional[str] = None
    topic: Optional[str] = None


@router.patch("/{document_id}", response_model=DocumentResponse)
async def update_document(
    document_id: int,
    request: DocumentUpdateRequest,
    current_user: User = Depends(get_current_user_required),
    document_service: DocumentService = Depends(get_document_service),
    db: Session = Depends(get_db),
):
    """Update a document's title, description, or collection/topic.

    Only the uploader can edit a document, even once it is shared."""
    document = document_service.get_document(document_id, current_user.id)
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )
    if request.title is not None:
        document.title = request.title.strip() or document.title
    if request.description is not None:
        document.description = request.description
    if request.topic is not None:
        document.topic = request.topic.strip() or None
    db.commit()
    db.refresh(document)
    return document


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: int,
    current_user: User = Depends(get_current_user_required),
    document_service: DocumentService = Depends(get_document_service),
):
    """
    Get details of a specific document.

    Returns 404 if the document doesn't exist or the user cannot read it.
    """
    document = document_service.get_readable_document(document_id, current_user.id)
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )
    return document


@router.get("/{document_id}/file")
def get_document_file(
    document_id: int,
    current_user: User = Depends(get_current_user_required),
    document_service: DocumentService = Depends(get_document_service),
):
    """
    Serve the original uploaded file so it can be viewed in the browser
    (PDFs render natively; text files display inline; other types download).
    """
    document = document_service.get_readable_document(document_id, current_user.id)
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    if not document.storage_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The original file is no longer available in storage.",
        )

    filename = document.original_filename or f"document-{document.id}"
    media_type = document.mime_type or "application/octet-stream"
    # Text-based formats are viewable in the browser; everything else too if
    # the browser supports it (e.g. PDF). "inline" lets the browser decide.
    headers = {"Content-Disposition": f"inline; filename*=UTF-8''{quote(filename)}"}
    if document.storage_path.startswith("s3://"):
        try:
            body = _s3_client().get_object(
                Bucket=settings.aws_s3_bucket_name,
                Key=_s3_key(document.storage_path),
            )["Body"]
        except Exception as exc:
            logger.exception("Document object read failed for document %s", document.id)
            if getattr(exc, "response", {}).get("Error", {}).get("Code") in ("NoSuchKey", "404"):
                raise HTTPException(
                    404, "The original file is no longer available in storage."
                ) from exc
            raise HTTPException(503, "Document storage is temporarily unavailable.") from exc

        def stream_object():
            try:
                yield from body.iter_chunks(chunk_size=64 * 1024)
            finally:
                body.close()

        return StreamingResponse(stream_object(), media_type=media_type, headers=headers)
    if not os.path.exists(document.storage_path):
        raise HTTPException(404, "The original file is no longer available in storage.")
    return FileResponse(document.storage_path, media_type=media_type, headers=headers)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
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
    document = document_service.get_readable_document(document_id, current_user.id)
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
