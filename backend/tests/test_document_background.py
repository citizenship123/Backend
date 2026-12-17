"""
Background document processing: uploads return immediately as PROCESSING and
settle to COMPLETED or FAILED without holding the request open.
"""

import io
import os
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import BackgroundTasks, FastAPI, UploadFile
from fastapi.testclient import TestClient

from app.config import settings
from app.database import get_db
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.routes.documents import router as documents_router
from app.services import document as document_module
from app.services.auth import get_current_user_required
from app.services.document import (
    INTERRUPTED_MESSAGE,
    PROCESSING_FAILED_MESSAGE,
    DocumentService,
    fail_stale_processing_documents,
    get_document_service,
    process_document_job,
)


class OneChunk:
    def extract_text(self, path, file_type):
        with open(path, "r", encoding="utf-8") as source:
            return source.read()

    def chunk_text(self, text, document_id, metadata):
        return [DocumentChunk(document_id=document_id, chunk_index=0, content=text)]


class BrokenExtraction(OneChunk):
    def extract_text(self, path, file_type):
        raise ValueError("unreadable file")


class NoEmbeddings:
    def embed_texts_or_none(self, texts):
        return [None for _ in texts]


@pytest.fixture
def shared_session(db_session, monkeypatch):
    """Background jobs open and close their own session; reuse the test one.

    The test session lives inside one outer transaction, where a rollback would
    also discard the uploaded row, so rollback only drops pending changes here.
    """
    monkeypatch.setattr(db_session, "close", lambda: None)
    monkeypatch.setattr(db_session, "rollback", db_session.expunge_all)
    return lambda: db_session


@pytest.fixture
def local_storage(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "storage_type", "local")
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    return tmp_path


def _upload(service, test_user, tasks, content=b"photosynthesis notes"):
    return service.upload_document(
        UploadFile(filename="notes.txt", file=io.BytesIO(content)),
        test_user.id,
        background_tasks=tasks,
    )


def _run(tasks: BackgroundTasks) -> None:
    for task in tasks.tasks:
        task.func(*task.args, **task.kwargs)


def test_upload_returns_processing_then_completes(
    db_session, test_user, shared_session, local_storage
):
    service = DocumentService(db_session, NoEmbeddings(), OneChunk(), shared_session)
    tasks = BackgroundTasks()

    document = _upload(service, test_user, tasks)

    assert document.status == DocumentStatus.PROCESSING
    assert len(tasks.tasks) == 1

    _run(tasks)
    db_session.refresh(document)
    assert document.status == DocumentStatus.COMPLETED
    assert document.total_chunks == 1
    # Local storage keeps the original for download.
    assert os.path.exists(document.storage_path)


def test_failed_processing_is_recorded_not_raised(
    db_session, test_user, shared_session, local_storage
):
    service = DocumentService(db_session, NoEmbeddings(), BrokenExtraction(), shared_session)
    tasks = BackgroundTasks()
    document = _upload(service, test_user, tasks)

    document_id = document.id
    _run(tasks)  # must not raise: nothing is waiting on a background task

    document = db_session.get(Document, document_id)
    assert document.status == DocumentStatus.FAILED
    assert document.error_message == PROCESSING_FAILED_MESSAGE


def test_job_for_a_deleted_document_cleans_up_quietly(
    db_session, test_user, shared_session, local_storage
):
    scratch = local_storage / "scratch.txt"
    scratch.write_text("orphan")

    process_document_job(shared_session, NoEmbeddings(), OneChunk(), 999_999, str(scratch), True)

    assert not scratch.exists()


def test_s3_scratch_file_is_removed_after_background_processing(
    db_session, test_user, shared_session, local_storage, monkeypatch
):
    class FakeS3:
        def put_object(self, **_kwargs):
            pass

    monkeypatch.setattr(document_module, "_s3_client", lambda: FakeS3())
    monkeypatch.setattr(settings, "storage_type", "s3")
    monkeypatch.setattr(settings, "aws_s3_bucket_name", "private-test-bucket")
    service = DocumentService(db_session, NoEmbeddings(), OneChunk(), shared_session)
    tasks = BackgroundTasks()

    document = _upload(service, test_user, tasks)
    assert os.listdir(local_storage)  # kept for the job to read

    _run(tasks)
    db_session.refresh(document)
    assert document.status == DocumentStatus.COMPLETED
    assert not os.listdir(local_storage)


def test_stale_processing_documents_are_failed_on_startup(db_session, test_user):
    def make(created_at):
        document = Document(
            user_id=test_user.id,
            original_filename="x.txt",
            file_type="txt",
            file_size=1,
            status=DocumentStatus.PROCESSING,
            created_at=created_at,
        )
        db_session.add(document)
        return document

    now = datetime.now(timezone.utc)
    stale = make(now - timedelta(hours=2))
    fresh = make(now)
    db_session.commit()

    assert fail_stale_processing_documents(db_session) == 1

    db_session.refresh(stale)
    db_session.refresh(fresh)
    assert stale.status == DocumentStatus.FAILED
    assert stale.error_message == INTERRUPTED_MESSAGE
    assert fresh.status == DocumentStatus.PROCESSING


def test_upload_route_responds_before_processing(
    db_session, test_user, shared_session, local_storage
):
    app = FastAPI()
    app.include_router(documents_router)
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_current_user_required] = lambda: test_user
    app.dependency_overrides[get_document_service] = lambda: DocumentService(
        db_session, NoEmbeddings(), OneChunk(), shared_session
    )

    response = TestClient(app).post(
        "/documents/upload", files={"file": ("notes.txt", b"cell biology", "text/plain")}
    )

    assert response.status_code == 201
    assert response.json()["status"] == "processing"
    # TestClient runs background tasks before returning, so the job has finished.
    document = db_session.get(Document, response.json()["id"])
    db_session.refresh(document)
    assert document.status == DocumentStatus.COMPLETED
