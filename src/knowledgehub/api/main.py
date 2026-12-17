"""FastAPI application exposing internal KnowledgeHub capabilities.

Security boundary: X-Authenticated-Role and X-Authenticated-User-ID must be
injected by a trusted authentication gateway that strips client-supplied
headers of the same names. Do not expose this service directly to untrusted
networks without integrating the organisation's identity provider.
"""
import json
from uuid import uuid4
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from knowledgehub.tools.claims_tools import ClaimsTools
from knowledgehub.retrieval.rag import RAGService
from knowledgehub.agents.workflow import run_assessment, resume_assessment
from knowledgehub.agents.streaming import stream_assessment
from knowledgehub.infrastructure.sqlite_store import ReviewStore
from knowledgehub.infrastructure.chat_memory import chat_history
from knowledgehub.core.exceptions import KnowledgeHubError
from knowledgehub.domain.models import ReviewerDecision as ReviewerDecisionModel

app = FastAPI(
    title="Claims Assessment", version="1.0.0",
    description="Internal preliminary claims assessment assistant",
)


class ReviewerDecisionRequest(BaseModel):
    decision: str
    reason: str | None = None


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=8, max_length=100)
    question: str = Field(min_length=1, max_length=2000)


class ClearChatRequest(BaseModel):
    session_id: str = Field(min_length=8, max_length=100)


def require_role(role: str | None):
    if role not in {"claims_officer", "claims_reviewer"}:
        raise HTTPException(status_code=403, detail="Authenticated internal role required")
    return role


@app.get("/health")
def health():
    return {"status": "ok", "service": "Claims Assessment"}


@app.post("/chat")
def chat(
    payload: ChatRequest,
    x_authenticated_role: str | None = Header(default=None),
    x_authenticated_user_id: str = Header(...),
):
    role = require_role(x_authenticated_role)
    history = chat_history.get(x_authenticated_user_id, role, payload.session_id)
    try:
        result = RAGService().answer(
            payload.question,
            role=role,
            conversation_history=history,
        )
        chat_history.add_exchange(
            x_authenticated_user_id,
            role,
            payload.session_id,
            payload.question,
            result["answer"],
        )
        return {"session_id": payload.session_id, **result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except KnowledgeHubError as exc:
        raise HTTPException(status_code=503, detail=exc.to_dict())
    except Exception:
        raise HTTPException(status_code=503, detail="Chat response could not be generated")


@app.post("/chat/clear")
def clear_chat(
    payload: ClearChatRequest,
    x_authenticated_role: str | None = Header(default=None),
    x_authenticated_user_id: str = Header(...),
):
    role = require_role(x_authenticated_role)
    chat_history.clear(x_authenticated_user_id, role, payload.session_id)
    return {"session_id": payload.session_id, "cleared": True}


@app.get("/claims/{claim_id}")
def claim_details(claim_id: str, x_authenticated_role: str | None = Header(default=None)):
    require_role(x_authenticated_role)
    try:
        return ClaimsTools().get_claim_details(claim_id).model_dump(mode="json")
    except KnowledgeHubError as exc:
        raise HTTPException(status_code=404, detail=exc.to_dict())


@app.post("/claims/{claim_id}/assessment")
def assess_claim(
    claim_id: str,
    x_authenticated_role: str | None = Header(default=None),
    x_request_id: str | None = Header(default=None),
):
    role = require_role(x_authenticated_role)
    request_id = x_request_id or str(uuid4())
    try:
        result = run_assessment(claim_id, role=role, thread_id=request_id)
        ReviewStore().create_request(
            request_id, claim_id, result, status="assessment_generated"
        )
        return {
            "request_id": request_id,
            "assessment": result,
            "status": "assessment_generated",
            "human_review_required": True,
        }
    except Exception:
        # Do not expose stack traces, prompts, retrieved text or internal details.
        raise HTTPException(status_code=500, detail="Assessment workflow could not be completed")


@app.post("/claims/{claim_id}/assessment/{request_id}/send-for-review")
def send_assessment_for_review(
    claim_id: str,
    request_id: str,
    x_authenticated_role: str | None = Header(default=None),
):
    role = require_role(x_authenticated_role)
    if role != "claims_officer":
        raise HTTPException(status_code=403, detail="Claims officer role required")
    try:
        status = ReviewStore().submit_for_review(request_id, claim_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {"request_id": request_id, "claim_id": claim_id, "status": status}


@app.post("/claims/{claim_id}/assessment/stream")
def stream_claim_assessment(claim_id: str, x_authenticated_role: str | None = Header(default=None)):
    role = require_role(x_authenticated_role)

    def event_stream():
        try:
            for event in stream_assessment(claim_id, role=role):
                yield f"data: {json.dumps(event)}\n\n"
        except Exception:
            yield f"data: {json.dumps({'event': 'failed', 'message': 'Assessment workflow failed'})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.get("/reviews/pending")
def pending_review_requests(x_authenticated_role: str | None = Header(default=None)):
    role = require_role(x_authenticated_role)
    if role != "claims_reviewer":
        raise HTTPException(status_code=403, detail="Claims reviewer role required")
    return ReviewStore().list_pending_requests()


@app.get("/workflow/tracking")
def workflow_tracking(x_authenticated_role: str | None = Header(default=None)):
    """List generated assessments and reviewer decisions for tracking."""
    require_role(x_authenticated_role)
    return ReviewStore().list_workflow_tracking()


@app.post("/reviews/{request_id}/decision")
def record_review_decision(
    request_id: str,
    payload: ReviewerDecisionRequest,
    x_authenticated_role: str | None = Header(default=None),
):
    role = require_role(x_authenticated_role)
    if role != "claims_reviewer":
        raise HTTPException(status_code=403, detail="Claims reviewer role required")
    try:
        decision = ReviewerDecisionModel(
            decision=payload.decision,
            reason=payload.reason,
        )
        # Resume the same LangGraph thread that was paused at human_review.
        resumed_state = resume_assessment(
            request_id,
            decision,
            role=role,
        )
        ReviewStore().record_decision(
            request_id, role, payload.decision, payload.reason
        )
        return {
            "request_id": request_id,
            "decision_recorded": True,
            "workflow_state": resumed_state,
        }
    except (ValueError, PermissionError):
        raise HTTPException(status_code=400, detail="Reviewer decision was not accepted")
