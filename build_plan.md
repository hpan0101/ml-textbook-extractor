# ML Textbook Extractor — Build Plan

The capstone extends the Week 1 homework pipeline with **Docling-based structured extraction**
for ML textbooks and a **block-based document schema** that preserves equations, figures, and
tables as first-class objects — not just flat markdown.

> **Revision note (2026-07-14):** both PDFs were probed with pdfminer and have good text
> layers — they are **born-digital, not scanned**. The plan below is reframed accordingly:
> Docling is the primary extractor because of its *structure* recovery (tables, formulas,
> layout, reading order), and OCR is kept as an auto-detected **fallback** path, off by default.

## Your Data (Confirmed)

Two ML textbooks (place copies in `data/pdfs/` for this repo):

| Book | Filename | Size | source_type | book_id |
|------|----------|------|-------------|---------|
| Machine Learning Engineering — Andriy Burkov | `Machine Learning Engineering (Andriy Burkov) (Z-Library).pdf` | ~48 MB | digital (verified) | `mle-burkov` |
| The Hundred-Page Machine Learning Book | `pdfcoffee.com_the-hundred-page-machine-learning-book-5-pdf-free.pdf` | ~7 MB | digital (verified) | `hundred-page-ml` |

Text-layer probe result (pdfminer, pages 6–10): Hundred-Page ML Book → 11,022 chars;
Burkov MLE → 4,622 chars. Both well above any "needs OCR" threshold.

Proposed `books.csv`:

```csv
title,filename,author,source_type,book_id
Machine Learning Engineering,Machine Learning Engineering (Andriy Burkov) (Z-Library).pdf,Andriy Burkov,digital,mle-burkov
The Hundred-Page Machine Learning Book,pdfcoffee.com_the-hundred-page-machine-learning-book-5-pdf-free.pdf,Andriy Burkov,digital,hundred-page-ml
```

Both books are equation/table-heavy, so they go through **Docling** for block-schema output
even though they are digital; `markitdown` remains a fast preview fallback only.

**Project root:** `Week1/capstone/ml-textbook-extractor/` with PDFs referenced from
`../ml_textbooks/` or copied into `data/pdfs/`.

```mermaid
flowchart LR
    PDFs[ML textbook PDFs] --> Ingest[Ingest and register]
    Ingest --> Probe{Has text layer?}
    Probe -->|yes - default| Docling[Docling structure pipeline - OCR off]
    Probe -->|no - fallback| DoclingOCR[Docling with OCR enabled]
    Docling --> Blocks[Block schema JSON]
    DoclingOCR --> Blocks
    Ingest -.quick preview.-> MarkItDown[MarkItDown flat markdown]
    Blocks --> Prepare[Prepare block documents]
    Prepare --> Chunk[Chunk by block type]
    Chunk --> Index[Build search index]
    Index --> Search[Search chunks]
    Search --> RAG[RAG answer]
```

---

## 1. Data Ingestion

| ID | Requirement |
|----|-------------|
| FR-1.1 | Accept two local ML textbook PDFs (your own files). |
| FR-1.2 | Read PDFs from `Week1/capstone/ml_textbooks/`; optionally mirror to `data/pdfs/` in the project. |
| FR-1.3 | Maintain a book registry (`books.csv`) with: title, filename, author, source_type (`digital` \| `scanned`), book_id. |
| FR-1.4 | Skip re-processing if structured output already exists (idempotent runs). |
| FR-1.5 | Probe each PDF's text layer at registration (e.g. < ~200 extractable chars over the first 10 pages ⇒ `scanned`); scanned books route through the Docling OCR fallback. Both current books are confirmed `digital`. |

## 2A. Text Extraction — Quick Preview (Homework Baseline)

| ID | Requirement |
|----|-------------|
| FR-2.1 | Convert PDFs to markdown using `markitdown` (like homework `convert_books.py`) as a fast preview/fallback. |
| FR-2.2 | Save flat markdown to `data/text/`. |
| FR-2.3 | Report extraction stats: line count, character count, page count. |
| FR-2.4 | Handle failures gracefully (log, continue with other books). |

## 2B. Structured Extraction — Docling

| ID | Requirement |
|----|-------------|
| FR-2B.1 | Use Docling as the **primary extractor for all books** — its value here is layout structure (tables, formulas, figures, reading order), not OCR. |
| FR-2B.2 | Run with **OCR off by default** (digital PDFs). OCR (EasyOCR/Tesseract via Docling) auto-enables only for books whose text-layer probe failed (FR-1.5). |
| FR-2B.3 | Run Docling's layout pipeline: page layout analysis, reading order, table structure recognition, formula detection, figure classification. |
| FR-2B.4 | Export each book to lossless JSON (DoclingDocument) and a human-readable Markdown view for inspection. |
| FR-2B.5 | Preserve page numbers and reading order so chunk provenance maps back to the physical book. |
| FR-2B.6 | Support a Granite-Docling VLM path as an optional upgrade for genuinely hard scans (not needed for the current books). |
| FR-2B.7 | Fall back to markitdown output only when Docling is unavailable. |
| FR-2B.8 | Support **page-range limiting** as a first-class CLI option (`--max-pages` / `--pages A-B`) so the 48 MB Burkov book never blocks iteration. |

**Why Docling for ML books:** naive extraction loses structure — formulas become garbled
text, tables collapse into lines, and figures lose captions. Docling recovers layout-aware
blocks that RAG can search and cite correctly, even on born-digital PDFs.

## 2C. Block-Based Document Schema

All extracted content — whether from Docling or markitdown — is normalized into a typed
block list per book.

### Block types

| Block type | Purpose | Key fields |
|------------|---------|-----------|
| `text` | Paragraphs, headings, lists | content, heading_level, section |
| `equation` | Inline or display math | latex, text_fallback, is_display |
| `figure` | Diagrams, plots, illustrations | caption, description, image_path, page |
| `table` | Structured numeric/tabular data | headers, rows, markdown_repr, caption |
| `code` | Pseudocode or Python examples | language, content |

### Schema requirements

| ID | Requirement |
|----|-------------|
| FR-2C.1 | Define Pydantic models: `TextBlock`, `EquationBlock`, `FigureBlock`, `TableBlock`, `CodeBlock`. |
| FR-2C.2 | Wrap blocks in a typed `Page` model (`page_number: int`, `blocks: list[Block]`) inside a `BookDocument` (`book_id`, `title`, `source_type`, `pages`). `Block` is a **discriminated union** on `type` so JSON round-trips cleanly. |
| FR-2C.3 | Each block carries provenance: book, page, block_index, section (chapter/heading if detected). |
| FR-2C.4 | Serialize to `data/structured/{book_id}.json` — one JSON file per book. |
| FR-2C.5 | Provide a `to_search_text()` method on each block returning plain text for indexing (equations use LaTeX + text fallback; figures use caption + description). |
| FR-2C.6 | Equations stored as LaTeX **when available**. Note: Docling emits LaTeX only with formula enrichment (`do_formula_enrichment=True`), which is slow on full textbooks — Week 1 default is the classic pipeline with `text_fallback` populated; enrichment is optional and best run on a page range. |
| FR-2C.7 | Tables stored as both structured rows (precise lookup) and markdown (LLM context). |
| FR-2C.8 | Figures store caption + auto-generated description (Docling figure classifier or manual alt text). |

### Example schema (illustrative)

```python
from typing import Annotated, Literal, Union
from pydantic import BaseModel, Field

class TextBlock(BaseModel):
    type: Literal["text"] = "text"
    content: str
    heading_level: int | None = None
    section: str | None = None

class EquationBlock(BaseModel):
    type: Literal["equation"] = "equation"
    latex: str | None = None
    text_fallback: str
    is_display: bool = False

class TableBlock(BaseModel):
    type: Literal["table"] = "table"
    headers: list[str]
    rows: list[list[str]]
    markdown_repr: str
    caption: str | None = None

class FigureBlock(BaseModel):
    type: Literal["figure"] = "figure"
    caption: str | None = None
    description: str
    image_path: str | None = None

class CodeBlock(BaseModel):
    type: Literal["code"] = "code"
    language: str = "python"
    content: str

Block = Annotated[
    Union[TextBlock, EquationBlock, TableBlock, FigureBlock, CodeBlock],
    Field(discriminator="type"),
]

class Page(BaseModel):
    page_number: int
    blocks: list[Block]

class BookDocument(BaseModel):
    book_id: str
    title: str
    source_type: Literal["digital", "scanned"]
    pages: list[Page]
```

## 3. Document Preparation

| ID | Requirement |
|----|-------------|
| FR-3.1 | Load structured JSON (preferred) or flat markdown (fallback). |
| FR-3.2 | Flatten blocks into indexable records: one record per block or merged text+equation groups. |
| FR-3.3 | Attach metadata: source, page, block_type, section. |
| FR-3.4 | Detect chapter/section headings from `TextBlock` with `heading_level`. |
| FR-3.5 | Keep equation and table blocks intact — do not split mid-formula or mid-table when chunking. |

## 4. Chunking for Retrieval

| ID | Requirement |
|----|-------------|
| FR-4.1 | Chunk at the block level first; merge adjacent text blocks up to a size limit. |
| FR-4.2 | Never split equation, table, or figure blocks across chunks. |
| FR-4.3 | Use `gitsource.chunk_documents` for text-heavy sequences; custom logic for mixed block types. |
| FR-4.4 | Configurable size and step (homework default: size=100 lines equivalent). |
| FR-4.5 | Tag each chunk with `block_types` present (e.g. `["text", "equation"]`) for filtered search. |
| FR-4.6 | Preserve provenance: source, page, section, start_block_index. |

## 5. Indexing and Search

| ID | Requirement |
|----|-------------|
| FR-5.1 | Build a `minsearch.Index` over chunk content + `block_types` keyword field. |
| FR-5.2 | Support filtering: "only tables about loss functions", "equations mentioning gradient". |
| FR-5.3 | Return ranked results with book, page, section, block type, and preview. |
| FR-5.4 | Example queries: "gradient descent update rule", "confusion matrix table", "bias-variance figure". |

## 6. RAG Q&A (Study Assistant)

| ID | Requirement |
|----|-------------|
| FR-6.1 | Implement `search` → `build_prompt` → `llm` → `rag` (like homework `q5_rag.py`). |
| FR-6.2 | System instructions: ML study assistant; answer only from textbook context; cite book + page + block type. |
| FR-6.3 | Include equation LaTeX and table markdown in context when retrieved chunks contain them. |
| FR-6.4 | Return answer + token usage. |
| FR-6.5 | Capstone demo query: e.g. `rag("What is the bias-variance tradeoff?")` with cited sources. |

## 7. Structured RAG Output (Homework-Aligned, Optional)

| ID | Requirement |
|----|-------------|
| FR-7.1 | Pydantic `RAGResponse`: answer, found_answer, confidence, answer_type, followup_questions. |
| FR-7.2 | Extend with `sources: list[SourceCitation]` — book, page, block_type, snippet. |

## 8. Non-Functional Requirements

| ID | Requirement |
|----|-------------|
| NFR-1 | Reproducible: same query + same index → same chunks. |
| NFR-2 | Local-first: PDFs, JSON blocks, and extracted images stay on your machine. |
| NFR-3 | Inspectable: open `data/structured/*.json` and markdown exports to verify extraction quality. |
| NFR-4 | Modular: extract, normalize, chunk, index, rag each runnable independently. |
| NFR-5 | Graceful degradation: if extraction fails on a page, log it and continue; do not crash the pipeline. |

---

## Step-by-Step Build Plan (Not All at Once)

We will **not** execute everything in one go. Each step is a small, reviewable milestone.
After every step:

1. I build only that step's code
2. I explain what it does and how it connects to your Week 1 homework
3. You review the output (open files, run the script, ask questions)
4. You say **"next step"** when you're ready to continue

This mirrors how the homework itself is structured (Q1 → Q2 → Q3 → …).

```mermaid
flowchart TD
    S0[Step 0: Scaffold] --> S1[Step 1: Block schema]
    S1 --> S2[Step 2: MarkItDown baseline]
    S2 --> S3[Step 3: Docling demo]
    S3 --> S4[Step 4: Normalize to JSON]
    S4 --> S5[Step 5: Chunk]
    S5 --> S6[Step 6: Index and search]
    S6 --> S7[Step 7: RAG]
    S7 --> S8[Step 8: Structured RAG - optional]
```

### Step 0 — Project scaffold (~10 min)

*What you learn:* how a capstone repo is organized.

- Create `Week1/capstone/ml-textbook-extractor/`
- Folders: `data/pdfs/`, `data/structured/`, `data/text/`
- `books.csv` pointing at your two PDFs in `../ml_textbooks/` (both `digital`)
- `pyproject.toml`, `.env.example`, README skeleton

**You verify:** folder structure makes sense; `books.csv` lists your two books.

### Step 1 — Block schema only (~15 min)

*What you learn:* why we model equations/tables as typed blocks, not flat text.

- Create `schema.py` with Pydantic models (`TextBlock`, `EquationBlock`, …, `Page`, `BookDocument`)
- A tiny `demo_schema.py` that constructs one fake page by hand

**You verify:** read `schema.py`; run demo; see JSON output.
No PDF processing yet — just the data model.

### Step 2 — MarkItDown baseline (~15 min)

*What you learn:* same as homework Q1 — quick text extraction.

- Create `extract_markitdown.py` (like `convert_books.py`)
- Run on one book first (Hundred-Page ML Book — smaller, faster)
- Save flat `.md` to `data/text/`

**You verify:** open the markdown; spot-check a chapter; note what equations/tables look like.
This gives you a baseline to compare against Docling later.

### Step 3 — Docling demo on one book (~20 min)

*What you learn:* how Docling recovers layout structure that markitdown flattens.

- Install `docling`
- Create `extract_docling.py` — OCR **off** (both books are digital); `--max-pages` option built in from the start
- Process the first N pages of one book; export raw Docling JSON + markdown preview

**You verify:** compare Docling output vs Step 2 markdown side by side.
We intentionally start with one book (and a page range) so you see the difference before scaling up.

### Step 4 — Normalize to block schema (~20 min)

*What you learn:* the bridge between Docling's output and our Pydantic models.

- Create `normalize.py` — map Docling elements → `BookDocument` blocks
- Run on both books; save `data/structured/{book_id}.json`

**You verify:** open JSON; find one equation block, one table block, one text block.

### Step 5 — Chunking (~15 min)

*What you learn:* same as homework Q2, but block-aware.

- Create `chunk.py` — prepare documents, sliding window, don't split equations/tables
- Print chunk counts per book (like `q2_chunking.py`)

**You verify:** inspect a few chunks; confirm equations stay whole.

### Step 6 — Index + search (~15 min)

*What you learn:* same as homework Q3/Q4.

- Create `index.py` and `search.py` with minsearch
- Run a search: "gradient descent learning rate"

**You verify:** top result shows correct book, page, preview.

### Step 7 — RAG (~20 min)

*What you learn:* same as homework Q5 — the full pipeline.

- Create `rag.py` with `search` → `build_prompt` → `llm` → `rag`
- Run one capstone demo query

**You verify:** answer is grounded in your books; note token usage.

### Step 8 — Structured output (optional)

*What you learn:* homework Q6 — Pydantic structured LLM responses.

- Add `RAGResponse` model with citations
- Compare token usage vs Step 7

### How we'll work together

| After each step | What happens |
|-----------------|--------------|
| I finish a step | Short explanation + what to run |
| You review | Open files, run script, ask questions |
| You're ready | Say "next step" or "go to Step 3" |
| Something's unclear | Ask anytime — we pause before continuing |

**Estimated total:** 8 steps across multiple sessions, not one marathon session.

---

## Suggested MVP for Week 1 Capstone

- Register 2 ML PDFs with verified `source_type` (both digital)
- Extract both books with Docling (OCR off, page-range option available)
- Normalize to block schema JSON (at minimum: text, equation, table)
- Chunk block-aware documents
- Build minsearch index
- RAG with one ML query + answer citing page/section
- Ship `README.md` describing requirements and setup

**Phase 2 (post-capstone):** figure descriptions, formula LaTeX enrichment / Granite-Docling
VLM, structured RAG with `SourceCitation`.

---

## README.md Draft

To be created at the project root (`Week1/capstone/ml-textbook-extractor/README.md`) in Step 0:

````markdown
# ML Textbook Extractor

A personal study tool that extracts structured content from machine learning
textbooks and answers questions using retrieval-augmented generation (RAG).

Built for Week 1 of the [AI Engineering Buildcamp](https://maven.com/alexey-grigorev/from-rag-to-agents): From RAG to Agents.

## Problem

ML textbooks are dense: equations, tables, figures, and code appear on almost
every page. Simple extractors flatten this structure — formulas become plain
text, tables collapse into lines, and figures lose their captions.

This project uses **Docling** to recover layout-aware structure, then stores
content in a **block-based schema** so search and RAG can treat equations,
tables, and figures as first-class objects. For scanned PDFs (none in the
current set — both books are born-digital), Docling's OCR path is available
as an automatic fallback.

## What It Does

1. **Ingest** — Register your ML textbook PDFs; probe each for a text layer.
2. **Extract** — Docling parses layout, tables, and formulas (OCR only if needed);
   markitdown provides a quick flat-markdown preview.
3. **Structure** — Normalize output into typed blocks: text, equation, figure, table, code.
4. **Chunk** — Split for RAG without breaking equations or tables mid-block.
5. **Search** — Find relevant passages by ML topic, block type, or book.
6. **Answer** — RAG pipeline answers study questions grounded in your books, with citations.

## Architecture

```
PDFs → Docling (layout + optional OCR) → Block Schema JSON → Chunk → Index → RAG
```

### Block types

| Type | Stored as | Used for |
|------|-----------|----------|
| `text` | Plain text + heading level | Definitions, explanations |
| `equation` | LaTeX (when enriched) + text fallback | Loss functions, update rules |
| `table` | Headers/rows + markdown | Metrics, hyperparameters |
| `figure` | Caption + description | Plots, diagrams |
| `code` | Language + source | Algorithm pseudocode |

## Project Structure

```
ml-textbook-extractor/
├── data/
│   ├── pdfs/              # Your ML textbook PDFs
│   ├── structured/        # Block schema JSON per book
│   ├── text/              # Flat markdown (preview/fallback)
│   └── images/            # Extracted figures (optional)
├── books.csv              # Book registry
├── extract_markitdown.py  # Flat markdown preview
├── extract_docling.py     # Docling structured extraction
├── schema.py              # Pydantic block models
├── normalize.py           # Docling output → block schema
├── chunk.py               # Block-aware chunking
├── index.py               # minsearch index
├── search.py              # Search with block-type filter
├── rag.py                 # search / build_prompt / llm / rag
├── .env.example
├── pyproject.toml
└── README.md
```

## Setup

### Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) package manager
- OpenAI API key (or compatible provider)

### Install

```bash
uv add docling "markitdown[pdf]" gitsource minsearch openai python-dotenv pydantic
```

Docling downloads its layout models on first run.

### Configure

```bash
cp .env.example .env
# Add your OPENAI_API_KEY
```

### Add your books

Register them in `books.csv`:

```csv
title,filename,author,source_type,book_id
Machine Learning Engineering,Machine Learning Engineering (Andriy Burkov) (Z-Library).pdf,Andriy Burkov,digital,mle-burkov
The Hundred-Page Machine Learning Book,pdfcoffee.com_the-hundred-page-machine-learning-book-5-pdf-free.pdf,Andriy Burkov,digital,hundred-page-ml
```

PDFs live in `Week1/capstone/ml_textbooks/` (already done).

### Run extraction

```bash
uv run python extract_docling.py            # full run
uv run python extract_docling.py --max-pages 30   # fast iteration
```

This produces `data/structured/{book_id}.json` for each book.

### Run RAG demo

```bash
uv run python rag.py
```

Example queries (tuned to your books):

```python
answer, usage = rag("What is model deployment in production?")       # Burkov — MLE
answer, usage = rag("Explain gradient descent and learning rate")    # Hundred-Page ML Book
answer, usage = rag("What is the bias-variance tradeoff?")           # either book
```

## Limitations (Week 1)

- Equation LaTeX requires Docling formula enrichment, which is slow on full
  books — Week 1 uses text fallback by default; enrichment is page-range only.
- Figure understanding is caption + description only (no vision QA yet).
- Granite-Docling VLM is optional; classic Docling pipeline is the default.
- Chunking tuned for study Q&A, not fine-grained citation-level precision.

## Roadmap

- Formula LaTeX enrichment / Granite-Docling VLM for equation-heavy pages
- Filter search by block type ("show me all loss-function equations")
- Structured RAG with `SourceCitation` (book, page, block type)
- Glossary mode for ML terms

## License

Personal learning project. Textbook PDFs are your own copies — do not
redistribute copyrighted material.
````

---

## How This Connects to Your Homework

| Homework step | Capstone equivalent |
|---------------|---------------------|
| [download_books.py](../homework/download_books.py) | Local ML PDF registry with text-layer probe |
| [convert_books.py](../homework/convert_books.py) | Docling extraction + markitdown preview |
| [q2_chunking.py](../homework/q2_chunking.py) | Block-aware chunking |
| [q3_indexing.py](../homework/q3_indexing.py) | Index with block-type metadata |
| [q5_rag.py](../homework/q5_rag.py) | ML study RAG with equation/table context |
| [q6_rag_structured.py](../homework/q6_rag_structured.py) | Structured answers + citations |

## Example User Stories

- *As a student*, I want Docling to preserve equations as typed blocks (LaTeX when
  available, text fallback otherwise), not flattened garbled text.
- *As a student*, I want tables extracted as structured rows so I can search
  "confusion matrix" and get the actual table.
- *As a student*, I want RAG answers to cite which book, page, and block type
  (equation vs text) the answer came from.
- *As a student*, I want to inspect `data/structured/*.json` and verify extraction
  quality before trusting RAG answers.
