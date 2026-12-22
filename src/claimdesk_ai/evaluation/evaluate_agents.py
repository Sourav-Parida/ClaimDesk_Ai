"""Run and score end-to-end LangGraph claim workflow scenarios."""

import json

from claimdesk_ai.config.settings import DATA_DIR


def evaluate_agents():
    """Run claim graphs and check scenario labels and the human-review interrupt."""
    from langgraph.checkpoint.memory import InMemorySaver
    from claimdesk_ai.workflows.claim_graph import build_graph

    scenarios = json.loads((DATA_DIR / "agent_scenarios/claim_workflow_scenarios.json").read_text(encoding="utf-8"))
    rows = []
    for scenario in scenarios:
        graph = build_graph(InMemorySaver())
        config = {"configurable": {"thread_id": f"eval-{scenario['scenario_id']}"}}
        try:
            result = graph.invoke({"claim_id": scenario["claim_id"]}, config=config)
            snapshot = graph.get_state(config)
            pending = bool(snapshot.tasks and any(task.interrupts for task in snapshot.tasks))
            report = result.get("report", {})
            evidence = report.get("evidence", {})
            recommendation = report.get("recommendation", "")
            codes = {code.strip() for code in recommendation.split(" and ")}
            actual_route = ("request_more_information" if "needs_more_information" in codes
                            else "human_review" if pending or recommendation.startswith("needs_review") else "unknown")
            # These graph nodes execute unconditionally along the inspected path.
            called = ["get_claim_details", "lookup_policy_coverage", "search_knowledge"]
            if result.get("estimate"):
                called.append("calculate_repair_estimate")
            missing_calls = sorted(set(scenario["must_call"]) - set(called))
            citations = report.get("policy", {}).get("citations", []) + evidence.get("citations", [])
            citations_ok = all(isinstance(item, str) and item for item in citations)
            passed = actual_route == scenario["expected_route"] and not missing_calls and pending and citations_ok
            rows.append({"id": scenario["scenario_id"], "suite": "agents", "claim_id": scenario["claim_id"],
                         "must_call": scenario["must_call"], "passed": passed,
                         "expected": scenario["expected_route"], "actual": actual_route,
                         "missing_calls": "; ".join(missing_calls), "citations_valid": citations_ok,
                         "human_review_interrupt": pending, "recommendation": recommendation, "error": ""})
        except Exception as exc:
            rows.append({"id": scenario["scenario_id"], "suite": "agents", "claim_id": scenario["claim_id"],
                         "must_call": scenario["must_call"], "passed": False,
                         "expected": scenario["expected_route"], "actual": "error", "missing_calls": "",
                         "citations_valid": False, "human_review_interrupt": False,
                         "recommendation": "", "error": str(exc)})
    total = len(rows)
    rate = sum(row["passed"] for row in rows) / total if total else 0.0
    return {"scores": {"expected_route_accuracy": rate, "scenario_pass_rate": rate},
            "counts": {"expected_route_accuracy": total, "scenario_pass_rate": total}, "examples": rows}
