"""Execute the supplied deterministic tool test cases."""
import json
from knowledgehub.config.settings import get_settings
from knowledgehub.tools.claims_tools import ClaimsTools
from knowledgehub.core.exceptions import KnowledgeHubError, ValidationError


def run_tool_evaluation():
    cases = json.loads((get_settings().evaluation_directory / "tool_test_cases.json").read_text())
    tools = ClaimsTools()
    details = []
    for case in cases:
        passed = False
        actual = None
        try:
            if case["tool"] == "get_claim_details":
                result = tools.get_claim_details(**case["input"])
                actual = "success"
                passed = case["expected"] == "success" and all(
                    assertion.split("=", 1)[1] == str(getattr(result, assertion.split("=", 1)[0]))
                    for assertion in case.get("assertions", [])
                )
            elif case["tool"] == "lookup_policy_coverage":
                result = tools.lookup_policy_coverage(**case["input"])
                actual = result.coverage_result
                passed = actual == case["expected"]
            elif case["tool"] == "calculate_repair_estimate":
                result = tools.calculate_repair_estimate(**case["input"])
                actual = "deterministic_total" if result.total_estimate_inr > 0 else "invalid_total"
                passed = actual == case["expected"]
        except KnowledgeHubError as exc:
            actual = "CLAIM_NOT_FOUND" if exc.error_code == "CLAIM_NOT_FOUND" else (
                "VALIDATION_ERROR" if isinstance(exc, ValidationError) else exc.error_code
            )
            passed = actual == case["expected"]
        details.append({"test_id": case["test_id"], "expected": case["expected"], "actual": actual, "passed": passed})
    return {"total": len(details), "passed": sum(row["passed"] for row in details), "failed": sum(not row["passed"] for row in details), "details": details}
