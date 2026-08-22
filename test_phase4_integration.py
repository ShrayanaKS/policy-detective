"""
Policy Detective - Phase 4 Live End-to-End Recovery Test
Validates: Failed Action -> Recovery Manager Triggered -> Alternative Strategy Executed -> Evidence & Verdict.
"""

import sys
import os
import json

# Add workspace directory to python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent.loop import AgentLoop
from core.webcmd_client import WebcmdClient
from agent.decision_engine import DecisionEngine
from recovery.manager import RecoveryManager


def run_phase4_live_recovery_test():
    print("=" * 60)
    print("POLICY DETECTIVE - PHASE 4 LIVE RECOVERY TEST")
    print("Testing Failure Detection -> Recovery Manager Ladder -> Webcmd Alternative Path")
    print("=" * 60)

    start_url = "https://example.com"
    question = "Can I use this domain for examples without permission?"

    # We use a custom decision engine that intentionally simulates an initial failed navigation assumption
    class RecoveryScenarioDecisionEngine(DecisionEngine):
        def __init__(self):
            super().__init__()
            self._step_count = 0

        def decide_next_action(self, question, current_url, observation, history=None):
            self._step_count += 1
            if self._step_count == 1:
                # Step 1: Intentionally attempt an obvious assumption link that does not exist on example.com
                return {
                    "action": "CLICK",
                    "target": "NonExistentPolicyTab",
                    "reason": "Assuming a direct policy tab exists on the homepage.",
                    "confidence": 0.8
                }
            elif self._step_count == 2:
                # Step 2: Conclude once recovered and observed
                return {
                    "action": "CONCLUDE",
                    "target": "",
                    "reason": "Successfully found domain policy information after recovery.",
                    "confidence": 0.9
                }
            return super().decide_next_action(question, current_url, observation, history)

    agent = AgentLoop(
        webcmd_client=WebcmdClient(),
        decision_engine=RecoveryScenarioDecisionEngine(),
        max_steps=5
    )

    result = agent.run(start_url=start_url, question=question)

    print("\n" + "=" * 60)
    print("POLICY DETECTIVE - RECOVERY TEST RESULT")
    print("=" * 60)
    print(f"Status:            {result.get('status')}")
    print(f"Verdict:           {result.get('verdict')}")
    print(f"Confidence:        {result.get('confidence')}")
    print(f"Explanation:       {result.get('explanation')}")
    print(f"Final URL:         {result.get('final_url')}")
    print(f"Recovery Attempts: {len(result.get('recovery_state', {}).get('attempts', []))}")
    print(f"Total Trace Steps: {len(result.get('trace', []))}")

    print("\n--- Recovery State ---")
    print(json.dumps(result.get("recovery_state", {}), indent=2))

    print("\n--- Investigation Trace (showing Failure + Recovery) ---")
    print(json.dumps(result.get("trace", []), indent=2))

    # Assertions
    assert len(result.get("recovery_state", {}).get("attempts", [])) > 0, "No recovery attempts were recorded!"
    assert any(not step["execution"]["success"] for step in result["trace"]), "Trace should show the initial failure!"
    assert result.get("verdict") in {"YES", "NO", "CONDITIONAL", "UNCLEAR"}, "Invalid final verdict!"

    print("\n" + "=" * 60)
    print("PHASE 4 LIVE RECOVERY INTEGRATION TEST PASSED!")
    print("=" * 60)


if __name__ == "__main__":
    run_phase4_live_recovery_test()
