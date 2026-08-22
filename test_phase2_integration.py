"""
Policy Detective - Phase 2 Live End-to-End Integration Test
Runs Agent Orchestrator + LLM Decision Loop + Action Validator + Webcmd Browser Execution.
"""

import sys
import os
import json

# Add workspace directory to python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent.loop import AgentLoop
from core.webcmd_client import WebcmdClient


def run_phase2_integration_test():
    print("=" * 60)
    print("POLICY DETECTIVE - PHASE 2 LIVE INTEGRATION TEST")
    print("Testing Observe -> Decide -> Validate -> Act (Webcmd) -> Observe Loop")
    print("=" * 60)

    start_url = "https://example.com"
    question = "Find the documentation policy and learn more section on this domain."

    agent = AgentLoop(
        webcmd_client=WebcmdClient(),
        max_steps=4
    )

    result = agent.run(start_url=start_url, question=question)

    print("\n" + "=" * 60)
    print("AGENT INVESTIGATION COMPLETED")
    print("=" * 60)
    print(f"Status:    {result.get('status')}")
    print(f"Reason:    {result.get('reason')}")
    print(f"Final URL: {result.get('final_url')}")
    print(f"Total Steps Executed: {len(result.get('trace', []))}")

    print("\n--- Complete Investigation Trace ---")
    print(json.dumps(result.get("trace", []), indent=2))

    # Assertions
    assert result.get("status") in {"READY_FOR_VERDICT", "MAX_STEPS_REACHED"}, "Unexpected status!"
    assert len(result.get("trace", [])) > 0, "No trace steps recorded!"
    assert all("validation" in step for step in result["trace"]), "Trace missing validation info!"
    assert all("execution" in step for step in result["trace"]), "Trace missing execution info!"

    print("\n" + "=" * 60)
    print("PHASE 2 INTEGRATION TEST PASSED SUCCESSFULLY!")
    print("=" * 60)


if __name__ == "__main__":
    run_phase2_integration_test()
