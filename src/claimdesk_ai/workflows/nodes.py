from langgraph.types import interrupt

from claimdesk_ai.tools.claims import get_claim_details
from claimdesk_ai.tools.policy import lookup_policy_coverage
from claimdesk_ai.tools.estimates import calculate_repair_estimate
from claimdesk_ai.tools.knowledge import search_knowledge
from claimdesk_ai.agents.supervisor import select_specialists
from claimdesk_ai.agents.coordinator import synthesize_recommendation
from claimdesk_ai.agents.policy_specialist import run_policy_specialist
from claimdesk_ai.agents.evidence_specialist import run_evidence_specialist


def load_claim(state):
    if state.get("claim"):
        return {"status": "loaded"}
    result = get_claim_details(state["claim_id"])
    if not result["ok"]:
        return {"status": "claim_not_found"}
    return {"claim": result["claim"], "status": "loaded"}


def check_policy(state):
    claim = state["claim"]
    result = lookup_policy_coverage(claim["policy_number"], claim["incident_date"], claim["damage_type"])
    if not result["ok"]:
        raise ValueError(result["error_code"])
    return {"policy": result}


def retrieve_evidence(state):
    claim = state["claim"]
    clauses = " ".join(state["policy"]["applicable_clause_ids"])
    policy = search_knowledge(clauses, ["policy"], 3)
    evidence = search_knowledge(claim["damage_type"] + " required evidence and inspection",
                                ["sop"], 2)
    if not policy or not evidence:
        raise ValueError("Index the policy and SOP documents first.")
    return {"passages": policy + evidence}


def supervisor(state):
    decision = select_specialists(state)
    return {"supervisor_decision": decision, "analyses": decision["specialists"]}


def policy_specialist(state):
    return {"policy_finding": run_policy_specialist(state["claim"], state["policy"],
                                    state.get("passages", []))}


def evidence_specialist(state):
    evidence = {"present": state["claim"].get("evidence_present", []),
                "missing": state["claim"].get("evidence_missing", [])}
    return {"evidence_finding": run_evidence_specialist(state["claim"], evidence,
                                                    state.get("passages", []))}


def coordinator(state):
    policy_finding = state.get("policy_finding") or {}
    evidence_finding = state.get("evidence_finding") or {}
    result = synthesize_recommendation(state["claim"], state["policy"], policy_finding, evidence_finding)
    return {"coordinated_findings": {
        "policy": policy_finding,
        "evidence": evidence_finding,
        "estimate": state.get("estimate"),
        "human_review_required": True,
        **result,
    }}


def calculate_estimate(state):
    claim = state["claim"]
    result = calculate_repair_estimate(claim["damage_type"], claim["vehicle_type"], claim["severity"])
    return {"estimate": result}


def prepare_assessment(state):
    claim = state["claim"]
    policy = state["policy"]
    passages = state["passages"]
    coordinated = state.get("coordinated_findings", {})
    status = coordinated["recommendation"]

    report = {
        "recommendation": status,
        "recommendation_reasons": coordinated.get("recommendation_reasons", []),
        "policy": {
            "clauses": policy["applicable_clause_ids"],
            "coverage": policy["coverage_result"],
            "reason": policy["explanation"],
            "citations": [row["chunk_id"] for row in passages if row["source_type"] == "policy"],
        },
        "evidence": {
            "present": claim["evidence_present"],
            "missing": claim["evidence_missing"],
            "next_step": "Request missing evidence" if claim["evidence_missing"] else "Review the case",
            "citations": [row["chunk_id"] for row in passages if row["source_type"] == "sop"],
        },
        "estimate": state["estimate"],
        "summary": claim["reported_description"],
        "uncertainty": "The reviewer must verify evidence and policy conditions.",
        "specialist_findings": {"policy": coordinated.get("policy", {}),
                                "evidence": coordinated.get("evidence", {})},
    }
    return {"report": report, "status": status}


def human_review(state):
    decision = interrupt(state["report"])
    statuses = {"approve": "approved_for_progression", "reject": "recommendation_rejected",
                "override": "recommendation_modified", "request_more_information": "needs_information"}
    return {"decision": decision, "status": statuses[decision["action"]]}
