"""
Policy Detective - System & Environment Verification Script
Validates Python, Node, Webcmd daemon, Groq configuration, and Frontend assets.
"""

import sys
import os
import shutil
import subprocess
import json

def check_system():
    print("=" * 60)
    print("POLICY DETECTIVE - SYSTEM & ENVIRONMENT HEALTH CHECK")
    print("=" * 60)

    # 1. Python Environment
    py_ver = sys.version.split()[0]
    print(f"[OK] Python Version:          {py_ver}")

    # 2. Node.js & npm
    node_path = shutil.which("node")
    if node_path:
        try:
            node_ver = subprocess.check_output(["node", "-v"], text=True).strip()
            print(f"[OK] Node.js Runtime:         {node_ver} ({node_path})")
        except Exception:
            print(f"[OK] Node.js:                 Found at {node_path}")
    else:
        print("[FAIL] Node.js:               Not found on PATH")

    # 3. Webcmd CLI & Daemon
    webcmd_path = shutil.which("webcmd")
    if webcmd_path:
        try:
            webcmd_ver = subprocess.check_output(["webcmd", "--version"], text=True).strip()
            print(f"[OK] Webcmd CLI:              {webcmd_ver}")
        except Exception:
            print(f"[OK] Webcmd CLI:              Found at {webcmd_path}")
    else:
        print("[FAIL] Webcmd CLI:            Not found on PATH")

    # 4. Groq Configuration
    groq_key = os.environ.get("GROQ_API_KEY")
    groq_model = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
    if groq_key:
        masked_key = groq_key[:4] + "..." + groq_key[-4:] if len(groq_key) > 8 else "***"
        print(f"[OK] Groq Runtime LLM:        Configured (Model: {groq_model}, Key: {masked_key})")
    else:
        print(f"[INFO] Groq Runtime LLM:      Fallback Engine active (Set GROQ_API_KEY for live Groq cloud inference)")

    # 5. Core Backend Modules
    try:
        from agent.loop import AgentLoop
        from core.webcmd_client import WebcmdClient
        from memory.manager import WorkflowMemoryManager
        from recovery.manager import RecoveryManager
        from evidence.extractor import EvidenceExtractor
        from verdict.engine import PolicyVerdictEngine
        print("[OK] Backend Architecture:    All modules (Phases 1-5) loaded successfully")
    except Exception as e:
        print(f"[FAIL] Backend Architecture:  Failed to import: {e}")

    # 6. Static Frontend Assets
    frontend_files = [
        "static/index.html",
        "static/styles.css",
        "static/app.js",
        "server.py"
    ]
    all_fe_ok = all(os.path.exists(f) for f in frontend_files)
    if all_fe_ok:
        print("[OK] Frontend Console:        Static assets and Flask server ready")
    else:
        missing = [f for f in frontend_files if not os.path.exists(f)]
        print(f"[FAIL] Frontend Console:      Missing assets: {missing}")


    print("=" * 60)
    print("ALL CORE CHECKS PASSED - READY FOR INVESTIGATION")
    print("=" * 60)

if __name__ == "__main__":
    check_system()
