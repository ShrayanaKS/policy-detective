from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Dict, List, Optional
import time


class ActionType(str, Enum):
    FETCH_URL = "FETCH_URL"
    BROWSER_NAVIGATE = "BROWSER_NAVIGATE"
    SNAPSHOT = "SNAPSHOT"
    CLICK = "CLICK"
    SEARCH = "SEARCH"
    OPEN_LINK = "OPEN_LINK"
    CONCLUDE = "CONCLUDE"


@dataclass
class AgentAction:
    """Structured action proposed by the LLM Decision Engine."""
    action: ActionType
    target: str = ""
    reason: str = ""
    confidence: float = 1.0
    raw_dict: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action": self.action.value if isinstance(self.action, ActionType) else str(self.action),
            "target": self.target,
            "reason": self.reason,
            "confidence": self.confidence
        }


@dataclass
class ValidationResult:
    """Result of Action Validator check."""
    valid: bool
    action: Optional[AgentAction] = None
    error: Optional[str] = None
    rejection_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "error": self.error,
            "rejection_reason": self.rejection_reason
        }


@dataclass
class TraceStep:
    """A single step in the investigation trace."""
    step: int
    url_before: str
    url_after: str
    observation_summary: str
    llm_action: Dict[str, Any]
    validation: Dict[str, Any]
    execution: Dict[str, Any]
    result: str
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
