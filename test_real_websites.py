import json
import time
import urllib.request


def test_real_website(name, url, question):
    print("=" * 70)
    print(f"[INVESTIGATING REAL WEBSITE] {name}")
    print(f"Target URL:  {url}")
    print(f"Question:    {question}")
    print("=" * 70)

    payload = json.dumps({
        "url": url,
        "question": question,
        "max_steps": 5
    }).encode("utf-8")

    req = urllib.request.Request(
        "http://127.0.0.1:5000/api/investigate",
        data=payload,
        headers={"Content-Type": "application/json"}
    )

    t0 = time.time()
    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"HTTP Error: {e}\n")
        return

    elapsed = round(time.time() - t0, 2)
    result = data.get("result", {})

    print(f"\nInvestigation Time: {elapsed} seconds")
    print(f"Status:             {result.get('status')}")
    print(f"Workflow Reused:    {result.get('workflow_reused')}")
    print(f"Final Verdict:      {result.get('verdict')}")
    print(f"Confidence:         {result.get('confidence', '').upper()}")
    print(f"Explanation:        {result.get('explanation')}")

    conditions = result.get("conditions", [])
    if conditions:
        print(f"\nConditions / Restrictions ({len(conditions)}):")
        for cond in conditions:
            print(f"   * {cond}")

    evidence = result.get("evidence", [])
    print(f"\nExtracted Grounded Evidence ({len(evidence)} items):")
    for i, ev in enumerate(evidence[:4]):
        text = ev.get("evidence_text", "").replace("\n", " ").strip()
        print(f"   [{i+1}] \"{text[:120]}...\"")
        print(f"       Source: {ev.get('source_title')} -> {ev.get('source_url')}")

    trace = result.get("trace", [])
    print(f"\nAgent Investigation Trace ({len(trace)} steps):")
    for step in trace:
        act = step.get("llm_action", {}).get("action")
        tgt = step.get("llm_action", {}).get("target", "")
        res = step.get("result", "")
        print(f"   Step {step.get('step')}: [{act}] {tgt[:35]} -> {res[:60]}")


    print("\n" + "-" * 70 + "\n")


if __name__ == "__main__":
    # Real Website 1: Python Software Foundation
    test_real_website(
        name="Python Software Foundation",
        url="https://www.python.org",
        question="What is the policy and license for downloading and using Python software?"
    )

    # Real Website 2: Wikipedia Policy & Guidelines
    test_real_website(
        name="Wikipedia",
        url="https://en.wikipedia.org/wiki/Wikipedia:Policies_and_guidelines",
        question="What are the core content policies and rules for editors on Wikipedia?"
    )
