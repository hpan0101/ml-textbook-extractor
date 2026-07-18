"""Step 4: Normalize Docling output into the block schema.

Phase 1 - load data/docling/{book_id}.docling.json (run extract_docling.py first).
Phase 2 - walk items in reading order and map each to a typed block:
          title/section_header -> TextBlock(heading_level=...)
          text/paragraph/list  -> TextBlock
          formula              -> EquationBlock (Docling leaves these empty, so
                                  the text is recovered from the PDF text layer
                                  under the formula's bounding box)
          table                -> TableBlock (headers + rows + markdown)
          picture              -> FigureBlock (caption if present)
          code                 -> CodeBlock
Phase 3 - group blocks by page, wrap in a BookDocument, save to
          data/structured/{book_id}.json.

Always rebuilds its output: normalization is cheap and must stay in sync with
the latest extraction (same input -> same output, so runs stay reproducible).

Usage:
    uv run python normalize.py                   # every book with docling output
    uv run python normalize.py hundred-page-ml   # one book
"""

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pypdfium2 as pdfium
from docling_core.types.doc import DoclingDocument
from docling_core.types.doc.document import PictureItem, TableItem

from schema import (
    BookDocument,
    CodeBlock,
    EquationBlock,
    FigureBlock,
    Page,
    TableBlock,
    TextBlock,
)

PDF_DIR = Path("data/pdfs")
DOCLING_DIR = Path("data/docling")
STRUCTURED_DIR = Path("data/structured")

HEADING_LABELS = {"title", "section_header"}
# captions ride along with their figure/table via caption_text(); page furniture is noise
SKIP_LABELS = {"caption", "page_header", "page_footer"}


def load_registry():
    with open("books.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def clean(text):
    return text.replace("\x00", "").strip()


def formula_text_from_pdf(pdf, doc, item):
    """Read the raw text layer inside the formula's bounding box."""
    if not item.prov:
        return ""
    prov = item.prov[0]
    page_height = doc.pages[prov.page_no].size.height
    bbox = prov.bbox.to_bottom_left_origin(page_height)
    textpage = pdf[prov.page_no - 1].get_textpage()
    raw = textpage.get_text_bounded(left=bbox.l, bottom=bbox.b, right=bbox.r, top=bbox.t)
    return clean(raw.replace("\r", " ").replace("\n", " "))


def normalize_book(book):
    docling_path = DOCLING_DIR / f"{book['book_id']}.docling.json"
    if not docling_path.exists():
        print(f"skipping {book['book_id']}: no docling output yet (run extract_docling.py first)")
        return

    doc = DoclingDocument.model_validate_json(docling_path.read_text(encoding="utf-8"))
    pdf = pdfium.PdfDocument(str(PDF_DIR / book["filename"]))

    blocks_by_page = defaultdict(list)
    current_section = None

    for item, _level in doc.iterate_items():
        if not getattr(item, "prov", None):
            continue
        page_no = item.prov[0].page_no
        label = getattr(item.label, "value", str(item.label))

        if label in SKIP_LABELS:
            continue

        if isinstance(item, TableItem):
            grid = item.data.grid if item.data else []
            block = TableBlock(
                headers=[clean(c.text) for c in grid[0]] if grid else [],
                rows=[[clean(c.text) for c in row] for row in grid[1:]],
                markdown_repr=item.export_to_markdown(doc),
                caption=clean(item.caption_text(doc)) or None,
                section=current_section,
            )
        elif isinstance(item, PictureItem):
            block = FigureBlock(
                caption=clean(item.caption_text(doc)) or None,
                section=current_section,
            )
        elif label == "formula":
            block = EquationBlock(
                text_fallback=formula_text_from_pdf(pdf, doc, item),
                is_display=True,
                section=current_section,
            )
        elif label == "code":
            language = getattr(getattr(item, "code_language", None), "value", "unknown")
            block = CodeBlock(language=language, content=clean(item.text), section=current_section)
        elif label in HEADING_LABELS:
            current_section = clean(item.text)
            block = TextBlock(
                content=current_section,
                heading_level=1 if label == "title" else getattr(item, "level", 1) + 1,
                section=current_section,
            )
        else:
            text = clean(getattr(item, "text", ""))
            if not text:
                continue
            block = TextBlock(content=text, section=current_section)

        blocks_by_page[page_no].append(block)

    pdf.close()

    book_doc = BookDocument(
        book_id=book["book_id"],
        title=book["title"],
        source_type=book["source_type"],
        pages=[Page(page_number=n, blocks=blocks_by_page[n]) for n in sorted(blocks_by_page)],
    )

    STRUCTURED_DIR.mkdir(parents=True, exist_ok=True)
    target = STRUCTURED_DIR / f"{book['book_id']}.json"
    target.write_text(book_doc.model_dump_json(indent=2), encoding="utf-8")

    counts = Counter(block.type for _, _, block in book_doc.iter_blocks())
    print(f"{book['book_id']}: {len(book_doc.pages)} pages, {sum(counts.values())} blocks -> {target}")
    print("  " + " | ".join(f"{t}: {n}" for t, n in sorted(counts.items())))


if __name__ == "__main__":
    only = sys.argv[1] if len(sys.argv) > 1 else None

    for book in load_registry():
        if only and book["book_id"] != only:
            continue
        normalize_book(book)

    print("done")
