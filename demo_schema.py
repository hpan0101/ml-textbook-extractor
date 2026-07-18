"""Step 1 demo: build one fake textbook page by hand and round-trip it.

Phase 1 - construct a Page with a heading, paragraph, equation, table, and figure.
Phase 2 - wrap it in a BookDocument and serialize to JSON (what data/structured/ will hold).
Phase 3 - load the JSON back and check every block gets its correct type again.
Phase 4 - show what each block looks like to the search index (to_search_text).
"""

from schema import (
    BookDocument,
    EquationBlock,
    FigureBlock,
    Page,
    TableBlock,
    TextBlock,
)

SECTION = "4.1 Gradient Descent"

page = Page(
    page_number=42,
    blocks=[
        TextBlock(content="Gradient Descent", heading_level=2, section=SECTION),
        TextBlock(
            content=(
                "Gradient descent minimizes the loss by repeatedly stepping "
                "in the direction of the negative gradient."
            ),
            section=SECTION,
        ),
        EquationBlock(
            latex=r"\theta \leftarrow \theta - \alpha \nabla_\theta J(\theta)",
            text_fallback="theta <- theta - alpha * gradient of J(theta)",
            is_display=True,
            section=SECTION,
        ),
        TableBlock(
            headers=["learning rate", "behaviour"],
            rows=[
                ["too small", "slow convergence"],
                ["too large", "divergence"],
            ],
            markdown_repr=(
                "| learning rate | behaviour |\n"
                "|---|---|\n"
                "| too small | slow convergence |\n"
                "| too large | divergence |"
            ),
            caption="Effect of the learning rate",
            section=SECTION,
        ),
        FigureBlock(
            caption="Figure 4.2: Loss surface with gradient descent steps",
            description="Bowl-shaped loss surface with arrows stepping toward the minimum.",
            section=SECTION,
        ),
    ],
)

book = BookDocument(
    book_id="demo-book",
    title="Demo: Hand-Built Page",
    source_type="digital",
    pages=[page],
)


if __name__ == "__main__":
    json_text = book.model_dump_json(indent=2)
    print("Phase 2 - serialized BookDocument:")
    print(json_text)

    restored = BookDocument.model_validate_json(json_text)
    types = [type(block).__name__ for _, _, block in restored.iter_blocks()]
    print("\nPhase 3 - block types after JSON round-trip:")
    print(f"  {types}")

    print("\nPhase 4 - to_search_text() per block:")
    for page_number, block_index, block in restored.iter_blocks():
        preview = block.to_search_text().replace("\n", " | ")
        print(f"  p{page_number} #{block_index} [{block.type:<8}] {preview[:80]}")
