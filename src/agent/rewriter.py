from pathlib import Path
from src.llm import generate

PROMPT_PATH = Path("prompts/rewriter.txt")


async def rewrite_query(message: str) -> str:
    system = PROMPT_PATH.read_text(encoding="utf-8") if PROMPT_PATH.exists() else ""
    try:
        rewritten = await generate(
            prompt=f"User: {message}\nQuery:",
            system=system,
            stream=False,
            temperature=0.1,
        )
        cleaned = str(rewritten).strip().strip('"')
        return cleaned if 3 <= len(cleaned) <= 220 else message
    except Exception:
        return message
