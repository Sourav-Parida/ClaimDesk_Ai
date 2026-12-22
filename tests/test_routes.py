"""Basic API tests: python -m unittest discover -s tests"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fastapi.testclient import TestClient
from claimdesk_ai.api.main import app


class TestRoutes(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_health(self):
        self.assertEqual(self.client.get("/health").status_code, 200)

    @patch("claimdesk_ai.api.routes.claims.get_claim_details")
    def test_claim(self, get_claim):
        get_claim.return_value = {"ok": True, "claim": {"claim_id": "CLM-0001"}}
        response = self.client.get("/claims/CLM-0001")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["claim_id"], "CLM-0001")

    @patch("claimdesk_ai.api.routes.claims.get_claim_details", return_value={"ok": False})
    def test_claim_not_found(self, get_claim):
        self.assertEqual(self.client.get("/claims/CLM-0001").status_code, 404)

    @patch("claimdesk_ai.api.routes.claims.run_claim_assistant", return_value={"answer": "Hello"})
    @patch("claimdesk_ai.api.routes.claims.open_chat")
    def test_claim_assistant(self, open_chat, assistant):
        response = self.client.post("/claims/assistant", json={"question": "Hello"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["answer"], "Hello")

    @patch("claimdesk_ai.api.routes.knowledge.ask")
    @patch("claimdesk_ai.api.routes.knowledge.standalone_question", return_value="Question?")
    @patch("claimdesk_ai.api.routes.knowledge.open_chat")
    def test_knowledge_query(self, open_chat, standalone, ask):
        ask.return_value = {"answer": "Answer", "citations": [], "retrieved_chunks": [], "abstained": False}
        response = self.client.post("/knowledge/query", json={"question": "Question?", "mode": "bm25"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["answer"], "Answer")

    @patch("claimdesk_ai.api.routes.reviews.generate_preliminary_assessment", return_value={"ok": True})
    def test_preliminary_assessment(self, generate):
        self.assertEqual(self.client.post("/claims/CLM-0001/preliminary-assessment").status_code, 200)

    @patch("claimdesk_ai.api.routes.reviews.decide", return_value={"ok": True})
    def test_review_decision(self, decide):
        response = self.client.post("/reviews/1/decision", json={"decision": "approve", "reason": "Reviewed"})
        self.assertEqual(response.status_code, 200)

    @patch("claimdesk_ai.api.routes.reviews.submit_review_run", side_effect=KeyError("missing"))
    def test_missing_report(self, submit):
        self.assertEqual(self.client.post("/reviews/1/submit").status_code, 404)

    def test_review_lists(self):
        for route, service in [("cases", "review_cases"), ("generated-reports", "generated_reports")]:
            with self.subTest(route=route), patch(f"claimdesk_ai.api.routes.reviews.{service}", return_value=[]):
                self.assertEqual(self.client.get(f"/reviews/{route}").json(), [])

    def test_invalid_requests(self):
        self.assertEqual(self.client.post("/claims/assistant", json={"question": ""}).status_code, 422)
        self.assertEqual(self.client.post("/knowledge/query", json={"question": ""}).status_code, 422)
        self.assertEqual(self.client.post("/claims/invalid/preliminary-assessment").status_code, 422)
        self.assertEqual(self.client.post("/reviews/1/decision", json={"decision": "approve"}).status_code, 422)

    @patch("claimdesk_ai.api.routes.reviews.pending_reviews", return_value=[])
    def test_pending_reviews(self, pending_reviews):
        response = self.client.get("/reviews/pending")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])


if __name__ == "__main__":
    unittest.main()
