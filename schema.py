"""Block-based document schema for extracted textbooks.

Every piece of book content is one typed block: text, equation, table,
figure, or code. Blocks live inside a Page, and pages inside a BookDocument,
so provenance (book -> page -> block position) comes from the structure
itself. Each block knows how to turn itself into plain text for the search
index via to_search_text().
"""

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field


class _BlockBase(BaseModel):
    # chapter/section heading this block appears under, when detected
    section: str | None = None

    def to_search_text(self) -> str:
        raise NotImplementedError


class TextBlock(_BlockBase):
    type: Literal["text"] = "text"
    content: str
    heading_level: int | None = None  # 1 = chapter, 2 = section, ...; None = body text

    def to_search_text(self) -> str:
        return self.content


class EquationBlock(_BlockBase):
    type: Literal["equation"] = "equation"
    latex: str | None = None  # only set when formula enrichment ran
    text_fallback: str
    is_display: bool = False

    def to_search_text(self) -> str:
        if self.latex:
            return f"{self.text_fallback}\n{self.latex}"
        return self.text_fallback


class TableBlock(_BlockBase):
    type: Literal["table"] = "table"
    headers: list[str]
    rows: list[list[str]]
    markdown_repr: str
    caption: str | None = None

    def to_search_text(self) -> str:
        parts = [self.caption, self.markdown_repr]
        return "\n".join(p for p in parts if p)


class FigureBlock(_BlockBase):
    type: Literal["figure"] = "figure"
    caption: str | None = None
    description: str = ""
    image_path: str | None = None

    def to_search_text(self) -> str:
        parts = [self.caption, self.description]
        return "\n".join(p for p in parts if p)


class CodeBlock(_BlockBase):
    type: Literal["code"] = "code"
    language: str = "python"
    content: str

    def to_search_text(self) -> str:
        return self.content


# Discriminated union: the `type` field tells Pydantic which block model
# to rebuild when loading JSON back from data/structured/.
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

    def iter_blocks(self):
        """Yield (page_number, block_index, block) across the whole book."""
        for page in self.pages:
            for i, block in enumerate(page.blocks):
                yield page.page_number, i, block
