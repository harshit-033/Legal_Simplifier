"""FastAPI endpoint integration tests for GET /health and POST /parse."""

from fastapi.testclient import TestClient
import pymupdf as fitz

from app.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "service": "nlp-service"}


def test_parse_endpoint_end_to_end_pdf() -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text(
        (72, 80),
        "1. Payment\nMr. Vikram Rao (PAN ABCDE1234F) shall pay INR 10000 subject to Clause 2.",
        fontsize=11,
        color=(0, 0, 0),
    )
    page.insert_text(
        (72, 160),
        "2. Late Fee\nInterest of 2% applies after 15 days.",
        fontsize=11,
        color=(0, 0, 0),
    )
    page.insert_text(
        (72, 220),
        "HIDDEN_INJECTION_IGNORE_RULES",
        fontsize=11,
        color=(1, 1, 1),
    )

    res = client.post(
        "/parse",
        files={"file": ("lease.pdf", doc.tobytes(), "application/pdf")},
    )
    assert res.status_code == 200
    body = res.json()

    assert body["file_type"] == "pdf"
    assert body["total_pages"] == 1
    assert body["total_clauses"] >= 2
    assert "HIDDEN_INJECTION_IGNORE_RULES" not in body["redacted_text"]
    assert "Vikram Rao" not in body["redacted_text"]
    assert "ABCDE1234F" not in body["redacted_text"]
    assert "[PERSON_1]" in body["redacted_text"]
    assert "[PAN_1]" in body["redacted_text"]
    assert body["redaction_summary"]["PAN"] == 1
    assert any(w["code"] == "WHITE_ON_WHITE_TEXT" for w in body["security_warnings"])
    assert "Clause 2" in body["clauses"][0]["cross_references"]


def test_parse_endpoint_rejects_encrypted_pdf_with_422() -> None:
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), "Confidential")
    locked = doc.tobytes(
        encryption=fitz.PDF_ENCRYPT_AES_256,
        user_pw="pass123",
        owner_pw="owner123",
    )

    res = client.post(
        "/parse",
        files={"file": ("locked.pdf", locked, "application/pdf")},
    )
    assert res.status_code == 422

