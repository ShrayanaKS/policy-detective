"""
Unit tests for Policy Detective Phase 2 components:
- ActionValidator
- ActionSchema
- DecisionEngine
- AgentLoop state handling, trace recording, and stopping conditions
"""

import unittest
from unittest.mock import MagicMock
from agent.action_schema import ActionType, AgentAction, ValidationResult
from agent.action_validator import ActionValidator
from agent.decision_engine import DecisionEngine
from agent.loop import AgentLoop
from core.webcmd_client import BrowserObservation, FetchObservation


class TestActionValidator(unittest.TestCase):

    def test_1_valid_action_accepted(self):
        raw = {
            "action": "CLICK",
            "target": "FAQ",
            "reason": "Looking for refund policy",
            "confidence": 0.95
        }
        res = ActionValidator.validate(raw)
        self.assertTrue(res.valid)
        self.assertIsNotNone(res.action)
        self.assertEqual(res.action.action, ActionType.CLICK)
        self.assertEqual(res.action.target, "FAQ")

    def test_2_invalid_action_rejected(self):
        raw = {
            "action": "RUN_SHELL_COMMAND",
            "command": "rm -rf /",
            "reason": "malicious action"
        }
        res = ActionValidator.validate(raw)
        self.assertFalse(res.valid)
        self.assertEqual(res.error, "UNSUPPORTED_ACTION")
        self.assertIn("not allowed", res.rejection_reason)

    def test_3_malformed_llm_output_handled(self):
        res1 = ActionValidator.validate("not a json object")
        self.assertFalse(res1.valid)
        self.assertEqual(res1.error, "MALFORMED_OUTPUT")

        res2 = ActionValidator.validate(12345)
        self.assertFalse(res2.valid)
        self.assertEqual(res2.error, "MALFORMED_OUTPUT")

    def test_4_missing_action_field_handled(self):
        raw = {"target": "FAQ", "reason": "No action specified"}
        res = ActionValidator.validate(raw)
        self.assertFalse(res.valid)
        self.assertEqual(res.error, "MISSING_ACTION")

    def test_empty_target_for_navigate_rejected(self):
        raw = {"action": "BROWSER_NAVIGATE", "target": ""}
        res = ActionValidator.validate(raw)
        self.assertFalse(res.valid)
        self.assertEqual(res.error, "EMPTY_TARGET")


class TestAgentLoop(unittest.TestCase):

    def setUp(self):
        self.mock_client = MagicMock()
        self.mock_client.create_session.return_value = "session_mock_123"
        self.mock_client.close_session.return_value = True
        self.mock_memory = MagicMock()
        self.mock_memory.find_workflow.return_value = None


    def test_5_agent_stops_on_conclude(self):
        # Initial navigation returns sample page
        self.mock_client.browser_navigate.return_value = BrowserObservation(
            ok=True,
            url="https://example.com",
            title="Example Domain",
            page_id="p1",
            snapshot="<page># Example Domain</page>"
        )

        mock_decision = MagicMock()
        mock_decision.decide_next_action.return_value = {
            "action": "CONCLUDE",
            "target": "",
            "reason": "Found required policy information",
            "confidence": 0.99
        }

        loop = AgentLoop(
            webcmd_client=self.mock_client,
            decision_engine=mock_decision,
            memory_manager=self.mock_memory,
            max_steps=6
        )


        result = loop.run("https://example.com", "What is the policy?")
        self.assertEqual(result["status"], "READY_FOR_VERDICT")
        self.assertEqual(len(result["trace"]), 1)
        self.assertEqual(result["trace"][0]["llm_action"]["action"], "CONCLUDE")
        self.mock_client.close_session.assert_called_once_with("session_mock_123")

    def test_6_agent_stops_at_max_agent_steps(self):
        self.mock_client.browser_navigate.return_value = BrowserObservation(
            ok=True,
            url="https://example.com",
            title="Example Domain",
            page_id="p1",
            snapshot="<page>Content</page>"
        )
        self.mock_client.open_link.return_value = BrowserObservation(
            ok=True,
            url="https://example.com/more",
            title="More",
            page_id="p2",
            snapshot="<page>More Content</page>"
        )

        # Decision engine keeps proposing SNAPSHOT without concluding
        mock_decision = MagicMock()
        mock_decision.decide_next_action.return_value = {
            "action": "SNAPSHOT",
            "target": "",
            "reason": "Inspecting further",
            "confidence": 0.7
        }
        self.mock_client.browser_snapshot.return_value = BrowserObservation(
            ok=True,
            url="https://example.com/more",
            title="More",
            page_id="p2",
            snapshot="<page>More</page>"
        )

        max_steps = 3
        loop = AgentLoop(
            webcmd_client=self.mock_client,
            decision_engine=mock_decision,
            memory_manager=self.mock_memory,
            max_steps=max_steps
        )


        result = loop.run("https://example.com", "Find policy")
        self.assertEqual(result["status"], "MAX_STEPS_REACHED")
        self.assertEqual(len(result["trace"]), max_steps)

    def test_7_webcmd_failure_is_recorded(self):
        self.mock_client.browser_navigate.return_value = BrowserObservation(
            ok=True,
            url="https://example.com",
            title="Example Domain",
            page_id="p1",
            snapshot="<page>Content</page>"
        )
        # Click action fails
        self.mock_client.open_link.return_value = BrowserObservation(
            ok=False,
            url="https://example.com",
            title="Example Domain",
            page_id="p1",
            snapshot="<page>Content</page>",
            error="Element not found: non_existent_btn"
        )

        mock_decision = MagicMock()
        mock_decision.decide_next_action.side_effect = [
            {"action": "CLICK", "target": "non_existent_btn", "reason": "Try click"},
            {"action": "CONCLUDE", "target": "", "reason": "Stop after failure"}
        ]

        loop = AgentLoop(
            webcmd_client=self.mock_client,
            decision_engine=mock_decision,
            memory_manager=self.mock_memory,
            max_steps=6
        )


        result = loop.run("https://example.com", "Test failure handling")
        self.assertGreaterEqual(len(result["trace"]), 2)
        # Check that the failed click step is present in the trace
        failed_steps = [s for s in result["trace"] if not s["execution"]["success"]]
        self.assertGreater(len(failed_steps), 0)
        self.assertEqual(failed_steps[0]["execution"]["error"], "Element not found: non_existent_btn")


    def test_8_successful_action_creates_trace_entry(self):
        self.mock_client.browser_navigate.return_value = BrowserObservation(
            ok=True,
            url="https://example.com",
            title="Example Domain",
            page_id="p1",
            snapshot="<page>Link</page>"
        )
        self.mock_client.open_link.return_value = BrowserObservation(
            ok=True,
            url="https://example.com/faq",
            title="FAQ Page",
            page_id="p2",
            snapshot="<page>FAQ Content</page>"
        )

        mock_decision = MagicMock()
        mock_decision.decide_next_action.side_effect = [
            {"action": "OPEN_LINK", "target": "https://example.com/faq", "reason": "Navigate to FAQ"},
            {"action": "CONCLUDE", "target": "", "reason": "Found FAQ"}
        ]

        loop = AgentLoop(
            webcmd_client=self.mock_client,
            decision_engine=mock_decision,
            memory_manager=self.mock_memory,
            max_steps=6
        )


        result = loop.run("https://example.com", "Find FAQ")
        self.assertEqual(len(result["trace"]), 2)
        step1 = result["trace"][0]
        self.assertEqual(step1["step"], 1)
        self.assertEqual(step1["url_before"], "https://example.com")
        self.assertEqual(step1["url_after"], "https://example.com/faq")
        self.assertTrue(step1["validation"]["valid"])
        self.assertTrue(step1["execution"]["success"])


if __name__ == "__main__":
    unittest.main()
