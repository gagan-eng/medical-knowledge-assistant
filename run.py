#!/usr/bin/env python3
"""Single-command localhost launcher for MedAssist (100% local Ollama + ChromaDB + SQLite)."""
import json
import os
import shutil
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

from dotenv import load_dotenv
import uvicorn


def ensure_env() -> None:
    env_path = Path(".env")
    example_path = Path(".env.example")
    if not env_path.exists() and example_path.exists():
        shutil.copy(example_path, env_path)
        print("[setup] Created .env from .env.example")
    load_dotenv(env_path)


def check_ollama() -> None:
    host = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
    primary = os.getenv("LLM_MODEL", "llama3.1:8b")
    fallback = os.getenv("LLM_FALLBACK_MODEL", "llama3.2:3b")

    try:
        with urllib.request.urlopen(f"{host}/api/tags", timeout=3) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError) as exc:
        print(
            f"\n[error] Ollama is not reachable at {host}.\n"
            f"  Fix: Start Ollama in another terminal with:\n"
            f"       ollama serve\n"
            f"  Details: {exc}\n"
        )
        sys.exit(1)

    installed = [m.get("name", "") for m in payload.get("models", []) if m.get("name")]
    if not installed:
        print(
            f"\n[error] No Ollama models are pulled yet.\n"
            f"  Fix: Pull the recommended local model once:\n"
            f"       ollama pull {primary}\n"
            f"  (Or for <= 8 GB RAM: ollama pull {fallback})\n"
        )
        sys.exit(1)

    has_primary = any(m == primary or m.startswith(f"{primary}:") for m in installed)
    has_fallback = any(m == fallback or m.startswith(f"{fallback}:") for m in installed)

    if has_primary:
        print(f"[ok] Ollama reachable ({host}) with primary model '{primary}'")
    elif has_fallback:
        print(
            f"[warn] Primary model '{primary}' not pulled; "
            f"auto-switching to fallback '{fallback}'.\n"
            f"       (To install primary later: ollama pull {primary})"
        )
    else:
        print(
            f"[warn] Neither '{primary}' nor '{fallback}' found; "
            f"using installed model '{installed[0]}'."
        )


def ensure_storage_and_index() -> None:
    from src.config import get_settings
    from src.ingest.index import ensure_base_index

    cfg = get_settings()
    cfg.chroma_persist_dir.mkdir(parents=True, exist_ok=True)
    cfg.upload_dir.mkdir(parents=True, exist_ok=True)
    cfg.sqlite_db_path.parent.mkdir(parents=True, exist_ok=True)

    count = ensure_base_index()
    print(f"[ok] Local ChromaDB ready ({count} chunks, embeddings: {cfg.embedding_model})")


def open_browser_when_ready(url: str) -> None:
    for _ in range(40):
        try:
            with urllib.request.urlopen(f"{url}/api/health", timeout=1):
                webbrowser.open(url)
                return
        except Exception:
            time.sleep(0.25)


def main() -> None:
    ensure_env()
    check_ollama()
    ensure_storage_and_index()

    host = "127.0.0.1"
    port = int(os.getenv("PORT", "8000"))
    url = f"http://{host}:{port}"

    if os.getenv("NO_BROWSER", "0") != "1":
        threading.Thread(target=open_browser_when_ready, args=(url,), daemon=True).start()

    print(f"[starting] MedAssist running locally at {url}")
    uvicorn.run("src.api.main:app", host=host, port=port, reload=False, log_level="info")


if __name__ == "__main__":
    main()
