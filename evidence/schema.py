import time
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, Optional


@dataclass
class EvidenceItem:
    """A verified factual statement extracted from website observation."""
    claim: str
    evidence_text: str
    source_url: str
    source_title: str
    location: str = "Page Content"
    confidence: str = "high"  # "high", "medium", "low"
    retrieved_by: str = "webcmd"
    trace_step: int = 1
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EvidenceItem":
        return cls(
            claim=str(data.get("claim", "")).strip(),
            evidence_text=str(data.get("evidence_text", "")).strip(),
            source_url=str(data.get("source_url", "")).strip(),
            source_title=str(data.get("source_title", "")).strip(),
            location=str(data.get("location", "Page Content")).strip(),
            confidence=str(data.get("confidence", "high")).lower().strip(),
            retrieved_by=str(data.get("retrieved_by", "webcmd")),
            trace_step=int(data.get("trace_step", 1)),
            timestamp=float(data.get("timestamp", time.time()))
        )
