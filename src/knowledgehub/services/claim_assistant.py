"""Let Gemini request the three deterministic claim tools."""

import json
import time

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from pydantic import ValidationError

from knowledgehub.observability.tracing import log_tool_call
from knowledgehub.schemas.tools import ClaimDetailsRequest, PolicyCoverageRequest, RepairEstimateRequest

from knowledgehub.tools.claims import get_claim_details
from knowledgehub.tools.estimates import calculate_repair_estimate
from knowledgehub.tools.policy import lookup_policy_coverage


@tool("get_claim_details", args_schema=ClaimDetailsRequest)
def claim_details_tool(claim_id: str) -> dict:
    """MUST call when the user asks about an individual claim. Reads authoritative stored claim facts."""
    return get_claim_details(claim_id)


@tool("lookup_policy_coverage", args_schema=PolicyCoverageRequest)
def policy_coverage_tool(policy_number: str, incident_date: str, damage_type: str) -> dict:
    """MUST call to check coverage for a policy, date, and damage type. Python rules decide; never guess coverage."""
    return lookup_policy_coverage(policy_number, incident_date, damage_type)


@tool("calculate_repair_estimate", args_schema=RepairEstimateRequest)
def repair_estimate_tool(damage_type: str, vehicle_type: str, severity: str) -> dict:
    """MUST call when the user requests an estimate. Uses the synthetic rate card; never invent totals."""
    return calculate_repair_estimate(damage_type, vehicle_type, severity)


TOOLS = [claim_details_tool, policy_coverage_tool, repair_estimate_tool]
TOOLS_BY_NAME = {item.name: item for item in TOOLS}


def run_claim_assistant(model, question: str) -> dict:
    """Run at most five model/tool steps and return Gemini's explanation plus tool results."""
    model_with_tools = model.bind_tools(TOOLS)
    messages = [
        SystemMessage(content=(
            "You are a claims assistant. Use the tools for stored claim facts, coverage, and estimates. "
            "Call all required tools before answering. Coverage results come from deterministic Python "
            "rules; do not override them. Explain estimates as indicative, and state that every result "
            "is preliminary and requires human review. Never invent missing data. "
            "All monetary amounts must be stated in Indian rupees (INR), never US dollars (USD), "
            "unless the user explicitly asks for another currency. For estimates, use the amount and "
            "currency returned by calculate_repair_estimate exactly; do not convert or relabel it. "
            "The configured repair rate card uses INR."
        )),
        HumanMessage(content=question),
    ]
    tool_results = []

    for step in range(5):
        response = model_with_tools.invoke(messages)
        messages.append(response)
        if not response.tool_calls:
            return {"answer": response.content, "tool_results": tool_results}

        for call in response.tool_calls:
            tool_name = call["name"]
            arguments = call["args"]
            logged_arguments = {}
            started = time.perf_counter()
            
            try:
                if tool_name not in TOOLS_BY_NAME:
                    result = {"ok": False, "error_code": "UNKNOWN_TOOL"}
                else:
                    schema = TOOLS_BY_NAME[tool_name].args_schema
                    validated_arguments = schema.model_validate(arguments)
                    logged_arguments = validated_arguments.model_dump(mode="json")
                    result = TOOLS_BY_NAME[tool_name].invoke(logged_arguments)
                status = "success" if result.get("ok") else "error"
                error_code = result.get("error_code")
            except ValidationError as error:
                result = {"ok": False, "error_code": "INVALID_ARGUMENTS",
                        "details": error.errors(include_input=False)}
                status = "error"
                error_code = "INVALID_ARGUMENTS"
            except Exception:
                result = {"ok": False, "error_code": "TOOL_EXECUTION_ERROR"}
                status = "error"
                error_code = "TOOL_EXECUTION_ERROR"
            duration_ms = (time.perf_counter() - started) * 1000
            log_tool_call(tool_name, logged_arguments, status, duration_ms, error_code)
            tool_results.append({"tool_name": tool_name, "result": result})
            messages.append(ToolMessage(
                content=json.dumps(result, ensure_ascii=False),
                tool_call_id=call["id"],
                name=tool_name,
            ))

    return {"answer": "Stopped after five tool-calling steps.", "tool_results": tool_results}
