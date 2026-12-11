import asyncio
import json
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from src.agent.graph import run_agent_stream
from src.api.models import (
    ChatMessageOut,
    ChatRequest,
    ChatResponse,
    DocumentOut,
    FeedbackRequest,
    HealthResponse,
    ModelSelectRequest,
    ModelsListResponse,
    SessionDetail,
    SessionRenameRequest,
    SessionSummary,
    UploadResponse,
)
from src.config import get_settings, set_active_model
from src.db import LocalDatabase
from src.ingest.index import (
    delete_document_chunks,
    get_vector_chunk_count,
    index_pdf_file,
)
from src.llm import list_installed_models, resolve_model

app = FastAPI(title="MedAssist Local RAG", docs_url="/api/docs")
db = LocalDatabase()

STATIC_DIR = Path(__file__).resolve().parent.parent / "ui" / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def serve_index():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/chat/stream")
async def chat_stream(req: ChatRequest):
    return StreamingResponse(
        run_agent_stream(req, db),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/chat", response_model=ChatResponse)
async def chat_sync(req: ChatRequest):
    final_payload = None
    async for raw_event in run_agent_stream(req, db):
        if raw_event.startswith("event: done"):
            data_line = raw_event.split("data: ", 1)[1].strip()
            final_payload = json.loads(data_line)
        elif raw_event.startswith("event: error"):
            data_line = raw_event.split("data: ", 1)[1].strip()
            raise HTTPException(status_code=502, detail=json.loads(data_line)["message"])
    if not final_payload:
        raise HTTPException(status_code=500, detail="Stream ended without final message")
    return ChatResponse(
        session_id=final_payload["session_id"],
        message=ChatMessageOut(**final_payload["message"]),
    )


@app.get("/api/sessions", response_model=list[SessionSummary])
async def get_sessions():
    return db.list_sessions()


@app.get("/api/sessions/{session_id}", response_model=SessionDetail)
async def get_session(session_id: str):
    session = db.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@app.patch("/api/sessions/{session_id}")
async def rename_session(session_id: str, body: SessionRenameRequest):
    if not db.rename_session(session_id, body.title):
        raise HTTPException(status_code=404, detail="Session not found")
    return {"ok": True}


@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str):
    if not db.delete_session(session_id):
        raise HTTPException(status_code=404, detail="Session not found")
    return {"ok": True}


@app.post("/api/upload", response_model=UploadResponse)
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    cfg = get_settings()
    cfg.upload_dir.mkdir(parents=True, exist_ok=True)
    doc_id = str(uuid.uuid4())
    safe_name = Path(file.filename).name
    dest_path = cfg.upload_dir / f"{doc_id}_{safe_name}"

    content = await file.read()
    dest_path.write_bytes(content)

    try:
        page_count, chunk_count = await asyncio.to_thread(
            index_pdf_file, doc_id=doc_id, filename=safe_name, file_path=dest_path
        )
    except ValueError as exc:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc))

    doc = db.add_document(
        doc_id=doc_id,
        filename=safe_name,
        file_path=str(dest_path),
        chunk_count=chunk_count,
        page_count=page_count,
    )
    return UploadResponse(
        document=doc,
        stages=["Uploaded PDF", f"Parsed {page_count} pages", f"Indexed {chunk_count} chunks"],
    )


@app.get("/api/documents", response_model=list[DocumentOut])
async def list_documents():
    return db.list_documents()


@app.delete("/api/documents/{doc_id}")
async def delete_document(doc_id: str):
    file_path = db.delete_document(doc_id)
    if not file_path:
        raise HTTPException(status_code=404, detail="Document not found")
    await asyncio.to_thread(delete_document_chunks, doc_id)
    Path(file_path).unlink(missing_ok=True)
    return {"ok": True}


@app.post("/api/feedback")
async def submit_feedback(req: FeedbackRequest):
    db.save_feedback(req.session_id, req.message_id, req.rating, req.comment)
    return {"ok": True}


@app.get("/api/models", response_model=ModelsListResponse)
async def get_models():
    cfg = get_settings()
    reachable, installed = await list_installed_models()
    chosen, notice = await resolve_model() if reachable else (cfg.active_model, cfg.fallback_notice)
    return ModelsListResponse(
        ollama_reachable=reachable,
        active_model=chosen,
        fallback_model=cfg.llm_fallback_model,
        installed_models=installed,
        fallback_notice=notice,
    )


@app.post("/api/models/select", response_model=ModelsListResponse)
async def select_model(req: ModelSelectRequest):
    cfg = get_settings()
    reachable, installed = await list_installed_models()
    if not reachable:
        raise HTTPException(status_code=503, detail="Ollama is not reachable at " + cfg.ollama_host)
    if req.model not in installed and not any(m.startswith(f"{req.model}:") for m in installed):
        raise HTTPException(status_code=400, detail=f"Model '{req.model}' is not installed in Ollama.")
    set_active_model(req.model, notice="")
    return ModelsListResponse(
        ollama_reachable=True,
        active_model=req.model,
        fallback_model=cfg.llm_fallback_model,
        installed_models=installed,
        fallback_notice="",
    )


@app.get("/api/health", response_model=HealthResponse)
async def health():
    cfg = get_settings()
    reachable, installed = await list_installed_models()
    chosen, notice = await resolve_model() if reachable else (cfg.active_model, cfg.fallback_notice)
    chunk_count = await asyncio.to_thread(get_vector_chunk_count)
    return HealthResponse(
        status="ok" if (reachable and len(installed) > 0) else "degraded",
        ollama_reachable=reachable,
        active_model=chosen,
        installed_models=installed,
        fallback_notice=notice,
        vector_chunk_count=chunk_count,
        embedding_model=cfg.embedding_model,
    )
