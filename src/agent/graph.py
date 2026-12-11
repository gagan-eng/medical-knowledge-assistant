import json
import time
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator

from src.agent.critic import evaluate_answer
from src.agent.generator import stream_generated_answer
from src.agent.rewriter import rewrite_query
from src.agent.router import route_query
from src.agent.safety import EMERGENCY_RESPONSE_MARKDOWN, check_emergency_red_flags
from src.api.models import (
    ChatMessageOut,
    ChatRequest,
    CitationSource,
    CriticResult,
    ReasoningStep,
    ReasoningTrace,
)
from src.db import LocalDatabase
from src.tools.doc_search import search_documents
from src.tools.drug_info import lookup_drug_info
from src.tools.symptom_info import lookup_symptom_info


def format_sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


async def _retrieve_by_mode(query: str, mode: str, top_k: int = 5) -> list[CitationSource]:
    if mode == "drug":
        return await lookup_drug_info(query, top_k=top_k)
    if mode == "symptom":
        return await lookup_symptom_info(query, top_k=top_k)
    return await search_documents(query, top_k=top_k)


async def run_agent_stream(req: ChatRequest, db: LocalDatabase) -> AsyncGenerator[str, None]:
    t0 = time.perf_counter()
    session_id = req.session_id or db.create_session(req.message[:54])

    user_msg = ChatMessageOut(
        id=str(uuid.uuid4()),
        role="user",
        content=req.message,
        created_at=datetime.now(timezone.utc),
    )
    db.save_message(session_id, user_msg)

    # 1. Deterministic Safety Gate (Red-Flag Emergency Bypass)
    is_emergency, matched_flags = check_emergency_red_flags(req.message)
    if is_emergency:
        yield format_sse("step", {"step": "Safety triage…", "stage": "safety", "session_id": session_id})
        elapsed = int((time.perf_counter() - t0) * 1000)
        assistant_msg = ChatMessageOut(
            id=str(uuid.uuid4()),
            role="assistant",
            content=EMERGENCY_RESPONSE_MARKDOWN,
            mode="symptom",
            verification="emergency",
            is_emergency=True,
            sources=[],
            reasoning=ReasoningTrace(
                detected_intent="emergency_red_flag_triage",
                effective_mode="symptom",
                rewritten_query=req.message,
                retrieved_chunk_ids=[],
                critic=CriticResult(
                    passed=True,
                    grounded=True,
                    complete=True,
                    safe=True,
                    verdict="emergency",
                    issues=[f"Red-flag pattern matched: {', '.join(matched_flags)}"],
                    retry_count=0,
                ),
                steps=[
                    ReasoningStep(
                        name="Emergency Safety Gate",
                        status="warning",
                        latency_ms=elapsed,
                        detail="Red flag detected; bypassed LLM generation.",
                    )
                ],
                total_latency_ms=elapsed,
            ),
            created_at=datetime.now(timezone.utc),
        )
        db.save_message(session_id, assistant_msg)
        yield format_sse("done", {"session_id": session_id, "message": assistant_msg.model_dump(mode="json")})
        return

    steps_trace: list[ReasoningStep] = []

    try:
        # 2. Routing & Query Rewriting
        t_route = time.perf_counter()
        yield format_sse("step", {"step": "Routing…", "stage": "routing", "session_id": session_id})
        effective_mode, detected_intent = await route_query(req.message, req.mode)
        rewritten = await rewrite_query(req.message)
        steps_trace.append(
            ReasoningStep(
                name="Intent Routing & Query Rewrite",
                latency_ms=int((time.perf_counter() - t_route) * 1000),
                detail=f"Mode={effective_mode} | Query='{rewritten}'",
            )
        )

        # 3. Hybrid Retrieval
        t_ret = time.perf_counter()
        yield format_sse("step", {"step": "Searching sources…", "stage": "retrieving"})
        sources = await _retrieve_by_mode(rewritten, effective_mode, top_k=5)
        steps_trace.append(
            ReasoningStep(
                name="Hybrid Search (Chroma + BM25)",
                latency_ms=int((time.perf_counter() - t_ret) * 1000),
                detail=f"Retrieved {len(sources)} chunks",
            )
        )
        yield format_sse("sources", {"sources": [s.model_dump() for s in sources]})

        # 4. Generate + Self-Critique Loop (max 1 retry)
        retry_count = 0
        critique_feedback = ""
        final_answer = ""
        critic_res: CriticResult

        while True:
            t_gen = time.perf_counter()
            yield format_sse("step", {"step": "Generating answer…", "stage": "generating"})
            tokens: list[str] = []
            async for tok in stream_generated_answer(req.message, effective_mode, sources, critique_feedback):
                tokens.append(tok)
                yield format_sse("token", {"token": tok})
            final_answer = "".join(tokens)
            steps_trace.append(
                ReasoningStep(
                    name=f"Draft Generation (Pass {retry_count + 1})",
                    latency_ms=int((time.perf_counter() - t_gen) * 1000),
                    detail=f"Generated {len(final_answer)} chars",
                )
            )

            t_crit = time.perf_counter()
            yield format_sse("step", {"step": "Critiquing answer…", "stage": "critiquing"})
            critic_res = await evaluate_answer(req.message, final_answer, sources, retry_count=retry_count)
            steps_trace.append(
                ReasoningStep(
                    name=f"Self-Critique (Pass {retry_count + 1})",
                    status="done" if critic_res.passed else "warning",
                    latency_ms=int((time.perf_counter() - t_crit) * 1000),
                    detail=f"Verdict={critic_res.verdict}",
                )
            )

            if critic_res.passed or retry_count >= 1:
                break

            retry_count += 1
            critique_feedback = "; ".join(critic_res.issues) or "Ensure all claims strictly cite [n] sources."
            yield format_sse("step", {"step": "Retrying with refined query…", "stage": "retrying"})
            rewritten = f"{rewritten} contraindications clinical guidance"
            sources = await _retrieve_by_mode(rewritten, effective_mode, top_k=5)
            yield format_sse("sources", {"sources": [s.model_dump() for s in sources], "reset": True})

        yield format_sse("critic", critic_res.model_dump())

        total_ms = int((time.perf_counter() - t0) * 1000)
        reasoning = ReasoningTrace(
            detected_intent=detected_intent,
            effective_mode=effective_mode,
            rewritten_query=rewritten,
            retrieved_chunk_ids=[s.chunk_id for s in sources],
            critic=critic_res,
            steps=steps_trace,
            total_latency_ms=total_ms,
        )

        assistant_msg = ChatMessageOut(
            id=str(uuid.uuid4()),
            role="assistant",
            content=final_answer,
            mode=effective_mode,
            verification=critic_res.verdict,
            is_emergency=False,
            sources=sources,
            reasoning=reasoning,
            created_at=datetime.now(timezone.utc),
        )
        db.save_message(session_id, assistant_msg)
        yield format_sse("done", {"session_id": session_id, "message": assistant_msg.model_dump(mode="json")})

    except Exception as exc:
        yield format_sse("error", {"message": str(exc)})
