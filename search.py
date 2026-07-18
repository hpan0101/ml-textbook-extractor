"""Step 6: Search the chunk index with optional block-type / book filters.

Phase 1 - build the index (index.py).
Phase 2 - run the query with minsearch keyword filters applied.
Phase 3 - print ranked results: book, page, section, block types, preview.

Usage:
    uv run python search.py "gradient descent learning rate"
    uv run python search.py "loss function" --only table
    uv run python search.py "gradient" --only equation --book hundred-page-ml
"""

import argparse
import sys

from index import build_index

# Windows consoles often default to cp1252, which cannot print Greek letters
# from equations - write UTF-8 and substitute anything the terminal rejects
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

index, documents = build_index()


def search(query, only=None, book=None, num_results=5):
    """Search chunks. `only` restricts to chunks containing that block type."""
    filter_dict = {}
    if only:
        filter_dict[f"has_{only}"] = "true"
    if book:
        filter_dict["source"] = book
    return index.search(query, filter_dict=filter_dict, num_results=num_results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Search the textbook chunk index")
    parser.add_argument("query")
    parser.add_argument("--only", choices=["equation", "table", "figure", "code"],
                        help="only chunks containing this block type")
    parser.add_argument("--book", help="restrict to one book_id from books.csv")
    parser.add_argument("-n", "--num-results", type=int, default=5)
    args = parser.parse_args()

    results = search(args.query, only=args.only, book=args.book,
                     num_results=args.num_results)

    filters = f" [only={args.only}]" if args.only else ""
    filters += f" [book={args.book}]" if args.book else ""
    print(f'Results for "{args.query}"{filters}:\n')

    for rank, r in enumerate(results, start=1):
        preview = " ".join(r["content"].split())[:110]
        print(f"{rank}. {r['source']} p.{r['page']} | {r['section']} | {r['block_types']}")
        print(f"   {preview}\n")
