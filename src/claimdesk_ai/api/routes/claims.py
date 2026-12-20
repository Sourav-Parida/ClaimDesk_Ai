"""Expose claim lookup and assistant endpoints."""

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from claimdesk_ai.services.claim_assistant import run_claim_assistant
from claimdesk_ai.services.rag_service import open_chat
from claimdesk_ai.services.review_service import (
    application_evidence, evidence_file_path,
)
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


@router.get("/claims/{claim_id}/evidence")
def list_evidence(claim_id: str):
    attachments = application_evidence(claim_id)
    if attachments is None:
        return []
    return [{"filename": item["filename"], "download_url": f"/claims/{claim_id}/evidence/{index}"}
            for index, item in enumerate(attachments)]


@router.get("/claims/{claim_id}/evidence/{index}")
def download_evidence(claim_id: str, index: int):
    try:
        path, filename = evidence_file_path(claim_id, index)
    except KeyError:
        raise HTTPException(404, "Evidence file not found.")
    return FileResponse(path, filename=filename)
