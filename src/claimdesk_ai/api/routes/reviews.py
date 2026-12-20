from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Header, HTTPException, Path
from pydantic import BaseModel, Field
from claimdesk_ai.schemas.reviews import ReviewDecision

from claimdesk_ai.services.review_service import (
    decide, generated_reports, generate_preliminary_assessment, pending_reviews,
    review_cases, submit_review_run,
)

router = APIRouter()
ClaimId = Annotated[str, Path(pattern=r"^CLM-\d{4}$")]


class Decision(ReviewDecision):
    decision: Literal["approve", "reject", "request_more_information"]
    reviewer_name: str = Field(default="Reviewer", min_length=1, max_length=100)


@router.post("/claims/{claim_id}/preliminary-assessment")
def assessment(claim_id: ClaimId, idempotency_key: str | None = Header(None, max_length=150)):
    result = generate_preliminary_assessment(claim_id, idempotency_key or uuid4().hex)
    if not result["ok"]:
        status_code = 404 if result["error_code"] == "CLAIM_NOT_FOUND" else 503
        raise HTTPException(status_code, result["error_code"])
    return result


@router.post("/reviews/{review_id}/decision")
def review(review_id: str, request: Decision):
    if not request.reason.strip():
        raise HTTPException(422, "Add reviewer remarks before recording the decision.")
    try:
        payload = request.model_dump(exclude={"reviewer_name", "decision"})
        payload["action"] = request.decision
        return decide(review_id, payload, request.reviewer_name)
    except KeyError:
        raise HTTPException(404, "Review not found.")
    except ValueError:
        raise HTTPException(409, "Review is not pending.")


@router.get("/reviews/pending")
def pending():
    return pending_reviews()


@router.get("/reviews/cases")
def cases():
    return review_cases()


@router.get("/reviews/generated-reports")
def reports():
    return generated_reports()


@router.post("/reviews/{review_id}/submit")
def submit_saved_report(review_id: str):
    try:
        return submit_review_run(review_id)
    except KeyError:
        raise HTTPException(404, "Generated report not found.")
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
