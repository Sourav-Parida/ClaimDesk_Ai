"""Combine deterministic policy checks and SOP-based evidence recommendations."""


def synthesize_recommendation(claim, coverage, evidence_finding):
    """Build a preliminary recommendation without changing claim evidence."""
    claim = claim if isinstance(claim, dict) else {}
    coverage = coverage if isinstance(coverage, dict) else {}
    evidence_finding = evidence_finding if isinstance(evidence_finding, dict) else {}
    active = coverage.get('policy_active_on_date')
    coverage_result = coverage.get('coverage_result')
    missing = claim.get('evidence_missing')

    policy_valid = (coverage.get('ok', True) is True and isinstance(active, bool)
                    and isinstance(coverage_result, str)
                    and coverage_result in {'not_covered', 'needs_review', 'covered'})
    evidence_valid = isinstance(missing, list)

    if not policy_valid:
        policy_code = 'needs_review_manually'
    elif not active:
        policy_code = 'Policy_was_Not_active'
    elif coverage_result == 'not_covered':
        policy_code = 'Coverage_not_covered_under_policy'
    elif coverage_result == 'needs_review':
        policy_code = 'needs_review_manually'
    else:
        policy_code = 'no_issue'

    # The recorded missing list remains authoritative and is not edited by the LLM.
    if not evidence_valid:
        recorded_evidence_code = 'needs_review_manually'
    elif missing:
        recorded_evidence_code = 'needs_more_information'
    else:
        recorded_evidence_code = 'no_issue'

    allowed = {'needs_more_information', 'needs_review_manually', 'no_issue'}
    specialist_code = evidence_finding.get('recommendation')
    specialist_reason = evidence_finding.get('recommendation_reason')
    citations = evidence_finding.get('citations')
    specialist_valid = (
        evidence_finding.get('status') == 'completed'
        and isinstance(specialist_code, str) and specialist_code in allowed
        and isinstance(specialist_reason, str) and bool(specialist_reason.strip())
        and isinstance(citations, list) and bool(citations)
        and all(isinstance(item, str) and item for item in citations)
    )
    if not specialist_valid:
        specialist_code = 'needs_review_manually'
        specialist_reason = 'Evidence specialist analysis or verified SOP citations unavailable.'
        citations = []

    reasons = [
        {'source': 'policy_rules', 'reason': policy_code, 'citations': []},
        {'source': 'claim_record', 'reason': recorded_evidence_code, 'citations': []},
        {'source': 'evidence_specialist', 'reason': f'{specialist_code}: {specialist_reason}', 'citations': citations},
    ]
    # Keep each concern once and leave out no-issue results.
    codes = []
    for code in (policy_code, recorded_evidence_code, specialist_code):
        if code != 'no_issue' and code not in codes:
            codes.append(code)

    # Use the recorded evidence concern first, if there is one.
    evidence_code = specialist_code
    if recorded_evidence_code != 'no_issue':
        evidence_code = recorded_evidence_code

    # A case can be ready if there are no concerns, or one side needs manual review.
    ready = False
    if policy_valid and evidence_valid and specialist_valid:
        if not codes:
            ready = True
        elif codes == ['needs_review_manually']:
            if policy_code == 'no_issue' or evidence_code == 'no_issue':
                ready = True
    return {
        'recommendation': 'ready_for_human_review_Can_be_approved' if ready else ' and '.join(codes),
        'recommendation_reasons': reasons,
    }
