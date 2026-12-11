import asyncio
import sys
from src.api.models import ChatRequest
from src.agent.graph import run_agent_stream
from src.db import LocalDatabase
from src.ingest.index import ensure_base_index


async def _ask(question: str) -> None:
    ensure_base_index()
    db = LocalDatabase()
    req = ChatRequest(message=question, mode="auto")
    async for raw in run_agent_stream(req, db):
        if raw.startswith("event: token"):
            import json
            tok = json.loads(raw.split("data: ", 1)[1])["token"]
            print(tok, end="", flush=True)
        elif raw.startswith("event: done"):
            import json
            msg = json.loads(raw.split("data: ", 1)[1])["message"]
            if msg.get("is_emergency"):
                print(msg["content"])
            print(f"\n\n[Verification: {msg.get('verification')}]")


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]).strip() or "What are the renal dosing limits for metformin?"
    asyncio.run(_ask(q))
