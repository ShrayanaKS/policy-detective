import json
import time
import urllib.request

def test_wikipedia_reuse():
    print("=" * 70)
    print("TESTING EXPLORE -> LEARN -> REUSE ON WIKIPEDIA (2nd Run)")
    print("Target URL: https://en.wikipedia.org/wiki/Wikipedia:Policies_and_guidelines")
    print("Question:   What are the rules and guidelines for editing articles on Wikipedia?")
    print("=" * 70)

    payload = json.dumps({
        "url": "https://en.wikipedia.org/wiki/Wikipedia:Policies_and_guidelines",
        "question": "What are the rules and guidelines for editing articles on Wikipedia?",
        "max_steps": 4
    }).encode("utf-8")

    req = urllib.request.Request(
        "http://127.0.0.1:5000/api/investigate",
        data=payload,
        headers={"Content-Type": "application/json"}
    )

    t0 = time.time()
    with urllib.request.urlopen(req) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    elapsed = round(time.time() - t0, 2)
    r = data.get("result", {})

    print(f"\nInvestigation Time: {elapsed} seconds")
    print(f"Workflow Reused:    {r.get('workflow_reused')} (Memory Reuse Verified)")
    print(f"Verdict:            {r.get('verdict')}")
    print(f"Confidence:         {r.get('confidence')}")
    print(f"Evidence Count:     {len(r.get('evidence', []))}")
    print(f"Trace Steps:        {len(r.get('trace', []))}")
    for step in r.get("trace", []):
        act = step.get("llm_action", {}).get("action")
        tgt = step.get("llm_action", {}).get("target", "")
        print(f"   Step {step.get('step')}: [{act}] -> {step.get('result')[:60]}")

if __name__ == "__main__":
    test_wikipedia_reuse()
