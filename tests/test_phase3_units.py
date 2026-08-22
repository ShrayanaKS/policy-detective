"""
Unit tests for Policy Detective Phase 3 components:
- EvidenceExtractor (anti-hallucination validation)
- EvidenceManager (deduplication & source tracking)
- PolicyVerdictEngine (YES, NO, CONDITIONAL, UNCLEAR)
"""

import unittest
from unittest.mock import MagicMock
from evidence.schema import EvidenceItem
from evidence.extractor import EvidenceExtractor
from evidence.manager import EvidenceManager
from verdict.schema import VerdictType, PolicyVerdict
from verdict.engine import PolicyVerdictEngine


class TestEvidenceExtractionAndManager(unittest.TestCase):

    def test_1_evidence_extraction_with_valid_evidence(self):
        extractor = EvidenceExtractor()
        obs = "Refund Policy: You can cancel your order within 14 days for a full refund."
        items = extractor.extract_evidence(
            question="Can I get a refund?",
            url="https://example.com/refund",
            title="Refund Policy",
            observation=obs,
            trace_step=2
        )
        self.assertGreater(len(items), 0)
        self.assertIn("14 days", items[0].evidence_text)
        self.assertEqual(items[0].source_url, "https://example.com/refund")
        self.assertEqual(items[0].trace_step, 2)

    def test_2_evidence_extraction_with_no_relevant_evidence(self):
        extractor = EvidenceExtractor()
        obs = "About Us: We are a company founded in 1990 selling widgets."
        items = extractor.extract_evidence(
            question="What is the refund and cancellation fee policy?",
            url="https://example.com/about",
            title="About Us",
            observation=obs,
            trace_step=1
        )
        # Should not extract irrelevant text as policy evidence
        self.assertEqual(len(items), 0)

    def test_3_invalid_evidence_schema_handled(self):
        mock_llm = MagicMock()
        mock_llm.is_configured.return_value = True
        # Return malformed evidence structure
        mock_llm.generate_json.return_value = {
            "evidence": [
                {"claim": "", "evidence_text": ""},  # empty
                "not a dict"
            ]
        }
        extractor = EvidenceExtractor(llm_provider=mock_llm)
        items = extractor.extract_evidence(
            question="Policy question",
            url="https://example.com",
            title="Title",
            observation="Some content",
            trace_step=1
        )
        self.assertEqual(len(items), 0)

    def test_11_evidence_trace_step_is_valid(self):
        item = EvidenceItem(
            claim="Claim 1",
            evidence_text="Refunds available",
            source_url="https://example.com/policy",
            source_title="Policy",
            trace_step=3
        )
        self.assertEqual(item.trace_step, 3)

    def test_12_no_fabricated_source_url_is_accepted(self):
        manager = EvidenceManager()
        tracked_urls = {"https://example.com", "https://example.com/faq"}
        
        valid_item = EvidenceItem(
            claim="Valid claim",
            evidence_text="Legitimate policy text",
            source_url="https://example.com/faq",
            source_title="FAQ",
            trace_step=2
        )
        fake_item = EvidenceItem(
            claim="Fake claim",
            evidence_text="Fabricated text",
            source_url="https://attacker.com/fake",
            source_title="Fake Page",
            trace_step=2
        )

        added = manager.add_evidence([valid_item, fake_item], valid_urls=tracked_urls)
        self.assertEqual(added, 1)
        self.assertEqual(len(manager.get_all_evidence()), 1)
        self.assertEqual(manager.get_all_evidence()[0].source_url, "https://example.com/faq")


class TestPolicyVerdictEngine(unittest.TestCase):

    def setUp(self):
        self.engine = PolicyVerdictEngine()

    def test_4_verdict_yes(self):
        evidence = [
            EvidenceItem(
                claim="Unrestricted access",
                evidence_text="Use in documentation examples is permitted without needing permission.",
                source_url="https://example.com",
                source_title="Example Domain",
                confidence="high"
            )
        ]
        verdict = self.engine.evaluate_verdict("Can I use this for documentation examples?", evidence)
        self.assertEqual(verdict.verdict, VerdictType.YES)
        self.assertEqual(verdict.confidence, "high")

    def test_5_verdict_no(self):
        evidence = [
            EvidenceItem(
                claim="No refunds",
                evidence_text="All sales are final. We maintain a strict no refund policy under any circumstances.",
                source_url="https://example.com/terms",
                source_title="Terms",
                confidence="high"
            )
        ]
        verdict = self.engine.evaluate_verdict("Can I get a refund?", evidence)
        self.assertEqual(verdict.verdict, VerdictType.NO)

    def test_6_verdict_conditional(self):
        evidence = [
            EvidenceItem(
                claim="Conditional refund",
                evidence_text="Refunds are available only if cancelled within 24 hours of booking and subject to a 10% fee.",
                source_url="https://example.com/terms",
                source_title="Terms",
                confidence="high"
            )
        ]
        verdict = self.engine.evaluate_verdict("Can I get a refund?", evidence)
        self.assertEqual(verdict.verdict, VerdictType.CONDITIONAL)
        self.assertGreater(len(verdict.conditions), 0)

    def test_7_8_missing_evidence_unclear(self):
        verdict = self.engine.evaluate_verdict("What is the refund policy?", [])
        self.assertEqual(verdict.verdict, VerdictType.UNCLEAR)
        self.assertEqual(verdict.confidence, "unclear")
        self.assertIn("No relevant policy evidence", verdict.explanation)

    def test_9_contradictory_evidence_handled(self):
        evidence = [
            EvidenceItem(
                claim="Standard policy",
                evidence_text="Full refund is permitted within 7 days.",
                source_url="https://example.com/policy",
                source_title="Policy"
            ),
            EvidenceItem(
                claim="Exception clause",
                evidence_text="Promotional bookings are strictly non-refundable.",
                source_url="https://example.com/terms",
                source_title="Terms"
            )
        ]
        verdict = self.engine.evaluate_verdict("Can I get a full refund on my promotional booking?", evidence)
        # Contradictory / exception rules evaluate to CONDITIONAL or NO based on terms
        self.assertIn(verdict.verdict, {VerdictType.CONDITIONAL, VerdictType.NO})

    def test_10_conditions_are_preserved(self):
        evidence = [
            EvidenceItem(
                claim="Rule",
                evidence_text="Cancellation is allowed if requested at least 48 hours prior to arrival.",
                source_url="https://example.com",
                source_title="Rules"
            )
        ]
        verdict = self.engine.evaluate_verdict("Can I cancel?", evidence)
        self.assertEqual(verdict.verdict, VerdictType.CONDITIONAL)
        self.assertTrue(any("48 hours" in c or "terms" in c for c in verdict.conditions))


if __name__ == "__main__":
    unittest.main()
