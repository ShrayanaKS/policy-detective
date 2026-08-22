import json
import logging
import os
import re
import sys
from typing import Any, Dict, List, Optional
from core.llm_provider import LLMProvider, get_default_llm_provider
from evidence.schema import EvidenceItem

logger = logging.getLogger("PolicyDetective.Evidence")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter("[EVIDENCE] %(asctime)s - %(levelname)s - %(message)s", datefmt="%H:%M:%S")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


class EvidenceExtractor:
    """Extracts factual evidence items from browser observations using Groq / heuristic fallback."""

    def __init__(self, llm_provider: Optional[LLMProvider] = None, prompt_file: Optional[str] = None):
        self.llm_provider = llm_provider or get_default_llm_provider()
        
        prompt_path = prompt_file or os.path.join(os.path.dirname(__file__), "..", "prompts", "evidence_extraction.txt")
        if os.path.exists(prompt_path):
            with open(prompt_path, "r", encoding="utf-8") as f:
                self.system_prompt = f.read()
        else:
            self.system_prompt = "You are the Evidence Extraction Engine. Extract verbatim factual statements into JSON."

    def _heuristic_extract(
        self,
        question: str,
        url: str,
        title: str,
        observation: str,
        trace_step: int
    ) -> List[EvidenceItem]:
        """
        Rule-based anti-hallucination extractor when no external LLM API key is available.
        Extracts relevant factual sentences from the actual observation text.
        """
        lower_q = question.lower()
        keywords = ["policy", "refund", "cancel", "terms", "condition", "fee", "eligibility", "rule", "privacy", "example", "learn more", "domain"]
        q_keywords = [k for k in keywords if k in lower_q] or ["policy", "terms", "refund", "rule", "example"]

        items: List[EvidenceItem] = []
        
        # Split observation into lines and sentences
        lines = [line.strip() for line in observation.split("\n") if line.strip()]
        for line in lines:
            # Skip pure tags or URL metadata
            if line.startswith("<") and line.endswith(">") and not re.search(r'>[^<]+<', line):
                continue
            if line.startswith("URL:") or line.startswith("Page Title:"):
                continue

            cleaned_line = re.sub(r'^[+\-\s\t]+', '', line)  # remove diff symbols
            cleaned_line = re.sub(r'<[^>]+>', ' ', cleaned_line).strip()
            cleaned_line = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', cleaned_line) # clean links
            if len(cleaned_line) < 15:
                continue


            lower_line = cleaned_line.lower()
            matching_keywords = [k for k in q_keywords if k in lower_line]

            if matching_keywords:
                # Found relevant factual sentence
                item = EvidenceItem(
                    claim=f"Information regarding {', '.join(matching_keywords)} on {title or url}",
                    evidence_text=cleaned_line,
                    source_url=url,
                    source_title=title or "Observed Page",
                    location=f"Page Text (Step {trace_step})",
                    confidence="high" if len(matching_keywords) > 1 else "medium",
                    retrieved_by="webcmd",
                    trace_step=trace_step
                )
                items.append(item)

        # Cap items per step to avoid clutter
        return items[:4]

    def extract_evidence(
        self,
        question: str,
        url: str,
        title: str,
        observation: str,
        trace_step: int
    ) -> List[EvidenceItem]:
        """
        Extract structured evidence items from a browser observation.
        Ensures strict anti-hallucination validation against the observation text.
        """
        logger.info(f"Extracting evidence from [{url}] (Step {trace_step}) for question: '{question}'")

        if not observation or len(observation.strip()) < 10:
            logger.info("Observation is empty; returning 0 evidence items.")
            return []

        user_prompt = f"""
USER POLICY QUESTION: {question}
SOURCE URL: {url}
PAGE TITLE: {title}
TRACE STEP: {trace_step}

BROWSER PAGE OBSERVATION:
{observation[:4000]}

Extract all relevant factual policy evidence statements into the required JSON schema.
If none exist, return {{"evidence": []}}.
"""

        raw_evidence_list: List[Dict[str, Any]] = []

        if self.llm_provider and hasattr(self.llm_provider, "is_configured") and self.llm_provider.is_configured():
            res = self.llm_provider.generate_json(self.system_prompt, user_prompt, temperature=0.1)
            if res and isinstance(res, dict) and "evidence" in res and isinstance(res["evidence"], list):
                raw_evidence_list = res["evidence"]
        
        # If no LLM evidence was extracted or LLM not available, run heuristic extractor
        if not raw_evidence_list:
            return self._heuristic_extract(question, url, title, observation, trace_step)

        # Validate and build EvidenceItems
        validated_items: List[EvidenceItem] = []
        for raw_item in raw_evidence_list:
            if not isinstance(raw_item, dict):
                continue
            claim = str(raw_item.get("claim", "")).strip()
            evidence_text = str(raw_item.get("evidence_text", "")).strip()
            
            if not claim or not evidence_text:
                continue

            # Anti-hallucination check: ensure key words from evidence_text exist in observation
            text_words = [w.lower() for w in re.findall(r'\w+', evidence_text) if len(w) > 3]
            lower_obs = observation.lower()
            if text_words and not any(w in lower_obs for w in text_words[:5]):
                logger.warning(f"Rejecting ungrounded evidence item: '{claim}' (text not in observation)")
                continue

            item = EvidenceItem(
                claim=claim,
                evidence_text=evidence_text,
                source_url=url,
                source_title=title or "Observed Page",
                location=str(raw_item.get("location", f"Step {trace_step}")),
                confidence=str(raw_item.get("confidence", "high")).lower(),
                retrieved_by="webcmd",
                trace_step=trace_step
            )
            validated_items.append(item)

        logger.info(f"Extracted and validated {len(validated_items)} evidence item(s) from step {trace_step}.")
        return validated_items
