import json
import time
import urllib.request


def test_query(title, url, question):
    print("=" * 65)
    print(f"INVESTIGATION: {title}")
    print(f"Target URL:    {url}")
    print(f"Question:      {question}")
    print("=" * 65)
    
    payload = json.dumps({"url": url, "question": question, "max_steps": 4}).encode("utf-8")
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
        print(f"HTTP Error: {e}")
        return

    elapsed = round(time.time() - t0, 2)
    r = data.get("result", {})
    
    print(f"Status:          {r.get('status')} ({elapsed}s)")
    print(f"Workflow Reused: {r.get('workflow_reused')}")
    print(f"Verdict:         {r.get('verdict')}")
    print(f"Confidence:      {r.get('confidence')}")
    print(f"Explanation:     {r.get('explanation')}")
    print(f"Evidence Count:  {len(r.get('evidence', []))}")
    
    for i, ev in enumerate(r.get("evidence", [])[:3]):
        quote = ev.get("evidence_text", "").replace("\n", " ")[:100]
        print(f"  Evidence #{i+1}: \"{quote}...\"")
        print(f"    Source: {ev.get('source_title')} ({ev.get('source_url')})")
    
    print(f"Trace Steps:     {len(r.get('trace', []))}")
    for step in r.get("trace", []):
        act = step.get("llm_action", {}).get("action")
        tgt = step.get("llm_action", {}).get("target", "")
        res = step.get("result", "")
        print(f"  Step {step.get('step')}: [{act}] target='{tgt}' -> {res}")
    print("\n")


if __name__ == "__main__":
    # Test 1: Documentation Permission (Reuses learned workflow from memory)
    test_query(
        "1. Documentation Permission (Workflow Reuse Demo)",
        "https://example.com",
        "Can I use this domain in documentation examples without asking for permission?"
    )

    # Test 2: Privacy Policy Discovery
    test_query(
        "2. Privacy & Data Protection Exploration",
        "https://example.com",
        "What is the privacy and personal data policy?"
    )

    # Test 3: Anti-Hallucination UNCLEAR Check
    test_query(
        "3. Missing / Unrelated Policy (Anti-Hallucination Check)",
        "https://example.com",
        "What is the baggage weight allowance and refund policy for international flights?"
    )
