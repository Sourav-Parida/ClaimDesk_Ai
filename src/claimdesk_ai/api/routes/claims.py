"""Expose claim lookup and assistant endpoints."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from claimdesk_ai.services.claim_assistant import run_claim_assistant
from claimdesk_ai.services.rag_service import open_chat
from claimdesk_ai.tools.claims import get_claim_details
from claimdesk_ai.schemas.tools import ClaimDetailsRequest

router = APIRouter()


class ClaimQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


@router.post("/claims/assistant")
def claim_assistant(request: ClaimQuestion):
    result = run_claim_assistant(open_chat(), request.question)
    return result


@router.get("/claims/{claim_id}")
def claim_details(claim_id: str):
    claim_id = ClaimDetailsRequest(claim_id=claim_id).claim_id
    result = get_claim_details(claim_id)
    if not result["ok"]:
        raise HTTPException(404, "Claim not found.")
    return result["claim"]


