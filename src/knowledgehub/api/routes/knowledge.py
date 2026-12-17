"""Unauthenticated local demo endpoints for AI-assisted document search."""

from collections import defaultdict, deque
from datetime import date
from threading import Lock
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter
from pydantic import BaseModel, Field

from knowledgehub.ingestion.indexer import open_vector_store
from knowledgehub.retrieval.context import search_filters, standalone_question
from knowledgehub.services.rag_service import PROVIDER_ERRORS, ask, open_chat

from knowledgehub.config.settings import CANDIDATES, TOP_K, SEARCH_MODE

router = APIRouter()
histories = defaultdict(lambda: deque(maxlen=6))
history_lock = Lock()


class Query(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    source_types: list[Literal["policy", "sop", "historical_claim"]] | None = None
    filename: str | None = None
    page: int | None = Field(None, ge=1)
    department: str | None = None
    effective_date: date | None = None
    version: str | None = None
    top_k: int = Field(default=TOP_K, ge=1, le=CANDIDATES)
    session_id: str | None = None
    mode: Literal["dense", "bm25", "hybrid"] = SEARCH_MODE


@router.post("/conversation")
@router.post("/knowledge/query")
def query(request: Query):
    session_id = request.session_id or uuid4().hex
    filters = search_filters(
        source_types=request.source_types,
        department=request.department,
        effective_date=request.effective_date,
        version=request.version, filename=request.filename, page=request.page,
    )
    index = None if request.mode == "bm25" else open_vector_store()
    history_key = session_id
    with history_lock:
        history = list(histories.get(history_key, ()))

    model = open_chat()
    try:
        rewritten = standalone_question(model, history, request.question)
    except PROVIDER_ERRORS:
        rewritten = request.question
    result = ask(
        index, model, request.question,
        mode=request.mode,
        top_k=request.top_k,
        filters=filters,
        standalone=rewritten,
    )

    if not result.get('generation_unavailable'):
        with history_lock:
            histories[history_key].append({"question": rewritten, "answer": result["answer"][:1500]})
    return {
        **result,
        "session_id": session_id,
        "applied_filters": filters,
        "rewritten_query": rewritten,
    }
