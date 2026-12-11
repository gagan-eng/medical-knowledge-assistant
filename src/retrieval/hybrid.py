import re
from rank_bm25 import BM25Okapi

from src.api.models import CitationSource, EffectiveModeType
from src.ingest.index import get_collection
from src.retrieval.filters import build_where_filter


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _extract_matched_terms(query: str, snippet: str) -> list[str]:
    q_terms = {t for t in _tokenize(query) if len(t) >= 4}
    s_lower = snippet.lower()
    return sorted([t for t in q_terms if t in s_lower])[:6]


def hybrid_search(
    query: str,
    mode: EffectiveModeType,
    top_k: int = 5,
) -> list[CitationSource]:
    col = get_collection()
    total_docs = col.count()
    if total_docs == 0:
        return []

    where_filter = build_where_filter(mode)
    n_candidates = min(max(top_k * 3, 12), total_docs)

    try:
        vec_res = col.query(
            query_texts=[query],
            n_results=n_candidates,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )
    except Exception:
        vec_res = {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}

    if not vec_res["ids"][0] and where_filter is not None:
        vec_res = col.query(
            query_texts=[query],
            n_results=n_candidates,
            include=["documents", "metadatas", "distances"],
        )

    vec_ids = vec_res["ids"][0]
    vec_docs = vec_res["documents"][0]
    vec_metas = vec_res["metadatas"][0]
    vec_dists = vec_res["distances"][0]

    candidates: dict[str, dict] = {}
    for rank, (cid, doc, meta, dist) in enumerate(zip(vec_ids, vec_docs, vec_metas, vec_dists), start=1):
        sim = max(0.0, min(1.0, 1.0 - float(dist)))
        candidates[cid] = {
            "chunk_id": cid,
            "text": doc,
            "meta": meta,
            "vec_rank": rank,
            "vec_sim": sim,
            "bm25_rank": None,
        }

    snapshot = col.get(include=["documents", "metadatas"])
    snap_ids = snapshot.get("ids") or []
    snap_docs = snapshot.get("documents") or []
    snap_metas = snapshot.get("metadatas") or []

    if snap_ids:
        tokenized_corpus = [_tokenize(d) for d in snap_docs]
        bm25 = BM25Okapi(tokenized_corpus)
        q_tokens = _tokenize(query)
        scores = bm25.get_scores(q_tokens) if q_tokens else [0.0] * len(snap_ids)
        ranked_indices = sorted(range(len(snap_ids)), key=lambda i: scores[i], reverse=True)[:n_candidates]

        for rank, idx in enumerate(ranked_indices, start=1):
            if scores[idx] <= 0:
                continue
            cid = snap_ids[idx]
            if cid not in candidates:
                candidates[cid] = {
                    "chunk_id": cid,
                    "text": snap_docs[idx],
                    "meta": snap_metas[idx],
                    "vec_rank": None,
                    "vec_sim": 0.45,
                    "bm25_rank": rank,
                }
            else:
                candidates[cid]["bm25_rank"] = rank

    k_rrf = 60.0
    scored_items: list[tuple[float, dict]] = []
    for item in candidates.values():
        rrf = 0.0
        if item["vec_rank"] is not None:
            rrf += 1.0 / (k_rrf + item["vec_rank"])
        if item["bm25_rank"] is not None:
            rrf += 1.0 / (k_rrf + item["bm25_rank"])
        display_score = min(0.99, max(0.15, (item["vec_sim"] * 0.7) + (rrf * 10.0)))
        scored_items.append((rrf, {**item, "display_score": round(display_score, 3)}))

    scored_items.sort(key=lambda pair: pair[0], reverse=True)
    top_items = [pair[1] for pair in scored_items[:top_k]]

    results: list[CitationSource] = []
    for idx, item in enumerate(top_items, start=1):
        meta = item["meta"] or {}
        page_val = meta.get("page")
        page_num = int(page_val) if isinstance(page_val, int) and page_val > 0 else None
        url_val = meta.get("url") or None
        snippet = item["text"]
        results.append(
            CitationSource(
                index=idx,
                chunk_id=item["chunk_id"],
                title=meta.get("title", "Clinical Reference"),
                source_type=meta.get("source_type", "MedlinePlus"),
                snippet=snippet,
                matched_terms=_extract_matched_terms(query, snippet),
                score=item["display_score"],
                url=url_val,
                page=page_num,
            )
        )
    return results
