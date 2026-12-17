"""Run model-backed LangGraph scenarios from the supplied evaluation file."""
import json
from uuid import uuid4
from knowledgehub.config.settings import get_settings
from knowledgehub.agents.workflow import run_assessment


def run_agent_evaluation(role: str = "claims_reviewer"):
    cases = json.loads((get_settings().evaluation_directory / "agent_scenarios.json").read_text())
    results = []
    for case in cases:
        # Unique checkpoint threads keep repeated evaluation runs independent.
        state = run_assessment(
            case["claim_id"],
            role=role,
            thread_id=f"eval-{case['scenario_id']}-{uuid4()}",
        )
        actual_route = state["recommended_next_action"]
        called = set(state.get("tools_called", []))
        missing_calls = sorted(set(case.get("must_call", [])) - called)
        results.append({
            "scenario_id": case["scenario_id"],
            "expected_route": case["expected_route"],
            "actual_route": actual_route,
            "route_correct": actual_route == case["expected_route"],
            "missing_required_calls": missing_calls,
            "passed": actual_route == case["expected_route"] and not missing_calls,
        })
    return {
        "total": len(results),
        "passed": sum(row["passed"] for row in results),
        "failed": sum(not row["passed"] for row in results),
        "details": results,
    }
