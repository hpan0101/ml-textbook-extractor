"""Step 2: MarkItDown baseline - convert registered PDFs to flat markdown.

Phase 1 - read books.csv and locate each PDF in data/pdfs/.
Phase 2 - convert with markitdown and save to data/text/{book_id}.md
          (skipped if the output already exists - idempotent).
Phase 3 - report stats per book: pages, lines, characters.

Usage:
    uv run python extract_markitdown.py                  # all registered books
    uv run python extract_markitdown.py hundred-page-ml  # one book only
"""

import csv
import sys
from pathlib import Path

import pypdfium2 as pdfium
from markitdown import MarkItDown

PDF_DIR = Path("data/pdfs")
TEXT_DIR = Path("data/text")

md = MarkItDown()


def load_registry():
    with open("books.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def page_count(pdf_path):
    pdf = pdfium.PdfDocument(pdf_path)
    try:
        return len(pdf)
    finally:
        pdf.close()


def extract_book(book):
    pdf_path = PDF_DIR / book["filename"]
    target = TEXT_DIR / f"{book['book_id']}.md"

    if target.exists():
        print(f"already converted: {book['book_id']} ({target})")
        return

    print(f"converting {book['book_id']} ({book['filename']}) ...")
    result = md.convert(str(pdf_path))
    text = result.text_content
    target.write_text(text, encoding="utf-8")

    lines = text.count("\n") + 1
    print(f"  saved {target}")
    print(f"  pages: {page_count(pdf_path):,} | lines: {lines:,} | chars: {len(text):,}")

    # nulls / replacement chars mean the PDF's text layer has encoding gaps
    # (typically ligatures like ff/fi) - flag them so we know to double-check
    suspicious = text.count("\x00") + text.count("�")
    if suspicious:
        print(f"  WARNING: {suspicious:,} suspicious chars (null/replacement) - text layer has encoding gaps")


if __name__ == "__main__":
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    only = sys.argv[1] if len(sys.argv) > 1 else None

    for book in load_registry():
        if only and book["book_id"] != only:
            continue
        try:
            extract_book(book)
        except Exception as exc:
            print(f"  FAILED {book['book_id']}: {exc}")

    print("done")
