"""
Document service for file upload, processing, and management.
"""

import codecs
import logging
import mimetypes
import os
import tempfile
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session, joinedload

from ..ai import EmbeddingService, get_embedding_service
from ..config import settings
from ..database import get_db
from ..models.document import Document, DocumentChunk, DocumentStatus
from .access import get_owned_document, get_readable_document, readable_documents
from .chunking import ChunkingService, get_chunking_service

logger = logging.getLogger(__name__)

_READ_CHUNK_SIZE = 1024 * 1024
_MIME_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain",
    "md": "text/markdown",
}


def _s3_client():
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        region_name=settings.aws_region,
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
            connect_timeout=5,
            read_timeout=30,
            retries={"max_attempts": 2},
        ),
    )


def validate_document_storage() -> None:
    """Refuse ephemeral local storage or incomplete object credentials in production."""
    if settings.is_production:
        if settings.storage_type != "s3" or not all(
            (
                settings.s3_endpoint_url,
                settings.aws_s3_bucket_name,
                settings.aws_access_key_id,
                settings.aws_secret_access_key,
            )
        ):
            raise RuntimeError("Production document storage requires private S3 configuration")
        if not settings.s3_endpoint_url.startswith("https://"):
            raise RuntimeError("Production S3 endpoint must use HTTPS")
        _s3_client().head_bucket(Bucket=settings.aws_s3_bucket_name)


def _uses_s3() -> bool:
    if settings.is_production and (
        settings.storage_type != "s3"
        or not settings.s3_endpoint_url
        or not settings.aws_s3_bucket_name
        or not settings.aws_access_key_id
        or not settings.aws_secret_access_key
        or not settings.s3_endpoint_url.startswith("https://")
    ):
        raise RuntimeError("Production document storage requires private S3 configuration")
    return settings.storage_type == "s3" and bool(settings.aws_s3_bucket_name)


def _s3_key(storage_path: str) -> str:
    prefix = f"s3://{settings.aws_s3_bucket_name}/"
    if not storage_path.startswith(prefix):
        raise ValueError("Document object is not in the configured bucket")
    return storage_path[len(prefix) :]


def _validate_file_signature(file_ext: str, content: bytes) -> None:
    """Reject obvious extension/content mismatches before parsing."""
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if file_ext == "pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="The file is not a valid PDF.")
    if file_ext == "docx" and not content.startswith(b"PK\x03\x04"):
        raise HTTPException(status_code=400, detail="The file is not a valid DOCX archive.")
    if file_ext in ("txt", "md"):
        try:
            content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=400, detail="Text uploads must use UTF-8 encoding."
            ) from exc


class DocumentService:
    """Service for managing document upload and processing."""

    def __init__(
        self,
        db: Session,
        embedding_service: EmbeddingService,
        chunking_service: ChunkingService,
    ):
        self.db = db
        self.embedding_service = embedding_service
        self.chunking_service = chunking_service
        self.upload_dir = settings.upload_dir if hasattr(settings, "upload_dir") else "./uploads"

    def upload_document(
        self,
        file: UploadFile,
        user_id: int,
        title: Optional[str] = None,
        description: Optional[str] = None,
        topic: Optional[str] = None,
    ) -> Document:
        """
        Upload and process a document.

        Args:
            file: The uploaded file
            user_id: ID of the user uploading
            title: Optional document title
            description: Optional document description
            topic: Optional user-named collection/topic

        Returns:
            Created Document record
        """
        # Validate file type
        file_ext = file.filename.split(".")[-1].lower() if file.filename else ""
        allowed_types = settings.allowed_file_types_list
        if file_ext not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail=f"File type '{file_ext}' not allowed. Allowed: {', '.join(allowed_types)}",
            )
        use_s3 = _uses_s3()

        # Bound memory regardless of the configured upload size. UploadFile's
        # spooled stream is copied to a temporary path for extraction.
        max_size_mb = settings.max_file_size_mb
        max_size = max_size_mb * 1024 * 1024
        file_size = 0
        unique_filename = f"{uuid.uuid4()}.{file_ext}"
        os.makedirs(self.upload_dir, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="wb", suffix=f".{file_ext}", dir=self.upload_dir, delete=False
        ) as temporary_file:
            file_path = temporary_file.name
            try:
                decoder = (
                    codecs.getincrementaldecoder("utf-8")() if file_ext in ("txt", "md") else None
                )
                header = b""
                while chunk := file.file.read(_READ_CHUNK_SIZE):
                    file_size += len(chunk)
                    if file_size > max_size:
                        raise HTTPException(
                            status_code=413,
                            detail=f"File too large. Max size: {max_size_mb}MB",
                        )
                    if len(header) < 8:
                        header += chunk[: 8 - len(header)]
                    if decoder:
                        try:
                            decoder.decode(chunk)
                        except UnicodeDecodeError as exc:
                            raise HTTPException(
                                400, "Text uploads must use UTF-8 encoding."
                            ) from exc
                    temporary_file.write(chunk)
                if decoder:
                    try:
                        decoder.decode(b"", final=True)
                    except UnicodeDecodeError as exc:
                        raise HTTPException(400, "Text uploads must use UTF-8 encoding.") from exc
                _validate_file_signature(file_ext, header)
            except BaseException:
                os.unlink(file_path)
                raise

        storage_path = file_path
        if use_s3:
            storage_key = f"documents/{user_id}/{unique_filename}"
            try:
                with open(file_path, "rb") as source:
                    _s3_client().put_object(
                        Bucket=settings.aws_s3_bucket_name,
                        Key=storage_key,
                        Body=source,
                        ContentLength=file_size,
                        ContentType=_MIME_TYPES[file_ext],
                    )
            except Exception:
                os.unlink(file_path)
                logger.exception("Document object upload failed")
                raise HTTPException(503, "Document storage is temporarily unavailable.")
            storage_path = f"s3://{settings.aws_s3_bucket_name}/{storage_key}"

        # Create document record
        document = Document(
            user_id=user_id,
            title=title or (file.filename.split(".")[0] if file.filename else "Untitled"),
            description=description,
            topic=topic.strip() if topic else None,
            original_filename=file.filename,
            stored_filename=unique_filename,
            file_type=file_ext,
            file_size=file_size,
            mime_type=_MIME_TYPES.get(file_ext)
            or file.content_type
            or mimetypes.guess_type(file.filename or "")[0]
            or "application/octet-stream",
            storage_path=storage_path,
            status=DocumentStatus.PROCESSING,
        )

        try:
            try:
                self.db.add(document)
                self.db.commit()
                self.db.refresh(document)
            except Exception:
                self.db.rollback()
                if use_s3:
                    try:
                        _s3_client().delete_object(
                            Bucket=settings.aws_s3_bucket_name,
                            Key=_s3_key(storage_path),
                        )
                    except Exception:
                        logger.exception("Could not remove orphaned document object")
                raise
            try:
                self._process_document(document, file_path)
            except Exception:
                logger.exception("Document processing failed for document %s", document.id)
                document.status = DocumentStatus.FAILED
                document.error_message = "Document processing failed."
                self.db.commit()
                raise HTTPException(500, "The document could not be processed.")
        finally:
            if use_s3 and os.path.exists(file_path):
                os.unlink(file_path)

        return document

    def _process_document(self, document: Document, file_path: str) -> None:
        """
        Process a document: extract text, chunk, and generate embeddings.

        Args:
            document: The document to process
        """
        # Extract text from file
        text_content = self.chunking_service.extract_text(file_path, document.file_type)

        if not text_content:
            raise ValueError("No text content could be extracted from the file")

        # Chunk the text
        chunks = self.chunking_service.chunk_text(
            text=text_content,
            document_id=document.id,
            metadata={
                "title": document.title,
                "source": document.original_filename,
            },
        )

        # Generate embeddings for chunks. embed_texts_or_none() returns real
        # vectors or None (never hash pseudo-vectors), so a failed/unavailable
        # embedding API leaves chunks un-embedded (keyword-searchable, and
        # re-embeddable later) instead of silently poisoning semantic search.
        if chunks:
            try:
                chunk_texts = [chunk.content for chunk in chunks]
                embeddings = self.embedding_service.embed_texts_or_none(chunk_texts)
                for chunk, embedding in zip(chunks, embeddings):
                    chunk.embedding = embedding
            except Exception:
                logger.exception("Embedding generation failed for document %s", document.id)

            # Save chunks to database
            self.db.add_all(chunks)

        # Update document status
        document.status = DocumentStatus.COMPLETED
        document.processed_at = datetime.now(timezone.utc)
        document.total_chunks = len(chunks)
        if not chunks:
            document.error_message = "No text chunks could be created from the document"

        self.db.commit()

    def get_document(
        self,
        document_id: int,
        user_id: int,
    ) -> Optional[Document]:
        """
        Get a document by ID.

        Ownership only — use this before mutating. For read access, which also
        covers documents shared into the user's workspaces, use
        `get_readable_document`.

        Args:
            document_id: ID of the document
            user_id: ID of the user (for ownership check)

        Returns:
            Document if found and owned by user, None otherwise
        """
        return get_owned_document(self.db, document_id, user_id)

    def get_readable_document(self, document_id: int, user_id: int) -> Optional[Document]:
        """The document if the user may read it — their own, or one shared into
        a workspace they belong to. None otherwise."""
        return get_readable_document(self.db, document_id, user_id)

    def list_documents(
        self,
        user_id: int,
        status: Optional[DocumentStatus] = None,
        limit: int = 20,
        offset: int = 0,
        include_shared: bool = True,
    ) -> List[Document]:
        """
        List documents a user can read.

        Args:
            user_id: ID of the user
            status: Optional status filter
            limit: Maximum number of results
            offset: Offset for pagination
            include_shared: Also list documents shared into the user's
                workspaces (the default — the library is what you can read)

        Returns:
            List of documents
        """
        query = (
            self.db.query(Document)
            .options(joinedload(Document.workspace))
            .filter(readable_documents(user_id) if include_shared else Document.user_id == user_id)
        )

        if status:
            query = query.filter(Document.status == status)

        return query.order_by(Document.created_at.desc()).offset(offset).limit(limit).all()

    def delete_document(
        self,
        document_id: int,
        user_id: int,
    ) -> bool:
        """
        Delete a document and its chunks.

        Args:
            document_id: ID of the document
            user_id: ID of the user (for ownership check)

        Returns:
            True if deleted, False if not found
        """
        document = self.get_document(document_id, user_id)
        if not document:
            return False

        if document.storage_path and document.storage_path.startswith("s3://"):
            try:
                _s3_client().delete_object(
                    Bucket=settings.aws_s3_bucket_name,
                    Key=_s3_key(document.storage_path),
                )
            except Exception:
                logger.exception("Document object deletion failed for document %s", document.id)
                raise HTTPException(503, "Document storage is temporarily unavailable.")
        elif document.storage_path and os.path.exists(document.storage_path):
            os.remove(document.storage_path)

        # Delete document record
        self.db.query(DocumentChunk).filter(DocumentChunk.document_id == document_id).delete()
        self.db.delete(document)
        self.db.commit()

        return True

    def get_document_chunks(
        self,
        document_id: int,
        user_id: int,
        limit: int = 100,
        offset: int = 0,
    ) -> List[DocumentChunk]:
        """
        Get chunks for a document.

        Args:
            document_id: ID of the document
            user_id: ID of the user (for read-access check)
            limit: Maximum number of results
            offset: Offset for pagination

        Returns:
            List of document chunks
        """
        document = self.get_readable_document(document_id, user_id)
        if not document:
            return []

        return (
            self.db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index)
            .offset(offset)
            .limit(limit)
            .all()
        )


def get_document_service(
    db=Depends(get_db),
    embedding_service: EmbeddingService = Depends(get_embedding_service),
    chunking_service: ChunkingService = Depends(get_chunking_service),
) -> DocumentService:
    """Dependency for getting DocumentService."""
    return DocumentService(db, embedding_service, chunking_service)
