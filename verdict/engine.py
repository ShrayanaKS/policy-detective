import json
import logging
import os
import sys
from typing import Any, Dict, List, Optional
from core.llm_provider import LLMProvider, get_default_llm_provider
from evidence.schema import EvidenceItem
from verdict.schema import VerdictType, PolicyVerdict

logger = logging.getLogger("PolicyDetective.Verdict")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter("[VERDICT] %(asctime)s - %(levelname)s - %(message)s", datefmt="%H:%M:%S")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


class PolicyVerdictEngine:
    """Evaluates collected evidence against user question to produce a structured verdict."""

    ALLOWED_VERDICTS = {v.value for v in VerdictType}

    def __init__(self, llm_provider: Optional[LLMProvider] = None, prompt_file: Optional[str] = None):
        self.llm_provider = llm_provider or get_default_llm_provider()
        
        prompt_path = prompt_file or os.path.join(os.path.dirname(__file__), "..", "prompts", "policy_verdict.txt")
        if os.path.exists(prompt_path):
            with open(prompt_path, "r", encoding="utf-8") as f:
                self.system_prompt = f.read()
        else:
            self.system_prompt = "You are the Policy Verdict Engine. Evaluate question against evidence and return JSON."

    def _heuristic_verdict(self, question: str, evidence: List[EvidenceItem]) -> PolicyVerdict:
        """Rule-based verdict engine when Groq API key is not configured."""
        if not evidence:
            return PolicyVerdict(
                verdict=VerdictType.UNCLEAR,
                explanation="No relevant policy evidence was found to answer the question.",
                conditions=[],
                evidence=[],
                confidence="unclear"
            )

        all_text = " ".join(e.evidence_text.lower() for e in evidence)
        primary_source_url = evidence[0].source_url if evidence else ""
        primary_source_title = evidence[0].source_title if evidence else ""

        # Subject relevance check
        import re
        q_terms = [w.lower() for w in re.findall(r'\w+', question) if len(w) > 3 and w.lower() not in {"what", "when", "where", "which", "this", "that", "with", "without", "have", "from", "about", "policy", "rules", "domain", "does", "will"}]
        matching_terms = [qt for qt in q_terms if qt in all_text]
        if q_terms and len(matching_terms) == 0:
            return PolicyVerdict(
                verdict=VerdictType.UNCLEAR,
                explanation="Evidence was retrieved but does not contain relevant policy details addressing the question.",
                conditions=[],
                evidence=evidence,
                confidence="low",
                source_url=primary_source_url,
                source_title=primary_source_title
            )

        # Check for conditional cues
        conditional_cues = ["if ", "unless", "within", "must", "subject to", "except", "only when", "provided that", "deadline", "hours", "days"]
        found_cues = [c for c in conditional_cues if c in all_text]


        # Check for prohibition cues
        no_cues = ["not permitted", "prohibited", "no refund", "non-refundable", "never", "cannot be", "strict no"]
        found_no = [c for c in no_cues if c in all_text]

        # Check for positive permission cues
        yes_cues = [
            "without needing permission",
            "without permission",
            "documentation examples",
            "documentation purposes",
            "permitted",
            "allowed",
            "available",
            "may cancel",
            "full refund",
            "eligible",
            "without restriction"
        ]
        found_yes = [c for c in yes_cues if c in all_text]

        if found_yes and not found_no and not found_cues:
            return PolicyVerdict(
                verdict=VerdictType.YES,
                explanation=f"Policy confirms this action is allowed ({', '.join(found_yes)}).",
                conditions=[],
                evidence=evidence,
                confidence="high",
                source_url=primary_source_url,
                source_title=primary_source_title
            )



        if found_no and not found_yes:
            return PolicyVerdict(
                verdict=VerdictType.NO,
                explanation=f"Policy explicitly prohibits or denies this action ({', '.join(found_no)}).",
                conditions=[],
                evidence=evidence,
                next_action=None,
                confidence="high",
                source_url=primary_source_url,
                source_title=primary_source_title
            )

        if found_cues or (found_yes and found_no):
            conditions = [f"Must adhere to terms: {e.evidence_text[:80]}..." for e in evidence[:2]]
            return PolicyVerdict(
                verdict=VerdictType.CONDITIONAL,
                explanation="Action is allowed subject to specified conditions and requirements.",
                conditions=conditions,
                evidence=evidence,
                next_action="Review specific conditions and follow the documented procedure.",
                confidence="high" if len(evidence) >= 2 else "medium",
                source_url=primary_source_url,
                source_title=primary_source_title
            )

        if found_yes:
            return PolicyVerdict(
                verdict=VerdictType.YES,
                explanation="Policy directly supports and permits the requested action.",
                conditions=[],
                evidence=evidence,
                next_action=None,
                confidence="high",
                source_url=primary_source_url,
                source_title=primary_source_title
            )

        return PolicyVerdict(
            verdict=VerdictType.UNCLEAR,
            explanation="Evidence was retrieved but is insufficient or ambiguous for a definitive ruling.",
            conditions=[],
            evidence=evidence,
            confidence="low",
            source_url=primary_source_url,
            source_title=primary_source_title
        )

    def evaluate_verdict(self, question: str, evidence: List[EvidenceItem]) -> PolicyVerdict:
        """Produce a structured verdict (YES / NO / CONDITIONAL / UNCLEAR) based on evidence."""
        logger.info(f"Evaluating policy verdict for question: '{question}' across {len(evidence)} evidence items.")

        if not evidence:
            logger.info("No evidence provided -> Returning UNCLEAR.")
            return PolicyVerdict(
                verdict=VerdictType.UNCLEAR,
                explanation="No relevant policy evidence was located on the website during the investigation.",
                conditions=[],
                evidence=[],
                next_action=None,
                confidence="unclear"
            )

        primary_source_url = evidence[0].source_url
        primary_source_title = evidence[0].source_title

        user_prompt = f"""
USER POLICY QUESTION: {question}

COLLECTED EVIDENCE ITEMS ({len(evidence)}):
{json.dumps([e.to_dict() for e in evidence], indent=2)}

Evaluate the policy question against the collected evidence and return the structured verdict JSON.
"""

        if self.llm_provider and hasattr(self.llm_provider, "is_configured") and self.llm_provider.is_configured():
            res = self.llm_provider.generate_json(self.system_prompt, user_prompt, temperature=0.1)
            if res and isinstance(res, dict):
                raw_v = str(res.get("verdict", "")).strip().upper()
                if raw_v in self.ALLOWED_VERDICTS:
                    conditions = res.get("conditions", [])
                    if not isinstance(conditions, list):
                        conditions = [str(conditions)] if conditions else []

                    confidence = str(res.get("confidence", "high")).lower().strip()
                    if confidence not in {"high", "medium", "low", "unclear"}:
                        confidence = "medium"

                    verdict_obj = PolicyVerdict(
                        verdict=VerdictType(raw_v),
                        explanation=str(res.get("explanation", "")).strip(),
                        conditions=[str(c).strip() for c in conditions],
                        evidence=evidence,
                        next_action=res.get("next_action"),
                        confidence=confidence,
                        source_url=primary_source_url,
                        source_title=primary_source_title
                    )
                    logger.info(f"Verdict produced: {verdict_obj.verdict.value} (Confidence: {verdict_obj.confidence})")
                    return verdict_obj
                else:
                    logger.warning(f"Invalid verdict label '{raw_v}' returned by LLM. Falling back to heuristic reasoning.")

        # Fallback to local deterministic reasoning
        verdict_obj = self._heuristic_verdict(question, evidence)
        logger.info(f"Heuristic Verdict produced: {verdict_obj.verdict.value} (Confidence: {verdict_obj.confidence})")
        return verdict_obj
