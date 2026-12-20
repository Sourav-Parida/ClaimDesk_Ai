import unittest
from unittest.mock import patch

from claimdesk_ai.agents.policy_specialist import run_policy_specialist
from claimdesk_ai.schemas.specialists import PolicySpecialistOutput


class FakeChain:
    def __init__(self, outputs):
        self.outputs = iter(outputs)
        self.calls = []

    def invoke(self, values):
        self.calls.append(dict(values))
        result = next(self.outputs)
        if isinstance(result, Exception):
            raise result
        return result


class FakePrompt:
    def __init__(self, chain):
        self.chain = chain

    def __or__(self, other):
        return self.chain


def output(citations):
    return PolicySpecialistOutput(summary='Policy summary', findings=['Policy finding'], citations=citations, recommendation='needs_review_manually')


class PolicySpecialistTests(unittest.TestCase):
    def run_with(self, responses):
        chain = FakeChain(responses)
        with patch('langchain_core.prompts.ChatPromptTemplate.from_messages', return_value=FakePrompt(chain)), \
             patch('langchain_google_genai.ChatGoogleGenerativeAI') as model, \
             patch('claimdesk_ai.agents.policy_specialist.get_gemini_api_key', return_value='test-key'):
            model.return_value.with_structured_output.return_value = object()
            result = run_policy_specialist({}, {}, [{'source_type': 'policy', 'chunk_id': 'POL-1', 'text': 'Policy text'}])
        return result, chain

    def test_invalid_citation_retried_with_allowed_ids(self):
        result, chain = self.run_with([output(['WRONG']), output(['POL-1'])])
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['recommendation'], 'needs_review_manually')
        self.assertEqual(result['citations'], ['POL-1'])
        self.assertEqual(len(chain.calls), 2)
        self.assertIn('POL-1', chain.calls[1]['allowed_ids'])
        self.assertIn('previous citations', chain.calls[1]['citation_feedback'])

    def test_invalid_or_missing_citations_still_require_review(self):
        result, chain = self.run_with([output([]), output(['WRONG'])])
        self.assertEqual(result['status'], 'needs_review')
        self.assertEqual(result['recommendation'], 'needs_review_manually')
        self.assertEqual(result['citations'], [])
        self.assertEqual(len(chain.calls), 2)

    def test_model_exception_falls_back_to_manual_review(self):
        result, chain = self.run_with([RuntimeError('private diagnostic')])
        self.assertEqual(result['status'], 'needs_review')
        self.assertEqual(result['recommendation'], 'needs_review_manually')
        self.assertNotIn('private diagnostic', str(result))
        self.assertEqual(len(chain.calls), 1)


if __name__ == '__main__':
    unittest.main()
