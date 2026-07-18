"""Step 6: Build the minsearch index over block-aware chunks.

Phase 1 - chunk both books (chunk.py) and flatten each chunk for indexing:
          minsearch keyword filters compare scalar values, so the
          block_types list becomes has_equation/has_table/... flags.
Phase 2 - fit a minsearch Index: full-text search on content + section,
          keyword filtering on book and block-type flags.
Phase 3 - report how many chunks were indexed (like q3_indexing.py).
"""

from minsearch import Index

from chunk import chunk_all_books

BLOCK_TYPE_FLAGS = ("equation", "table", "figure", "code")


def prepare_for_indexing(chunks):
    """Make chunks filterable: scalar keyword flags + no None text fields."""
    docs = []
    for chunk in chunks:
        doc = dict(chunk)
        doc["section"] = chunk["section"] or ""
        for block_type in BLOCK_TYPE_FLAGS:
            doc[f"has_{block_type}"] = "true" if block_type in chunk["block_types"] else "false"
        docs.append(doc)
    return docs


def build_index():
    documents = prepare_for_indexing(chunk_all_books())

    index = Index(
        text_fields=["content", "section"],
        keyword_fields=["source"] + [f"has_{t}" for t in BLOCK_TYPE_FLAGS],
    )
    index.fit(documents)

    return index, documents


if __name__ == "__main__":
    index, documents = build_index()
    print(f"chunks indexed: {len(documents)}")
    for flag in BLOCK_TYPE_FLAGS:
        n = sum(1 for d in documents if d[f"has_{flag}"] == "true")
        print(f"  chunks containing a {flag}: {n}")
