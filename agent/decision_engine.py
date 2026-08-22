import json
import logging
import os
import re
import sys
from typing import Any, Dict, List, Optional
from agent.action_schema import ActionType, AgentAction, TraceStep
from core.llm_provider import LLMProvider, GroqProvider, get_default_llm_provider

logger = logging.getLogger("PolicyDetective.LLM")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter("[LLM] %(asctime)s - %(levelname)s - %(message)s", datefmt="%H:%M:%S")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


class DecisionEngine:
    """LLM / Reasoning Engine that decides the next browser action based on observation and question."""

    def __init__(
        self,
        prompt_file: Optional[str] = None,
        llm_provider: Optional[LLMProvider] = None
    ):
        self.llm_provider = llm_provider or get_default_llm_provider()

        if prompt_file and os.path.exists(prompt_file):
            with open(prompt_file, "r", encoding="utf-8") as f:
                self.system_prompt = f.read()
        else:
            default_prompt_path = os.path.join(os.path.dirname(__file__), "..", "prompts", "agent_decision.txt")
            if os.path.exists(default_prompt_path):
                with open(default_prompt_path, "r", encoding="utf-8") as f:
                    self.system_prompt = f.read()
            else:
                self.system_prompt = "You are the navigation brain of Policy Detective. Return structured JSON actions only."

    def _heuristic_decision(
        self,
        question: str,
        current_url: str,
        observation: str,
        history: List[TraceStep]
    ) -> Dict[str, Any]:
        """
        Intelligent navigation heuristic when no external Groq API key is present.
        Inspects links, page text, and keywords to navigate towards policy evidence.
        """
        lower_obs = observation.lower()
        lower_q = question.lower()

        # Check if current page already answers the question or contains key policy details
        keywords = ["policy", "refund", "cancel", "faq", "terms", "condition", "eligibility", "rule", "fee", "help", "example", "learn more"]
        q_keywords = [k for k in keywords if k in lower_q]
        
        # Check visited URLs in history to prevent loops
        visited_urls = {step.url_after for step in history if step.url_after}

        # If we have taken steps and the current page has substantial content or relevant text
        if len(history) >= 2 and any(k in lower_obs for k in (q_keywords or ["policy", "privacy", "terms"])):
            return {
                "action": "CONCLUDE",
                "target": "",
                "reason": f"Sufficient relevant policy text found on current page ({current_url}).",
                "confidence": 0.88
            }

        # Look for relevant links in the observation/snapshot
        link_matches = re.findall(r'\[([^\]]+)\]\(([^)]+)\)', observation)
        html_link_matches = re.findall(r'<link[^>]*href="([^"]+)"[^>]*>([^<]+)</link>', observation)

        candidates = []
        for text, href in link_matches:
            candidates.append((text.strip(), href.strip()))
        for href, text in html_link_matches:
            candidates.append((text.strip(), href.strip()))

        # Prioritize links matching question or policy keywords
        for text, href in candidates:
            text_lower = text.lower()
            href_lower = href.lower()
            if any(k in text_lower or k in href_lower for k in (q_keywords or ["learn more", "faq", "policy", "help", "terms", "about"])):
                if href not in visited_urls:
                    return {
                        "action": "OPEN_LINK",
                        "target": href if href.startswith("http") else text,
                        "reason": f"Found relevant link '{text}' ({href}) related to inquiry.",
                        "confidence": 0.85
                    }

        # If candidate links exist, pick the first unvisited link
        for text, href in candidates:
            if href not in visited_urls:
                return {
                    "action": "OPEN_LINK",
                    "target": href if href.startswith("http") else text,
                    "reason": f"Exploring link '{text}' to discover relevant section.",
                    "confidence": 0.70
                }

        # Conclude if nothing else
        return {
            "action": "CONCLUDE",
            "target": "",
            "reason": "Explored available pages; ready for verdict evaluation.",
            "confidence": 0.75
        }

    def decide_next_action(
        self,
        question: str,
        current_url: str,
        observation: str,
        history: Optional[List[TraceStep]] = None
    ) -> Dict[str, Any]:
        """
        Determine the next browser action using Groq LLM (or heuristic fallback).
        """
        history = history or []
        logger.info(f"Deciding next action for question: '{question}' (URL: {current_url}, History Steps: {len(history)})")

        prompt = f"""
QUESTION: {question}
CURRENT URL: {current_url}
PREVIOUS ACTIONS ({len(history)}):
{json.dumps([h.to_dict() for h in history[-3:]], indent=2)}

CURRENT PAGE OBSERVATION:
{observation[:3000]}

Decide the single best NEXT action to locate policy evidence. Output valid JSON matching the action schema.
"""

        # Try Groq runtime LLM
        if self.llm_provider:
            res = self.llm_provider.generate_json(self.system_prompt, prompt, temperature=0.1)
            if res and isinstance(res, dict) and "action" in res:
                return res

        # Fallback to local intelligent decision engine
        return self._heuristic_decision(question, current_url, observation, history)
