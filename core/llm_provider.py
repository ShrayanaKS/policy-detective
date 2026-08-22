import json
import logging
import os
import sys
import urllib.request
import urllib.error
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

logger = logging.getLogger("PolicyDetective.LLMProvider")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter("[GROQ] %(asctime)s - %(levelname)s - %(message)s", datefmt="%H:%M:%S")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


class LLMProvider(ABC):
    """Abstract interface for LLM Reasoning Providers."""

    @abstractmethod
    def generate_json(self, system_prompt: str, user_prompt: str, temperature: float = 0.1) -> Optional[Dict[str, Any]]:
        """Generate structured JSON response from the LLM."""
        pass


class GroqProvider(LLMProvider):
    """
    Groq API Runtime Provider.
    Uses Groq's high-speed inference engine (e.g. llama-3.3-70b-versatile, llama-3.1-8b-instant).
    """

    GROQ_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or os.environ.get("GROQ_API_KEY", "").strip()
        self.model = model or os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
        if self.api_key:
            logger.info(f"GroqProvider initialized with model '{self.model}' (API Key detected).")
        else:
            logger.info("GroqProvider initialized (No GROQ_API_KEY detected; fallback engine will be used when needed).")

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate_json(self, system_prompt: str, user_prompt: str, temperature: float = 0.1) -> Optional[Dict[str, Any]]:
        if not self.api_key:
            logger.debug("GROQ_API_KEY not configured, cannot make API call.")
            return None

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": temperature
        }

        data = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
            "User-Agent": "PolicyDetective/1.0"
        }

        req = urllib.request.Request(self.GROQ_ENDPOINT, data=data, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw_bytes = resp.read()
                resp_json = json.loads(raw_bytes.decode("utf-8"))
                content = resp_json["choices"][0]["message"]["content"]
                
                # Parse JSON content
                parsed = json.loads(content)
                logger.info(f"Groq API returned structured response successfully (model: {self.model}).")
                return parsed
        except urllib.error.HTTPError as he:
            err_body = he.read().decode("utf-8", errors="replace") if hasattr(he, "read") else ""
            logger.error(f"Groq API HTTP Error {he.code}: {he.reason} - Body: {err_body}")
            return None
        except Exception as e:
            logger.error(f"Groq API call exception: {e}")
            return None


def get_default_llm_provider() -> GroqProvider:
    """Factory method to get the default runtime LLM provider (Groq)."""
    return GroqProvider()
