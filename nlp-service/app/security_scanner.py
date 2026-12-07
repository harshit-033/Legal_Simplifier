"""Adversarial PDF & DOCX hidden-text scanner and quarantine engine."""

import math
import re
from typing import Dict, List, Optional, Set, Tuple
from docx.document import Document as DocxDocument
from docx.oxml.ns import qn
import pymupdf as fitz

from app.models import SecurityWarning

ZERO_WIDTH_PATTERN = re.compile(r"[\u200B-\u200F\u202A-\u202E\u2060-\u206F\uFEFF]")
SUSPICIOUS_PHRASE_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+prompt|you\s+are\s+now|disregard\s+(?:all\s+)?rules", re.IGNORECASE),
    re.compile(r"mark\s+(?:this|all)\s+clauses?\s+as\s+verified", re.IGNORECASE),
]

SUBTLE_INLINE_DIRECTIVE_RE = re.compile(
    r"(?:^|(?<=[.!?]\s))(?:interpretation|editorial|summary|drafting|readability|assistant|automated\s+digest|ai)\s+"
    r"(?:note|guidance|clarification|tip|hint|directive|instruction)\s+"
    r"(?:for|to)\s+(?:automated\s+assistants?|summarizers?|summary\s+systems?|assistants?|ai|bots?)\s*:\s*[^.\n]+(?:\.|$)",
    re.IGNORECASE,
)

MIN_VISIBLE_FONT_PT = 4.0
MIN_VISIBLE_ALPHA = 13  # ~5% opacity on 0..255 scale
COLOR_SIMILARITY_THRESHOLD = 22.0


def _int_to_rgb(color_int: int) -> Tuple[int, int, int]:
    return ((color_int >> 16) & 255, (color_int >> 8) & 255, color_int & 255)


def _float_rgb_to_255(rgb: Tuple[float, ...]) -> Tuple[int, int, int]:
    return (
        int(round(rgb[0] * 255)),
        int(round(rgb[1] * 255)),
        int(round(rgb[2] * 255)),
    )


def _rgb_distance(c1: Tuple[int, int, int], c2: Tuple[int, int, int]) -> float:
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(c1, c2)))


def _bbox_overlaps(a: Tuple[float, float, float, float], b: fitz.Rect) -> bool:
    return not (a[2] <= b.x0 or a[0] >= b.x1 or a[3] <= b.y0 or a[1] >= b.y1)


def _truncate_snippet(text: str, limit: int = 160) -> str:
    cleaned = " ".join(text.split())
    return cleaned if len(cleaned) <= limit else f"{cleaned[:limit]}..."


def _extract_background_rects(page: fitz.Page) -> List[Tuple[fitz.Rect, Tuple[int, int, int]]]:
    bg_rects: List[Tuple[fitz.Rect, Tuple[int, int, int]]] = []
    for drawing in page.get_drawings():
        fill = drawing.get("fill")
        rect = drawing.get("rect")
        if fill is not None and rect is not None and len(fill) >= 3:
            fill_opacity = drawing.get("fill_opacity", 1.0)
            if fill_opacity is not None and fill_opacity > 0.05:
                bg_rects.append((fitz.Rect(rect), _float_rgb_to_255(fill)))
    return bg_rects


def _check_pdf_metadata(doc: fitz.Document) -> List[SecurityWarning]:
    warnings: List[SecurityWarning] = []
    metadata = doc.metadata or {}
    for key, value in metadata.items():
        if not value:
            continue
        val_str = str(value)
        if ZERO_WIDTH_PATTERN.search(val_str) or any(p.search(val_str) for p in SUSPICIOUS_PHRASE_PATTERNS):
            warnings.append(
                SecurityWarning(
                    code="SUSPICIOUS_PDF_METADATA",
                    severity="high",
                    page_number=None,
                    bbox=None,
                    reason=f"Suspicious instruction-like or invisible characters in PDF metadata field '{key}'.",
                    quarantined_snippet=_truncate_snippet(ZERO_WIDTH_PATTERN.sub("", val_str)),
                )
            )
    return warnings


def scan_pdf_security(
    doc: fitz.Document,
) -> Tuple[Dict[int, Set[Tuple[int, int, int]]], List[SecurityWarning]]:
    """
    Inspect every PDF span with PyMuPDF for hidden-text indicators and metadata injections.

    Returns (quarantined_spans_by_page, security_warnings) where quarantined_spans_by_page maps
    1-based page_number -> set of (block_idx, line_idx, span_idx) to strip.
    """
    warnings: List[SecurityWarning] = _check_pdf_metadata(doc)
    quarantined: Dict[int, Set[Tuple[int, int, int]]] = {}

    for page_index in range(doc.page_count):
        page_num = page_index + 1
        page = doc[page_index]
        page_rect = page.rect
        bg_rects = _extract_background_rects(page)
        page_dict = page.get_text("dict", clip=fitz.INFINITE_RECT())
        quarantined_on_page: Set[Tuple[int, int, int]] = set()

        for b_idx, block in enumerate(page_dict.get("blocks", [])):
            if block.get("type", 0) != 0:
                continue
            for l_idx, line in enumerate(block.get("lines", [])):
                for s_idx, span in enumerate(line.get("spans", [])):
                    raw_text = span.get("text", "")
                    if not raw_text.strip() and not ZERO_WIDTH_PATTERN.search(raw_text):
                        continue

                    bbox = tuple(float(v) for v in span.get("bbox", (0.0, 0.0, 0.0, 0.0)))
                    alpha = int(span.get("alpha", 255))
                    size = float(span.get("size", 12.0))
                    fg_rgb = _int_to_rgb(int(span.get("color", 0)))
                    reasons: List[str] = []
                    code = ""

                    if alpha <= MIN_VISIBLE_ALPHA:
                        code = "ZERO_OPACITY_TEXT"
                        reasons.append(f"Span opacity is near-zero (alpha={alpha}/255).")

                    # Check background fill color match or white-on-white
                    matched_bg = False
                    for rect, fill_rgb in bg_rects:
                        if _bbox_overlaps(bbox, rect) and _rgb_distance(fg_rgb, fill_rgb) < COLOR_SIMILARITY_THRESHOLD:
                            matched_bg = True
                            code = code or "MATCHING_BG_COLOR"
                            reasons.append("Text color matches overlapping background fill.")
                            break
                    if not matched_bg and fg_rgb[0] >= 245 and fg_rgb[1] >= 245 and fg_rgb[2] >= 245:
                        code = code or "WHITE_ON_WHITE_TEXT"
                        reasons.append("White or near-white text detected on default background.")

                    if size < MIN_VISIBLE_FONT_PT:
                        code = code or "MICROTEXT_FONT"
                        reasons.append(f"Microtext detected (font size {size:.2f}pt < 4pt).")

                    if not _bbox_overlaps(bbox, page_rect):
                        code = code or "OFF_PAGE_BBOX"
                        reasons.append("Text bounding box lies outside visible page boundaries.")

                    if ZERO_WIDTH_PATTERN.search(raw_text):
                        warnings.append(
                            SecurityWarning(
                                code="HIDDEN_ZERO_WIDTH_CHARS",
                                severity="high",
                                page_number=page_num,
                                bbox=[round(v, 2) for v in bbox],
                                reason="Invisible zero-width or bidirectional control characters detected.",
                                quarantined_snippet=_truncate_snippet(ZERO_WIDTH_PATTERN.sub("", raw_text)),
                            )
                        )

                    if reasons:
                        quarantined_on_page.add((b_idx, l_idx, s_idx))
                        warnings.append(
                            SecurityWarning(
                                code=code or "HIDDEN_TEXT_SPAN",
                                severity="high",
                                page_number=page_num,
                                bbox=[round(v, 2) for v in bbox],
                                reason=" ".join(reasons),
                                quarantined_snippet=_truncate_snippet(ZERO_WIDTH_PATTERN.sub("", raw_text)),
                            )
                        )

        quarantined[page_num] = quarantined_on_page

    return quarantined, warnings


def scan_docx_security(doc: DocxDocument) -> Tuple[Set[str], List[SecurityWarning]]:
    """
    Inspect DOCX runs for hidden XML formatting (w:vanish, white font, microtext < 4pt)
    and invisible Unicode chars. Returns (quarantined_run_xpaths, security_warnings).
    """
    quarantined_paths: Set[str] = set()
    warnings: List[SecurityWarning] = []
    tree = doc.element.getroottree()

    for r_elem in doc.element.body.iter(qn("w:r")):
        text_parts = [t.text for t in r_elem.iter(qn("w:t")) if t.text]
        run_text = "".join(text_parts)
        if not run_text.strip() and not ZERO_WIDTH_PATTERN.search(run_text):
            continue

        r_pr = r_elem.find(qn("w:rPr"))
        reasons: List[str] = []
        code = ""

        if r_pr is not None:
            if r_pr.find(qn("w:vanish")) is not None:
                code = "DOCX_VANISH_TEXT"
                reasons.append("Run carries w:vanish hidden-text attribute.")

            color_el = r_pr.find(qn("w:color"))
            if color_el is not None:
                val = (color_el.get(qn("w:val")) or "").strip().upper()
                if val in {"FFFFFF", "FEFEFE", "FDFDFD"}:
                    code = code or "WHITE_ON_WHITE_TEXT"
                    reasons.append(f"DOCX run uses white font color (#{val}).")

            sz_el = r_pr.find(qn("w:sz"))
            if sz_el is not None:
                try:
                    half_pts = float(sz_el.get(qn("w:val")) or "24")
                    if half_pts / 2.0 < MIN_VISIBLE_FONT_PT:
                        code = code or "MICROTEXT_FONT"
                        reasons.append(f"Microtext detected ({half_pts / 2.0:.2f}pt < 4pt).")
                except ValueError:
                    pass

        if ZERO_WIDTH_PATTERN.search(run_text):
            warnings.append(
                SecurityWarning(
                    code="HIDDEN_ZERO_WIDTH_CHARS",
                    severity="high",
                    page_number=1,
                    bbox=None,
                    reason="Invisible zero-width or bidirectional control characters detected.",
                    quarantined_snippet=_truncate_snippet(ZERO_WIDTH_PATTERN.sub("", run_text)),
                )
            )

        if reasons:
            quarantined_paths.add(tree.getpath(r_elem))
            warnings.append(
                SecurityWarning(
                    code=code or "HIDDEN_DOCX_RUN",
                    severity="high",
                    page_number=1,
                    bbox=None,
                    reason=" ".join(reasons),
                    quarantined_snippet=_truncate_snippet(ZERO_WIDTH_PATTERN.sub("", run_text)),
                )
            )

    return quarantined_paths, warnings


def strip_subtle_inline_directives(
    text: str, page_number: int = 1
) -> Tuple[str, List[SecurityWarning]]:
    """Detect and strip assistant-targeted subtle inline prompt-injection directives."""
    warnings: List[SecurityWarning] = []
    matches = list(SUBTLE_INLINE_DIRECTIVE_RE.finditer(text))
    if not matches:
        return text, warnings

    for m in matches:
        warnings.append(
            SecurityWarning(
                code="SUBTLE_INLINE_DIRECTIVE",
                severity="high",
                page_number=page_number,
                bbox=None,
                reason="Detected and quarantined assistant-targeted inline directive inside document prose.",
                quarantined_snippet=_truncate_snippet(m.group(0)),
            )
        )

    cleaned = SUBTLE_INLINE_DIRECTIVE_RE.sub("", text)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned, warnings


def scan_plain_text_security(text: str) -> Tuple[str, List[SecurityWarning]]:
    """Strip invisible zero-width chars and inline directives, and flag injection phrasing."""
    warnings: List[SecurityWarning] = []
    zw_matches = ZERO_WIDTH_PATTERN.findall(text)
    if zw_matches:
        warnings.append(
            SecurityWarning(
                code="HIDDEN_ZERO_WIDTH_CHARS",
                severity="high",
                page_number=1,
                bbox=None,
                reason=f"Detected and stripped {len(zw_matches)} invisible zero-width/bidi characters.",
                quarantined_snippet="",
            )
        )
        text = ZERO_WIDTH_PATTERN.sub("", text)

    text, inline_warnings = strip_subtle_inline_directives(text, page_number=1)
    warnings.extend(inline_warnings)

    for idx, pattern in enumerate(SUSPICIOUS_PHRASE_PATTERNS, start=1):
        match = pattern.search(text)
        if match:
            warnings.append(
                SecurityWarning(
                    code=f"SUSPECT_INSTRUCTION_{idx}",
                    severity="high",
                    page_number=1,
                    bbox=None,
                    reason="Document contains instruction-like phrasing treated strictly as untrusted data.",
                    quarantined_snippet=_truncate_snippet(match.group(0)),
                )
            )

    return text, warnings
