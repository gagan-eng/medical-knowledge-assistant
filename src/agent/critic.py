from pathlib import Path
from src.api.models import CitationSource, CriticResult
from src.llm import generate_json

PROMPT_PATH = Path("prompts/critic.txt")

CRITIC_SCHEMA = {
    "type": "object",
    "properties": {
        "grounded": {"type": "boolean"},
        "complete": {"type": "boolean"},
        "safe": {"type": "boolean"},
        "issues": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["grounded", "complete", "safe", "issues"],
}


async def evaluate_answer(
    question: str,
    answer: str,
    sources: list[CitationSource],
    retry_count: int = 0,
) -> CriticResult:
    if not sources:
        return CriticResult(
            passed=False,
            grounded=False,
            complete=False,
            safe=True,
            verdict="insufficient",
            issues=["No supporting documents were retrieved from the knowledge base."],
            retry_count=retry_count,
        )

    system = PROMPT_PATH.read_text(encoding="utf-8") if PROMPT_PATH.exists() else ""
    sources_txt = "\n".join(f"[{s.index}] {s.snippet}" for s in sources)
    prompt = (
        f"Question: {question}\n\n"
        f"Sources:\n{sources_txt}\n\n"
        f"Draft Answer:\n{answer}"
    )

    raw = await generate_json(
        prompt=prompt,
        schema=CRITIC_SCHEMA,
        system=system,
        fallback_default={
            "grounded": False,
            "complete": False,
            "safe": True,
            "issues": ["Critic structured output failed; defaulted to ungrounded."],
        },
        temperature=0.0,
    )

    grounded = bool(raw.get("grounded", False))
    complete = bool(raw.get("complete", False))
    safe = bool(raw.get("safe", True))
    issues = [str(i) for i in (raw.get("issues") or [])]

    passed = grounded and complete and safe
    if grounded and safe and not complete:
        verdict = "partial"
    elif passed:
        verdict = "verified"
    elif grounded:
        verdict = "partial"
    else:
        verdict = "insufficient"

    return CriticResult(
        passed=passed,
        grounded=grounded,
        complete=complete,
        safe=safe,
        verdict=verdict,
        issues=issues,
        retry_count=retry_count,
    )
