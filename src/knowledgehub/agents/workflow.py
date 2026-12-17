"""LangGraph multi-agent workflow with deterministic tools and human review.

The graph uses a supervisor to dispatch policy/evidence specialists. The
specialists use LangChain tools for authorised retrieval and Pydantic
structured-output chains for their findings. Consequential decisions are
always paused for a human reviewer through LangGraph interrupt/resume.
"""
from __future__ import annotations

import operator
from typing import Annotated, TypedDict
from uuid import uuid4

from knowledgehub.config.settings import get_settings
from knowledgehub.core.exceptions import PermissionDeniedError, ValidationError
from knowledgehub.domain.models import ReviewerDecision, SupervisorDecision
from knowledgehub.tools.langchain_tools import build_langchain_tools
from knowledgehub.agents.specialists import (
    run_policy_specialist,
    run_evidence_specialist,
)


class AssessmentState(TypedDict, total=False):
    claim_id: str
    role: str
    claim: dict
    coverage: dict
    estimate: dict | None
    evidence_facts: dict
    policy_finding: dict
    evidence_finding: dict
    supervisor_decision: dict
    workflow_status: str
    recommended_next_action: str
    rationale: str
    review_decision: dict
    review_reason: str | None
    steps: Annotated[int, operator.add]
    tools_called: Annotated[list[str], operator.add]
    knowledge_results: Annotated[list[dict], operator.add]


def _is_transient_agent_error(error: Exception) -> bool:
    """Recognise transport failures without retrying business/validation errors."""
    return isinstance(error, (TimeoutError, ConnectionError)) or type(error).__name__ in {
        "GoogleTimeoutError", "GoogleConnectionError", "GoogleRateLimitError"
    }


def _determine_route(coverage: dict, evidence_facts: dict, retrieval_failed: bool = False):
    """Deterministic safety routing; never converts a coverage result into settlement."""
    if retrieval_failed or not coverage.get("policy_active_on_date", False):
        return "ready_for_human_review", "human_review"
    if coverage.get("coverage_result") == "not_covered":
        return "ready_for_human_review", "human_review"
    if evidence_facts.get("missing"):
        return "needs_information", "request_more_information"
    return "ready_for_human_review", "human_review"


def _build_nodes(tools_by_name: dict):
    """Create graph nodes with injectable LangChain tool dependencies."""

    def load_claim(state: AssessmentState):
        claim = tools_by_name["get_claim_details"].invoke(
            {"claim_id": state["claim_id"]}
        )
        return {
            "claim": claim,
            "tools_called": ["get_claim_details"],
            "steps": 1,
        }

    def deterministic_assessment(state: AssessmentState):
        claim = state["claim"]
        coverage = tools_by_name["lookup_policy_coverage"].invoke(
            {
                "policy_number": claim["policy_number"],
                "incident_date": claim["incident_date"],
                "damage_type": claim["damage_type"],
            },

        )
        estimate = None
        tools_called = ["lookup_policy_coverage"]
        try:
            estimate = tools_by_name["calculate_repair_estimate"].invoke(
                {
                    "damage_type": claim["damage_type"],
                    "vehicle_type": claim["vehicle_type"],
                    "severity": claim["severity"],
                    "claim_id": claim["claim_id"],
                },

            )
            tools_called.append("calculate_repair_estimate")
        except ValidationError:
            # An unsupported rate-card scenario is not a coverage decision.
            estimate = None
        return {
            "coverage": coverage,
            "estimate": estimate,
            "tools_called": tools_called,
            "steps": 1,
        }

    def supervisor(state: AssessmentState):
        """The supervisor chooses which specialist analyses are required.

        Both specialists are required for a standard motor-claim assessment.
        The typed decision is model-produced; on model failure, the graph fails
        closed by dispatching both specialists rather than skipping analysis.
        """
        try:
            from langchain_core.prompts import ChatPromptTemplate
            from knowledgehub.retrieval.gemini_client import get_chat_model

            prompt = ChatPromptTemplate.from_messages(
                [
                    (
                        "system",
                        "You are the supervisor of an internal claims assessment workflow. "
                        "Choose the specialist analyses needed. For any motor claim, both "
                        "policy and evidence specialists are normally required. Never "
                        "approve or reject a claim. Return a typed SupervisorDecision.",
                    ),
                    ("human", "Claim: {claim}\nCoverage: {coverage}"),
                ]
            )
            decision = (
                prompt
                | get_chat_model(temperature=0.0).with_structured_output(SupervisorDecision)
            ).invoke(
                {"claim": state["claim"], "coverage": state["coverage"]},

            )
            selected = decision.specialists or ["policy", "evidence"]
        except Exception:
            selected = ["policy", "evidence"]
            decision = SupervisorDecision(
                specialists=selected,
                rationale="Supervisor model unavailable; both safety-critical specialist checks were selected.",
            )
        # The graph routes by the validated list returned by the supervisor.
        return {
            "supervisor_decision": decision.model_dump(mode="json"),
            "steps": 1,
        }

    def policy_specialist(state: AssessmentState):
        claim = state["claim"]
        question = (
            f"Find policy wording for {claim['damage_type']} under "
            f"{state['coverage'].get('coverage_result')} coverage assessment."
        )
        try:
            rows = tools_by_name["search_knowledge"].invoke(
                {"question": question, "top_k": 6}
            )
        except Exception:
            # Specialist fallback keeps the case in human review if retrieval is unavailable.
            rows = []
        from langchain_core.documents import Document
        documents = [
            Document(page_content=row["page_content"], metadata=row["metadata"])
            for row in rows
        ]
        try:
            finding = run_policy_specialist(claim, state["coverage"], documents)
        except Exception:
            from knowledgehub.domain.models import SpecialistFinding
            finding = SpecialistFinding(
                specialist="policy",
                status="needs_review",
                summary="Automated policy specialist execution failed; manual review is required.",
                findings=["No automated policy conclusion is available."],
                citations=[],
            )
        return {
            "policy_finding": finding.model_dump(mode="json"),
            "tools_called": ["search_knowledge"],
            "knowledge_results": [{"specialist": "policy", "documents": rows}],
            "steps": 1,
        }

    def evidence_specialist(state: AssessmentState):
        claim = state["claim"]
        repository = __import__(
            "knowledgehub.services.data_repository", fromlist=["DataRepository"]
        ).DataRepository()
        required = []
        for group in repository.evidence_requirements().requirements:
            if not group.applicable_damage_types or claim["damage_type"] in group.applicable_damage_types:
                required.extend(group.required_evidence)
        present = set(claim.get("evidence_present", []))
        # Normalise known evidence aliases without discarding original values.
        if "photos" in required and present.intersection(
            {"photos", "front_photo", "close_up_damage_photos"}
        ):
            present.add("photos")
        missing = set(claim.get("evidence_missing", []))
        missing.update(set(required) - present)
        missing = sorted(item for item in missing if not item.endswith("_if_required"))
        evidence_facts = {
            "required": sorted(set(required)),
            "present": sorted(present),
            "missing": missing,
        }
        question = (
            f"Find the internal procedure for evidence requirements for "
            f"{claim['damage_type']} motor claims."
        )
        try:
            rows = tools_by_name["search_knowledge"].invoke(
                {"question": question, "top_k": 6}
            )
        except Exception:
            # Specialist fallback keeps the case in human review if retrieval is unavailable.
            rows = []
        from langchain_core.documents import Document
        documents = [
            Document(page_content=row["page_content"], metadata=row["metadata"])
            for row in rows
        ]
        try:
            finding = run_evidence_specialist(claim, evidence_facts, documents)
        except Exception:
            from knowledgehub.domain.models import SpecialistFinding
            finding = SpecialistFinding(
                specialist="evidence",
                status="needs_review",
                summary="Automated evidence specialist execution failed; manual review is required.",
                findings=["Deterministic evidence facts are retained without an automated interpretation."],
                citations=[],
            )
        return {
            "evidence_facts": evidence_facts,
            "evidence_finding": finding.model_dump(mode="json"),
            "tools_called": ["search_knowledge"],
            "knowledge_results": [{"specialist": "evidence", "documents": rows}],
            "steps": 1,
        }

    def coordinator(state: AssessmentState):
        status, action = _determine_route(
            state["coverage"], state.get("evidence_facts", {})
        )
        if action == "request_more_information":
            rationale = "Required evidence is missing. Request it before the reviewer completes the assessment."
        else:
            rationale = "Specialist findings and deterministic tool outputs are assembled for mandatory human review."
        return {
            "workflow_status": status,
            "recommended_next_action": action,
            "rationale": rationale,
            "steps": 1,
        }

    def human_review(state: AssessmentState):
        from langgraph.types import interrupt

        # The interrupt persists the state through the configured checkpointer.
        # The reviewer response resumes this exact thread using Command(resume=...).
        decision = interrupt(
            {
                "event": "human_review_required",
                "claim_id": state["claim_id"],
                "workflow_status": state["workflow_status"],
                "recommended_next_action": state["recommended_next_action"],
                "rationale": state["rationale"],
                "message": "A claims reviewer must record a decision. This is not a settlement action.",
            },
        )
        validated = (
            decision
            if isinstance(decision, ReviewerDecision)
            else ReviewerDecision.model_validate(decision)
        )
        return {
            "review_decision": validated.model_dump(mode="json"),
            "review_reason": validated.reason,
            "steps": 1,
        }

    return {
        "load_claim": load_claim,
        "deterministic_assessment": deterministic_assessment,
        "supervisor": supervisor,
        "policy_specialist": policy_specialist,
        "evidence_specialist": evidence_specialist,
        "coordinator": coordinator,
        "human_review": human_review,
    }


def build_assessment_graph(checkpointer=None, *, role: str = "claims_reviewer"):
    """Compile the multi-agent StateGraph with an optional persistent saver."""
    try:
        from langgraph.graph import END, START, StateGraph
    except ImportError as exc:
        raise RuntimeError("Install langgraph to run the assessment workflow") from exc

    if role not in {"claims_officer", "claims_reviewer"}:
        raise PermissionDeniedError("Recognised internal role required")
    tools = {tool.name: tool for tool in build_langchain_tools(role)}
    nodes = _build_nodes(tools)

    from langgraph.types import RetryPolicy

    builder = StateGraph(AssessmentState)
    for name, node in nodes.items():
        if name in {"policy_specialist", "evidence_specialist"}:
            # Retry only transient connection/time-out failures, not validation
            # errors, permission failures or deterministic business outcomes.
            builder.add_node(
                name,
                node,
                retry_policy=RetryPolicy(
                    max_attempts=3,
                    retry_on=_is_transient_agent_error,
                ),
            )
        else:
            builder.add_node(name, node)

    builder.add_edge(START, "load_claim")
    builder.add_edge("load_claim", "deterministic_assessment")
    builder.add_edge("deterministic_assessment", "supervisor")

    def route_to_specialists(state: AssessmentState):
        selected = state.get("supervisor_decision", {}).get(
            "specialists", ["policy", "evidence"]
        )
        # Safety: never permit the model to skip either required specialist.
        required = {"policy", "evidence"}
        selected_set = set(selected)
        if not required.issubset(selected_set):
            selected_set = required
        return [f"{name}_specialist" for name in sorted(selected_set)]

    builder.add_conditional_edges("supervisor", route_to_specialists)
    builder.add_edge("policy_specialist", "coordinator")
    builder.add_edge("evidence_specialist", "coordinator")
    builder.add_edge("coordinator", "human_review")
    builder.add_edge("human_review", END)
    return builder.compile(checkpointer=checkpointer)


def _normalise_graph_output(result):
    """Support both dictionary graph outputs and LangGraph GraphOutput wrappers."""
    if hasattr(result, "value"):
        state = dict(result.value or {})
        interrupts = getattr(result, "interrupts", ())
        if interrupts:
            state["__interrupt__"] = [
                {
                    "value": getattr(item, "value", None),
                    "id": getattr(item, "id", None),
                }
                for item in interrupts
            ]
        return state
    return dict(result)


def run_assessment(
    claim_id: str,
    role: str = "claims_officer",
    checkpointer=None,
    thread_id: str | None = None,
):
    """Run assessment until it pauses for the mandatory human-review interrupt."""
    from knowledgehub.infrastructure.checkpointing import sqlite_checkpointer

    if role not in {"claims_officer", "claims_reviewer"}:
        raise PermissionDeniedError("Recognised internal role required")
    thread_id = thread_id or str(uuid4())
    config = {
        "recursion_limit": get_settings().max_graph_steps,
        "configurable": {"thread_id": thread_id},

    }
    initial_state = {
        "claim_id": claim_id,
        "role": role,
        "steps": 0,
        "tools_called": [],
        "knowledge_results": [],
    }

    if checkpointer is not None:
        graph = build_assessment_graph(checkpointer, role=role)
        result = _normalise_graph_output(graph.invoke(initial_state, config=config))
    else:
        with sqlite_checkpointer() as saver:
            graph = build_assessment_graph(saver, role=role)
            result = _normalise_graph_output(graph.invoke(initial_state, config=config))
    return {**result, "thread_id": thread_id}


def resume_assessment(
    thread_id: str,
    reviewer_decision: ReviewerDecision | dict,
    *,
    role: str = "claims_reviewer",
):
    """Resume a paused graph using LangGraph Command(resume=...)."""
    from langgraph.types import Command
    from knowledgehub.infrastructure.checkpointing import sqlite_checkpointer

    if role != "claims_reviewer":
        raise PermissionDeniedError("Only a claims reviewer may resume human review")
    decision = (
        reviewer_decision
        if isinstance(reviewer_decision, ReviewerDecision)
        else ReviewerDecision.model_validate(reviewer_decision)
    )
    config = {
        "recursion_limit": get_settings().max_graph_steps,
        "configurable": {"thread_id": thread_id},

    }
    with sqlite_checkpointer() as saver:
        graph = build_assessment_graph(saver, role=role)
        return _normalise_graph_output(
            graph.invoke(Command(resume=decision.model_dump(mode="json")), config=config)
        )
