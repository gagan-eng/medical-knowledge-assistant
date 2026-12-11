import json
import logging
from typing import Any, AsyncGenerator, Optional

import httpx
from src.config import get_settings, set_active_model

logger = logging.getLogger(__name__)


async def list_installed_models() -> tuple[bool, list[str]]:
    """Query local Ollama /api/tags. Returns (reachable, model_names)."""
    cfg = get_settings()
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"{cfg.ollama_host}/api/tags")
            if resp.status_code != 200:
                return False, []
            data = resp.json()
            names = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            return True, names
    except Exception:
        return False, []


def _match_model(target: str, installed: list[str]) -> Optional[str]:
    if not target:
        return None
    for name in installed:
        if name == target or name.startswith(f"{target}:"):
            return name
    return None


async def resolve_model() -> tuple[str, str]:
    """
    Ensure an installed local model is selected.
    If active_model isn't installed or fails, automatically try LLM_FALLBACK_MODEL.
    Returns (chosen_model, fallback_notice).
    """
    cfg = get_settings()
    reachable, installed = await list_installed_models()
    if not reachable or not installed:
        return cfg.active_model, ""

    matched_active = _match_model(cfg.active_model, installed)
    if matched_active:
        if matched_active != cfg.active_model:
            set_active_model(matched_active, cfg.fallback_notice)
        return matched_active, cfg.fallback_notice

    matched_fallback = _match_model(cfg.llm_fallback_model, installed)
    if matched_fallback:
        notice = (
            f"Primary model '{cfg.llm_model}' not installed; "
            f"switched automatically to fallback '{matched_fallback}'."
        )
        set_active_model(matched_fallback, notice)
        return matched_fallback, notice

    # Use first available local model if neither primary nor fallback tag matches
    first = installed[0]
    notice = f"Configured model '{cfg.llm_model}' not found; using '{first}'."
    set_active_model(first, notice)
    return first, notice


def _is_oom_or_missing(status_code: int, body_text: str) -> bool:
    lowered = body_text.lower()
    return status_code in (404, 500) and any(
        k in lowered for k in ("not found", "memory", "oom", "requires more system memory")
    )


async def generate(
    prompt: str,
    system: str = "",
    stream: bool = False,
    temperature: float = 0.3,
) -> str | AsyncGenerator[str, None]:
    """
    Local Ollama text generation via /api/generate.
    - When stream=False: awaits full string response (with automatic fallback on OOM/missing).
    - When stream=True: returns an async generator yielding token strings live.
    """
    cfg = get_settings()
    model, _ = await resolve_model()

    if stream:
        return _stream_tokens(prompt=prompt, system=system, model=model, temperature=temperature)

    return await _generate_once(prompt=prompt, system=system, model=model, temperature=temperature)


async def _generate_once(prompt: str, system: str, model: str, temperature: float) -> str:
    cfg = get_settings()
    payload = {
        "model": model,
        "prompt": prompt,
        "system": system,
        "stream": False,
        "options": {
            "temperature": temperature,
            "num_ctx": cfg.llm_num_ctx,
        },
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(f"{cfg.ollama_host}/api/generate", json=payload)
        if resp.status_code != 200:
            if _is_oom_or_missing(resp.status_code, resp.text) and model != cfg.llm_fallback_model:
                notice = f"Model '{model}' unavailable or out of memory; falling back to '{cfg.llm_fallback_model}'."
                set_active_model(cfg.llm_fallback_model, notice)
                payload["model"] = cfg.llm_fallback_model
                resp = await client.post(f"{cfg.ollama_host}/api/generate", json=payload)
            resp.raise_for_status()
        return resp.json().get("response", "").strip()


async def _stream_tokens(
    prompt: str, system: str, model: str, temperature: float
) -> AsyncGenerator[str, None]:
    cfg = get_settings()
    payload = {
        "model": model,
        "prompt": prompt,
        "system": system,
        "stream": True,
        "options": {
            "temperature": temperature,
            "num_ctx": cfg.llm_num_ctx,
        },
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        async with client.stream("POST", f"{cfg.ollama_host}/api/generate", json=payload) as resp:
            if resp.status_code != 200:
                err_body = (await resp.aread()).decode("utf-8", errors="ignore")
                if _is_oom_or_missing(resp.status_code, err_body) and model != cfg.llm_fallback_model:
                    notice = f"Model '{model}' out of memory/missing; using '{cfg.llm_fallback_model}'."
                    set_active_model(cfg.llm_fallback_model, notice)
                    async for tok in _stream_tokens(prompt, system, cfg.llm_fallback_model, temperature):
                        yield tok
                    return
                raise RuntimeError(f"Ollama error ({resp.status_code}): {err_body}")

            async for line in resp.aiter_lines():
                if not line:
                    continue
                chunk = json.loads(line)
                token = chunk.get("response", "")
                if token:
                    yield token
                if chunk.get("done"):
                    break


async def generate_json(
    prompt: str,
    schema: dict[str, Any],
    system: str = "",
    fallback_default: Optional[dict[str, Any]] = None,
    temperature: float = 0.1,
) -> dict[str, Any]:
    """
    Structured JSON generation using Ollama's native `format` JSON schema constraint.
    Retries once on JSON parse failure, then falls back to `fallback_default`.
    """
    cfg = get_settings()
    model, _ = await resolve_model()

    payload = {
        "model": model,
        "prompt": prompt,
        "system": system,
        "stream": False,
        "format": schema,
        "options": {
            "temperature": temperature,
            "num_ctx": cfg.llm_num_ctx,
        },
    }

    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=90.0) as client:
                resp = await client.post(f"{cfg.ollama_host}/api/generate", json=payload)
                resp.raise_for_status()
                raw = resp.json().get("response", "").strip()
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    return parsed
        except Exception as exc:
            logger.warning("Structured JSON parse attempt %d failed: %s", attempt + 1, exc)

    return dict(fallback_default or {})
