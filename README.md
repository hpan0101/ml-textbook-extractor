# ML Textbook Extractor

A personal study tool that extracts structured content from machine learning
textbooks and answers questions using retrieval-augmented generation (RAG).

Built for Week 1 of the [AI Engineering Buildcamp](https://maven.com/alexey-grigorev/from-rag-to-agents): From RAG to Agents.

Full requirements and the step-by-step build plan live in
[build_plan.md](build_plan.md).

## Status

| Step | What | Done |
|------|------|------|
| 0 | Project scaffold (folders, registry, deps) | ✅ |
| 1 | Block schema (Pydantic models) | ✅ |
| 2 | MarkItDown baseline extraction | ✅ |
| 3 | Docling structured extraction demo | ✅ |
| 4 | Normalize to block schema JSON | ✅ |
| 5 | Block-aware chunking | ✅ |
| 6 | minsearch index + search | ✅ |
| 7 | RAG pipeline | ✅ |
| 8 | Structured RAG output (optional) | ✅ |

## Layout

```
ml-textbook-extractor/
├── data/
│   ├── pdfs/              # Your ML textbook PDFs (not committed)
│   ├── structured/        # Block schema JSON per book (Step 4 output)
│   └── text/              # Flat markdown previews (Step 2 output)
├── books.csv              # Book registry: title, filename, author, source_type, book_id
├── build_plan.md          # Requirements and step-by-step build plan
├── .env.example           # Copy to .env and add your OPENAI_API_KEY
└── pyproject.toml
```

## Setup

```bash
uv sync
cp .env.example .env   # then add your OPENAI_API_KEY
```

Place your textbook PDFs in `data/pdfs/` using the filenames listed in `books.csv`.

Both registered books are born-digital (verified with a text-layer probe), so
extraction runs Docling with OCR off by default.

Textbook PDFs are personal copies — never commit or redistribute them.
