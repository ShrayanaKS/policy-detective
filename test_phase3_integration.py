"""
Policy Detective - Phase 3 Live End-to-End Integration Test
Validates: User Question + Webcmd Live Navigation -> Grounded Evidence Extraction -> Policy Verdict Engine.
"""

import sys
import os
import json

# Add workspace directory to python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent.loop import AgentLoop
from core.webcmd_client import WebcmdClient


def run_phase3_integration_test():
    print("=" * 60)
    print("POLICY DETECTIVE - PHASE 3 LIVE INTEGRATION TEST")
    print("Testing End-to-End: Browser Investigation -> Evidence -> Verdict")
    print("=" * 60)

    start_url = "https://example.com"
    question = "Can I use this domain in documentation examples without asking for permission?"

    agent = AgentLoop(
        webcmd_client=WebcmdClient(),
        max_steps=4
    )

    result = agent.run(start_url=start_url, question=question)

    print("\n" + "=" * 60)
    print("POLICY DETECTIVE - FINAL STRUCTURED RESULT")
    print("=" * 60)
    print(f"Verdict:      {result.get('verdict')}")
    print(f"Confidence:   {result.get('confidence')}")
    print(f"Explanation:  {result.get('explanation')}")
    print(f"Conditions:   {result.get('conditions')}")
    print(f"Next Action:  {result.get('next_action')}")
    print(f"Source URL:   {result.get('source_url')}")
    print(f"Source Title: {result.get('source_title')}")
    print(f"Total Evidence Items: {len(result.get('evidence', []))}")
    print(f"Total Trace Steps:    {len(result.get('trace', []))}")

    print("\n--- Extracted Evidence Items ---")
    print(json.dumps(result.get("evidence", []), indent=2))

    print("\n--- Investigation Trace ---")
    print(json.dumps(result.get("trace", []), indent=2))

    # Assertions
    assert result.get("verdict") in {"YES", "NO", "CONDITIONAL", "UNCLEAR"}, f"Invalid verdict: {result.get('verdict')}"
    assert len(result.get("evidence", [])) > 0, "Expected evidence to be extracted!"
    assert all("evidence_text" in e and "source_url" in e for e in result["evidence"]), "Malformed evidence item!"
    assert len(result.get("trace", [])) > 0, "Investigation trace is empty!"

    print("\n" + "=" * 60)
    print("PHASE 3 INTEGRATION TEST PASSED SUCCESSFULLY!")
    print("=" * 60)


if __name__ == "__main__":
    run_phase3_integration_test()
