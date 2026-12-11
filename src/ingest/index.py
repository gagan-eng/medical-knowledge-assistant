import json
from pathlib import Path
from typing import Optional

import chromadb
from chromadb.utils import embedding_functions

from src.config import get_settings
from src.ingest.chunk import build_document_chunks
from src.ingest.fetch_sources import ensure_seed_files
from src.ingest.parse import parse_pdf

_CLIENT: Optional[chromadb.PersistentClient] = None
_EMBED_FN = None


def _get_embedding_fn():
    global _EMBED_FN
    if _EMBED_FN is None:
        cfg = get_settings()
        _EMBED_FN = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=cfg.embedding_model
        )
    return _EMBED_FN


def get_collection():
    global _CLIENT
    cfg = get_settings()
    cfg.chroma_persist_dir.mkdir(parents=True, exist_ok=True)
    if _CLIENT is None:
        _CLIENT = chromadb.PersistentClient(path=str(cfg.chroma_persist_dir))
    return _CLIENT.get_or_create_collection(
        name=cfg.chroma_collection,
        embedding_function=_get_embedding_fn(),
        metadata={"hnsw:space": "cosine"},
    )


def get_vector_chunk_count() -> int:
    try:
        return get_collection().count()
    except Exception:
        return 0


def upsert_chunk_records(records: list[dict]) -> int:
    if not records:
        return 0
    col = get_collection()
    col.upsert(
        ids=[r["chunk_id"] for r in records],
        documents=[r["text"] for r in records],
        metadatas=[
            {
                "doc_id": r["doc_id"],
                "title": r["title"],
                "source_type": r["source_type"],
                "page": int(r["page"]) if r.get("page") is not None else -1,
                "url": r.get("url") or "",
            }
            for r in records
        ],
    )
    return len(records)


def ensure_base_index() -> int:
    col = get_collection()
    if col.count() > 0:
        return col.count()

    seed_path = ensure_seed_files()
    docs = json.loads(seed_path.read_text(encoding="utf-8"))
    all_records: list[dict] = []
    for d in docs:
        all_records.extend(
            build_document_chunks(
                doc_id=d["doc_id"],
                title=d["title"],
                source_type=d["source_type"],
                pages=[{"page": None, "text": d["text"]}],
                url=d.get("url"),
            )
        )
    upsert_chunk_records(all_records)
    return col.count()


def index_pdf_file(doc_id: str, filename: str, file_path: str | Path) -> tuple[int, int]:
    pages = parse_pdf(file_path)
    if not pages:
        raise ValueError("Could not extract readable text from the uploaded PDF.")
    records = build_document_chunks(
        doc_id=doc_id,
        title=filename,
        source_type="Uploaded PDF",
        pages=pages,
        url=None,
    )
    upsert_chunk_records(records)
    return len(pages), len(records)


def delete_document_chunks(doc_id: str) -> None:
    get_collection().delete(where={"doc_id": doc_id})
