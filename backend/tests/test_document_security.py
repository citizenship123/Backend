"""Upload validation regression tests."""

import asyncio
import io
import os
import zipfile

import pytest
from fastapi import HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.config import settings
from app.routes.documents import get_document_file
from app.services.chunking import ChunkingService, SemanticChunker
from app.services.document import (
    DocumentService,
    _validate_file_signature,
    validate_document_storage,
)


class FakeS3:
    def __init__(self):
        self.objects = {}

    def put_object(self, Bucket, Key, Body, ContentLength, ContentType):
        assert ContentType == "text/plain"
        content = Body.read()
        assert len(content) == ContentLength
        self.objects[(Bucket, Key)] = content

    def get_object(self, Bucket, Key):
        data = self.objects[(Bucket, Key)]

        class Body:
            def iter_chunks(self, chunk_size):
                yield data

            def close(self):
                pass

        return {"Body": Body()}

    def delete_object(self, Bucket, Key):
        self.objects.pop((Bucket, Key))

    def head_bucket(self, Bucket):
        assert Bucket == "private-test-bucket"


class FakeChunking:
    def extract_text(self, path, file_type):
        with open(path, "r", encoding="utf-8") as source:
            return source.read()

    def chunk_text(self, **_kwargs):
        return []


@pytest.mark.parametrize(
    ("extension", "content"),
    [
        ("pdf", b"%PDF-1.7\n"),
        ("docx", b"PK\x03\x04fake"),
        ("txt", "salom".encode()),
        ("md", "# Title".encode()),
    ],
)
def test_accepts_expected_file_signatures(extension, content):
    _validate_file_signature(extension, content)


@pytest.mark.parametrize(
    ("extension", "content"),
    [("pdf", b"not-pdf"), ("docx", b"not-zip"), ("txt", b"\xff\xfe")],
)
def test_rejects_mismatched_file_signatures(extension, content):
    with pytest.raises(HTTPException) as exc:
        _validate_file_signature(extension, content)
    assert exc.value.status_code == 400


def test_rejects_empty_upload():
    with pytest.raises(HTTPException) as exc:
        _validate_file_signature("pdf", b"")
    assert exc.value.status_code == 400


def test_s3_upload_download_and_delete(monkeypatch, tmp_path, db_session, test_user):
    from app.services import document as document_module

    fake_s3 = FakeS3()
    monkeypatch.setattr(document_module, "_s3_client", lambda: fake_s3)
    monkeypatch.setattr("app.routes.documents._s3_client", lambda: fake_s3)
    monkeypatch.setattr(settings, "storage_type", "s3")
    monkeypatch.setattr(settings, "aws_s3_bucket_name", "private-test-bucket")
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    service = DocumentService(db_session, object(), FakeChunking())
    document = service.upload_document(
        UploadFile(filename="notes.txt", file=io.BytesIO(b"research notes")), test_user.id
    )

    assert document.storage_path.startswith("s3://private-test-bucket/documents/")
    assert not os.listdir(tmp_path)
    assert next(iter(fake_s3.objects.values())) == b"research notes"

    response = get_document_file(document.id, current_user=test_user, document_service=service)

    async def read_body():
        return b"".join([chunk async for chunk in response.body_iterator])

    assert asyncio.run(read_body()) == b"research notes"
    assert service.delete_document(document.id, test_user.id)
    assert not fake_s3.objects


def test_production_requires_durable_storage(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "storage_type", "local")
    with pytest.raises(RuntimeError, match="private S3 configuration"):
        validate_document_storage()


def test_production_rejects_plaintext_s3_endpoint(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "storage_type", "s3")
    monkeypatch.setattr(settings, "s3_endpoint_url", "http://objects.example.test")
    monkeypatch.setattr(settings, "aws_s3_bucket_name", "private-test-bucket")
    monkeypatch.setattr(settings, "aws_access_key_id", "test-access")
    monkeypatch.setattr(settings, "aws_secret_access_key", "test-secret")
    with pytest.raises(RuntimeError, match="HTTPS"):
        validate_document_storage()


def test_production_checks_configured_object_bucket(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "storage_type", "s3")
    monkeypatch.setattr(settings, "s3_endpoint_url", "https://objects.example.test")
    monkeypatch.setattr(settings, "aws_s3_bucket_name", "private-test-bucket")
    monkeypatch.setattr(settings, "aws_access_key_id", "test-access")
    monkeypatch.setattr(settings, "aws_secret_access_key", "test-secret")
    monkeypatch.setattr("app.services.document._s3_client", lambda: FakeS3())
    validate_document_storage()


def test_legacy_local_original_still_downloads(tmp_path, db_session, test_user, test_document):
    original = tmp_path / "legacy.pdf"
    original.write_bytes(b"%PDF-1.7\nlegacy")
    test_document.storage_path = str(original)
    db_session.commit()
    service = DocumentService(db_session, object(), FakeChunking())
    response = get_document_file(test_document.id, current_user=test_user, document_service=service)
    assert isinstance(response, FileResponse)
    assert response.path == str(original)


def test_upload_size_limit_leaves_no_temp_file(monkeypatch, tmp_path, db_session, test_user):
    monkeypatch.setattr(settings, "storage_type", "local")
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    monkeypatch.setattr(settings, "max_file_size_mb", 1)
    service = DocumentService(db_session, object(), FakeChunking())
    with pytest.raises(HTTPException) as exc:
        service.upload_document(
            UploadFile(filename="notes.txt", file=io.BytesIO(b"a" * (1024 * 1024 + 1))),
            test_user.id,
        )
    assert exc.value.status_code == 413
    assert not os.listdir(tmp_path)


def test_docx_archive_limit(tmp_path, monkeypatch):
    file_path = tmp_path / "large.docx"
    with zipfile.ZipFile(file_path, "w") as archive:
        archive.writestr("word/document.xml", b"x" * 100)
    service = ChunkingService()
    monkeypatch.setattr(service, "MAX_DOCX_ARCHIVE_BYTES", 50)
    with pytest.raises(ValueError, match="archive is too large"):
        service._extract_docx_text(str(file_path))


def test_pdf_page_limit(tmp_path, monkeypatch):
    import pypdf

    class ManyPagePdf:
        def __init__(self, _path):
            self.pages = [object()] * 301

    monkeypatch.setattr(pypdf, "PdfReader", ManyPagePdf)
    service = ChunkingService()
    with pytest.raises(ValueError, match="too many pages"):
        service._extract_pdf_text(str(tmp_path / "ignored.pdf"))


def test_semantic_chunker_initializes_start_position(monkeypatch):
    class Tokenizer:
        def encode(self, value):
            return list(value.encode())

    monkeypatch.setattr("app.services.chunking.tiktoken.get_encoding", lambda _name: Tokenizer())
    chunker = SemanticChunker(chunk_size=256, min_chunk_size=1)
    chunks = chunker.chunk("A short section with enough words to make a chunk.")
    assert chunks and chunks[0].start_char == 0
