"""Pydantic schemas returned by Gemini's LangChain structured-output wrapper."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AnswerCitation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_id: str = Field(description="Exact document ID from retrieved context")
    page: int | None = Field(default=None, ge=1, description="One-based source PDF page number when provenance is available")
    quote: str = Field(min_length=1, description="Short supporting quotation from context")


class GroundedAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str = Field(description="Answer grounded only in the supplied context")
    abstained: bool = Field(description="True when context does not support an answer")
    citations: list[AnswerCitation] = Field(default_factory=list)


class SpecialistCitation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_id: str
    page: int | None = Field(default=None, ge=1)
    quote: str = Field(min_length=1)


class SpecialistOutput(BaseModel):
    """Minimal structured fields requested from Gemini; provenance is enriched locally."""
    model_config = ConfigDict(extra="forbid")
    specialist: Literal["policy", "evidence"]
    status: Literal["complete", "needs_review", "needs_information"]
    summary: str
    findings: list[str] = Field(default_factory=list)
    citations: list[SpecialistCitation] = Field(default_factory=list)
