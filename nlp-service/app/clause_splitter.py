"""Hierarchical legal clause segmentation and cross-reference extraction."""

import re
from typing import List, Optional, Tuple

from app.models import ClauseItem
from app.parser import PageContent

HIERARCHICAL_HEADER_RE = re.compile(
    r"^(?:"
    r"(?:Clause|Section|Article)\s+\d+(?:\.\d+)*(?:\([a-z0-9]+\))*"
    r"|\d+(?:\.\d+)+\.?"
    r"|\d+\."
    r"|\([a-z]{1,3}\)"
    r"|\([ivxlcdm]+\)"
    r")(?=\s|$)",
    re.IGNORECASE,
)

CROSS_REF_PATTERNS = [
    re.compile(
        r"(?:subject\s+to|under|pursuant\s+to|in\s+accordance\s+with|as\s+defined\s+in|defined\s+in|refer\s+to|set\s+forth\s+in)\s+"
        r"((?:Clause|Section|Article|Schedule|Annexure)\s+[A-Za-z0-9.()]+|\d+(?:\.\d+)+(?:\([a-z0-9]+\))*)",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b((?:Clause|Section|Article)\s+\d+(?:\.\d+)*(?:\([a-z0-9]+\))*)",
        re.IGNORECASE,
    ),
]

MAX_TOS_CHUNK_CHARS = 1000


def extract_cross_references(text: str) -> List[str]:
    """Extract normalized internal legal cross-references from a clause."""
    found: List[str] = []
    seen: set[str] = set()
    for pattern in CROSS_REF_PATTERNS:
        for match in pattern.finditer(text):
            ref = " ".join(match.group(1).split()).rstrip(".,;:")
            norm = ref.lower()
            if ref and norm not in seen:
                seen.add(norm)
                found.append(ref)
    return found


def _is_markdown_table(block: str) -> bool:
    lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
    return len(lines) >= 2 and lines[0].startswith("|") and lines[1].startswith("|")


def _extract_clause_marker(block: str) -> Optional[str]:
    first_line = block.splitlines()[0].strip() if block.splitlines() else ""
    match = HIERARCHICAL_HEADER_RE.match(first_line)
    return match.group(0).strip() if match else None


def _split_block_on_subclauses(block: str) -> List[str]:
    """Split a multi-line block whenever an internal line starts with a new hierarchical header."""
    lines = block.splitlines()
    if len(lines) <= 1 or _is_markdown_table(block):
        return [block]

    chunks: List[List[str]] = []
    current: List[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if current and HIERARCHICAL_HEADER_RE.match(stripped):
            chunks.append(current)
            current = [stripped]
        else:
            current.append(stripped)
    if current:
        chunks.append(current)
    return ["\n".join(c) for c in chunks]


def split_clauses(pages: List[PageContent]) -> Tuple[str, List[ClauseItem]]:
    """
    Segment parsed pages into hierarchical clauses (or bounded paragraph chunks for unnumbered ToS)
    with page_number, char_start, char_end, and cross_references.
    """
    # Build page-annotated raw blocks while preserving page offsets
    page_blocks: List[Tuple[int, str]] = []
    full_page_texts: List[str] = []

    for page in pages:
        if not page.text.strip():
            continue
        full_page_texts.append(page.text)
        raw_blocks = [b.strip() for b in re.split(r"\n\s*\n+", page.text) if b.strip()]
        for raw_block in raw_blocks:
            for sub_block in _split_block_on_subclauses(raw_block):
                page_blocks.append((page.page_number, sub_block))

    full_text = "\n\n".join(full_page_texts)
    if not page_blocks:
        return full_text, []

    numbered_count = sum(1 for _, blk in page_blocks if _extract_clause_marker(blk) is not None)
    use_hierarchical = numbered_count >= 2

    grouped_blocks: List[Tuple[int, Optional[str], str]] = []

    if use_hierarchical:
        for page_num, blk in page_blocks:
            if _is_markdown_table(blk) and grouped_blocks:
                prev_page, prev_heading, prev_text = grouped_blocks[-1]
                grouped_blocks[-1] = (prev_page, prev_heading, f"{prev_text}\n\n{blk}")
                continue
            marker = _extract_clause_marker(blk)
            first_line = blk.splitlines()[0].strip()
            heading = first_line if marker and len(first_line) <= 120 else marker
            grouped_blocks.append((page_num, heading, blk))
    else:
        # Unnumbered Terms of Service fallback: bounded paragraph chunks
        buf_page = page_blocks[0][0]
        buf_parts: List[str] = []
        buf_len = 0
        for page_num, blk in page_blocks:
            if _is_markdown_table(blk):
                if buf_parts:
                    grouped_blocks.append((buf_page, None, "\n\n".join(buf_parts)))
                    buf_parts = []
                    buf_len = 0
                grouped_blocks.append((page_num, None, blk))
                continue
            if buf_parts and buf_len + len(blk) + 2 > MAX_TOS_CHUNK_CHARS:
                grouped_blocks.append((buf_page, None, "\n\n".join(buf_parts)))
                buf_page = page_num
                buf_parts = [blk]
                buf_len = len(blk)
            else:
                if not buf_parts:
                    buf_page = page_num
                buf_parts.append(blk)
                buf_len += len(blk) + 2
        if buf_parts:
            grouped_blocks.append((buf_page, None, "\n\n".join(buf_parts)))

    clauses: List[ClauseItem] = []
    cursor = 0
    for idx, (page_num, heading, raw_text) in enumerate(grouped_blocks, start=1):
        start = full_text.find(raw_text, cursor)
        if start == -1:
            start = cursor
        end = start + len(raw_text)
        cursor = end

        clauses.append(
            ClauseItem(
                clause_id=f"CL-{idx}",
                heading=heading,
                raw_text=raw_text,
                redacted_text=raw_text,
                page_number=page_num,
                char_start=start,
                char_end=end,
                cross_references=extract_cross_references(raw_text),
            )
        )

    return full_text, clauses

