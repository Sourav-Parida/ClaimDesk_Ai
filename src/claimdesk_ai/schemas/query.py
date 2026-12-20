from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from claimdesk_ai.config.settings import CANDIDATES, SEARCH_MODE, TOP_K

SourceType = Literal["policy", "sop", "historical_claim"]


class KnowledgeQueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    source_types: list[SourceType] | None = None
    filename: str | None = None
    page: int | None = Field(None, ge=1)
    top_k: int = Field(default=TOP_K, ge=1, le=CANDIDATES)
    session_id: str | None = None
    department: str | None = None
    effective_date: date | None = None
    version: str | None = None
    mode: Literal["dense", "bm25", "hybrid"] = SEARCH_MODE


class RetrievedChunk(BaseModel):
    chunk_id: str
    text: str
    metadata: dict
    rrf_score: float | None = None
    rerank_score: float | None = None


class KnowledgeQueryResponse(BaseModel):
    answer: str
    citations: list[str]
    retrieved_chunks: list[RetrievedChunk]
    abstained: bool
    rewritten_query: str
    applied_filters: dict
    session_id: str
