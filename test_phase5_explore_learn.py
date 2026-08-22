"""
Policy Detective - Phase 5 Live End-to-End Test 1: EXPLORE -> LEARN
Validates that a fresh website investigation explores via Webcmd and learns a workflow stored in memory.json.
"""

import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent.loop import AgentLoop
from core.webcmd_client import WebcmdClient
from memory.manager import WorkflowMemoryManager


def run_explore_learn_test():
    print("=" * 60)
    print("POLICY DETECTIVE - PHASE 5 LIVE TEST 1: EXPLORE -> LEARN")
    print("Testing First Investigation -> Navigation -> Evidence -> Learn Workflow")
    print("=" * 60)

    memory_manager = WorkflowMemoryManager()
    memory_manager.clear()  # Ensure clean slate for first exploration

    agent = AgentLoop(
        webcmd_client=WebcmdClient(),
        memory_manager=memory_manager,
        max_steps=4
    )

    start_url = "https://example.com"
    question = "Can I use this domain in documentation examples without permission?"

    result = agent.run(start_url=start_url, question=question)

    print("\n" + "=" * 60)
    print("FIRST INVESTIGATION RESULT")
    print("=" * 60)
    print(f"Status:          {result.get('status')}")
    print(f"Workflow Reused: {result.get('workflow_reused')}")
    print(f"Verdict:         {result.get('verdict')}")
    print(f"Evidence Count:  {len(result.get('evidence', []))}")
    print(f"Final URL:       {result.get('final_url')}")

    # Inspect memory.json
    memory_file = memory_manager.memory_file
    print(f"\nInspecting memory storage: {memory_file}")
    assert os.path.exists(memory_file), "memory.json was not created!"
    
    with open(memory_file, "r", encoding="utf-8") as f:
        stored_data = json.load(f)

    print("\n--- memory.json Content ---")
    print(json.dumps(stored_data, indent=2))

    assert "example.com" in stored_data, "example.com not found in memory!"
    cat_keys = list(stored_data["example.com"].keys())
    assert len(cat_keys) > 0, "No learned workflow categories stored!"
    
    first_wf = stored_data["example.com"][cat_keys[0]]
    print(f"\nLearned Workflow ID: {first_wf['workflow_id']}")
    print(f"Learned Path Steps:  {len(first_wf['path'])}")
    print(f"Destination URL:     {first_wf['destination_url']}")

    assert len(first_wf["path"]) > 0, "Learned path should have steps!"
    assert first_wf["status"] == "verified", "Workflow should be marked verified!"

    print("\n" + "=" * 60)
    print("PHASE 5 TEST 1 (EXPLORE -> LEARN) PASSED SUCCESSFULLY!")
    print("=" * 60)


if __name__ == "__main__":
    run_explore_learn_test()
