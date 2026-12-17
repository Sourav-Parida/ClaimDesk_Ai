"""Public request/response schemas for API routes."""
from pydantic import BaseModel, Field


class AssessmentRequest(BaseModel):
    claim_id: str = Field(min_length=1)
