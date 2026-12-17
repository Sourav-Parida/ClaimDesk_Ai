from typing_extensions import TypedDict


class ClaimState(TypedDict, total=False):
    claim_id: str
    claim: dict
    policy: dict
    passages: list
    estimate: dict
    report: dict
    status: str
    decision: dict
    policy_finding: dict
    evidence_finding: dict
    analyses: list
    supervisor_decision: dict
    coordinated_findings: dict
