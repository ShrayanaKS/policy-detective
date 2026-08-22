import logging
import sys
from typing import Any, Dict, Optional
from agent.action_schema import ActionType, AgentAction, ValidationResult

logger = logging.getLogger("PolicyDetective.Validator")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter("[VALIDATOR] %(asctime)s - %(levelname)s - %(message)s", datefmt="%H:%M:%S")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


class ActionValidator:
    """Validates actions proposed by LLM before they can be executed by Webcmd."""

    ALLOWED_ACTIONS = {a.value for a in ActionType}

    @classmethod
    def validate(cls, raw_action: Any) -> ValidationResult:
        """Validate raw dictionary/object from LLM against the allowed action schema."""
        if not isinstance(raw_action, dict):
            logger.warning(f"Action rejected: Expected dict, got {type(raw_action).__name__}")
            return ValidationResult(
                valid=False,
                error="MALFORMED_OUTPUT",
                rejection_reason=f"Expected JSON object, got {type(raw_action).__name__}"
            )

        # Check 'action' field presence
        action_name = raw_action.get("action")
        if not action_name or not isinstance(action_name, str):
            logger.warning("Action rejected: Missing or non-string 'action' field")
            return ValidationResult(
                valid=False,
                error="MISSING_ACTION",
                rejection_reason="The 'action' field is required and must be a string."
            )

        action_name = action_name.strip().upper()

        # Check if action is supported
        if action_name not in cls.ALLOWED_ACTIONS:
            logger.warning(f"Action rejected: Unsupported action '{action_name}'")
            return ValidationResult(
                valid=False,
                error="UNSUPPORTED_ACTION",
                rejection_reason=f"Action '{action_name}' is not allowed. Allowed: {sorted(list(cls.ALLOWED_ACTIONS))}"
            )

        target = raw_action.get("target") or ""
        if not isinstance(target, str):
            target = str(target)
        target = target.strip()

        reason = raw_action.get("reason", "")
        if not isinstance(reason, str):
            reason = str(reason)

        confidence = raw_action.get("confidence", 1.0)
        try:
            confidence = float(confidence)
            confidence = max(0.0, min(1.0, confidence))
        except (ValueError, TypeError):
            confidence = 0.5

        # Specific action target validations
        if action_name in {ActionType.FETCH_URL.value, ActionType.BROWSER_NAVIGATE.value}:
            if not target:
                logger.warning(f"Action rejected: '{action_name}' requires a non-empty target URL")
                return ValidationResult(
                    valid=False,
                    error="EMPTY_TARGET",
                    rejection_reason=f"'{action_name}' requires a non-empty target URL."
                )
            if not (target.startswith("http://") or target.startswith("https://") or target.startswith("/")):
                logger.warning(f"Action rejected: URL target must start with http://, https://, or / (got '{target}')")
                return ValidationResult(
                    valid=False,
                    error="INVALID_URL",
                    rejection_reason=f"Target for '{action_name}' must be a valid URL starting with http://, https://, or /"
                )

        elif action_name in {ActionType.CLICK.value, ActionType.OPEN_LINK.value}:
            if not target:
                logger.warning(f"Action rejected: '{action_name}' requires a non-empty element target/link text")
                return ValidationResult(
                    valid=False,
                    error="EMPTY_TARGET",
                    rejection_reason=f"'{action_name}' requires a non-empty target string (element text, selector, or ref)."
                )

        elif action_name == ActionType.SEARCH.value:
            if not target:
                logger.warning("Action rejected: 'SEARCH' requires a non-empty query string")
                return ValidationResult(
                    valid=False,
                    error="EMPTY_TARGET",
                    rejection_reason="'SEARCH' requires a non-empty search query target."
                )

        # Build validated AgentAction
        agent_action = AgentAction(
            action=ActionType(action_name),
            target=target,
            reason=reason,
            confidence=confidence,
            raw_dict=raw_action
        )

        logger.info(f"Action ACCEPTED: {agent_action.action.value} -> target: '{agent_action.target}' (confidence: {agent_action.confidence:.2f})")
        return ValidationResult(valid=True, action=agent_action)
