from pathlib import Path
from typing import AsyncGenerator
from src.api.models import CitationSource, EffectiveModeType
from src.llm import generate

PROMPT_PATH = Path("prompts/generator.txt")


def format_context_block(sources: list[CitationSource]) -> str:
    if not sources:
        return "No relevant sources were found in the local knowledge base."
    blocks = []
    for s in sources:
        page_note = f" (Page {s.page})" if s.page else ""
        blocks.append(f"[{s.index}] {s.title} [{s.source_type}]{page_note}:\n{s.snippet}")
    return "\n\n".join(blocks)


async def stream_generated_answer(
    message: str,
    mode: EffectiveModeType,
    sources: list[CitationSource],
    critique_feedback: str = "",
) -> AsyncGenerator[str, None]:
    system = PROMPT_PATH.read_text(encoding="utf-8") if PROMPT_PATH.exists() else ""
    context_str = format_context_block(sources)

    retry_note = (
        f"\nPrevious draft feedback to fix: {critique_feedback}\n"
        if critique_feedback
        else ""
    )
    user_prompt = (
        f"Mode: {mode}\n"
        f"Context:\n{context_str}\n"
        f"{retry_note}\n"
        f"User Question: {message}\n\n"
        f"Answer (with [n] citations):"
    )

    token_stream = await generate(
        prompt=user_prompt,
        system=system,
        stream=True,
        temperature=0.3,
    )
    async for token in token_stream:
        yield token
