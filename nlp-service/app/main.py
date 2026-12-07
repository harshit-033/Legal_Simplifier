"""FastAPI entrypoint for secure legal document ingestion, scanning, parsing, and PII redaction."""

import logging
from typing import List
from fastapi import FastAPI, File, HTTPException, UploadFile

from app.clause_splitter import split_clauses
from app.models import HealthResponse, ParseResponse, TextProcessRequest
from app.parser import PageContent, parse_docx_bytes, parse_pdf_bytes
from app.pii_redactor import RedactionSession
from app.security_scanner import scan_plain_text_security
from app.validators import MAX_UPLOAD_BYTES, validate_upload

# Quiet logging: never log raw document text, snippets, or token maps.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("nlp-service")

app = FastAPI(title="Legal Simplifier NLP Service", version="0.2.0")


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", service="nlp-service")


def _finalize_pipeline(
    document_name: str,
    file_type: str,
    pages: List[PageContent],
    tables: list,
    security_warnings: list,
    total_pages: int,
) -> ParseResponse:
    full_text, clauses = split_clauses(pages)

    session = RedactionSession()
    redacted_text = session.redact(full_text, count_occurrences=True)
    for clause in clauses:
        clause.redacted_text = session.redact(clause.raw_text, count_occurrences=False)

    logger.info(
        "Parsed document metadata: type=%s pages=%d clauses=%d tables=%d warnings=%d redactions=%d",
        file_type,
        total_pages,
        len(clauses),
        len(tables),
        len(security_warnings),
        sum(session.summary.values()),
    )

    return ParseResponse(
        document_name=document_name,
        file_type=file_type,  # type: ignore[arg-type]
        total_pages=total_pages,
        total_clauses=len(clauses),
        redacted_text=redacted_text,
        redaction_summary=session.summary,
        token_map=session.token_map,
        tables=tables,
        clauses=clauses,
        security_warnings=security_warnings,
    )


@app.post("/parse", response_model=ParseResponse)
async def parse_document(file: UploadFile = File(...)) -> ParseResponse:
    content = await file.read()
    validated = validate_upload(file.filename or "upload.pdf", content)

    if validated.file_type == "pdf":
        parsed = parse_pdf_bytes(validated.content)
    else:
        parsed = parse_docx_bytes(validated.content)

    return _finalize_pipeline(
        document_name=validated.filename,
        file_type=validated.file_type,
        pages=parsed.pages,
        tables=parsed.tables,
        security_warnings=parsed.security_warnings,
        total_pages=parsed.total_pages,
    )


@app.post("/process/text", response_model=ParseResponse)
def process_text(payload: TextProcessRequest) -> ParseResponse:
    if len(payload.text.encode("utf-8")) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Text payload exceeds 10 MB limit.")

    cleaned_text, warnings = scan_plain_text_security(payload.text)
    return _finalize_pipeline(
        document_name=payload.document_name,
        file_type="txt",
        pages=[PageContent(page_number=1, text=cleaned_text)],
        tables=[],
        security_warnings=warnings,
        total_pages=1,
    )
