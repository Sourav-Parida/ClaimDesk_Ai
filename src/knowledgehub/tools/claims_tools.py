"""Deterministic business tools. No LLM is used for factual calculations."""
from datetime import date
from knowledgehub.services.data_repository import DataRepository
from knowledgehub.domain.models import CoverageDecision, RepairEstimate
from knowledgehub.core.exceptions import ResourceNotFoundError, ValidationError


class ClaimsTools:
    def __init__(self, repository: DataRepository | None = None):
        self.repository = repository or DataRepository()

    def get_claim_details(self, claim_id: str):
        for claim in self.repository.claims():
            if claim.claim_id == claim_id:
                return claim
        raise ResourceNotFoundError("Claim", claim_id)

    def lookup_policy_coverage(self, policy_number: str, incident_date: date | str, damage_type: str) -> CoverageDecision:
        incident = date.fromisoformat(incident_date) if isinstance(incident_date, str) else incident_date
        policy = next((p for p in self.repository.policies() if p.policy_number == policy_number), None)
        if policy is None:
            raise ResourceNotFoundError("Policy", policy_number)

        active = policy.effective_date <= incident <= policy.expiry_date
        if policy.cancelled_effective_date and incident >= policy.cancelled_effective_date:
            active = False

        rules = self.repository.coverage_rules().rules
        matched = []
        result = "needs_review"
        explanation = "No deterministic training rule matched; human review is required."

        # Apply date and cancellation rules first. These are hard boundary checks.
        if incident < policy.effective_date or incident > policy.expiry_date:
            rule = next(r for r in rules if r.rule_id == "PERIOD-001")
            matched, result, explanation = [rule.rule_id], rule.result, rule.reason
        elif policy.cancelled_effective_date and incident >= policy.cancelled_effective_date:
            rule = next(r for r in rules if r.rule_id == "CANCEL-001")
            matched, result, explanation = [rule.rule_id], rule.result, rule.reason
        elif policy.policy_type == "third_party_only":
            rule = next(r for r in rules if r.rule_id == "TP-OWN-001")
            matched, result, explanation = [rule.rule_id], rule.result, rule.reason
        elif damage_type in {"wear_and_tear", "engine_failure", "mechanical_breakdown"}:
            rule = next(r for r in rules if r.rule_id == "WEAR-001")
            matched, result, explanation = [rule.rule_id], rule.result, rule.reason
        elif damage_type == "theft":
            rule = next(r for r in rules if r.rule_id == "THEFT-001")
            matched, result, explanation = [rule.rule_id], rule.result, rule.reason
        elif damage_type in {"fire", "fire_damage"}:
            rule = next(r for r in rules if r.rule_id == "FIRE-001")
            matched, result, explanation = [rule.rule_id], rule.result, rule.reason
        elif policy.policy_type == "comprehensive" and active:
            rule = next(r for r in rules if r.rule_id == "OD-ACC-001")
            matched, result, explanation = [rule.rule_id], rule.result, rule.reason

        return CoverageDecision(
            policy_active_on_date=active,
            coverage_result=result,
            applicable_clause_ids=[policy.document_id],
            exclusions_checked=["policy period", "cancellation", "policy type", "damage category"],
            rule_ids=matched,
            explanation=explanation,
        )

    def calculate_repair_estimate(self, damage_type: str, vehicle_type: str, severity: str, claim_id: str | None = None) -> RepairEstimate:
        card = self.repository.repair_rate_card()
        if damage_type not in card.damage_types:
            raise ValidationError(f"Unsupported damage type: {damage_type}", error_code="UNKNOWN_DAMAGE_TYPE")
        if vehicle_type not in card.labour_rate_per_hour:
            raise ValidationError(f"Unsupported vehicle type: {vehicle_type}", error_code="UNKNOWN_VEHICLE_TYPE")
        if severity not in card.severity_multiplier:
            raise ValidationError(f"Unsupported severity: {severity}", error_code="UNKNOWN_SEVERITY")

        scenario = card.damage_types[damage_type]
        parts_base = sum(scenario.parts.values())
        labour_base = scenario.labour_hours * card.labour_rate_per_hour[vehicle_type]
        multiplier = card.severity_multiplier[severity]
        pre_tax = (parts_base + labour_base) * multiplier
        tax = pre_tax * card.tax_rate
        total = pre_tax + tax
        return RepairEstimate(
            claim_id=claim_id, damage_type=damage_type, vehicle_type=vehicle_type,
            severity=severity, parts_cost_inr=round(parts_base * multiplier, 2),
            labour_cost_inr=round(labour_base * multiplier, 2),
            severity_adjustment_inr=round((parts_base + labour_base) * (multiplier - 1), 2),
            tax_inr=round(tax, 2), total_estimate_inr=round(total, 2),
        )
