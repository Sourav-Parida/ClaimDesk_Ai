"""Unauthenticated local demo endpoints for AI-assisted document search."""

from collections import defaultdict, deque
from threading import Lock
from uuid import uuid4

from fastapi import APIRouter

from claimdesk_ai.ingestion.indexer import open_vector_store
from claimdesk_ai.retrieval.context import search_filters, standalone_question
from claimdesk_ai.services.rag_service import PROVIDER_ERRORS, ask, open_chat

from claimdesk_ai.schemas.query import KnowledgeQueryRequest, KnowledgeQueryResponse

router = APIRouter()
histories = defaultdict(lambda: deque(maxlen=6))
history_lock = Lock()


@router.post("/conversation")
@router.post("/knowledge/query")
def query(request: KnowledgeQueryRequest) -> KnowledgeQueryResponse:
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
