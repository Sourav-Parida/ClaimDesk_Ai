"""Application service that combines deterministic tool results."""
from knowledgehub.tools.claims_tools import ClaimsTools
from knowledgehub.core.exceptions import ValidationError


class AssessmentService:
    def __init__(self, tools=None):
        self.tools = tools or ClaimsTools()

    def prepare_preliminary_assessment(self, claim_id: str):
        claim = self.tools.get_claim_details(claim_id)
        coverage = self.tools.lookup_policy_coverage(claim.policy_number, claim.incident_date, claim.damage_type)
        try:
            estimate = self.tools.calculate_repair_estimate(
                claim.damage_type, claim.vehicle_type, claim.severity, claim_id
            )
        except ValidationError:
            # A missing rate-card scenario is not a reason to fail coverage analysis.
            estimate = None
        return {
            "claim": claim.model_dump(mode="json"),
            "coverage": coverage.model_dump(mode="json"),
            "estimate": estimate.model_dump(mode="json") if estimate else None,
            "decision_boundary": "Preliminary assessment only. A human reviewer makes the consequential decision.",
        }
