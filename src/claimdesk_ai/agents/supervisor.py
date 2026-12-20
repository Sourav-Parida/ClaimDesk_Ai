"""Deterministic selection of the mandatory claim specialists."""


def select_specialists(state):
    """Retain the existing supervisor decision shape without a model call."""
    return {
        "specialists": ["evidence", "policy"],
        "rationale": "Policy and evidence specialist reviews are required for every claim.",
    }
