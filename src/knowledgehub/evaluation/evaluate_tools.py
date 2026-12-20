"""Golden-case evaluation for deterministic execution and LLM tool selection."""

import json

from knowledgehub.config.settings import DATA_DIR


def evaluate_tools():
    """Execute tools on golden inputs and compare outcomes/assertions."""
    from knowledgehub.tools.claims import get_claim_details
    from knowledgehub.tools.estimates import calculate_repair_estimate
    from knowledgehub.tools.policy import lookup_policy_coverage

    implementations = {"get_claim_details": get_claim_details,
                       "lookup_policy_coverage": lookup_policy_coverage,
                       "calculate_repair_estimate": calculate_repair_estimate}
    cases = json.loads((DATA_DIR / "evaluation/tool_test_cases.json").read_text(encoding="utf-8"))
    rows = []
    for case in cases:
        expected = case.get("expected")
        try:
            result = implementations[case["tool"]](**case["input"])
            ok = result.get("ok", True) if isinstance(result, dict) else True
            if expected in {"success", "needs_review", "not_covered"}:
                passed = bool(ok) and (expected == "success" or result.get("coverage_result") == expected)
                for assertion in case.get("assertions", []):
                    key, value = assertion.split("=", 1)
                    actual = result.get("claim", {}).get(key) if "claim" in result else result.get(key)
                    passed = passed and str(actual) == value
            else:
                passed = result.get("error_code") == expected
            detail = result
        except (TypeError, ValueError, KeyError) as exc:
            passed = expected == "VALIDATION_ERROR"
            detail = {"error": str(exc)}
        rows.append({"id": case["test_id"], "suite": "tools", "input": case["input"], "passed": passed,
                     "expected": expected, "actual": json.dumps(detail, ensure_ascii=False, default=str)})
    total = len(rows)
    return {"scores": {"tool_execution_accuracy": sum(r["passed"] for r in rows) / total if total else 0.0},
            "counts": {"tool_execution_accuracy": total}, "examples": rows}


def evaluate_tool_selection(model=None):
    """Check whether the model selects the golden tool and valid exact arguments."""
    from knowledgehub.services.claim_assistant import TOOLS_BY_NAME
    from knowledgehub.services.rag_service import open_chat

    cases = json.loads((DATA_DIR / "evaluation/tool_test_cases.json").read_text(encoding="utf-8"))
    model = (model or open_chat()).bind_tools(list(TOOLS_BY_NAME.values()))
    instructions = {"get_claim_details": "Look up this claim",
                    "lookup_policy_coverage": "Check this policy's coverage",
                    "calculate_repair_estimate": "Calculate an indicative repair estimate"}
    rows = []
    for case in cases:
        expected_tool = case["tool"]
        prompt = instructions[expected_tool] + ". Use these inputs exactly: " + json.dumps(case["input"])
        response = model.invoke(prompt)
        call = response.tool_calls[0] if response.tool_calls else {}
        selected = call.get("name") == expected_tool
        arguments = call.get("args", {})
        try:
            valid = selected and bool(TOOLS_BY_NAME[expected_tool].args_schema.model_validate(arguments))
        except (ValueError, TypeError):
            valid = False
        rows.append({"id": case["test_id"], "suite": "tool_selection", "expected_tool": expected_tool,
                     "selected_tool": call.get("name", ""), "selected": selected, "schema_valid": valid,
                     "arguments_match": arguments == case["input"], "input": case["input"]})
    total = len(rows)
    return {"scores": {"tool_selection_accuracy": sum(r["selected"] for r in rows) / total if total else 0.0,
                       "tool_schema_accuracy": sum(r["schema_valid"] for r in rows) / total if total else 0.0,
                       "exact_argument_accuracy": sum(r["arguments_match"] for r in rows) / total if total else 0.0},
            "counts": {"tool_selection_accuracy": total, "tool_schema_accuracy": total,
                       "exact_argument_accuracy": total}, "examples": rows}
