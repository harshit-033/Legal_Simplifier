"""File intake validation: 10 MB limit, magic-byte MIME verification, encryption/corruption checks."""

import io
import zipfile
from dataclasses import dataclass
from typing import Literal
import pymupdf as fitz
from docx import Document as DocxDocument
from fastapi import HTTPException

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB invariant

PDF_MAGIC = b"%PDF-"
ZIP_MAGIC = b"PK\x03\x04"


@dataclass(frozen=True)
class ValidatedUpload:
    filename: str
    file_type: Literal["pdf", "docx"]
    content: bytes


def detect_true_file_type(content: bytes) -> Literal["pdf", "docx"]:
    """Verify file type via magic bytes and container structure rather than file extension."""
    if len(content) == 0:
        raise HTTPException(status_code=422, detail="Uploaded file is empty.")

    if content[:1024].lstrip().startswith(PDF_MAGIC):
        return "pdf"

    if content.startswith(ZIP_MAGIC):
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                names = set(zf.namelist())
                if "EncryptedPackage" in names:
                    raise HTTPException(
                        status_code=422,
                        detail="Password-protected or encrypted DOCX files are not supported.",
                    )
                if "word/document.xml" in names:
                    return "docx"
        except HTTPException:
            raise
        except zipfile.BadZipFile as exc:
            raise HTTPException(status_code=422, detail="Malformed DOCX archive.") from exc

    raise HTTPException(
        status_code=422,
        detail="Unsupported or spoofed file type. Only valid PDF and DOCX files are accepted.",
    )


def validate_upload(filename: str, content: bytes) -> ValidatedUpload:
    """Enforce size limit, true MIME/magic bytes, and decryptability/integrity checks."""
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds 10 MB limit.")

    file_type = detect_true_file_type(content)

    if file_type == "pdf":
        try:
            doc = fitz.open(stream=content, filetype="pdf")
        except Exception as exc:
            raise HTTPException(status_code=422, detail="Malformed or unreadable PDF file.") from exc
        try:
            if doc.is_encrypted or doc.needs_pass:
                raise HTTPException(
                    status_code=422,
                    detail="Password-protected or encrypted PDF files are not supported.",
                )
            if doc.page_count == 0:
                raise HTTPException(status_code=422, detail="PDF contains zero pages.")
        finally:
            doc.close()
    else:
        try:
            DocxDocument(io.BytesIO(content))
        except Exception as exc:
            raise HTTPException(
                status_code=422,
                detail="Malformed, corrupted, or encrypted DOCX file.",
            ) from exc

    return ValidatedUpload(filename=filename or f"document.{file_type}", file_type=file_type, content=content)
