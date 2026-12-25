import unittest
from unittest.mock import patch

from demo import run_demo
from verdict.schema import VerdictType


class DemoTests(unittest.TestCase):
    @patch.dict("os.environ", {"GROQ_API_KEY": "unused"})
    @patch("core.llm_provider.GroqProvider.generate_json")
    def test_demo_uses_only_sample_evidence(self, generate):
        supported, missing = run_demo()
        generate.assert_not_called()
        self.assertEqual(supported.verdict, VerdictType.CONDITIONAL)
        self.assertIn("14 days", supported.evidence[0].evidence_text)
        self.assertEqual(missing.verdict, VerdictType.UNCLEAR)
        self.assertEqual(missing.evidence, [])
