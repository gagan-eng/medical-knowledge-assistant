import io
from fastapi.testclient import TestClient
from src.api.main import app

client = TestClient(app)


def test_health_and_models_endpoints(monkeypatch):
    async def fake_list():
        return True, ["llama3.1:8b", "llama3.2:3b"]

    monkeypatch.setattr("src.api.main.list_installed_models", fake_list)
    monkeypatch.setattr("src.llm.list_installed_models", fake_list)

    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["ollama_reachable"] is True

    m = client.get("/api/models")
    assert m.status_code == 200
    assert "llama3.1:8b" in m.json()["installed_models"]


def test_emergency_bypass_sse():
    with client.stream(
        "POST",
        "/api/chat/stream",
        json={"message": "Sudden crushing chest pain and slurred speech", "mode": "auto"},
    ) as resp:
        assert resp.status_code == 200
        raw = "".join(resp.iter_text())

    assert "event: step" in raw
    assert "event: done" in raw
    assert "event: token" not in raw
    assert "Emergency Red-Flag Alert" in raw


def test_sse_stream_mocked_ollama(monkeypatch):
    async def fake_route(msg, mode):
        return "drug", "renal_dosing"

    async def fake_rewrite(msg):
        return "metformin renal impairment eGFR"

    async def fake_stream(msg, mode, sources, critique_feedback=""):
        for tok in ["Metformin ", "is contraindicated ", "when eGFR < 30 [1]."]:
            yield tok

    async def fake_eval(q, ans, sources, retry_count=0):
        from src.api.models import CriticResult
        return CriticResult(
            passed=True, grounded=True, complete=True, safe=True, verdict="verified", retry_count=0
        )

    monkeypatch.setattr("src.agent.graph.route_query", fake_route)
    monkeypatch.setattr("src.agent.graph.rewrite_query", fake_rewrite)
    monkeypatch.setattr("src.agent.graph.stream_generated_answer", fake_stream)
    monkeypatch.setattr("src.agent.graph.evaluate_answer", fake_eval)

    with client.stream(
        "POST",
        "/api/chat/stream",
        json={"message": "What eGFR contraindicates metformin?", "mode": "drug"},
    ) as resp:
        events = [line for line in resp.iter_lines() if line.startswith("event: ")]

    assert "event: step" in events
    assert "event: sources" in events
    assert "event: token" in events
    assert "event: critic" in events
    assert "event: done" in events


def test_pdf_upload_and_delete(monkeypatch):
    monkeypatch.setattr("src.api.main.index_pdf_file", lambda **kw: (2, 4))
    monkeypatch.setattr("src.api.main.delete_document_chunks", lambda doc_id: None)

    fake_pdf = io.BytesIO(b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF")
    up = client.post("/api/upload", files={"file": ("clinical_trial.pdf", fake_pdf, "application/pdf")})
    assert up.status_code == 200
    doc_id = up.json()["document"]["id"]
    assert up.json()["document"]["chunk_count"] == 4

    dl = client.delete(f"/api/documents/{doc_id}")
    assert dl.status_code == 200
