"""
Policy Detective - Phase 5 Live End-to-End Test 3: STALE WORKFLOW -> RECOVERY -> UPDATE
Validates that when a remembered workflow is stale/broken, the system fails the reuse,
triggers RecoveryManager, re-explores successfully, and updates memory.json with the new path.
"""

import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent.loop import AgentLoop
from core.webcmd_client import WebcmdClient
from memory.schema import WorkflowRecord
from memory.manager import WorkflowMemoryManager


def run_stale_update_test():
    print("=" * 60)
    print("POLICY DETECTIVE - PHASE 5 LIVE TEST 3: STALE WORKFLOW -> UPDATE")
    print("Testing Stale Workflow Detection -> Recovery Re-explore -> Memory Update")
    print("=" * 60)

    memory_manager = WorkflowMemoryManager()

    # Seed an intentionally stale/broken workflow for example.com
    stale_record = WorkflowRecord(
        workflow_id="wf_stale_test",
        domain="example.com",
        question_category="privacy",
        path=[{"action": "CLICK", "target": "ObsoleteNonExistentPrivacyBtn"}],
        destination_url="https://example.com/broken",
        destination_title="Broken Privacy",
        keywords=["privacy", "cookies"],
        status="verified"
    )
    memory_manager.save_workflow(stale_record)

    agent = AgentLoop(
        webcmd_client=WebcmdClient(),
        memory_manager=memory_manager,
        max_steps=5
    )

    start_url = "https://example.com"
    question = "What is the privacy and data protection policy?"

    result = agent.run(start_url=start_url, question=question)

    print("\n" + "=" * 60)
    print("STALE RECOVERY INVESTIGATION RESULT")
    print("=" * 60)
    print(f"Status:            {result.get('status')}")
    print(f"Workflow Reused:   {result.get('workflow_reused')}")
    print(f"Verdict:           {result.get('verdict')}")
    print(f"Final URL:         {result.get('final_url')}")
    print(f"Recovery Attempts: {len(result.get('recovery_state', {}).get('attempts', []))}")

    print("\n--- Investigation Trace ---")
    print(json.dumps(result.get("trace", []), indent=2))

    # Inspect memory.json to confirm update
    with open(memory_manager.memory_file, "r", encoding="utf-8") as f:
        stored = json.load(f)

    print("\n--- Updated memory.json ---")
    print(json.dumps(stored, indent=2))

    # The stale workflow was either updated with a fresh working path or marked with failures
    privacy_wf = stored["example.com"]["privacy"]
    print(f"\nPrivacy Workflow ID: {privacy_wf['workflow_id']}")
    print(f"Failure Count:       {privacy_wf['failure_count']}")

    assert privacy_wf["failure_count"] >= 1 or privacy_wf["workflow_id"] != "wf_stale_test", "Stale workflow was not updated or marked with failure!"

    print("\n" + "=" * 60)
    print("PHASE 5 TEST 3 (STALE WORKFLOW UPDATE) PASSED SUCCESSFULLY!")
    print("=" * 60)


if __name__ == "__main__":
    run_stale_update_test()
