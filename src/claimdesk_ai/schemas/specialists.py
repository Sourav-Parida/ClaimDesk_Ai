from typing import Literal

from pydantic import BaseModel, Field


class PolicySpecialistOutput(BaseModel):
    summary: str
    findings: list[str] = Field(default_factory=list)
    citations: list[str] = Field(default_factory=list, description="Supplied policy chunk IDs only")


class EvidenceSpecialistOutput(BaseModel):
    summary: str
    findings: list[str] = Field(default_factory=list)
    citations: list[str] = Field(default_factory=list, description="Supplied SOP chunk IDs only")
    recommendation: Literal["needs_more_information", "needs_review_manually", "no_issue"] = Field(
        description="Evidence review recommendation based on the supplied claim facts and SOP excerpts"
    )
    recommendation_reason: str = Field(min_length=1, description="Explain the SOP-based recommendation briefly")


class PolicyFinding(BaseModel):
    applicable_clauses: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    citations: list[str] = Field(default_factory=list)
    explanation: str


class EvidenceFinding(BaseModel):
    required_evidence: list[str] = Field(default_factory=list)
    present_evidence: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    next_step: str
    citations: list[str] = Field(default_factory=list)


class CoordinatorFinding(BaseModel):
    summary: str
    policy_finding: PolicyFinding
    evidence_finding: EvidenceFinding
    recommendation: str
    uncertainty: str
