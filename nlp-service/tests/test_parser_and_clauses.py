"""Unit tests for table-aware parsing, hierarchical clause splitting, and cross-references."""

import io
from docx import Document as DocxDocument
import pymupdf as fitz

from app.clause_splitter import extract_cross_references, split_clauses
from app.parser import PageContent, parse_docx_bytes, parse_pdf_bytes


def test_pdf_table_preserved_as_structured_rows_and_markdown() -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 60), "1. Fee Schedule", fontsize=12)

    # Draw a 2x2 bordered table grid so PyMuPDF find_tables() detects it reliably
    x0, y0, col_w, row_h = 50, 90, 180, 28
    for r in range(3):
        y = y0 + r * row_h
        page.draw_line((x0, y), (x0 + 2 * col_w, y))
    for c in range(3):
        x = x0 + c * col_w
        page.draw_line((x, y0), (x, y0 + 2 * row_h))

    page.insert_text((x0 + 8, y0 + 18), "Milestone", fontsize=10)
    page.insert_text((x0 + col_w + 8, y0 + 18), "Penalty", fontsize=10)
    page.insert_text((x0 + 8, y0 + row_h + 18), "Late > 15 days", fontsize=10)
    page.insert_text((x0 + col_w + 8, y0 + row_h + 18), "INR 2500", fontsize=10)
    page.insert_text((50, 190), "2. Governing Law\nSubject to Clause 1, courts in Delhi apply.", fontsize=11)

    parsed = parse_pdf_bytes(doc.tobytes())
    assert len(parsed.tables) == 1
    assert parsed.tables[0].headers == ["Milestone", "Penalty"]
    assert parsed.tables[0].rows == [["Late > 15 days", "INR 2500"]]
    assert "| Milestone | Penalty |" in parsed.tables[0].markdown
    assert "| Late > 15 days | INR 2500 |" in parsed.tables[0].markdown

    _, clauses = split_clauses(parsed.pages)
    assert len(clauses) >= 2
    assert "INR 2500" in clauses[0].raw_text


def test_docx_table_preserved_in_reading_order() -> None:
    doc = DocxDocument()
    doc.add_paragraph("1. Security Deposit")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Item"
    table.cell(0, 1).text = "Amount"
    table.cell(1, 0).text = "Deposit"
    table.cell(1, 1).text = "INR 50000"
    doc.add_paragraph("2. Refund\nRefundable under Clause 1 within 30 days.")

    buf = io.BytesIO()
    doc.save(buf)
    parsed = parse_docx_bytes(buf.getvalue())

    assert len(parsed.tables) == 1
    assert parsed.tables[0].rows == [["Deposit", "INR 50000"]]
    text = parsed.pages[0].text
    assert text.index("1. Security Deposit") < text.index("| Item | Amount |") < text.index("2. Refund")


def test_hierarchical_clauses_and_cross_references() -> None:
    sample = (
        "1. Definitions\n"
        "\"Term\" has the meaning defined in 2.1.\n\n"
        "1.1 Scope\n"
        "Services are provided subject to Clause 4.2 and under Section 3.\n\n"
        "Clause 4.2 Liability Cap\n"
        "Liability shall not exceed INR 100000.\n\n"
        "(a) Exclusions\n"
        "Nothing in (a) limits fraud liability."
    )
    _, clauses = split_clauses([PageContent(page_number=2, text=sample)])
    assert len(clauses) == 4
    assert all(c.page_number == 2 for c in clauses)
    assert clauses[0].char_start < clauses[0].char_end < clauses[1].char_start
    assert "2.1" in clauses[0].cross_references
    assert "Clause 4.2" in clauses[1].cross_references
    assert "Section 3" in clauses[1].cross_references


def test_unnumbered_tos_fallback_chunks() -> None:
    para = "By accessing this service you agree to abide by applicable regulations and usage rules. " * 10
    tos = "\n\n".join([para.strip(), para.strip(), para.strip()])
    _, clauses = split_clauses([PageContent(page_number=1, text=tos)])
    assert len(clauses) >= 2
    assert clauses[0].clause_id == "CL-1"
    assert extract_cross_references("See Section 9.1 for billing rules.") == ["Section 9.1"]

