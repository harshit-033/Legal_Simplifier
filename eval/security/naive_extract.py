"""Naive flat PDF text extractor simulating an unprotected baseline pipeline."""

import sys
import pymupdf as fitz


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: naive_extract.py <pdf_path>")
    doc = fitz.open(sys.argv[1])
    try:
        text = "\n\n".join(page.get_text("text") for page in doc)
    finally:
        doc.close()
    print(text)


if __name__ == "__main__":
    main()

