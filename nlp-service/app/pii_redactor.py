"""Local Indian PII redactor and request-scoped reversible tokenizer."""

import re
from typing import Dict, List, Tuple

# Ordered carefully so specific formats (email, PAN, IFSC, Aadhaar) mask before generic digits.
PII_PATTERNS: List[Tuple[str, re.Pattern[str], bool]] = [
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), False),
    ("PAN", re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"), False),
    ("IFSC", re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b"), False),
    (
        "BANK_ACC",
        re.compile(
            r"\b(?:A/c|Account\s*(?:No\.?|Number)?|Bank\s*Account)[:\s#-]*([0-9]{9,18})\b",
            re.IGNORECASE,
        ),
        True,
    ),
    ("AADHAAR", re.compile(r"\b[2-9][0-9]{3}[\s-]?[0-9]{4}[\s-]?[0-9]{4}\b"), False),
    (
        "PHONE",
        re.compile(
            r"(?:\+91[\s-]?)?\b[6-9][0-9]{9}\b|\+\d{1,3}[\s-]?\d{3,4}[\s-]?\d{3,4}[\s-]?\d{3,4}"
        ),
        False,
    ),
    (
        "PERSON",
        re.compile(
            r"\b(?:Mr\.|Mrs\.|Ms\.|Dr\.|Shri|Smt\.)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}\b"
        ),
        False,
    ),
    (
        "PERSON",
        re.compile(
            r"\b(?:Signed\s+by|Director|Proprietor|Authorized\s+Signatory|Witness)\s*[:\-]\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\b"
        ),
        True,
    ),
    (
        "ADDRESS",
        re.compile(
            r"\b(?:residing\s+at|address(?:ed)?\s*(?:at|:))\s+([^\n.;|)]{10,120})",
            re.IGNORECASE,
        ),
        True,
    ),
]


class RedactionSession:
    """Request-scoped deterministic PII tokenizer; never persisted to disk or logged."""

    def __init__(self) -> None:
        self.token_map: Dict[str, str] = {}
        self._reverse_lookup: Dict[str, str] = {}
        self._counters: Dict[str, int] = {}
        self.summary: Dict[str, int] = {}

    def _get_or_create_token(self, label: str, raw_value: str, count_occurrence: bool) -> str:
        normalized = raw_value.strip()
        if count_occurrence:
            self.summary[label] = self.summary.get(label, 0) + 1

        if normalized in self._reverse_lookup:
            return self._reverse_lookup[normalized]

        self._counters[label] = self._counters.get(label, 0) + 1
        token = f"[{label}_{self._counters[label]}]"
        self.token_map[token] = normalized
        self._reverse_lookup[normalized] = token
        return token

    def redact(self, text: str, count_occurrences: bool = True) -> str:
        redacted = text
        for label, pattern, uses_capture_group in PII_PATTERNS:
            if uses_capture_group:
                def _group_replacer(
                    match: re.Match[str], lbl: str = label, count: bool = count_occurrences
                ) -> str:
                    full = match.group(0)
                    captured = match.group(1)
                    token = self._get_or_create_token(lbl, captured, count)
                    return full.replace(captured, token, 1)

                redacted = pattern.sub(_group_replacer, redacted)
            else:
                def _full_replacer(
                    match: re.Match[str], lbl: str = label, count: bool = count_occurrences
                ) -> str:
                    return self._get_or_create_token(lbl, match.group(0), count)

                redacted = pattern.sub(_full_replacer, redacted)
        return redacted


def redact_pii(text: str) -> Tuple[str, Dict[str, int], Dict[str, str]]:
    """
    Mask PII entities in text using deterministic tokens.

    Returns (redacted_text, redaction_summary, token_map).
    """
    session = RedactionSession()
    redacted_text = session.redact(text, count_occurrences=True)
    return redacted_text, session.summary, session.token_map
