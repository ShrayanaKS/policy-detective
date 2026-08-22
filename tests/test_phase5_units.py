"""
Unit tests for Policy Detective Phase 5 Application Workflow Memory:
- Explore -> Learn -> Reuse lifecycle
- Persistence to memory.json
- Stale detection & update
- Safety & security checks
"""

import os
import json
import tempfile
import unittest
from memory.schema import WorkflowRecord
from memory.categorizer import QuestionCategorizer
from memory.manager import WorkflowMemoryManager


class TestWorkflowMemoryManager(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_memory_path = os.path.join(self.temp_dir.name, "test_memory.json")
        self.manager = WorkflowMemoryManager(memory_file=self.temp_memory_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_1_save_a_workflow(self):
        record = WorkflowRecord(
            workflow_id="wf_1",
            domain="example.com",
            question_category="refund",
            path=[{"action": "CLICK", "target": "FAQ"}],
            destination_url="https://example.com/refund",
            destination_title="Refund Policy"
        )
        self.manager.save_workflow(record)
        self.assertTrue(os.path.exists(self.temp_memory_path))
        with open(self.temp_memory_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.assertIn("example.com", data)
        self.assertIn("refund", data["example.com"])

    def test_2_load_a_workflow(self):
        record = WorkflowRecord(
            workflow_id="wf_2",
            domain="example.com",
            question_category="cancellation",
            path=[{"action": "OPEN_LINK", "target": "Cancel"}],
            destination_url="https://example.com/cancel",
            destination_title="Cancel Policy"
        )
        self.manager.save_workflow(record)

        # Reload new manager instance with same file
        new_manager = WorkflowMemoryManager(memory_file=self.temp_memory_path)
        found = new_manager.find_workflow("https://example.com", "Can I cancel?")
        self.assertIsNotNone(found)
        self.assertEqual(found.workflow_id, "wf_2")

    def test_3_find_workflow_by_domain(self):
        domain = QuestionCategorizer.extract_domain("https://sub.example.com/some/path")
        self.assertEqual(domain, "sub.example.com")

    def test_4_find_workflow_by_domain_and_category(self):
        record = WorkflowRecord(
            workflow_id="wf_eligibility",
            domain="example.com",
            question_category="eligibility",
            path=[{"action": "CLICK", "target": "Admissions"}],
            destination_url="https://example.com/admissions",
            destination_title="Eligibility"
        )
        self.manager.save_workflow(record)
        found = self.manager.find_workflow("example.com", "What are the eligibility requirements for students?")
        self.assertIsNotNone(found)
        self.assertEqual(found.question_category, "eligibility")

    def test_5_no_workflow_returns_none(self):
        found = self.manager.find_workflow("unknown.org", "What is the policy?")
        self.assertIsNone(found)

    def test_6_successful_workflow_is_stored(self):
        trace = [
            {"llm_action": {"action": "OPEN_LINK", "target": "FAQ"}, "execution": {"success": True}},
            {"llm_action": {"action": "CONCLUDE", "target": ""}, "execution": {"success": True}}
        ]
        verdict = {
            "verdict": "YES",
            "evidence": [{"claim": "Permitted", "evidence_text": "Allowed"}],
            "source_url": "https://example.com/faq",
            "source_title": "FAQ"
        }
        learned = self.manager.learn_from_investigation("https://example.com", "Can I get a refund?", trace, verdict)
        self.assertIsNotNone(learned)
        self.assertEqual(learned.domain, "example.com")
        self.assertEqual(learned.destination_url, "https://example.com/faq")

    def test_7_failed_workflow_is_not_stored_as_successful(self):
        trace = [{"llm_action": {"action": "CLICK", "target": "Broken"}, "execution": {"success": False}}]
        verdict = {"verdict": "UNCLEAR", "evidence": []}
        learned = self.manager.learn_from_investigation("https://example.com", "Refund?", trace, verdict)
        self.assertIsNone(learned)

    def test_8_reuse_increments_success_count(self):
        record = WorkflowRecord(
            workflow_id="wf_reuse",
            domain="example.com",
            question_category="refund",
            path=[{"action": "CLICK", "target": "FAQ"}],
            destination_url="https://example.com/refund",
            destination_title="Refund Policy",
            success_count=1
        )
        self.manager.save_workflow(record)
        self.manager.record_success("wf_reuse")
        found = self.manager.find_workflow("example.com", "Refund query")
        self.assertEqual(found.success_count, 2)

    def test_9_failed_reuse_increments_failure_count(self):
        record = WorkflowRecord(
            workflow_id="wf_fail",
            domain="example.com",
            question_category="refund",
            path=[{"action": "CLICK", "target": "FAQ"}],
            destination_url="https://example.com/refund",
            destination_title="Refund Policy",
            failure_count=0
        )
        self.manager.save_workflow(record)
        self.manager.record_failure("wf_fail", mark_stale_threshold=3)
        found = self.manager.find_workflow("example.com", "Refund query")
        self.assertEqual(found.failure_count, 1)
        self.assertEqual(found.status, "verified")

    def test_10_stale_workflow_is_not_blindly_reused(self):
        record = WorkflowRecord(
            workflow_id="wf_stale",
            domain="example.com",
            question_category="refund",
            path=[{"action": "CLICK", "target": "FAQ"}],
            destination_url="https://example.com/refund",
            destination_title="Refund Policy",
            status="stale"
        )
        self.manager.save_workflow(record)
        # find_workflow should reject stale workflow
        found = self.manager.find_workflow("example.com", "Can I get a refund?")
        self.assertIsNone(found)

    def test_11_workflow_can_be_updated(self):
        record1 = WorkflowRecord(
            workflow_id="wf_orig",
            domain="example.com",
            question_category="refund",
            path=[{"action": "CLICK", "target": "OldLink"}],
            destination_url="https://example.com/old",
            destination_title="Old"
        )
        self.manager.save_workflow(record1)

        # Update with new path
        record2 = WorkflowRecord(
            workflow_id="wf_orig",
            domain="example.com",
            question_category="refund",
            path=[{"action": "CLICK", "target": "NewLink"}],
            destination_url="https://example.com/new",
            destination_title="New"
        )
        self.manager.save_workflow(record2)
        found = self.manager.find_workflow("example.com", "Can I get a refund?")
        self.assertEqual(found.destination_url, "https://example.com/new")

    def test_12_duplicate_workflow_does_not_create_duplicate_entries(self):
        record1 = WorkflowRecord(
            workflow_id="wf_1",
            domain="example.com",
            question_category="refund",
            path=[{"action": "CLICK", "target": "FAQ"}],
            destination_url="https://example.com/refund",
            destination_title="Refund"
        )
        self.manager.save_workflow(record1)
        self.manager.save_workflow(record1)
        with open(self.temp_memory_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(len(data["example.com"]), 1)

    def test_13_memory_survives_application_restart(self):
        record = WorkflowRecord(
            workflow_id="wf_persist",
            domain="site.com",
            question_category="terms",
            path=[{"action": "CLICK", "target": "Terms"}],
            destination_url="https://site.com/terms",
            destination_title="Terms"
        )
        self.manager.save_workflow(record)
        
        # New instance from same file
        restarted_manager = WorkflowMemoryManager(memory_file=self.temp_memory_path)
        found = restarted_manager.find_workflow("site.com", "What are the terms of service?")
        self.assertIsNotNone(found)
        self.assertEqual(found.workflow_id, "wf_persist")

    def test_14_memory_does_not_contain_secrets(self):
        record = WorkflowRecord(
            workflow_id="wf_safe",
            domain="example.com",
            question_category="rules",
            path=[{"action": "CLICK", "target": "Rules"}],
            destination_url="https://example.com/rules",
            destination_title="Rules"
        )
        self.manager.save_workflow(record)
        with open(self.temp_memory_path, "r", encoding="utf-8") as f:
            content = f.read()
        for forbidden in ["password", "secret", "bearer", "api_key", "cookie", "token"]:
            self.assertNotIn(f'"{forbidden}"', content.lower())


if __name__ == "__main__":
    unittest.main()
