"""
Unit tests for Phase 6 Frontend Server and API routes
"""

import json
import unittest
from unittest.mock import patch, MagicMock
from server import app


class TestPhase6Server(unittest.TestCase):

    def setUp(self):
        self.client = app.test_client()

    def test_1_health_endpoint(self):
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(data["service"], "Policy Detective")

    def test_2_memory_endpoint(self):
        res = self.client.get("/api/memory")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIsInstance(data, dict)

    def test_3_static_index_html(self):
        res = self.client.get("/")
        self.addCleanup(res.close)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"POLICY DETECTIVE", res.data)
        self.assertIn(b"Investigation Trace", res.data)

    def test_4_investigate_validation_errors(self):
        # Empty payload
        res = self.client.post("/api/investigate", json={})
        self.assertEqual(res.status_code, 400)

        # Missing question
        res = self.client.post("/api/investigate", json={"url": "https://example.com"})
        self.assertEqual(res.status_code, 400)

    @patch("server.AgentLoop")
    def test_5_investigate_successful_dispatch(self, mock_agent_class):
        mock_instance = MagicMock()
        mock_instance.run.return_value = {
            "status": "READY_FOR_VERDICT",
            "verdict": "YES",
            "explanation": "Permitted in examples.",
            "conditions": [],
            "evidence": [{"claim": "Permitted", "evidence_text": "Allowed without permission"}],
            "workflow_reused": False,
            "confidence": "high",
            "trace": []
        }
        mock_agent_class.return_value = mock_instance

        res = self.client.post("/api/investigate", json={
            "url": "https://example.com",
            "question": "Can I use this domain?"
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["result"]["verdict"], "YES")


if __name__ == "__main__":
    unittest.main()
