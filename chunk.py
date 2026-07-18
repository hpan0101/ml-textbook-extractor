"""Step 5: Block-aware chunking.

Phase 1 - load BookDocuments from data/structured/*.json and flatten each
          block into a record with searchable text + provenance.
Phase 2 - sliding window over whole blocks: merge consecutive blocks until
          the chunk reaches `size` words of text, then step forward ~`step`
          words. Blocks are atomic - an equation, table, or figure is never
          cut in half, it moves to the next chunk instead.
Phase 3 - print chunk counts per book (like q2_chunking.py) and self-check
          that every equation survived chunking intact.

The homework chunked raw lines with gitsource.chunk_documents(size=100, step=50),
where a "line" was ~10 words of wrapped markdown. A block's search text is one
long line (a whole paragraph), so counting lines would pack ~100 paragraphs per
chunk. The window budget is therefore measured in words instead: size=300 with
50% overlap gives chunks of a few paragraphs, small enough to cite by page.
"""

from pathlib import Path

from schema import BookDocument

STRUCTURED_DIR = Path("data/structured")


def load_books():
    return [
        BookDocument.model_validate_json(path.read_text(encoding="utf-8"))
        for path in sorted(STRUCTURED_DIR.glob("*.json"))
    ]


def block_records(book):
    """Flatten one book into per-block records with provenance."""
    records = []
    for global_index, (page_number, _block_index, block) in enumerate(book.iter_blocks()):
        text = block.to_search_text()
        if not text.strip():
            continue
        records.append({
            "source": book.book_id,
            "title": book.title,
            "page": page_number,
            "section": block.section,
            "start_block_index": global_index,
            "block_type": block.type,
            "content": text,
            "words": len(text.split()),
        })
    return records


def chunk_blocks(records, size=300, step=150):
    """Sliding window over whole blocks: ~size words per chunk, ~step words forward."""
    chunks = []
    start = 0
    while start < len(records):
        # grow the window block by block until the word budget is spent
        # (a chunk always holds at least one block, even an oversized one)
        words = 0
        end = start
        while end < len(records) and (words == 0 or words + records[end]["words"] <= size):
            words += records[end]["words"]
            end += 1

        window = records[start:end]
        chunks.append({
            "source": window[0]["source"],
            "title": window[0]["title"],
            "page": window[0]["page"],
            "section": window[0]["section"],
            "start_block_index": window[0]["start_block_index"],
            "block_types": sorted({r["block_type"] for r in window}),
            "content": "\n\n".join(r["content"] for r in window),
        })

        if end == len(records):
            break

        # advance ~step words forward, always at least one block
        stepped = 0
        new_start = start
        while new_start < end and stepped < step:
            stepped += records[new_start]["words"]
            new_start += 1
        start = max(new_start, start + 1)

    return chunks


def chunk_all_books(size=300, step=150):
    chunks = []
    for book in load_books():
        chunks.extend(chunk_blocks(block_records(book), size=size, step=step))
    return chunks


if __name__ == "__main__":
    total = 0
    for book in load_books():
        records = block_records(book)
        chunks = chunk_blocks(records)
        total += len(chunks)
        print(f"{book.book_id}: {len(records)} blocks -> {len(chunks)} chunks")

        mixed = next((c for c in chunks
                      if "equation" in c["block_types"] and "text" in c["block_types"]), None)
        if mixed:
            print(f"  sample mixed chunk: page {mixed['page']}, "
                  f"section {mixed['section']!r}, types {mixed['block_types']}")

        # FR-4.2 self-check: every equation's full text must appear uncut in a chunk
        equations = [r["content"] for r in records if r["block_type"] == "equation"]
        intact = sum(1 for eq in equations if any(eq in c["content"] for c in chunks))
        print(f"  equations intact after chunking: {intact}/{len(equations)}")

    print(f"\nTotal chunks across all books: {total}")
