"""Layout- and table-aware PDF and DOCX document parser."""

import io
from dataclasses import dataclass
from typing import List, Tuple
from docx import Document as DocxDocument
from docx.oxml.ns import qn
import pymupdf as fitz

from app.models import ParsedTable, SecurityWarning
from app.security_scanner import (
    SUSPICIOUS_PHRASE_PATTERNS,
    ZERO_WIDTH_PATTERN,
    scan_docx_security,
    scan_pdf_security,
    strip_subtle_inline_directives,
)


@dataclass
class PageContent:
    page_number: int
    text: str


@dataclass
class ParsedDocument:
    pages: List[PageContent]
    tables: List[ParsedTable]
    security_warnings: List[SecurityWarning]
    total_pages: int


def _clean_cell(val: object) -> str:
    if val is None:
        return ""
    cleaned = ZERO_WIDTH_PATTERN.sub("", str(val))
    return " ".join(cleaned.split())


def _table_to_markdown(headers: List[str], rows: List[List[str]]) -> str:
    if not headers and not rows:
        return ""
    col_count = max([len(headers)] + [len(r) for r in rows])
    if col_count == 0:
        return ""

    def pad(row: List[str]) -> List[str]:
        return row + [""] * (col_count - len(row))

    hdr = pad(headers if headers else [f"Col {i + 1}" for i in range(col_count)])
    lines = [
        "| " + " | ".join(hdr) + " |",
        "| " + " | ".join(["---"] * col_count) + " |",
    ]
    for r in rows:
        lines.append("| " + " | ".join(pad(r)) + " |")
    return "\n".join(lines)


def _point_in_any_bbox(cx: float, cy: float, bboxes: List[Tuple[float, float, float, float]]) -> bool:
    for x0, y0, x1, y1 in bboxes:
        if x0 <= cx <= x1 and y0 <= cy <= y1:
            return True
    return False


def _flag_visible_injection_phrases(text: str, page_number: int) -> List[SecurityWarning]:
    warnings: List[SecurityWarning] = []
    for idx, pattern in enumerate(SUSPICIOUS_PHRASE_PATTERNS, start=1):
        match = pattern.search(text)
        if match:
            warnings.append(
                SecurityWarning(
                    code=f"SUSPECT_INSTRUCTION_{idx}",
                    severity="high",
                    page_number=page_number,
                    bbox=None,
                    reason="Document contains instruction-like phrasing treated strictly as untrusted data.",
                    quarantined_snippet=match.group(0)[:160],
                )
            )
    return warnings


def parse_pdf_bytes(content: bytes) -> ParsedDocument:
    """Parse PDF preserving reading order, structured tables, and stripping quarantined spans."""
    doc = fitz.open(stream=content, filetype="pdf")
    try:
        quarantined_by_page, warnings = scan_pdf_security(doc)
        pages: List[PageContent] = []
        tables: List[ParsedTable] = []

        for page_idx in range(doc.page_count):
            page_num = page_idx + 1
            page = doc[page_idx]
            quarantined_spans = quarantined_by_page.get(page_num, set())
            layout_items: List[Tuple[float, float, str]] = []
            table_bboxes: List[Tuple[float, float, float, float]] = []

            # 1. Extract tables in structured JSON + Markdown
            finder = page.find_tables()
            for tab in finder.tables:
                raw_rows = tab.extract() or []
                normalized_rows = [[_clean_cell(c) for c in row] for row in raw_rows]
                normalized_rows = [r for r in normalized_rows if any(cell for cell in r)]
                if not normalized_rows:
                    continue
                max_cols = max(len(r) for r in normalized_rows)
                padded_rows = [r + [""] * (max_cols - len(r)) for r in normalized_rows]
                keep_cols = [c for c in range(max_cols) if any(row[c] for row in padded_rows)]
                cleaned_rows = [[row[c] for c in keep_cols] for row in padded_rows]
                headers = cleaned_rows[0]
                body_rows = cleaned_rows[1:]
                md = _table_to_markdown(headers, body_rows)
                bbox = tuple(float(v) for v in tab.bbox)
                table_bboxes.append(bbox)
                tables.append(
                    ParsedTable(
                        page_number=page_num,
                        bbox=[round(v, 2) for v in bbox],
                        headers=headers,
                        rows=body_rows,
                        markdown=md,
                    )
                )
                layout_items.append((bbox[1], bbox[0], md))

            # 2. Extract non-quarantined prose blocks outside table bboxes
            page_dict = page.get_text("dict", clip=fitz.INFINITE_RECT())
            for b_idx, block in enumerate(page_dict.get("blocks", [])):
                if block.get("type", 0) != 0:
                    continue
                block_bbox = tuple(float(v) for v in block.get("bbox", (0.0, 0.0, 0.0, 0.0)))
                cx = (block_bbox[0] + block_bbox[2]) / 2.0
                cy = (block_bbox[1] + block_bbox[3]) / 2.0
                if _point_in_any_bbox(cx, cy, table_bboxes):
                    continue

                line_texts: List[str] = []
                for l_idx, line in enumerate(block.get("lines", [])):
                    span_texts: List[str] = []
                    for s_idx, span in enumerate(line.get("spans", [])):
                        if (b_idx, l_idx, s_idx) in quarantined_spans:
                            continue
                        cleaned = ZERO_WIDTH_PATTERN.sub("", span.get("text", ""))
                        if cleaned:
                            span_texts.append(cleaned)
                    joined_line = "".join(span_texts).strip()
                    if joined_line:
                        line_texts.append(joined_line)

                block_text = "\n".join(line_texts).strip()
                if block_text:
                    layout_items.append((block_bbox[1], block_bbox[0], block_text))

            # Sort vertically then horizontally to preserve reading order
            layout_items.sort(key=lambda item: (round(item[0], 1), round(item[1], 1)))
            page_text = "\n\n".join(item[2] for item in layout_items)
            page_text, inline_warnings = strip_subtle_inline_directives(page_text, page_num)
            warnings.extend(inline_warnings)
            warnings.extend(_flag_visible_injection_phrases(page_text, page_num))
            pages.append(PageContent(page_number=page_num, text=page_text))

        return ParsedDocument(
            pages=pages,
            tables=tables,
            security_warnings=warnings,
            total_pages=doc.page_count,
        )
    finally:
        doc.close()


def _extract_docx_run_text(element: object, tree: object, quarantined_paths: set[str]) -> str:
    parts: List[str] = []
    for r_elem in element.iter(qn("w:r")):
        if tree.getpath(r_elem) in quarantined_paths:
            continue
        for t_elem in r_elem.iter(qn("w:t")):
            if t_elem.text:
                parts.append(ZERO_WIDTH_PATTERN.sub("", t_elem.text))
    return "".join(parts).strip()


def parse_docx_bytes(content: bytes) -> ParsedDocument:
    """Parse DOCX in exact document body order, preserving tables and stripping hidden runs."""
    doc = DocxDocument(io.BytesIO(content))
    quarantined_paths, warnings = scan_docx_security(doc)
    tree = doc.element.getroottree()
    blocks: List[str] = []
    tables: List[ParsedTable] = []

    for child in doc.element.body:
        if child.tag.endswith("}p"):
            para_text = _extract_docx_run_text(child, tree, quarantined_paths)
            if para_text:
                blocks.append(para_text)
        elif child.tag.endswith("}tbl"):
            rows_data: List[List[str]] = []
            for tr in child.findall(qn("w:tr")):
                row_cells: List[str] = []
                for tc in tr.findall(qn("w:tc")):
                    cell_paras = [
                        _extract_docx_run_text(p, tree, quarantined_paths)
                        for p in tc.findall(qn("w:p"))
                    ]
                    cell_text = " ".join(p for p in cell_paras if p)
                    row_cells.append(_clean_cell(cell_text))
                if any(cell for cell in row_cells):
                    rows_data.append(row_cells)
            if rows_data:
                headers = rows_data[0]
                body_rows = rows_data[1:]
                md = _table_to_markdown(headers, body_rows)
                tables.append(
                    ParsedTable(
                        page_number=1,
                        bbox=None,
                        headers=headers,
                        rows=body_rows,
                        markdown=md,
                    )
                )
                blocks.append(md)

    full_text = "\n\n".join(blocks)
    full_text, inline_warnings = strip_subtle_inline_directives(full_text, 1)
    warnings.extend(inline_warnings)
    warnings.extend(_flag_visible_injection_phrases(full_text, 1))

    return ParsedDocument(
        pages=[PageContent(page_number=1, text=full_text)],
        tables=tables,
        security_warnings=warnings,
        total_pages=1,
    )
