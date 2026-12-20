"""Look up an authoritative claim record from the synthetic claims file."""

import json

from claimdesk_ai.config.settings import DATA_DIR
from claimdesk_ai.schemas.tools import ClaimDetailsRequest

def get_claim_details(claim_id: str) -> dict:
    """Read an authoritative claim record from the synthetic claims file."""
    request = ClaimDetailsRequest(claim_id=claim_id)
    claims = json.loads((DATA_DIR / "synthetic_db/claims.json").read_text(encoding="utf-8"))

    for claim in claims:
        if claim["claim_id"] == request.claim_id:
            fields = [
                "claim_id", "policy_number", "incident_date", "claim_status",
                "severity", "evidence_present", "evidence_missing",
                "vehicle_type", "damage_type", "reported_description", "estimated_damage_amount",
            ]
            return {"ok": True, "claim": {field: claim[field] for field in fields}}

    return {"ok": False, "error_code": "CLAIM_NOT_FOUND"}
