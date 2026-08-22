import logging
import sys
from typing import Any, Dict, List, Optional, Set
from evidence.schema import EvidenceItem

logger = logging.getLogger("PolicyDetective.EvidenceManager")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter("[EVIDENCE] %(asctime)s - %(levelname)s - %(message)s", datefmt="%H:%M:%S")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


class EvidenceManager:
    """Accumulates, deduplicates, and manages verified evidence across the investigation."""

    def __init__(self):
        self._evidence: List[EvidenceItem] = []
        self._seen_signatures: Set[str] = set()

    def _make_signature(self, item: EvidenceItem) -> str:
        """Create a normalized key to detect duplicates."""
        norm_text = "".join(ch.lower() for ch in item.evidence_text if ch.isalnum())
        return f"{item.source_url}::{norm_text[:60]}"

    def add_evidence(self, items: List[EvidenceItem], valid_urls: Optional[Set[str]] = None) -> int:
        """Add new evidence items, filtering out duplicates and unverified sources."""
        added_count = 0
        for item in items:
            # Validate source url if known
            if valid_urls and item.source_url not in valid_urls and not any(item.source_url.startswith(u) for u in valid_urls):
                logger.warning(f"Rejected evidence item with untracked source URL: {item.source_url}")
                continue

            sig = self._make_signature(item)
            if sig in self._seen_signatures:
                logger.debug(f"Skipping duplicate evidence: {item.claim[:40]}...")
                continue

            self._seen_signatures.add(sig)
            self._evidence.append(item)
            added_count += 1
            logger.info(f"Accumulated Evidence [{item.confidence.upper()}]: '{item.claim}' (from {item.source_url})")

        return added_count

    def get_all_evidence(self) -> List[EvidenceItem]:
        """Return all collected evidence items."""
        return list(self._evidence)

    def to_dict_list(self) -> List[Dict[str, Any]]:
        """Return all evidence items formatted as dictionary list."""
        return [item.to_dict() for item in self._evidence]

    def clear(self):
        """Clear all collected evidence."""
        self._evidence.clear()
        self._seen_signatures.clear()
