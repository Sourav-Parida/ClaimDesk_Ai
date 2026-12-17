"""Canonical Pydantic domain models used throughout KnowledgeHub.

The models intentionally mirror the supplied Northstar training dataset. Dates
that define policy validity live in PolicySchedule; document metadata dates are
descriptive and may be absent when the source document does not declare them.
"""
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DomainModel(BaseModel):
    """Shared strict validation settings for domain objects."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, validate_assignment=True)


class DocumentMetadata(DomainModel):
    document_id: str = Field(min_length=1)
    source_type: Literal["policy", "sop", "historical_claim", "internal_guideline"]
    title: str = Field(min_length=1)
    effective_date: date | None = None
    expiry_date: date | None = None
    created_date: date | None = None
    version: str = Field(min_length=1)
    department: str = Field(min_length=1)
    access_level: Literal["shared", "claims_officer", "claims_reviewer"]
    file_pdf: str | None = None
    file_txt_mirror: str | None = None

    @model_validator(mode="after")
    def validate_source_dates(self):
        """Validate dates only where the source type requires them.

        Policy validity is authoritative in policy_schedules.json, so policy
        document metadata is not forced to duplicate those dates.
        """
        if self.source_type == "historical_claim" and self.created_date is None:
            raise ValueError("Historical claim metadata requires created_date")
        if self.source_type == "internal_guideline" and self.effective_date is None:
            raise ValueError("Internal guidelines require effective_date")
        if self.effective_date and self.expiry_date and self.expiry_date < self.effective_date:
            raise ValueError("expiry_date cannot precede effective_date")
        return self


class ClaimRecord(DomainModel):
    claim_id: str = Field(min_length=1)
    policy_number: str = Field(min_length=1)
    incident_date: date
    claim_status: str = Field(min_length=1)
    vehicle_type: Literal["hatchback", "sedan", "SUV"]
    damage_type: str = Field(min_length=1)
    severity: Literal["minor", "moderate", "major"]
    reported_description: str = Field(min_length=1)
    estimated_damage_amount: float = Field(ge=0)
    assigned_team: str = Field(min_length=1)
    evidence_present: list[str] = Field(default_factory=list)
    evidence_missing: list[str] = Field(default_factory=list)


class PolicySchedule(DomainModel):
    policy_number: str = Field(min_length=1)
    policy_type: Literal["comprehensive", "third_party_only"]
    document_id: str = Field(min_length=1)
    effective_date: date
    expiry_date: date
    cancelled_effective_date: date | None = None
    insured_declared_value: float = Field(ge=0)
    deductible_inr: float = Field(ge=0)
    status: Literal["active", "expired", "cancelled"]

    @model_validator(mode="after")
    def validate_policy_dates(self):
        if self.expiry_date < self.effective_date:
            raise ValueError("Policy expiry cannot precede its effective date")
        return self


class Citation(DomainModel):
    document_id: str
    title: str
    source_type: Literal["policy", "sop", "historical_claim", "internal_guideline"]
    chunk_id: str
    page: int | None = Field(default=None, ge=1)
    section: str | None = None
    quoted_text: str = Field(min_length=1)


class RetrievedChunk(DomainModel):
    chunk_id: str
    text: str = Field(min_length=1)
    metadata: DocumentMetadata
    score: float | None = None


class CoverageDecision(DomainModel):
    policy_active_on_date: bool
    coverage_result: Literal["covered", "not_covered", "needs_review"]
    applicable_clause_ids: list[str] = Field(default_factory=list)
    exclusions_checked: list[str] = Field(default_factory=list)
    rule_ids: list[str] = Field(default_factory=list)
    explanation: str = Field(min_length=1)


class RepairEstimate(DomainModel):
    claim_id: str | None = None
    damage_type: str
    vehicle_type: str
    severity: Literal["minor", "moderate", "major"]
    parts_cost_inr: float = Field(ge=0)
    labour_cost_inr: float = Field(ge=0)
    severity_adjustment_inr: float
    tax_inr: float = Field(ge=0)
    total_estimate_inr: float = Field(ge=0)
    currency: Literal["INR"] = "INR"
    disclaimer: str = "Indicative training estimate only; not a repair authorisation or settlement decision."


class EvidenceFinding(DomainModel):
    requirement_group: str
    required: list[str]
    present: list[str]
    missing: list[str]


class SpecialistFinding(DomainModel):
    specialist: Literal["policy", "evidence"]
    status: Literal["complete", "needs_review", "needs_information"]
    summary: str
    citations: list[Citation] = Field(default_factory=list)
    findings: list[str] = Field(default_factory=list)


class PreliminaryAssessment(DomainModel):
    claim_id: str
    policy_number: str
    coverage: CoverageDecision
    evidence: list[EvidenceFinding] = Field(default_factory=list)
    repair_estimate: RepairEstimate | None = None
    specialist_findings: list[SpecialistFinding] = Field(default_factory=list)
    workflow_status: Literal["needs_review", "needs_information", "ready_for_human_review"]
    recommended_next_action: Literal["human_review", "request_more_information"]
    rationale: str
    citations: list[Citation] = Field(default_factory=list)


class SupervisorDecision(DomainModel):
    """Typed routing instruction returned by the LangChain supervisor chain."""
    specialists: list[Literal["policy", "evidence"]] = Field(min_length=1)
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def require_unique_specialists(self):
        if len(self.specialists) != len(set(self.specialists)):
            raise ValueError("Supervisor specialist list cannot contain duplicates")
        return self


class ReviewerDecision(DomainModel):
    """Human reviewer input for the LangGraph interrupt/resume boundary."""
    decision: Literal["approve", "override", "request_more_information"]
    reason: str | None = None

    @model_validator(mode="after")
    def require_override_reason(self):
        if self.decision == "override" and not self.reason:
            raise ValueError("A reason is required when overriding an assessment")
        return self
