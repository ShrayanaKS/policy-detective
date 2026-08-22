import json
import logging
import os
import sys
from flask import Flask, request, jsonify, send_from_directory
from agent.loop import AgentLoop
from core.webcmd_client import WebcmdClient
from core.llm_provider import get_default_llm_provider
from memory.manager import WorkflowMemoryManager

logger = logging.getLogger("PolicyDetective.Server")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter("[SERVER] %(asctime)s - %(levelname)s - %(message)s", datefmt="%H:%M:%S")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

app = Flask(__name__, static_folder="static", static_url_path="")

# Initialize single shared memory manager and webcmd client
memory_mgr = WorkflowMemoryManager()
webcmd_client = WebcmdClient()
llm_provider = get_default_llm_provider()


@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({
        "status": "healthy",
        "service": "Policy Detective",
        "version": "1.0.0",
        "groq_configured": llm_provider.is_configured() if hasattr(llm_provider, "is_configured") else False
    })


@app.route("/api/memory", methods=["GET"])
def get_memory():
    memory_mgr.load()
    return jsonify(memory_mgr._memory)


@app.route("/api/memory/reset", methods=["POST"])
def reset_memory():
    logger.info("Resetting application workflow memory.")
    memory_mgr.clear()
    return jsonify({"ok": True, "message": "Workflow memory cleared successfully."})



@app.route("/api/investigate", methods=["POST"])
def investigate():
    data = request.get_json() or {}
    url = data.get("url", "").strip()
    question = data.get("question", "").strip()
    max_steps = int(data.get("max_steps", 6))

    if not url or not question:
        return jsonify({"ok": False, "error": "Both 'url' and 'question' are required."}), 400

    logger.info(f"Received investigation request: URL='{url}', Question='{question}'")

    agent = AgentLoop(
        webcmd_client=webcmd_client,
        llm_provider=llm_provider,
        memory_manager=memory_mgr,
        max_steps=max_steps
    )

    try:
        result = agent.run(start_url=url, question=question)
        return jsonify({"ok": True, "result": result})
    except Exception as e:
        logger.error(f"Investigation error: {e}", exc_info=True)
        return jsonify({"ok": False, "error": str(e)}), 500


def run_server(host="127.0.0.1", port=5000):
    logger.info(f"Starting Policy Detective UI Server on http://{host}:{port}")
    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    run_server()
