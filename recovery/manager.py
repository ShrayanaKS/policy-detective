import logging
import re
import sys
from typing import Any, Dict, List, Optional, Set
from agent.action_schema import ActionType, AgentAction, TraceStep, ValidationResult
from agent.action_validator import ActionValidator
from agent.decision_engine import DecisionEngine
from recovery.schema import RecoveryStrategy, RecoveryAttempt, RecoveryState

logger = logging.getLogger("PolicyDetective.Recovery")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter("[RECOVERY] %(asctime)s - %(levelname)s - %(message)s", datefmt="%H:%M:%S")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


class RecoveryManager:
    """
    Policy Detective Recovery Manager.
    Implements 7-level recovery ladder:
    1. Retry -> 2. Browser Escalation -> 3. Site Search -> 4. Related Links ->
    5. Document / PDF -> 6. Re-plan -> 7. Unable to Verify
    """

    def __init__(
        self,
        validator: Optional[ActionValidator] = None,
        decision_engine: Optional[DecisionEngine] = None,
        max_retries_per_action: int = 1,
        max_recovery_attempts: int = 6
    ):
        self.validator = validator or ActionValidator()
        self.decision_engine = decision_engine or DecisionEngine()
        self.state = RecoveryState(
            max_retries_per_action=max_retries_per_action,
            max_recovery_attempts=max_recovery_attempts
        )
        self._action_retry_counts: Dict[str, int] = {}

    def reset(self):
        """Reset the recovery state for a new investigation."""
        self.state = RecoveryState(
            max_retries_per_action=self.state.max_retries_per_action,
            max_recovery_attempts=self.state.max_recovery_attempts
        )
        self._action_retry_counts.clear()

    def _get_action_key(self, action: AgentAction) -> str:
        return f"{action.action.value}::{action.target}"

    def record_attempt(
        self,
        strategy: RecoveryStrategy,
        action_dict: Dict[str, Any],
        reason: str,
        result: str,
        success: bool
    ):
        """Record the outcome of a recovery attempt."""
        attempt = RecoveryAttempt(
            strategy=strategy,
            attempt_num=len(self.state.attempts) + 1,
            action_attempted=action_dict,
            reason=reason,
            result=result,
            success=success
        )
        self.state.attempts.append(attempt)
        self.state.strategies_used.add(strategy.value)
        if not success:
            self.state.failed_actions.append(action_dict)

    def determine_recovery_action(
        self,
        failed_action: AgentAction,
        failure_error: str,
        current_url: str,
        current_observation: str,
        question: str,
        history: List[TraceStep]
    ) -> AgentAction:
        """
        Determine next recovery action using the 7-level recovery ladder.
        Guarantees that all returned actions pass ActionValidator.
        """
        logger.info(f"Triggered for failed action [{failed_action.action.value}] -> Error: {failure_error}")

        if not self.state.can_recover():
            logger.warning("Recovery budget exhausted -> Escalating to LEVEL 7 (UNABLE_TO_VERIFY).")
            return self._level_7_unable_to_verify()

        action_key = self._get_action_key(failed_action)
        retry_count = self._action_retry_counts.get(action_key, 0)

        # ----------------------------------------------------
        # LEVEL 1: RETRY (Max 1 retry per action)
        # ----------------------------------------------------
        if retry_count < self.state.max_retries_per_action and RecoveryStrategy.RETRY.value not in self.state.strategies_used:
            self._action_retry_counts[action_key] = retry_count + 1
            logger.info(f"Strategy: RETRY (Attempt {retry_count + 1}/{self.state.max_retries_per_action}) for '{failed_action.target}'")
            self.record_attempt(
                strategy=RecoveryStrategy.RETRY,
                action_dict=failed_action.to_dict(),
                reason=f"Transient failure on {failed_action.action.value}: {failure_error}",
                result="Retrying action once",
                success=True
            )
            return failed_action

        # ----------------------------------------------------
        # LEVEL 2: BROWSER ESCALATION
        # ----------------------------------------------------
        if failed_action.action == ActionType.FETCH_URL and RecoveryStrategy.BROWSER_ESCALATION.value not in self.state.strategies_used:
            logger.info(f"Strategy: BROWSER_ESCALATION. Upgrading static fetch of '{failed_action.target}' to interactive browser.")
            action = AgentAction(
                action=ActionType.BROWSER_NAVIGATE,
                target=failed_action.target or current_url,
                reason="Escalating from static fetch to full browser session after fetch failure."
            )
            val = self.validator.validate(action.to_dict())
            if val.valid:
                self.record_attempt(
                    strategy=RecoveryStrategy.BROWSER_ESCALATION,
                    action_dict=action.to_dict(),
                    reason="Static fetch failed or required interactive browser session",
                    result="Escalated to BROWSER_NAVIGATE",
                    success=True
                )
                return val.action  # type: ignore

        # ----------------------------------------------------
        # LEVEL 3: SITE SEARCH
        # ----------------------------------------------------
        if RecoveryStrategy.SITE_SEARCH.value not in self.state.strategies_used:
            logger.info("Strategy: SITE_SEARCH. Deriving search terms from policy question.")
            candidate_keywords = ["cancellation policy", "refund policy", "terms and conditions", "eligibility", "faq", "rules", "policy"]
            lower_q = question.lower()
            # Sort by length of matching word overlap
            scored = []
            for k in candidate_keywords:
                overlap = sum(1 for w in k.split() if w in lower_q and len(w) > 2)
                if overlap > 0:
                    scored.append((overlap, k))
            scored.sort(key=lambda x: x[0], reverse=True)
            search_query = scored[0][1] if scored else "policy FAQ"


            action = AgentAction(
                action=ActionType.SEARCH,
                target=search_query,
                reason=f"Searching website for '{search_query}' after direct navigation path failed."
            )
            val = self.validator.validate(action.to_dict())
            if val.valid:
                self.record_attempt(
                    strategy=RecoveryStrategy.SITE_SEARCH,
                    action_dict=action.to_dict(),
                    reason=f"Navigating to site search for '{search_query}'",
                    result="Executed site search action",
                    success=True
                )
                return val.action  # type: ignore

        # ----------------------------------------------------
        # LEVEL 4: RELATED LINKS
        # ----------------------------------------------------
        if RecoveryStrategy.RELATED_LINKS.value not in self.state.strategies_used:
            logger.info("Strategy: RELATED_LINKS. Inspecting observation for candidate policy links.")
            visited_urls = {step.url_after for step in history if step.url_after}
            visited_urls.add(current_url)

            # Find links in observation
            link_matches = re.findall(r'\[([^\]]+)\]\(([^)]+)\)', current_observation)
            html_links = re.findall(r'<link[^>]*href="([^"]+)"[^>]*>([^<]+)</link>', current_observation)
            candidates = [(t.strip(), h.strip()) for t, h in link_matches] + [(t.strip(), h.strip()) for h, t in html_links]

            policy_terms = ["faq", "help", "terms", "policy", "support", "about", "rules", "learn more"]
            for text, href in candidates:
                if any(p in text.lower() or p in href.lower() for p in policy_terms):
                    if href not in visited_urls and text != failed_action.target:
                        action = AgentAction(
                            action=ActionType.OPEN_LINK,
                            target=href if href.startswith("http") else text,
                            reason=f"Recovery: following alternative related link '{text}'"
                        )
                        val = self.validator.validate(action.to_dict())
                        if val.valid:
                            self.record_attempt(
                                strategy=RecoveryStrategy.RELATED_LINKS,
                                action_dict=action.to_dict(),
                                reason=f"Found unvisited candidate link '{text}'",
                                result="Discovered candidate related link",
                                success=True
                            )
                            return val.action  # type: ignore

        # ----------------------------------------------------
        # LEVEL 5: DOCUMENT / PDF
        # ----------------------------------------------------
        if RecoveryStrategy.DOCUMENT_PDF.value not in self.state.strategies_used:
            # Check for pdf or document links
            pdf_links = re.findall(r'href="([^"]+\.pdf[^"]*)"', current_observation) or re.findall(r'\(([^)]+\.pdf[^)]*)\)', current_observation)
            if pdf_links:
                pdf_target = pdf_links[0]
                logger.info(f"Strategy: DOCUMENT_PDF. Found document link '{pdf_target}'.")
                action = AgentAction(
                    action=ActionType.OPEN_LINK,
                    target=pdf_target,
                    reason=f"Inspecting policy document PDF at '{pdf_target}'"
                )
                val = self.validator.validate(action.to_dict())
                if val.valid:
                    self.record_attempt(
                        strategy=RecoveryStrategy.DOCUMENT_PDF,
                        action_dict=action.to_dict(),
                        reason="Discovered PDF document link",
                        result=f"Opening PDF link {pdf_target}",
                        success=True
                    )
                    return val.action  # type: ignore
            else:
                logger.info("Strategy: DOCUMENT_PDF. No document/PDF links found on current page.")

        # ----------------------------------------------------
        # LEVEL 6: RE-PLAN (Groq LLM Reasoning)
        # ----------------------------------------------------
        if RecoveryStrategy.REPLAN.value not in self.state.strategies_used:
            logger.info("Strategy: REPLAN. Invoking Groq decision layer with recovery context.")
            replan_prompt_addition = f"""
RECOVERY RE-PLANNING REQUIRED:
Previous action failed: {failed_action.to_dict()}
Error: {failure_error}
Recovery attempts so far: {[a.to_dict() for a in self.state.attempts]}

Choose an entirely NEW, alternative action from the allowed schema to continue finding evidence.
"""
            raw_replan = self.decision_engine.decide_next_action(
                question=f"{question}\n\n{replan_prompt_addition}",
                current_url=current_url,
                observation=current_observation,
                history=history
            )
            val = self.validator.validate(raw_replan)
            if val.valid and val.action and (val.action.target != failed_action.target or val.action.action != failed_action.action):
                self.record_attempt(
                    strategy=RecoveryStrategy.REPLAN,
                    action_dict=val.action.to_dict(),
                    reason="Groq generated alternative navigation plan",
                    result="New action selected via re-plan",
                    success=True
                )
                return val.action

        # ----------------------------------------------------
        # LEVEL 7: UNABLE TO VERIFY
        # ----------------------------------------------------
        logger.info("Strategy: UNABLE_TO_VERIFY. All recovery strategies exhausted.")
        return self._level_7_unable_to_verify()

    def _level_7_unable_to_verify(self) -> AgentAction:
        """Return safe fallback action concluding as UNCLEAR."""
        action = AgentAction(
            action=ActionType.CONCLUDE,
            target="",
            reason="Unable to verify the policy from the available website information.",
            confidence=0.0
        )
        self.record_attempt(
            strategy=RecoveryStrategy.UNABLE_TO_VERIFY,
            action_dict=action.to_dict(),
            reason="All 6 recovery levels exhausted or budget reached",
            result="Concluded as UNCLEAR",
            success=False
        )
        return action
