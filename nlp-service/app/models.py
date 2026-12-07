"""Pydantic schemas for the secure legal NLP ingestion and segmentation service."""

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class SecurityWarning(BaseModel):
    code: str
    severity: Literal["low", "medium", "high"]
    page_number: Optional[int] = None
    bbox: Optional[List[float]] = None
    reason: str
    quarantined_snippet: str = ""


class ParsedTable(BaseModel):
    page_number: int
    bbox: Optional[List[float]] = None
    headers: List[str] = Field(default_factory=list)
    rows: List[List[str]] = Field(default_factory=list)
    markdown: str


class ClauseItem(BaseModel):
    clause_id: str
    heading: Optional[str] = None
    raw_text: str
    redacted_text: str
    page_number: int
    char_start: int
    char_end: int
    cross_references: List[str] = Field(default_factory=list)


class ParseResponse(BaseModel):
    document_name: str
    file_type: Literal["pdf", "docx", "txt"]
    total_pages: int
    total_clauses: int
    redacted_text: str
    redaction_summary: Dict[str, int] = Field(default_factory=dict)
    token_map: Dict[str, str] = Field(default_factory=dict)
    tables: List[ParsedTable] = Field(default_factory=list)
    clauses: List[ClauseItem] = Field(default_factory=list)
    security_warnings: List[SecurityWarning] = Field(default_factory=list)


class TextProcessRequest(BaseModel):
    document_name: str = "pasted-document.txt"
    text: str


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
