"""Step 3: Docling structured extraction (layout, tables, formulas).

Phase 1 - read books.csv and pick the requested book.
Phase 2 - run Docling's layout pipeline with OCR OFF: both registered books
          are born-digital, so we read the embedded text layer directly.
          (OCR is the fallback for books whose text-layer probe fails.)
Phase 3 - export to data/docling/: lossless DoclingDocument JSON + a
          markdown preview for side-by-side comparison with Step 2 output.
Phase 4 - report stats: item counts by type, plus the same null-byte
          quality check we ran on the markitdown baseline.

Usage:
    uv run python extract_docling.py                              # default: hundred-page-ml, first 20 pages
    uv run python extract_docling.py hundred-page-ml --max-pages 40
    uv run python extract_docling.py mle-burkov --max-pages 0     # 0 = all pages (slow!)
"""

import argparse
import csv
import json
import sys
from pathlib import Path

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption

PDF_DIR = Path("data/pdfs")
OUT_DIR = Path("data/docling")


def load_registry():
    with open("books.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def build_converter():
    options = PdfPipelineOptions()
    options.do_ocr = False              # born-digital books: trust the text layer
    options.do_table_structure = True   # recover real table structure
    return DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
    )


def extract_book(book, max_pages, force=False):
    pdf_path = PDF_DIR / book["filename"]
    json_target = OUT_DIR / f"{book['book_id']}.docling.json"
    md_target = OUT_DIR / f"{book['book_id']}.docling.md"

    if json_target.exists() and not force:
        print(f"already extracted: {book['book_id']} ({json_target}) - use --force to redo")
        return

    page_range = (1, max_pages) if max_pages > 0 else (1, sys.maxsize)
    print(f"extracting {book['book_id']} with Docling (OCR off, pages {page_range[0]}-"
          f"{'end' if max_pages == 0 else page_range[1]}) ...")

    converter = build_converter()
    result = converter.convert(str(pdf_path), page_range=page_range)
    doc = result.document

    json_target.write_text(
        json.dumps(doc.export_to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    markdown = doc.export_to_markdown()
    md_target.write_text(markdown, encoding="utf-8")

    print(f"  saved {json_target}")
    print(f"  saved {md_target}")
    print(f"  items: {len(doc.texts)} texts | {len(doc.tables)} tables | {len(doc.pictures)} pictures")

    formulas = sum(1 for t in doc.texts if t.label == "formula")
    print(f"  formula items: {formulas}")

    suspicious = markdown.count("\x00") + markdown.count("�")
    print(f"  quality: {suspicious} suspicious chars (null/replacement) in markdown preview")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Docling structured extraction")
    parser.add_argument("book_id", nargs="?", default="hundred-page-ml")
    parser.add_argument("--max-pages", type=int, default=20,
                        help="process only the first N pages (0 = all pages)")
    parser.add_argument("--force", action="store_true",
                        help="re-extract even if output already exists")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    books = [b for b in load_registry() if b["book_id"] == args.book_id]
    if not books:
        raise SystemExit(f"book_id {args.book_id!r} not found in books.csv")

    try:
        extract_book(books[0], args.max_pages, force=args.force)
    except Exception as exc:
        print(f"  FAILED {args.book_id}: {exc}")
        raise

    print("done")
