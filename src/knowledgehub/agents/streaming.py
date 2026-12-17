"""Safe workflow progress streaming; never emit private model reasoning."""
from uuid import uuid4

from knowledgehub.agents.workflow import build_assessment_graph
from knowledgehub.infrastructure.checkpointing import sqlite_checkpointer
from knowledgehub.config.settings import get_settings


def stream_assessment(
    claim_id: str,
    role: str = "claims_officer",
    checkpointer=None,
    thread_id: str | None = None,
):
    if role not in {"claims_officer", "claims_reviewer"}:
        raise PermissionError("A recognised internal role is required")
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

    def _stream(graph):
        paused_for_review = False
        for update in graph.stream(
            initial_state,
            config=config,
            stream_mode="updates",
        ):
            for node_name, node_update in update.items():
                if node_name == "__interrupt__":
                    paused_for_review = True
                    yield {
                        "event": "human_review_required",
                        "thread_id": thread_id,
                    }
                else:
                    yield {
                        "event": "workflow_step",
                        "step": node_name,
                        "thread_id": thread_id,
                    }
        yield {
            "event": "awaiting_reviewer" if paused_for_review else "workflow_completed",
            "thread_id": thread_id,
        }

    if checkpointer is not None:
        yield from _stream(build_assessment_graph(checkpointer, role=role))
    else:
        with sqlite_checkpointer() as saver:
            yield from _stream(build_assessment_graph(saver, role=role))
