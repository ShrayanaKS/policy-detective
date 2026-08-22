"""
Policy Detective - Phase 1 Verification Script
Tests Python -> Webcmd -> Real Website -> Browser Session -> Observation loop.
"""

import sys
import os

# Add workspace directory to python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.webcmd_client import WebcmdClient


def run_phase1_verification():
    print("=" * 60)
    print("POLICY DETECTIVE - PHASE 1 VERIFICATION")
    print("Testing Python -> Webcmd -> Real Website -> Browser Observation")
    print("=" * 60)

    client = WebcmdClient()

    # Step 1: Test Static Fetch (Tier 1)
    print("\n--- [1] Testing Fast Static Fetch ---")
    test_url = "https://example.com"
    fetch_obs = client.fetch_url(test_url)
    print(f"Fetch Success: {fetch_obs.success}")
    print(f"Status Code:   {fetch_obs.status}")
    print(f"Final URL:     {fetch_obs.final_url}")
    print(f"Page Title:    {fetch_obs.title}")
    print(f"Content Sample:\n{fetch_obs.content[:200]}...")

    assert fetch_obs.success, "Static fetch failed!"
    assert "Example Domain" in fetch_obs.title, "Expected title not found!"

    # Step 2: Test Interactive Browser Session (Tier 2)
    print("\n--- [2] Testing Interactive Browser Session & Snapshot ---")
    session_id = client.create_session()
    print(f"Obtained Session ID: {session_id}")
    assert session_id is not None, "Failed to obtain browser session ID!"

    try:
        # Navigate to test website
        nav_obs = client.browser_navigate(session_id, test_url)
        print(f"Browser Nav OK:     {nav_obs.ok}")
        print(f"Browser Page URL:   {nav_obs.url}")
        print(f"Browser Page Title: {nav_obs.title}")
        print(f"Page ID:            {nav_obs.page_id}")
        print(f"\nAccessibility Snapshot Diff Sample:\n{nav_obs.snapshot[:300]}...")

        assert nav_obs.ok, f"Browser navigation failed: {nav_obs.error}"
        assert "example.com" in nav_obs.url, "URL mismatch!"
        assert "Example Domain" in nav_obs.title, "Title mismatch!"
        assert len(nav_obs.snapshot) > 0, "Snapshot is empty!"

    finally:
        print("\n--- [3] Cleaning up Session ---")
        closed = client.close_session(session_id)
        print(f"Session [{session_id}] Closed: {closed}")

    print("\n" + "=" * 60)
    print("PHASE 1 VERIFICATION SUCCESSFUL!")
    print("Python successfully controlled Webcmd and received structured browser observations.")
    print("=" * 60)


if __name__ == "__main__":
    run_phase1_verification()
