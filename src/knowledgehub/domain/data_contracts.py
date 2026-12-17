"""Pydantic contracts for the on-disk reference and evaluation datasets.

These contracts preserve the shape of the supplied data pack instead of
forcing the source JSON into a newly invented schema.
"""
from typing import Literal
from pydantic import Field, model_validator
from knowledgehub.domain.models import DomainModel, ClaimRecord, PolicySchedule


class ClaimsDataset(DomainModel):
    claims: list[ClaimRecord] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_claim_ids(self):
        ids = [x.claim_id for x in self.claims]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate claim IDs found")
        return self


class PoliciesDataset(DomainModel):
    policies: list[PolicySchedule] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_policy_numbers(self):
        ids = [x.policy_number for x in self.policies]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate policy numbers found")
        return self


class CoverageRule(DomainModel):
    rule_id: str = Field(min_length=1)
    condition: str = Field(min_length=1)
    result: Literal["covered", "not_covered", "needs_review"]
    reason: str = Field(min_length=1)


class CoverageRulesDataset(DomainModel):
    rule_set_id: str = Field(min_length=1)
    rules: list[CoverageRule] = Field(min_length=1)
    implementation_note: str | None = None

    @model_validator(mode="after")
    def unique_rule_ids(self):
        ids = [x.rule_id for x in self.rules]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate coverage rule IDs found")
        return self


class DamageRate(DomainModel):
    parts: dict[str, float]
    labour_hours: float = Field(ge=0)


class RepairRateCard(DomainModel):
    rate_card_id: str
    currency: Literal["INR"]
    version: str
    damage_types: dict[str, DamageRate]
    labour_rate_per_hour: dict[Literal["hatchback", "sedan", "SUV"], float]
    severity_multiplier: dict[Literal["minor", "moderate", "major"], float]
    tax_rate: float = Field(ge=0, le=1)
    calculation_note: str


class EvidenceRequirement(DomainModel):
    requirement_id: str
    claim_type: str
    required_evidence: list[str] = Field(min_length=1)
    applicable_damage_types: list[str] = Field(default_factory=list)
    condition_note: str | None = None


class EvidenceRequirementsDataset(DomainModel):
    schema_version: str = "1.0"
    requirements: list[EvidenceRequirement] = Field(min_length=1)


class RetrievalGoldenCase(DomainModel):
    id: str
    question: str
    expected_sources: list[str]
    answer_facts: list[str]
    unanswerable: bool = False


class GenerationGoldenCase(DomainModel):
    id: str
    question: str
    expected_sources: list[str]
    expected_answer_facts: list[str]
    answerable: bool
    must_abstain: bool = False
    evaluation_notes: str | None = None


class ToolTestCase(DomainModel):
    test_id: str
    tool: str
    input: dict
    expected: str
    assertions: list[str] = Field(default_factory=list)


class AgentScenario(DomainModel):
    scenario_id: str
    name: str
    claim_id: str
    expected_route: str
    must_call: list[str]
    reason: str


class DocumentMetadataDataset(DomainModel):
    documents: list[dict] = Field(min_length=1)
