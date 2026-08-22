"""
Unit tests for Policy Detective Phase 4 Recovery Manager:
- Level 1: Retry
- Level 2: Browser Escalation
- Level 3: Site Search
- Level 4: Related Links
- Level 5: Document / PDF
- Level 6: Re-plan (Groq decision layer)
- Level 7: Unable to Verify
- Recovery Budget and Safety constraints
"""

import unittest
from unittest.mock import MagicMock
from agent.action_schema import ActionType, AgentAction, TraceStep
from agent.action_validator import ActionValidator
from agent.decision_engine import DecisionEngine
from recovery.schema import RecoveryStrategy, RecoveryAttempt, RecoveryState
from recovery.manager import RecoveryManager
from verdict.schema import VerdictType


class TestRecoveryManager(unittest.TestCase):

    def setUp(self):
        self.validator = ActionValidator()
        self.decision_engine = MagicMock()
        self.manager = RecoveryManager(
            validator=self.validator,
            decision_engine=self.decision_engine,
            max_retries_per_action=1,
            max_recovery_attempts=5
        )

    def test_1_retry_succeeds(self):
        failed_action = AgentAction(action=ActionType.CLICK, target="FAQ", reason="Look for FAQ")
        recovery_action = self.manager.determine_recovery_action(
            failed_action=failed_action,
            failure_error="Temporary timeout",
            current_url="https://example.com",
            current_observation="<page>FAQ link</page>",
            question="Where is the policy?",
            history=[]
        )
        self.assertEqual(recovery_action.action, ActionType.CLICK)
        self.assertEqual(recovery_action.target, "FAQ")
        self.assertEqual(len(self.manager.state.attempts), 1)
        self.assertEqual(self.manager.state.attempts[0].strategy, RecoveryStrategy.RETRY)

    def test_2_retry_fails_and_escalates_to_search_or_links(self):
        failed_action = AgentAction(action=ActionType.CLICK, target="FAQ", reason="Look for FAQ")
        # Attempt 1: Retry
        self.manager.determine_recovery_action(
            failed_action=failed_action,
            failure_error="Temporary timeout",
            current_url="https://example.com",
            current_observation="<page>FAQ link</page>",
            question="Can I get a refund?",
            history=[]
        )
        # Attempt 2: After retry failed, escalates to Site Search
        recovery_action_2 = self.manager.determine_recovery_action(
            failed_action=failed_action,
            failure_error="Still failing",
            current_url="https://example.com",
            current_observation="<page>Content</page>",
            question="Can I get a refund?",
            history=[]
        )
        self.assertEqual(recovery_action_2.action, ActionType.SEARCH)
        self.assertIn("refund", recovery_action_2.target.lower())

    def test_3_browser_escalation_works_when_required(self):
        failed_fetch = AgentAction(action=ActionType.FETCH_URL, target="https://example.com/dynamic", reason="Fetch dynamic page")
        recovery_action = self.manager.determine_recovery_action(
            failed_action=failed_fetch,
            failure_error="Client requires JavaScript execution",
            current_url="https://example.com",
            current_observation="Requires JS",
            question="Policy query",
            history=[]
        )
        # Level 1 retries fetch once
        # Next escalation upgrades to BROWSER_NAVIGATE
        recovery_action_2 = self.manager.determine_recovery_action(
            failed_action=failed_fetch,
            failure_error="Fetch still blocked",
            current_url="https://example.com",
            current_observation="Requires JS",
            question="Policy query",
            history=[]
        )
        self.assertEqual(recovery_action_2.action, ActionType.BROWSER_NAVIGATE)
        self.assertEqual(recovery_action_2.target, "https://example.com/dynamic")

    def test_4_site_search_recovery(self):
        failed_action = AgentAction(action=ActionType.CLICK, target="Help", reason="Help")
        # Mark retry as used
        self.manager.state.strategies_used.add(RecoveryStrategy.RETRY.value)
        self.manager.state.strategies_used.add(RecoveryStrategy.BROWSER_ESCALATION.value)

        recovery_action = self.manager.determine_recovery_action(
            failed_action=failed_action,
            failure_error="No button found",
            current_url="https://example.com",
            current_observation="<page>No links</page>",
            question="What is the cancellation policy?",
            history=[]
        )
        self.assertEqual(recovery_action.action, ActionType.SEARCH)
        self.assertIn("cancellation", recovery_action.target.lower())

    def test_5_related_link_recovery(self):
        failed_action = AgentAction(action=ActionType.CLICK, target="MissingLink", reason="Link")
        # Mark retry, escalation, search as used
        self.manager.state.strategies_used.add(RecoveryStrategy.RETRY.value)
        self.manager.state.strategies_used.add(RecoveryStrategy.BROWSER_ESCALATION.value)
        self.manager.state.strategies_used.add(RecoveryStrategy.SITE_SEARCH.value)

        obs = '<div><link href="https://example.com/terms">Terms and Conditions</link></div>'
        recovery_action = self.manager.determine_recovery_action(
            failed_action=failed_action,
            failure_error="Link missing",
            current_url="https://example.com",
            current_observation=obs,
            question="Terms policy",
            history=[]
        )
        self.assertEqual(recovery_action.action, ActionType.OPEN_LINK)
        self.assertIn("terms", recovery_action.target.lower())

    def test_6_7_recovery_budget_prevents_infinite_loops(self):
        failed_action = AgentAction(action=ActionType.CLICK, target="LoopBtn", reason="Loop")
        # Exhaust budget
        for _ in range(6):
            self.manager.determine_recovery_action(
                failed_action=failed_action,
                failure_error="Fail",
                current_url="https://example.com",
                current_observation="Nothing",
                question="Policy",
                history=[]
            )
        
        # When exhausted, level 7 is triggered
        exhausted_action = self.manager.determine_recovery_action(
            failed_action=failed_action,
            failure_error="Fail",
            current_url="https://example.com",
            current_observation="Nothing",
            question="Policy",
            history=[]
        )
        self.assertEqual(exhausted_action.action, ActionType.CONCLUDE)
        self.assertIn("Unable to verify", exhausted_action.reason)

    def test_8_9_replan_invokes_groq_and_passes_validator(self):
        failed_action = AgentAction(action=ActionType.CLICK, target="Btn", reason="Btn")
        # Mark levels 1 to 5 as used
        for s in [RecoveryStrategy.RETRY, RecoveryStrategy.BROWSER_ESCALATION, RecoveryStrategy.SITE_SEARCH, RecoveryStrategy.RELATED_LINKS, RecoveryStrategy.DOCUMENT_PDF]:
            self.manager.state.strategies_used.add(s.value)

        # Mock LLM decision response
        self.decision_engine.decide_next_action.return_value = {
            "action": "BROWSER_NAVIGATE",
            "target": "https://example.com/alternative-policy",
            "reason": "Re-planned to check alternative policy URL",
            "confidence": 0.9
        }

        recovery_action = self.manager.determine_recovery_action(
            failed_action=failed_action,
            failure_error="All prior strategies failed",
            current_url="https://example.com",
            current_observation="<page>Root</page>",
            question="Policy question",
            history=[]
        )
        self.assertEqual(recovery_action.action, ActionType.BROWSER_NAVIGATE)
        self.assertEqual(recovery_action.target, "https://example.com/alternative-policy")
        self.assertTrue(self.validator.validate(recovery_action.to_dict()).valid)

    def test_10_exhausted_recovery_returns_unclear(self):
        exhausted_action = self.manager._level_7_unable_to_verify()
        self.assertEqual(exhausted_action.action, ActionType.CONCLUDE)
        self.assertEqual(exhausted_action.confidence, 0.0)
        self.assertIn("Unable to verify", exhausted_action.reason)


if __name__ == "__main__":
    unittest.main()
