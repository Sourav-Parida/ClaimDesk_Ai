"""Combine the policy and evidence specialists' structured recommendations."""


def synthesize_recommendation(claim, coverage, policy_finding, evidence_finding):
    """Allow one manual-review concern when the other specialist has no issue."""
    permitted = {
        'policy': {'Policy_was_Not_active', 'Coverage_not_covered_under_policy', 'needs_review_manually', 'no_issue'},
        'evidence': {'needs_more_information', 'needs_review_manually', 'no_issue'},
    }
    reasons = []
    codes = []
    successful = True
    for name, finding in (('policy', policy_finding), ('evidence', evidence_finding)):
        finding = finding if isinstance(finding, dict) else {}
        code = finding.get('recommendation')
        if finding.get('status') != 'completed' or code not in permitted[name]:
            successful = False
            code = 'needs_review_manually'
        reasons.append({'source': f'{name}_specialist', 'reason': code,
                        'citations': finding.get('citations') or []})
        if code != 'no_issue' and code not in codes:
            codes.append(code)
    # A single completed manual-review finding is ready for human review, not approval.
    ready = successful and (
            not codes 
            or (
                len(codes) == 1 
                and codes[0] == 'needs_review_manually'
                and sum(r['reason'] == 'needs_review_manually' for r in reasons) == 1
            )
        )
    return {'recommendation': 'ready_for_human_review_Can_be_approved' if ready else ' and '.join(codes),
            'recommendation_reasons': reasons}
