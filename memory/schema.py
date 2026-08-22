import time
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional


@dataclass
class WorkflowRecord:
    """A learned, reproducible navigation workflow for a domain and question category."""
    workflow_id: str
    domain: str
    question_category: str
    path: List[Dict[str, Any]]
    destination_url: str
    destination_title: str
    keywords: List[str] = field(default_factory=list)
    last_verified: float = field(default_factory=time.time)
    success_count: int = 1
    failure_count: int = 0
    status: str = "verified"  # "verified", "stale", "deprecated"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WorkflowRecord":
        return cls(
            workflow_id=str(data.get("workflow_id", "")),
            domain=str(data.get("domain", "")),
            question_category=str(data.get("question_category", "general")),
            path=data.get("path", []),
            destination_url=str(data.get("destination_url", "")),
            destination_title=str(data.get("destination_title", "")),
            keywords=data.get("keywords", []),
            last_verified=float(data.get("last_verified", time.time())),
            success_count=int(data.get("success_count", 1)),
            failure_count=int(data.get("failure_count", 0)),
            status=str(data.get("status", "verified"))
        )
