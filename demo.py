"""Run the verdict stage on synthetic evidence without browser or cloud access."""

from unittest.mock import patch

from evidence.schema import EvidenceItem
from verdict.engine import PolicyVerdictEngine


def run_demo():
    question = "Can I request a refund?"
    policy = EvidenceItem(
        claim="Refund window",
        evidence_text="You may request a refund within 14 days of purchase.",
        source_url="https://shop.example/returns",
        source_title="Sample return policy",
        retrieved_by="fixture",
    )
    with patch.dict("os.environ", {"GROQ_API_KEY": ""}):
        engine = PolicyVerdictEngine()
        return [engine.evaluate_verdict(question, items) for items in ([policy], [])]


if __name__ == "__main__":
    for result in run_demo():
        print(result.verdict.value, result.explanation)
        for item in result.evidence:
            print(item.evidence_text, item.source_url)
