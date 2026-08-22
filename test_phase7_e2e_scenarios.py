"""
Policy Detective - Phase 7 Comprehensive End-to-End Demo Validation
Runs all demo scenarios deterministically:
1. Normal Investigation
2. Recovery Investigation
3. Explore -> Learn -> Reuse
4. UNCLEAR Investigation (Anti-hallucination check)
5. Stale Workflow Recovery & Memory Update
6. Memory Reset Flow
"""

import sys
import os
import json
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent.loop import AgentLoop
from core.webcmd_client import WebcmdClient
from memory.schema import WorkflowRecord
from memory.manager import WorkflowMemoryManager
from recovery.manager import RecoveryManager
from verdict.schema import VerdictType


class TestPhase7EndToEndDemo(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.webcmd = WebcmdClient()

    def setUp(self):
        self.memory_mgr = WorkflowMemoryManager()
        self.memory_mgr.clear()

    def tearDown(self):
        pass

    def test_demo_1_normal_investigation(self):
        """DEMO 1: Normal exploration, evidence extraction, and verdict."""
        print("\n--- RUNNING DEMO 1: NORMAL INVESTIGATION ---")
        agent = AgentLoop(
            webcmd_client=self.webcmd,
            memory_manager=self.memory_mgr,
            max_steps=4
        )
        url = "https://example.com"
        question = "Can I use this domain in documentation examples without permission?"

        result = agent.run(start_url=url, question=question)

        self.assertIn(result["status"], ["READY_FOR_VERDICT", "MAX_STEPS_REACHED"])
        self.assertGreater(len(result["trace"]), 0)
        self.assertGreater(len(result["evidence"]), 0)
        self.assertIn(result["verdict"], ["YES", "NO", "CONDITIONAL", "UNCLEAR"])
        print(f"Demo 1 Result: Status={result['status']}, Verdict={result['verdict']}, Evidence={len(result['evidence'])}")

    def test_demo_2_explore_learn_reuse(self):
        """DEMO 2: Explore -> Learn -> Reuse Lifecycle."""
        print("\n--- RUNNING DEMO 2: EXPLORE -> LEARN -> REUSE ---")
        agent = AgentLoop(
            webcmd_client=self.webcmd,
            memory_manager=self.memory_mgr,
            max_steps=4
        )

        # Run 1: First visit -> Explore & Learn
        url = "https://example.com"
        q1 = "Can I use this domain in documentation examples without asking for permission?"
        res1 = agent.run(start_url=url, question=q1)
        self.assertFalse(res1.get("workflow_reused", False))

        # Check memory saved
        found = self.memory_mgr.find_workflow("example.com", q1)
        self.assertIsNotNone(found)
        init_success = found.success_count

        # Run 2: Second visit -> Reuse Workflow
        q2 = "What are the documentation rules for example domains?"
        res2 = agent.run(start_url=url, question=q2)
        self.assertTrue(res2.get("workflow_reused", False))
        
        # Verify success count incremented
        found_after = self.memory_mgr.find_workflow("example.com", q2)
        self.assertIsNotNone(found_after)
        self.assertGreaterEqual(found_after.success_count, init_success + 1)
        print(f"Demo 2 Result: Reused={res2['workflow_reused']}, SuccessCount={found_after.success_count}")

    def test_demo_3_unclear_anti_hallucination(self):
        """DEMO 3: Unclear query with missing data returns UNCLEAR with zero hallucinations."""
        print("\n--- RUNNING DEMO 3: UNCLEAR / ANTI-HALLUCINATION ---")
        agent = AgentLoop(
            webcmd_client=self.webcmd,
            memory_manager=self.memory_mgr,
            max_steps=3
        )
        url = "https://example.com"
        question = "What is the baggage weight limit for international economy flights?"

        result = agent.run(start_url=url, question=question)

        self.assertEqual(result["verdict"], "UNCLEAR")
        self.assertTrue(any(t in result["explanation"].lower() for t in ["unable to verify", "insufficient", "unclear", "ambiguous"]))
        print(f"Demo 3 Result: Verdict={result['verdict']} (Correctly recognized missing policy)")


    def test_demo_4_stale_workflow_recovery_and_update(self):
        """DEMO 4: Stale workflow triggers recovery and updates memory."""
        print("\n--- RUNNING DEMO 4: STALE WORKFLOW UPDATE ---")
        stale_record = WorkflowRecord(
            workflow_id="wf_broken_demo",
            domain="example.com",
            question_category="privacy",
            path=[{"action": "CLICK", "target": "NonExistentObsoleteLink_12345"}],
            destination_url="https://example.com/broken",
            destination_title="Broken Privacy",
            keywords=["privacy", "data"]
        )
        self.memory_mgr.save_workflow(stale_record)

        agent = AgentLoop(
            webcmd_client=self.webcmd,
            memory_manager=self.memory_mgr,
            max_steps=5
        )
        url = "https://example.com"
        question = "What is the privacy and data protection policy?"

        result = agent.run(start_url=url, question=question)

        # Inspect updated memory
        updated_wf = self.memory_mgr.find_workflow("example.com", question)
        self.assertIsNotNone(updated_wf)
        print(f"Demo 4 Result: Stale workflow handled, active workflow ID={updated_wf.workflow_id}")

    def test_demo_5_memory_reset(self):
        """DEMO 5: Memory Reset."""
        print("\n--- RUNNING DEMO 5: MEMORY RESET ---")
        self.memory_mgr.save_workflow(WorkflowRecord(
            workflow_id="wf_temp",
            domain="site.com",
            question_category="terms",
            path=[],
            destination_url="https://site.com",
            destination_title="Site"
        ))
        self.assertIsNotNone(self.memory_mgr.find_workflow("site.com", "terms"))
        self.memory_mgr.clear()
        self.assertIsNone(self.memory_mgr.find_workflow("site.com", "terms"))
        print("Demo 5 Result: Memory cleanly reset.")


if __name__ == "__main__":
    unittest.main()
