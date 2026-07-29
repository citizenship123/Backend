"""Upload validation regression tests."""

import pytest
from fastapi import HTTPException

from app.services.document import _validate_file_signature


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
