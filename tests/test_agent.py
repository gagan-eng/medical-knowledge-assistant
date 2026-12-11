import asyncio
from src.agent.critic import evaluate_answer
from src.agent.router import route_query
from src.api.models import CitationSource


def test_router_and_critic_with_mocked_ollama(monkeypatch):
    async def fake_generate_json(prompt, schema, system="", fallback_default=None, temperature=0.1):
        if "mode" in schema.get("properties", {}):
            return {"mode": "drug", "intent": "renal_dosing"}
        return {"grounded": True, "complete": True, "safe": True, "issues": []}

    monkeypatch.setattr("src.agent.router.generate_json", fake_generate_json)
    monkeypatch.setattr("src.agent.critic.generate_json", fake_generate_json)

    mode, intent = asyncio.run(route_query("Metformin renal dosing?", "auto"))
    assert mode == "drug"
    assert intent == "renal_dosing"

    src = [
        CitationSource(
            index=1,
            chunk_id="c1",
            title="FDA Metformin",
            source_type="FDA",
            snippet="Contraindicated below eGFR 30.",
            score=0.9,
        )
    ]
    res = asyncio.run(evaluate_answer("Metformin eGFR?", "Contraindicated below eGFR 30 [1].", src))
    assert res.passed is True
    assert res.verdict == "verified"
