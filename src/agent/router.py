from pathlib import Path
from src.api.models import EffectiveModeType, ModeType
from src.llm import generate_json

PROMPT_PATH = Path("prompts/router.txt")

ROUTER_SCHEMA = {
    "type": "object",
    "properties": {
        "mode": {"type": "string", "enum": ["drug", "symptom", "docs"]},
        "intent": {"type": "string"},
    },
    "required": ["mode", "intent"],
}


async def route_query(message: str, requested_mode: ModeType) -> tuple[EffectiveModeType, str]:
    if requested_mode in ("docs", "drug", "symptom"):
        return requested_mode, f"user_selected_{requested_mode}"

    system = PROMPT_PATH.read_text(encoding="utf-8") if PROMPT_PATH.exists() else ""
    result = await generate_json(
        prompt=f'User Query: "{message}"',
        schema=ROUTER_SCHEMA,
        system=system,
        fallback_default={"mode": "docs", "intent": "general_clinical_lookup"},
        temperature=0.0,
    )
    mode = result.get("mode", "docs")
    if mode not in ("docs", "drug", "symptom"):
        mode = "docs"
    intent = str(result.get("intent") or f"{mode}_lookup")
    return mode, intent
