"""Step 8: Structured RAG output with Pydantic citations + token comparison.

Phase 1 - define RAGResponse (answer, found_answer, confidence, answer_type,
          followup_questions) extended with sources: list[SourceCitation]
          carrying book, page, block_type, snippet (FR-7.1 / FR-7.2).
Phase 2 - same search + prompt as Step 7, but the model answers via
          responses.parse directly into the RAGResponse schema.
Phase 3 - run the same query through Step 7 and Step 8 and compare token
          usage (like q6_rag_structured.py).

Usage:
    uv run python rag_structured.py
    uv run python rag_structured.py "How does gradient descent work?"
"""

import json
import sys
from typing import Literal

from pydantic import BaseModel, Field

from rag import build_prompt, instructions, openai_client, rag as rag_unstructured, search


class SourceCitation(BaseModel):
    book: str = Field(description="book_id the claim comes from")
    page: int = Field(description="page number in the book")
    block_type: Literal["text", "equation", "figure", "table", "code"] = Field(
        description="the kind of block the information came from"
    )
    snippet: str = Field(description="short quote from the context supporting the claim")


class RAGResponse(BaseModel):
    answer: str = Field(description="The answer to the question, in markdown")
    found_answer: bool = Field(description="True if the context contained the answer")
    confidence: float = Field(description="Confidence score from 0.0 to 1.0")
    answer_type: Literal["definition", "explanation", "comparison", "how-to", "reference"] = Field(
        description="The category of the answer"
    )
    followup_questions: list[str] = Field(description="Suggested follow-up study questions")
    sources: list[SourceCitation] = Field(description="Citations backing the claims in the answer")


def llm(user_prompt, instructions_text=instructions, model="gpt-4o-mini"):
    response = openai_client.responses.parse(
        model=model,
        input=[
            {"role": "system", "content": instructions_text},
            {"role": "user", "content": user_prompt},
        ],
        text_format=RAGResponse,
    )
    return response.output_parsed, response.usage


def rag(query, num_results=5):
    search_results = search(query, num_results=num_results)
    prompt = build_prompt(query, search_results)
    return llm(prompt)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    query = sys.argv[1] if len(sys.argv) > 1 else "What is the bias-variance tradeoff?"

    print("Running Step 7 (unstructured)...")
    _, usage_unstructured = rag_unstructured(query)

    print("Running Step 8 (structured)...")
    parsed, usage_structured = rag(query)

    print(f'\nQuery: "{query}"\n')
    print("Structured RAG response:")
    print(json.dumps(parsed.model_dump(), indent=2, ensure_ascii=False))

    print("\nToken comparison:")
    print(f"  Step 7 (unstructured): in {usage_unstructured.input_tokens}, out {usage_unstructured.output_tokens}")
    print(f"  Step 8 (structured):   in {usage_structured.input_tokens}, out {usage_structured.output_tokens}")
    print(f"  extra input tokens (schema cost): "
          f"{usage_structured.input_tokens - usage_unstructured.input_tokens}")
