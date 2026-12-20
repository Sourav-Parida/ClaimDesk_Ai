import unittest
from pydantic import ValidationError
from claimdesk_ai.agents.coordinator import synthesize_recommendation
from claimdesk_ai.schemas.specialists import EvidenceSpecialistOutput, PolicySpecialistOutput


def finding(code):
    return {'status': 'completed', 'recommendation': code, 'citations': ['source-1']}


class RecommendationCodesTests(unittest.TestCase):
    def test_both_no_issue_are_required_for_ready(self):
        result = synthesize_recommendation({}, {}, finding('no_issue'), finding('no_issue'))
        self.assertEqual(result['recommendation'], 'ready_for_human_review_Can_be_approved')
        self.assertEqual(len(result['recommendation_reasons']), 2)

    def test_both_concerns_are_preserved(self):
        result = synthesize_recommendation({}, {}, finding('Policy_was_Not_active'), finding('needs_more_information'))
        self.assertEqual(result['recommendation'], 'Policy_was_Not_active and needs_more_information')
        self.assertEqual(result['recommendation_reasons'][1]['citations'], ['source-1'])

    def test_coverage_not_covered(self):
        result = synthesize_recommendation({}, {}, finding('Coverage_not_covered_under_policy'), finding('no_issue'))
        self.assertEqual(result['recommendation'], 'Coverage_not_covered_under_policy')

    def test_one_manual_review_and_one_no_issue_is_ready(self):
        for policy, evidence in ((finding('needs_review_manually'), finding('no_issue')),
                                 (finding('no_issue'), finding('needs_review_manually'))):
            result = synthesize_recommendation({}, {}, policy, evidence)
            self.assertEqual(result['recommendation'], 'ready_for_human_review_Can_be_approved')
            self.assertIn('needs_review_manually', [r['reason'] for r in result['recommendation_reasons']])

    def test_two_manual_reviews_are_not_all_good(self):
        result = synthesize_recommendation({}, {}, finding('needs_review_manually'), finding('needs_review_manually'))
        self.assertEqual(result['recommendation'], 'needs_review_manually')

    def test_missing_failed_or_unknown_specialist_cannot_produce_ready(self):
        for policy in ({}, {'status':'needs_review','recommendation':'no_issue'}, finding('unexpected')):
            result = synthesize_recommendation({}, {}, policy, finding('no_issue'))
            self.assertEqual(result['recommendation'], 'needs_review_manually')

    def test_schema_rejects_free_text(self):
        for model in (PolicySpecialistOutput, EvidenceSpecialistOutput):
            with self.assertRaises(ValidationError):
                model(summary='summary', recommendation='looks fine')


if __name__ == '__main__':
    unittest.main()
