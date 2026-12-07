"""Unit tests for local Indian PII redaction and reversible tokenization."""

from app.pii_redactor import redact_pii


def test_indian_pii_redactor_masks_all_required_types() -> None:
    raw = (
        "Agreement between Mr. Rajesh Sharma (PAN ABCDE1234F, Aadhaar 2345 6789 0123, "
        "Phone +91 9876543210, Email rajesh.sharma@example.in, "
        "Account No: 123456789012, IFSC HDFC0001234, residing at 42 MG Road, Bengaluru 560001) "
        "and Ms. Priya Nair. Witness: Arjun Mehta."
    )
    redacted, summary, token_map = redact_pii(raw)

    for sensitive in (
        "Rajesh Sharma",
        "Priya Nair",
        "Arjun Mehta",
        "ABCDE1234F",
        "2345 6789 0123",
        "9876543210",
        "rajesh.sharma@example.in",
        "123456789012",
        "HDFC0001234",
        "42 MG Road, Bengaluru 560001",
    ):
        assert sensitive not in redacted

    assert "[PERSON_1]" in redacted
    assert "[PERSON_2]" in redacted
    assert "[PERSON_3]" in redacted
    assert "[PAN_1]" in redacted
    assert "[AADHAAR_1]" in redacted
    assert "[PHONE_1]" in redacted
    assert "[EMAIL_1]" in redacted
    assert "[BANK_ACC_1]" in redacted
    assert "[IFSC_1]" in redacted
    assert "[ADDRESS_1]" in redacted

    assert summary["PERSON"] == 3
    assert summary["PAN"] == 1
    assert summary["AADHAAR"] == 1
    assert summary["IFSC"] == 1
    assert token_map["[PAN_1]"] == "ABCDE1234F"
    assert token_map["[IFSC_1]"] == "HDFC0001234"

