"""Unit tests for file intake validation (magic bytes, size limits, encryption, corruption)."""

import io
import zipfile
from docx import Document as DocxDocument
from fastapi import HTTPException
import pymupdf as fitz
import pytest

from app.validators import MAX_UPLOAD_BYTES, validate_upload


def _make_pdf_bytes(password: str | None = None) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "1. Payment Terms\nPay INR 5000.")
    if password:
        return doc.tobytes(
            encryption=fitz.PDF_ENCRYPT_AES_256,
            user_pw=password,
            owner_pw=password,
        )
    return doc.tobytes()


def _make_docx_bytes() -> bytes:
    doc = DocxDocument()
    doc.add_paragraph("1. Confidentiality\nReceiving party shall keep terms secret.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_accepts_valid_pdf_and_docx() -> None:
    pdf_res = validate_upload("contract.pdf", _make_pdf_bytes())
    assert pdf_res.file_type == "pdf"

    docx_res = validate_upload("contract.docx", _make_docx_bytes())
    assert docx_res.file_type == "docx"


def test_rejects_spoofed_extension_with_422() -> None:
    with pytest.raises(HTTPException) as exc:
        validate_upload("fake.pdf", b"This is plain text pretending to be a PDF")
    assert exc.value.status_code == 422


def test_rejects_malformed_pdf_and_docx_with_422() -> None:
    with pytest.raises(HTTPException) as pdf_exc:
        validate_upload("broken.pdf", b"%PDF-1.7\ncorrupted-garbage")
    assert pdf_exc.value.status_code == 422

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("not_a_docx.txt", "hello")
    with pytest.raises(HTTPException) as docx_exc:
        validate_upload("broken.docx", buf.getvalue())
    assert docx_exc.value.status_code == 422


def test_rejects_password_protected_pdf_with_422() -> None:
    encrypted = _make_pdf_bytes(password="secret123")
    with pytest.raises(HTTPException) as exc:
        validate_upload("locked.pdf", encrypted)
    assert exc.value.status_code == 422


def test_rejects_oversized_upload_with_413() -> None:
    oversized = b"%PDF-1.4\n" + (b"0" * MAX_UPLOAD_BYTES)
    with pytest.raises(HTTPException) as exc:
        validate_upload("huge.pdf", oversized)
    assert exc.value.status_code == 413

