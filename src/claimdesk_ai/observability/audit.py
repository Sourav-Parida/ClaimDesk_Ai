"""Structured audit events for claim workflow executions."""

import json
from datetime import datetime, timezone


NODE_EVENTS = {
    "load_claim": "claim_loaded",
    "check_policy": "policy_checked",
    "retrieve_evidence": "evidence_retrieved",
    "calculate_estimate": "estimate_calculated",
    "supervisor": "specialists_routed",
    "policy_specialist": "policy_analysis_completed",
    "evidence_specialist": "evidence_analysis_completed",
    "coordinator": "findings_coordinated",
    "prepare_assessment": "assessment_prepared",
    "__interrupt__": "review_required",
    "human_review": "completed",
}


def record_audit_event(db, run, event, **details):
    """Persist an audit event in the review database and return its payload."""
    row = {"execution_id": run["id"], "claim_id": run["claim"], "event": event,
           "timestamp": datetime.now(timezone.utc).isoformat(), **details}
    db.execute("INSERT INTO events VALUES (?,?)", (run["id"], json.dumps(row)))
    db.commit()
    return row


def fetch_audit_events(db, run_id):
    """Load persisted audit event payloads for one workflow execution, oldest first."""
    rows = db.execute("SELECT body FROM events WHERE run=? ORDER BY rowid", (run_id,)).fetchall()
    return [json.loads(row[0]) for row in rows]


def completed_audit_nodes(events):
    """Return successful workflow nodes in the intended graph order."""
    order = ("load_claim", "check_policy", "retrieve_evidence", "calculate_estimate",
             "supervisor", "policy_specialist", "evidence_specialist", "coordinator",
             "prepare_assessment", "human_review")
    completed = {item.get("node") for item in events
                 if item.get("event") not in {"failed", "review_required"}
                 and item.get("node") and item.get("node") != "__interrupt__"}
    if any(item.get("event") == "completed" for item in events):
        completed.add("human_review")
    return [node for node in order if node in completed]
