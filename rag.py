"""Step 7: RAG - answer study questions grounded in the textbooks.

Phase 1 - search the chunk index (search.py) for the question.
Phase 2 - build the prompt: question + retrieved chunks as JSON context.
          Chunks carry book, page, section, block_types, and content
          (including equation text and table markdown), so the model can
          cite book + page + block type.
Phase 3 - call gpt-4o-mini via the Responses API; return answer + usage.

Usage:
    uv run python rag.py                                    # demo query (FR-6.5)
    uv run python rag.py "How does gradient descent work?"
"""

import json
import os
import sys

from dotenv import load_dotenv
from openai import OpenAI

from search import search

load_dotenv()
if not os.getenv("OPENAI_API_KEY"):
    raise SystemExit(
        "Missing OPENAI_API_KEY. Copy .env.example to .env and add your key."
    )

openai_client = OpenAI()

instructions = """
You're an ML study assistant. Answer the QUESTION using only the provided
CONTEXT chunks extracted from the user's machine learning textbooks.

Rules:
- If the context does not contain the answer, say so - do not invent facts.
- Cite every claim as (book, p.page, block type), e.g. (mle-burkov, p.171, figure).
- When the context contains a relevant equation or table, include it in the answer.
""".strip()

prompt_template = """
<QUESTION>
{question}
</QUESTION>

<CONTEXT>
{context}
</CONTEXT>
""".strip()


def build_prompt(question, search_results):
    context = [
        {
            "book": r["source"],
            "page": r["page"],
            "section": r["section"],
            "block_types": r["block_types"],
            "content": r["content"],
        }
        for r in search_results
    ]
    return prompt_template.format(
        question=question,
        context=json.dumps(context, indent=2),
    )


def llm(user_prompt, instructions_text=instructions, model="gpt-4o-mini"):
    response = openai_client.responses.create(
        model=model,
        input=[
            {"role": "system", "content": instructions_text},
            {"role": "user", "content": user_prompt},
        ],
    )
    return response.output_text, response.usage


def rag(query, num_results=5):
    search_results = search(query, num_results=num_results)
    prompt = build_prompt(query, search_results)
    answer, usage = llm(prompt)
    return answer, usage


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    query = sys.argv[1] if len(sys.argv) > 1 else "What is the bias-variance tradeoff?"

    answer, usage = rag(query)

    print(f'Query: "{query}"\n')
    print("RAG answer:")
    print(answer)
    print(f"\nInput tokens:  {usage.input_tokens}")
    print(f"Output tokens: {usage.output_tokens}")
    print(f"Total tokens:  {usage.total_tokens}")
