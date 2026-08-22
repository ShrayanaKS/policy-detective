import json
import logging
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# Configure logging with standard format
logger = logging.getLogger("PolicyDetective.Webcmd")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter("[WEBCMD] %(asctime)s - %(levelname)s - %(message)s", datefmt="%H:%M:%S")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


@dataclass
class FetchObservation:
    """Observation returned from fast static HTTP fetch via Webcmd."""
    status: int
    url: str
    final_url: str
    title: str
    content: str
    content_type: str
    extraction_source: str
    raw_response: Dict[str, Any] = field(default_factory=dict)
    success: bool = True
    error: Optional[str] = None


@dataclass
class BrowserObservation:
    """Observation returned from interactive browser session via Webcmd."""
    ok: bool
    url: str
    title: str
    page_id: str
    snapshot: str
    logs: List[str] = field(default_factory=list)
    artifacts: List[Any] = field(default_factory=list)
    error: Optional[str] = None
    raw_response: Dict[str, Any] = field(default_factory=dict)


class WebcmdClient:
    """Python bridge to the Webcmd Browser-Agent Infrastructure CLI."""

    def __init__(self, cli_command: str = "webcmd"):
        self.cli_command = cli_command

    def _run_cli(self, args: List[str], timeout_sec: int = 60) -> Dict[str, Any]:
        """Execute a webcmd command and parse the JSON output."""
        cmd = [self.cli_command] + args
        logger.info(f"Executing: {' '.join(cmd)}")
        try:
            # On Windows shell=True is needed if webcmd is a .cmd/.ps1 wrapper
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                shell=(os.name == "nt"),
                timeout=timeout_sec,
                encoding="utf-8",
                errors="replace"
            )
            stdout = proc.stdout.strip()
            stderr = proc.stderr.strip()

            if proc.returncode != 0 and not stdout:
                logger.error(f"Command failed (code {proc.returncode}): {stderr}")
                return {"ok": False, "error": stderr or f"Process exited with code {proc.returncode}"}

            # Attempt JSON parse of output
            try:
                # webcmd might output JSON directly or mixed with logs; locate the JSON envelope
                first_brace = stdout.find("{")
                last_brace = stdout.rfind("}")
                if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
                    json_str = stdout[first_brace:last_brace + 1]
                    data = json.loads(json_str)
                    return data
                else:
                    return {"ok": proc.returncode == 0, "text": stdout, "error": stderr if proc.returncode != 0 else None}
            except json.JSONDecodeError as jde:
                logger.warning(f"Could not parse JSON response: {jde}. Raw stdout: {stdout[:200]}")
                return {"ok": proc.returncode == 0, "text": stdout, "error": str(jde)}

        except subprocess.TimeoutExpired:
            logger.error(f"Command timed out after {timeout_sec}s: {' '.join(cmd)}")
            return {"ok": False, "error": f"Command timed out after {timeout_sec}s"}
        except Exception as e:
            logger.error(f"Execution exception: {e}")
            return {"ok": False, "error": str(e)}

    def fetch_url(self, url: str) -> FetchObservation:
        """Perform a fast tiered HTTP fetch with readability extraction using Webcmd."""
        logger.info(f"Fetching URL via webcmd web fetch: {url}")
        res = self._run_cli(["web", "fetch", "--url", url, "-f", "json"], timeout_sec=45)

        if "status" in res:
            return FetchObservation(
                status=res.get("status", 200),
                url=res.get("requestedUrl", url),
                final_url=res.get("finalUrl", url),
                title=res.get("title", ""),
                content=res.get("content", ""),
                content_type=res.get("contentType", ""),
                extraction_source=res.get("extractionSource", ""),
                raw_response=res,
                success=True
            )
        else:
            return FetchObservation(
                status=0,
                url=url,
                final_url=url,
                title="",
                content="",
                content_type="",
                extraction_source="",
                raw_response=res,
                success=False,
                error=res.get("error", "Unknown fetch error")
            )

    def create_session(self) -> Optional[str]:
        """Create an isolated browser session."""
        logger.info("Creating browser session via webcmd session create...")
        res = self._run_cli(["session", "create", "-f", "json"], timeout_sec=30)
        session_id = res.get("id")
        if session_id:
            logger.info(f"Browser session created successfully: {session_id}")
            return session_id
        logger.error(f"Failed to create session: {res}")
        return None

    def close_session(self, session_id: str) -> bool:
        """Close an active browser session."""
        logger.info(f"Closing browser session: {session_id}")
        res = self._run_cli(["session", "close", session_id], timeout_sec=30)
        return bool(res.get("closed", True) or res.get("alreadyIdle", False) or res.get("ok", True))

    def run_browser_script(self, session_id: str, script_js: str, timeout_sec: int = 60) -> BrowserObservation:
        """Execute JavaScript inside the Playwright context of a specific session."""
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
            f.write(script_js)
            temp_path = f.name

        try:
            res = self._run_cli(
                ["--session", session_id, "browser", "run", "--file", temp_path],
                timeout_sec=timeout_sec
            )

            page_info = res.get("page") or {}
            return BrowserObservation(
                ok=res.get("ok", False),
                url=page_info.get("url", ""),
                title=page_info.get("title", ""),
                page_id=page_info.get("id", ""),
                snapshot=res.get("snapshotDiff", ""),
                logs=res.get("logs", []),
                artifacts=res.get("artifacts", []),
                error=res.get("error", {}).get("message") if isinstance(res.get("error"), dict) else res.get("error"),
                raw_response=res
            )
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    def browser_navigate(self, session_id: str, url: str) -> BrowserObservation:
        """Navigate to a URL and capture the resulting page snapshot."""
        logger.info(f"Navigating session [{session_id}] to: {url}")
        script = f"""
        await page.goto('{url}', {{ waitUntil: 'domcontentloaded', timeout: 30000 }});
        """
        return self.run_browser_script(session_id, script)

    def browser_snapshot(self, session_id: str) -> BrowserObservation:
        """Capture current page snapshot without navigation."""
        logger.info(f"Capturing snapshot for session [{session_id}]")
        script = """
        // No-op evaluate to refresh state and return latest page snapshot
        await page.evaluate(() => document.title);
        """
        return self.run_browser_script(session_id, script)

    def browser_click(self, session_id: str, target: str) -> BrowserObservation:
        """Click an element by CSS selector, text, or ref."""
        logger.info(f"Clicking target '{target}' in session [{session_id}]")
        # Support clicking by ref (e.g. l3), text, or selector
        escaped_target = target.replace("'", "\\'")
        script = f"""
        try {{
            // 1. Try exact selector
            await page.click('{escaped_target}', {{ timeout: 3000 }});
        }} catch (e1) {{
            try {{
                // 2. Try text selector
                await page.locator('text="{escaped_target}"').first().click({{ timeout: 3000 }});
            }} catch (e2) {{
                // 3. Try link text
                await page.locator(`a:has-text("{escaped_target}")`).first().click({{ timeout: 5000 }});
            }}
        }}
        """

        return self.run_browser_script(session_id, script)

    def open_link(self, session_id: str, href_or_text: str) -> BrowserObservation:
        """Open a link either by direct navigation (if full URL) or by clicking link text."""
        if href_or_text.startswith("http://") or href_or_text.startswith("https://"):
            return self.browser_navigate(session_id, href_or_text)
        return self.browser_click(session_id, href_or_text)

