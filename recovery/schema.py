import time
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Dict, List, Optional, Set


class RecoveryStrategy(str, Enum):
    RETRY = "RETRY"
    BROWSER_ESCALATION = "BROWSER_ESCALATION"
    SITE_SEARCH = "SITE_SEARCH"
    RELATED_LINKS = "RELATED_LINKS"
    DOCUMENT_PDF = "DOCUMENT_PDF"
    REPLAN = "REPLAN"
    UNABLE_TO_VERIFY = "UNABLE_TO_VERIFY"


@dataclass
class RecoveryAttempt:
    """Record of an executed recovery attempt."""
    strategy: RecoveryStrategy
    attempt_num: int
    action_attempted: Dict[str, Any]
    reason: str
    result: str
    success: bool
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["strategy"] = self.strategy.value
        return data


@dataclass
class RecoveryState:
    """Tracks active recovery status, budgets, and historical attempts."""
    current_level: int = 1
    attempts: List[RecoveryAttempt] = field(default_factory=list)
    failed_actions: List[Dict[str, Any]] = field(default_factory=list)
    strategies_used: Set[str] = field(default_factory=set)
    max_retries_per_action: int = 1
    max_recovery_attempts: int = 6

    def can_recover(self) -> bool:
        return len(self.attempts) < self.max_recovery_attempts

    def to_dict(self) -> Dict[str, Any]:
        return {
            "current_level": self.current_level,
            "attempts": [a.to_dict() for a in self.attempts],
            "failed_actions": self.failed_actions,
            "strategies_used": list(self.strategies_used),
            "max_recovery_attempts": self.max_recovery_attempts
        }
