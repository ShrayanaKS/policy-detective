"""
Policy Detective - Phase 5 Live End-to-End Test 2: REUSE
Validates that a second related investigation finds and reuses the learned workflow,
navigates via Webcmd, and performs fresh evidence & verdict verification.
"""

import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent.loop import AgentLoop
from core.webcmd_client import WebcmdClient
from memory.manager import WorkflowMemoryManager


def run_reuse_test():
    print("=" * 60)
    print("POLICY DETECTIVE - PHASE 5 LIVE TEST 2: REUSE")
    print("Testing Workflow Lookup -> Workflow Reuse -> Fresh Verification")
    print("=" * 60)

    memory_manager = WorkflowMemoryManager()
    
    # Verify memory has learned workflow from Test 1
    found_init = memory_manager.find_workflow("example.com", "What are the rules and guidelines for example domains?")
    print(f"Memory check before run: Found workflow: {found_init.workflow_id if found_init else None}")
    assert found_init is not None, "Memory should contain learned workflow from Test 1!"
    init_success_count = found_init.success_count

    agent = AgentLoop(
        webcmd_client=WebcmdClient(),
        memory_manager=memory_manager,
        max_steps=4
    )

    start_url = "https://example.com"
    question = "What are the rules and guidelines for example domains?"

    result = agent.run(start_url=start_url, question=question)

    print("\n" + "=" * 60)
    print("SECOND INVESTIGATION RESULT (REUSE)")
    print("=" * 60)
    print(f"Status:          {result.get('status')}")
    print(f"Workflow Reused: {result.get('workflow_reused')}")
    print(f"Verdict:         {result.get('verdict')}")
    print(f"Evidence Count:  {len(result.get('evidence', []))}")
    print(f"Final URL:       {result.get('final_url')}")

    print("\n--- Investigation Trace (showing Workflow Reuse) ---")
    print(json.dumps(result.get("trace", []), indent=2))

    # Assertions
    assert result.get("workflow_reused") is True, "Workflow was not flagged as reused!"
    assert any("[REUSED WORKFLOW]" in step.get("observation_summary", "") for step in result.get("trace", [])), "Trace should indicate reused workflow steps!"
    
    # Check success count updated in memory.json
    with open(memory_manager.memory_file, "r", encoding="utf-8") as f:
        stored = json.load(f)
    print("\n--- Updated memory.json ---")
    print(json.dumps(stored, indent=2))

    wf_record = stored["example.com"][found_init.question_category]
    print(f"\nWorkflow Success Count: {wf_record['success_count']} (was {init_success_count})")
    assert wf_record["success_count"] >= init_success_count + 1, "Success count was not incremented!"

    print("\n" + "=" * 60)
    print("PHASE 5 TEST 2 (REUSE) PASSED SUCCESSFULLY!")
    print("=" * 60)


if __name__ == "__main__":
    run_reuse_test()
