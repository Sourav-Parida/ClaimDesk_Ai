"""LangGraph claim assessment with parallel specialists and human review."""

from langgraph.graph import END, START, StateGraph

from claimdesk_ai.workflows import nodes
from claimdesk_ai.workflows.state import ClaimState


def build_graph(saver=None):
    """Compile the multi-agent claim graph, optionally with a persistent checkpointer."""
    graph = StateGraph(ClaimState)
    for name in ("load_claim", "check_policy", "retrieve_evidence", "calculate_estimate",
                 "supervisor", "policy_specialist", "evidence_specialist", "coordinator",
                 "prepare_assessment", "human_review"):
        graph.add_node(name, getattr(nodes, name))

    graph.add_edge(START, "load_claim")
    graph.add_conditional_edges(
        "load_claim", lambda state: "check_policy" if state.get("claim") else END,
        ["check_policy", END],
    )
    graph.add_edge("check_policy", "retrieve_evidence")
    graph.add_edge("retrieve_evidence", "calculate_estimate")
    graph.add_edge("calculate_estimate", "supervisor")

    def route_to_specialists(state):
        # Model routing can request additional work but may not skip either safety specialist.
        selected = {name for name in state.get("analyses", []) if name in {"policy", "evidence"}}
        selected.update({"policy", "evidence"})
        return [f"{name}_specialist" for name in sorted(selected)]

    graph.add_conditional_edges("supervisor", route_to_specialists)
    graph.add_edge(["policy_specialist", "evidence_specialist"], "coordinator")
    graph.add_edge("coordinator", "prepare_assessment")
    graph.add_edge("prepare_assessment", "human_review")
    graph.add_edge("human_review", END)
    return graph.compile(checkpointer=saver)
