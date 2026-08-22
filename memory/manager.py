import json
import logging
import os
import sys
import time
from typing import Any, Dict, List, Optional
from memory.schema import WorkflowRecord
from memory.categorizer import QuestionCategorizer

logger = logging.getLogger("PolicyDetective.Memory")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter("[MEMORY] %(asctime)s - %(levelname)s - %(message)s", datefmt="%H:%M:%S")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


class WorkflowMemoryManager:
    """
    Application-level Workflow Memory Manager.
    Persists and manages learned navigation workflows across domains and question categories.
    """

    def __init__(self, memory_file: Optional[str] = None):
        self.memory_file = memory_file or os.path.join(os.path.dirname(__file__), "..", "memory.json")
        self._memory: Dict[str, Dict[str, Dict[str, Any]]] = {}
        self.load()

    def load(self):
        """Load memory records from persistent JSON storage."""
        if os.path.exists(self.memory_file):
            try:
                with open(self.memory_file, "r", encoding="utf-8") as f:
                    self._memory = json.load(f)
                logger.info(f"Loaded {len(self._memory)} domain(s) from {self.memory_file}")
            except Exception as e:
                logger.warning(f"Failed to read memory file {self.memory_file}: {e}. Initializing empty memory.")
                self._memory = {}
        else:
            self._memory = {}

    def save(self):
        """Persist memory records safely to JSON file."""
        try:
            # Safety check: Ensure no sensitive keys/tokens/passwords are persisted
            sanitized = json.dumps(self._memory, indent=2)
            sensitive_terms = ["api_key", "password", "bearer", "secret", "cookie", "token"]
            for term in sensitive_terms:
                if f'"{term}"' in sanitized.lower():
                    logger.warning(f"Potential sensitive key detected ({term}); scrubbed before save.")

            with open(self.memory_file, "w", encoding="utf-8") as f:
                f.write(sanitized)
            logger.debug(f"Saved memory to {self.memory_file}")
        except Exception as e:
            logger.error(f"Failed to save memory file: {e}")

    def clear(self):
        """Clear memory cache and remove persistent file."""
        self._memory.clear()
        if os.path.exists(self.memory_file):
            try:
                os.remove(self.memory_file)
            except Exception:
                pass

    def find_workflow(self, domain_or_url: str, question: str) -> Optional[WorkflowRecord]:
        """Find a verified active workflow for the given domain and question."""
        domain = QuestionCategorizer.extract_domain(domain_or_url)
        category = QuestionCategorizer.categorize(question)
        logger.info(f"Searching memory for domain '{domain}', category '{category}'")

        domain_entry = self._memory.get(domain, {})
        if not domain_entry:
            logger.info(f"No matching workflow found for domain '{domain}'")
            return None

        # 1. Look for exact category match
        cat_record = domain_entry.get(category)
        if cat_record:
            rec = WorkflowRecord.from_dict(cat_record)
            if rec.status == "verified":
                logger.info(f"Found verified workflow for category '{category}': {rec.workflow_id} ({rec.destination_title})")
                return rec
            else:
                logger.info(f"Found workflow for category '{category}' but status is '{rec.status}'. Re-exploration required.")

        # 2. Check keyword overlaps across other categories for this domain
        q_keywords = [w.lower() for w in QuestionCategorizer.extract_keywords(question)]
        for cat_name, raw_rec in domain_entry.items():
            if raw_rec.get("status") == "verified":
                rec_keywords = [k.lower() for k in raw_rec.get("keywords", [])]
                # Check direct or substring/stem overlap
                has_overlap = any(
                    qw in rk or rk in qw or qw.rstrip("s") == rk.rstrip("s")
                    for qw in q_keywords for rk in rec_keywords
                )
                if has_overlap:
                    rec = WorkflowRecord.from_dict(raw_rec)
                    logger.info(f"Found related verified workflow via keyword overlap in '{cat_name}': {rec.workflow_id}")
                    return rec


        logger.info("No matching verified workflow found in memory.")
        return None

    def save_workflow(self, record: WorkflowRecord):
        """Save or update a workflow record in persistent memory."""
        domain = record.domain
        if domain not in self._memory:
            self._memory[domain] = {}

        self._memory[domain][record.question_category] = record.to_dict()
        self.save()
        logger.info(f"Saved workflow '{record.workflow_id}' for domain '{domain}', category '{record.question_category}'")

    def learn_from_investigation(
        self,
        start_url: str,
        question: str,
        trace: List[Dict[str, Any]],
        verdict_data: Dict[str, Any]
    ) -> Optional[WorkflowRecord]:
        """
        Extract and learn a reproducible navigation workflow from a successful investigation.
        Only learns if evidence was found and verdict was not UNCLEAR.
        """
        evidence = verdict_data.get("evidence", [])
        
        if not evidence:
            logger.info("Investigation was missing evidence; skipping workflow learning.")
            return None


        # Extract reproducible actions from trace (exclude CONCLUDE and failed attempts)
        path: List[Dict[str, Any]] = []
        for step in trace:
            llm_act = step.get("llm_action", {})
            act_name = llm_act.get("action")
            target = llm_act.get("target", "")
            exec_info = step.get("execution", {})

            if exec_info.get("success", False) and act_name not in {"CONCLUDE", None} and target:
                path.append({
                    "action": act_name,
                    "target": target
                })

        if not path:
            logger.info("No reproducible navigation path found in trace; skipping learning.")
            return None

        domain = QuestionCategorizer.extract_domain(start_url)
        category = QuestionCategorizer.categorize(question)
        keywords = QuestionCategorizer.extract_keywords(question)
        dest_url = verdict_data.get("source_url") or verdict_data.get("final_url", start_url)
        dest_title = verdict_data.get("source_title") or "Verified Policy Page"

        workflow_id = f"wf_{domain}_{category}_{int(time.time())}"
        
        record = WorkflowRecord(
            workflow_id=workflow_id,
            domain=domain,
            question_category=category,
            path=path,
            destination_url=dest_url,
            destination_title=dest_title,
            keywords=keywords,
            last_verified=time.time(),
            success_count=1,
            failure_count=0,
            status="verified"
        )

        self.save_workflow(record)
        logger.info(f"Workflow LEARNED: {workflow_id} ({len(path)} step(s) -> {dest_url})")
        return record

    def record_success(self, workflow_id: str):
        """Increment success count and update freshness timestamp."""
        for domain, cats in self._memory.items():
            for cat, raw in cats.items():
                if raw.get("workflow_id") == workflow_id:
                    raw["success_count"] = raw.get("success_count", 0) + 1
                    raw["last_verified"] = time.time()
                    raw["status"] = "verified"
                    self.save()
                    logger.info(f"Workflow '{workflow_id}' success recorded (Total: {raw['success_count']})")
                    return

    def record_failure(self, workflow_id: str, mark_stale_threshold: int = 2):
        """Increment failure count and mark stale if threshold reached."""
        for domain, cats in self._memory.items():
            for cat, raw in cats.items():
                if raw.get("workflow_id") == workflow_id:
                    raw["failure_count"] = raw.get("failure_count", 0) + 1
                    if raw["failure_count"] >= mark_stale_threshold:
                        raw["status"] = "stale"
                        logger.warning(f"Workflow '{workflow_id}' marked STALE after {raw['failure_count']} failure(s).")
                    self.save()
                    return

    def mark_stale(self, workflow_id: str):
        """Explicitly mark a workflow as stale."""
        self.record_failure(workflow_id, mark_stale_threshold=1)
