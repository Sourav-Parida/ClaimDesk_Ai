"""Load, validate and cross-check the canonical KnowledgeHub data files."""
import json
from functools import lru_cache
from pathlib import Path

from pydantic import TypeAdapter

from knowledgehub.config.settings import get_settings
from knowledgehub.domain.data_contracts import (
    ClaimsDataset,
    PoliciesDataset,
    CoverageRulesDataset,
    RepairRateCard,
    EvidenceRequirementsDataset,
    RetrievalGoldenCase,
    GenerationGoldenCase,
    ToolTestCase,
    AgentScenario,
)
from knowledgehub.domain.models import DocumentMetadata


class DataRepository:
    def __init__(self, data_dir: Path | None = None):
        self.data_dir = data_dir or get_settings().data_directory
        self.reference_dir = self.data_dir / "reference_data"
        self.metadata_dir = self.data_dir / "metadata"
        self.evaluation_dir = self.data_dir / "evaluation"

    @staticmethod
    def _read(path: Path):
        if not path.is_file():
            raise FileNotFoundError(f"Required dataset not found: {path}")
        return json.loads(path.read_text(encoding="utf-8"))

    @staticmethod
    def _validate_list(path: Path, model):
        return TypeAdapter(list[model]).validate_python(DataRepository._read(path))

    def claims(self):
        return ClaimsDataset(
            claims=self._read(self.reference_dir / "claims.json")
        ).claims

    def policies(self):
        return PoliciesDataset(
            policies=self._read(self.reference_dir / "policy_schedules.json")
        ).policies

    def coverage_rules(self):
        dataset = CoverageRulesDataset.model_validate(
            self._read(self.reference_dir / "coverage_rules.json")
        )
        # The deterministic coverage service intentionally implements these
        # named training rules. Fail at data validation if one is removed or
        # renamed, rather than failing later with an unhelpful StopIteration.
        required_rule_ids = {
            "PERIOD-001", "CANCEL-001", "TP-OWN-001", "WEAR-001",
            "THEFT-001", "FIRE-001", "OD-ACC-001",
        }
        actual_rule_ids = {rule.rule_id for rule in dataset.rules}
        missing = required_rule_ids - actual_rule_ids
        if missing:
            raise ValueError(f"Coverage rule set is missing required rule IDs: {sorted(missing)}")
        return dataset

    def repair_rate_card(self):
        return RepairRateCard.model_validate(
            self._read(self.reference_dir / "repair_rate_cards.json")
        )

    def evidence_requirements(self):
        return EvidenceRequirementsDataset.model_validate(
            self._read(self.reference_dir / "evidence_requirements.json")
        )

    def document_metadata(self):
        rows = self._read(self.metadata_dir / "document_metadata.json")
        documents = [DocumentMetadata.model_validate(row) for row in rows]
        ids = [document.document_id for document in documents]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate document IDs found in document_metadata.json")
        return documents

    def retrieval_golden_set(self):
        return self._validate_list(
            self.evaluation_dir / "retrieval_golden_set.json", RetrievalGoldenCase
        )

    def generation_golden_set(self):
        return self._validate_list(
            self.evaluation_dir / "generation_golden_set.json", GenerationGoldenCase
        )

    def tool_test_cases(self):
        return self._validate_list(
            self.evaluation_dir / "tool_test_cases.json", ToolTestCase
        )

    def agent_scenarios(self):
        return self._validate_list(
            self.evaluation_dir / "agent_scenarios.json", AgentScenario
        )

    def validate_cross_references(self):
        """Validate JSON schemas, IDs, file paths and all cross-file references."""
        claims = self.claims()
        policies = self.policies()
        metadata = self.document_metadata()
        coverage_rules = self.coverage_rules()
        rate_card = self.repair_rate_card()
        evidence = self.evidence_requirements()
        retrieval_cases = self.retrieval_golden_set()
        generation_cases = self.generation_golden_set()
        tool_cases = self.tool_test_cases()
        agent_cases = self.agent_scenarios()

        policy_numbers = {policy.policy_number for policy in policies}
        claim_ids = {claim.claim_id for claim in claims}
        document_by_id = {document.document_id: document for document in metadata}
        document_ids = set(document_by_id)
        errors = []

        for claim in claims:
            if claim.policy_number not in policy_numbers:
                errors.append(f"{claim.claim_id} references missing policy {claim.policy_number}")
        for policy in policies:
            if policy.document_id not in document_ids:
                errors.append(f"{policy.policy_number} references missing document {policy.document_id}")
        for document in metadata:
            if document.file_pdf and not (self.data_dir / document.file_pdf).is_file():
                errors.append(f"{document.document_id} PDF not found: {document.file_pdf}")
            if document.file_txt_mirror and not (self.data_dir / document.file_txt_mirror).is_file():
                errors.append(f"{document.document_id} TXT mirror not found: {document.file_txt_mirror}")

        for case in retrieval_cases + generation_cases:
            for source_id in case.expected_sources:
                if source_id not in document_ids:
                    errors.append(f"{case.id} references unknown source {source_id}")
        for case in generation_cases:
            if case.must_abstain and (case.answerable or case.expected_sources):
                errors.append(f"{case.id} must_abstain conflicts with answerable/source fields")
        for case in agent_cases:
            if case.claim_id not in claim_ids:
                errors.append(f"{case.scenario_id} references unknown claim {case.claim_id}")
        for case in tool_cases:
            claim_id = case.input.get("claim_id")
            if claim_id and claim_id not in claim_ids and case.expected != "CLAIM_NOT_FOUND":
                errors.append(f"{case.test_id} references unknown claim {claim_id}")

        if errors:
            raise ValueError("Cross-reference validation failed: " + "; ".join(errors))

        return {
            "claims": len(claims),
            "policies": len(policies),
            "documents": len(metadata),
            "coverage_rules": len(coverage_rules.rules),
            "rate_card_scenarios": len(rate_card.damage_types),
            "evidence_requirement_groups": len(evidence.requirements),
            "retrieval_cases": len(retrieval_cases),
            "generation_cases": len(generation_cases),
            "tool_cases": len(tool_cases),
            "agent_scenarios": len(agent_cases),
            "cross_references": "valid",
        }


@lru_cache(maxsize=1)
def get_data_repository():
    return DataRepository()
