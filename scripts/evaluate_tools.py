import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from knowledgehub.config.settings import DATA_DIR, STORAGE_DIR
from knowledgehub.services.claim_assistant import TOOLS_BY_NAME
from knowledgehub.services.rag_service import open_chat


def evaluate_tools():
    cases = json.loads((DATA_DIR / "evaluation/tool_test_cases.json").read_text())
    model = open_chat().bind_tools(list(TOOLS_BY_NAME.values()))
    instructions = {"get_claim_details": "Look up this claim",
                    "lookup_policy_coverage": "Check this policy's coverage",
                    "calculate_repair_estimate": "Calculate an indicative repair estimate"}
    rows = []
    for case in cases:
        name = case["tool"]
        prompt = instructions[name] + ". Use these inputs exactly: " + json.dumps(case["input"])
        response = model.invoke(prompt)
        calls = response.tool_calls
        call = calls[0] if calls else {}
        selected = call.get("name") == name
        arguments = call.get("args", {})
        valid = False
        if selected:
            try:
                TOOLS_BY_NAME[name].args_schema.model_validate(arguments)
                valid = True
            except ValueError:
                pass
        rows.append({"id": case["test_id"], "selected": selected, "schema_valid": valid,
                    "arguments_match": arguments == case["input"],
                    "expected_invalid": case["expected"] == "VALIDATION_ERROR"})
    return {"cases": rows, "selection_accuracy": sum(row["selected"] for row in rows) / len(rows)}


if __name__ == "__main__":
    results = evaluate_tools()
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    (STORAGE_DIR / "tool_selection.json").write_text(json.dumps(results, indent=2))
    print(results["selection_accuracy"])
