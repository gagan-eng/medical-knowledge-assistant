from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field

ModeType = Literal["auto", "docs", "drug", "symptom"]
EffectiveModeType = Literal["docs", "drug", "symptom"]
VerificationStatus = Literal["verified", "partial", "insufficient", "emergency"]


class CitationSource(BaseModel):
    index: int
    chunk_id: str
    title: str
    source_type: Literal["FDA", "MedlinePlus", "PubMed", "Uploaded PDF"]
    snippet: str
    matched_terms: list[str] = Field(default_factory=list)
    score: float = Field(ge=0.0, le=1.0)
    url: Optional[str] = None
    page: Optional[int] = None


class ReasoningStep(BaseModel):
    name: str
    status: Literal["done", "warning", "skipped"] = "done"
    latency_ms: int
    detail: str


class CriticResult(BaseModel):
    passed: bool
    grounded: bool
    complete: bool
    safe: bool
    verdict: VerificationStatus
    issues: list[str] = Field(default_factory=list)
    retry_count: int = 0


class ReasoningTrace(BaseModel):
    detected_intent: str
    effective_mode: EffectiveModeType
    rewritten_query: str
    retrieved_chunk_ids: list[str]
    critic: CriticResult
    steps: list[ReasoningStep]
    total_latency_ms: int


class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    message: str = Field(min_length=1, max_length=8000)
    mode: ModeType = "auto"


class ChatMessageOut(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    mode: Optional[EffectiveModeType] = None
    verification: Optional[VerificationStatus] = None
    is_emergency: bool = False
    sources: list[CitationSource] = Field(default_factory=list)
    reasoning: Optional[ReasoningTrace] = None
    feedback: Optional[Literal["up", "down"]] = None
    created_at: datetime


class ChatResponse(BaseModel):
    session_id: str
    message: ChatMessageOut


class SessionSummary(BaseModel):
    id: str
    title: str
    updated_at: datetime
    message_count: int


class SessionDetail(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[ChatMessageOut]


class SessionRenameRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)


class DocumentOut(BaseModel):
    id: str
    filename: str
    chunk_count: int
    page_count: int
    uploaded_at: datetime


class UploadResponse(BaseModel):
    document: DocumentOut
    stages: list[str]


class FeedbackRequest(BaseModel):
    message_id: str
    session_id: str
    rating: Literal["up", "down"]
    comment: Optional[str] = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    ollama_reachable: bool
    active_model: str
    installed_models: list[str] = Field(default_factory=list)
    fallback_notice: str = ""
    vector_chunk_count: int
    embedding_model: str


class ModelsListResponse(BaseModel):
    ollama_reachable: bool
    active_model: str
    fallback_model: str
    installed_models: list[str]
    fallback_notice: str = ""


class ModelSelectRequest(BaseModel):
    model: str = Field(min_length=1, max_length=120)
