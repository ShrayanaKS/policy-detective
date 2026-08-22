import logging
import sys
from typing import Any, Dict, List, Optional, Set
from core.webcmd_client import WebcmdClient, BrowserObservation, FetchObservation
from core.llm_provider import LLMProvider, get_default_llm_provider
from agent.action_schema import ActionType, AgentAction, TraceStep, ValidationResult
from agent.action_validator import ActionValidator
from agent.decision_engine import DecisionEngine
from evidence.schema import EvidenceItem
from evidence.extractor import EvidenceExtractor
from evidence.manager import EvidenceManager
from verdict.schema import VerdictType, PolicyVerdict
from verdict.engine import PolicyVerdictEngine
from recovery.schema import RecoveryStrategy, RecoveryAttempt, RecoveryState
from recovery.manager import RecoveryManager
from memory.schema import WorkflowRecord
from memory.manager import WorkflowMemoryManager

# Configure Agent Logger
logger = logging.getLogger("PolicyDetective.Agent")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter("[AGENT] %(asctime)s - %(levelname)s - %(message)s", datefmt="%H:%M:%S")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


class AgentLoop:
    """
    Policy Detective Orchestrator with Integrated Workflow Memory & Recovery.
    Manages Explore -> Learn -> Reuse lifecycle alongside Webcmd.
    """

    def __init__(
        self,
        webcmd_client: Optional[WebcmdClient] = None,
        llm_provider: Optional[LLMProvider] = None,
        decision_engine: Optional[DecisionEngine] = None,
        validator: Optional[ActionValidator] = None,
        evidence_extractor: Optional[EvidenceExtractor] = None,
        evidence_manager: Optional[EvidenceManager] = None,
        verdict_engine: Optional[PolicyVerdictEngine] = None,
        recovery_manager: Optional[RecoveryManager] = None,
        memory_manager: Optional[WorkflowMemoryManager] = None,
        max_steps: int = 6
    ):
        self.llm_provider = llm_provider or get_default_llm_provider()
        self.client = webcmd_client or WebcmdClient()
        self.decision_engine = decision_engine or DecisionEngine(llm_provider=self.llm_provider)
        self.validator = validator or ActionValidator()
        self.evidence_extractor = evidence_extractor or EvidenceExtractor(llm_provider=self.llm_provider)
        self.evidence_manager = evidence_manager or EvidenceManager()
        self.verdict_engine = verdict_engine or PolicyVerdictEngine(llm_provider=self.llm_provider)
        self.recovery_manager = recovery_manager or RecoveryManager(
            validator=self.validator,
            decision_engine=self.decision_engine
        )
        self.memory_manager = memory_manager or WorkflowMemoryManager()
        self.max_steps = max_steps

    def _execute_action(
        self,
        session_id: str,
        action: AgentAction,
        current_url: str
    ) -> tuple[bool, Optional[str], str, str, str, str]:
        """Execute a single validated action via Webcmd."""
        exec_success = True
        exec_error = None
        new_url = current_url
        new_title = ""
        new_obs = ""
        result_desc = ""

        if action.action == ActionType.FETCH_URL:
            fetch_res = self.client.fetch_url(action.target)
            exec_success = fetch_res.success
            exec_error = fetch_res.error
            new_url = fetch_res.final_url
            new_title = fetch_res.title
            new_obs = f"Fetched Content ({fetch_res.title}):\n{fetch_res.content}"
            result_desc = f"Fetched {fetch_res.status} from {action.target}"

        elif action.action == ActionType.BROWSER_NAVIGATE:
            nav_res = self.client.browser_navigate(session_id, action.target)
            exec_success = nav_res.ok
            exec_error = nav_res.error
            new_url = nav_res.url or action.target
            new_title = nav_res.title
            new_obs = f"Page Title: {new_title}\nURL: {new_url}\n\nSnapshot:\n{nav_res.snapshot}"
            result_desc = f"Navigated to {new_url}"

        elif action.action in {ActionType.CLICK, ActionType.OPEN_LINK}:
            click_res = self.client.open_link(session_id, action.target)
            exec_success = click_res.ok
            exec_error = click_res.error
            if click_res.url:
                new_url = click_res.url
            if click_res.title:
                new_title = click_res.title
            new_obs = f"Page Title: {new_title}\nURL: {new_url}\n\nSnapshot:\n{click_res.snapshot}"
            result_desc = f"Clicked/Opened '{action.target}'"

        elif action.action == ActionType.SNAPSHOT:
            snap_res = self.client.browser_snapshot(session_id)
            exec_success = snap_res.ok
            exec_error = snap_res.error
            if snap_res.title:
                new_title = snap_res.title
            new_obs = f"Page Title: {new_title}\nURL: {new_url}\n\nSnapshot:\n{snap_res.snapshot}"
            result_desc = "Captured fresh page snapshot"

        elif action.action == ActionType.SEARCH:
            click_res = self.client.browser_click(session_id, "input[type='search'], input[name='q'], input[placeholder*='Search']")
            exec_success = click_res.ok
            exec_error = click_res.error
            new_obs = f"Page Title: {new_title}\nURL: {new_url}\n\nSnapshot:\n{click_res.snapshot}"
            result_desc = f"Searched for '{action.target}'"

        return exec_success, exec_error, new_url, new_title, new_obs, result_desc

    def run(self, start_url: str, question: str) -> Dict[str, Any]:
        """Execute complete autonomous policy investigation with Memory and Recovery."""
        logger.info("=" * 60)
        logger.info(f"Starting investigation for: '{question}'")
        logger.info(f"Target Start URL: {start_url}")
        logger.info(f"Max Steps: {self.max_steps}")
        logger.info("=" * 60)

        trace: List[TraceStep] = []
        visited_urls: Set[str] = {start_url}
        session_id: Optional[str] = None
        current_url = start_url
        current_title = ""
        current_observation = ""
        self.evidence_manager.clear()
        self.recovery_manager.reset()

        # Step 0: Check Workflow Memory
        print("[MEMORY] Searching for known workflow...")
        cached_wf = self.memory_manager.find_workflow(start_url, question)
        wf_reused = False

        try:
            # 1. Initialize Browser Session
            session_id = self.client.create_session()
            if not session_id:
                logger.error("Failed to initialize browser session with Webcmd!")
                verdict = self.verdict_engine.evaluate_verdict(question, [])
                return {
                    "status": "FAILED",
                    "error": "Could not create browser session",
                    "verdict": verdict.to_dict(),
                    "trace": []
                }

            # 2. Initial Navigation
            logger.info(f"[OBSERVATION] Navigating to initial URL: {start_url}")
            initial_obs = self.client.browser_navigate(session_id, start_url)
            current_url = initial_obs.url or start_url
            current_title = initial_obs.title
            visited_urls.add(current_url)
            current_observation = f"Page Title: {current_title}\nURL: {current_url}\n\nSnapshot:\n{initial_obs.snapshot}"

            # Extract initial evidence
            init_evidence = self.evidence_extractor.extract_evidence(
                question=question,
                url=current_url,
                title=current_title,
                observation=current_observation,
                trace_step=1
            )
            self.evidence_manager.add_evidence(init_evidence, valid_urls=visited_urls)

            step_num = 1

            # 3. If Workflow Found, Attempt Reuse
            if cached_wf and cached_wf.path:
                print(f"[MEMORY] Found verified workflow: '{cached_wf.workflow_id}' ({cached_wf.question_category})")
                print(f"[MEMORY] Attempting reuse ({len(cached_wf.path)} steps)...")
                wf_success = True

                for planned_step in cached_wf.path:
                    val_res = self.validator.validate(planned_step)
                    if not val_res.valid:
                        wf_success = False
                        break

                    action = val_res.action  # type: ignore
                    url_before = current_url
                    print(f"[MEMORY] Replaying workflow step: {action.action.value} -> '{action.target}'")
                    
                    exec_success, exec_error, new_url, new_title, new_obs, result_desc = self._execute_action(
                        session_id, action, current_url
                    )

                    if not exec_success:
                        print(f"[MEMORY] Workflow replay failed on step '{action.target}': {exec_error}")
                        print("[MEMORY] Marking workflow stale -> Escalating to Recovery...")
                        self.memory_manager.record_failure(cached_wf.workflow_id)
                        wf_success = False
                        break

                    current_url = new_url
                    current_title = new_title or current_title
                    if new_obs:
                        current_observation = new_obs
                    visited_urls.add(current_url)

                    # Extract evidence during reuse
                    reused_evidence = self.evidence_extractor.extract_evidence(
                        question=question,
                        url=current_url,
                        title=current_title,
                        observation=current_observation,
                        trace_step=step_num
                    )
                    self.evidence_manager.add_evidence(reused_evidence, valid_urls=visited_urls)

                    step_entry = TraceStep(
                        step=step_num,
                        url_before=url_before,
                        url_after=current_url,
                        observation_summary=f"[REUSED WORKFLOW] {current_url}",
                        llm_action=action.to_dict(),
                        validation={"valid": True},
                        execution={"success": True},
                        result=f"Reused path step: {result_desc}"
                    )
                    trace.append(step_entry)
                    step_num += 1

                if wf_success:
                    print(f"[MEMORY] Workflow destination reached: {current_url}")
                    print("[MEMORY] Fresh policy verification required.")
                    self.memory_manager.record_success(cached_wf.workflow_id)
                    wf_reused = True

            # 4. Main Agent Loop (if not concluded by reuse)
            while step_num <= self.max_steps:
                logger.info(f"--- Step {step_num}/{self.max_steps} ---")
                print(f"[OBSERVATION] Current URL: {current_url} | Title: {current_title}")

                # [LLM DECISION]
                print("[LLM] Deciding next action...")
                raw_decision = self.decision_engine.decide_next_action(
                    question=question,
                    current_url=current_url,
                    observation=current_observation,
                    history=trace
                )

                # [ACTION VALIDATION]
                val_result: ValidationResult = self.validator.validate(raw_decision)
                
                # Retry once if invalid
                if not val_result.valid:
                    logger.warning(f"[VALIDATOR] Action rejected: {val_result.rejection_reason}. Requesting re-decision...")
                    raw_decision = self.decision_engine.decide_next_action(
                        question=f"{question} (PREVIOUS ACTION REJECTED: {val_result.rejection_reason})",
                        current_url=current_url,
                        observation=current_observation,
                        history=trace
                    )
                    val_result = self.validator.validate(raw_decision)
                    if not val_result.valid:
                        logger.error(f"[VALIDATOR] Repeatedly invalid action. Halting step: {val_result.rejection_reason}")
                        break

                action: AgentAction = val_result.action  # type: ignore
                print(f"[LLM] Action: {action.action.value} | Target: '{action.target}' | Reason: {action.reason}")
                print(f"[VALIDATOR] Action accepted ({action.action.value})")

                url_before = current_url

                # Check CONCLUDE
                if action.action == ActionType.CONCLUDE:
                    logger.info(f"Investigation CONCLUDED by agent: {action.reason}")
                    step_entry = TraceStep(
                        step=step_num,
                        url_before=url_before,
                        url_after=current_url,
                        observation_summary=f"Concluded on {current_url}",
                        llm_action=action.to_dict(),
                        validation=val_result.to_dict(),
                        execution={"success": True, "action": "CONCLUDE"},
                        result=action.reason
                    )
                    trace.append(step_entry)
                    break

                # [WEBCMD EXECUTION]
                print(f"[WEBCMD] Executing browser action: {action.action.value}")
                exec_success, exec_error, new_url, new_title, new_obs, result_desc = self._execute_action(
                    session_id, action, current_url
                )

                # Check if failure requires Recovery Manager
                if not exec_success:
                    print(f"[WEBCMD] Action failed: {exec_error}")
                    print("[RECOVERY] Triggered")
                    
                    recovery_action = self.recovery_manager.determine_recovery_action(
                        failed_action=action,
                        failure_error=exec_error or "Unknown execution error",
                        current_url=current_url,
                        current_observation=current_observation,
                        question=question,
                        history=trace
                    )

                    # Record failed action step
                    step_entry = TraceStep(
                        step=step_num,
                        url_before=url_before,
                        url_after=current_url,
                        observation_summary=f"Action Failed: {exec_error}",
                        llm_action=action.to_dict(),
                        validation=val_result.to_dict(),
                        execution={"success": False, "error": exec_error},
                        result=f"Triggered recovery: {recovery_action.action.value}"
                    )
                    trace.append(step_entry)
                    step_num += 1

                    if recovery_action.action == ActionType.CONCLUDE:
                        # Unable to verify
                        step_entry = TraceStep(
                            step=step_num,
                            url_before=current_url,
                            url_after=current_url,
                            observation_summary="Recovery exhausted",
                            llm_action=recovery_action.to_dict(),
                            validation={"valid": True},
                            execution={"success": False, "action": "CONCLUDE"},
                            result=recovery_action.reason
                        )
                        trace.append(step_entry)
                        break

                    # Execute recovery action
                    print(f"[RECOVERY] Executing recovery action: {recovery_action.action.value} -> '{recovery_action.target}'")
                    r_success, r_error, new_url, new_title, new_obs, result_desc = self._execute_action(
                        session_id, recovery_action, current_url
                    )
                    exec_success = r_success
                    exec_error = r_error
                    action = recovery_action

                # Handle successful execution
                if exec_success:
                    print(f"[WEBCMD] Action succeeded. New URL: {new_url}")
                    current_url = new_url
                    current_title = new_title or current_title
                    if new_obs:
                        current_observation = new_obs
                    visited_urls.add(current_url)

                    # Extract evidence
                    new_evidence = self.evidence_extractor.extract_evidence(
                        question=question,
                        url=current_url,
                        title=current_title,
                        observation=current_observation,
                        trace_step=step_num
                    )
                    self.evidence_manager.add_evidence(new_evidence, valid_urls=visited_urls)

                # Record Trace Step
                step_entry = TraceStep(
                    step=step_num,
                    url_before=url_before,
                    url_after=current_url,
                    observation_summary=f"Visited {current_url} ({current_title})",
                    llm_action=action.to_dict(),
                    validation=val_result.to_dict(),
                    execution={"success": exec_success, "error": exec_error},
                    result=result_desc
                )
                trace.append(step_entry)
                step_num += 1

            # 5. Generate Final Verdict
            logger.info("Evaluating final policy verdict with collected evidence...")
            all_evidence = self.evidence_manager.get_all_evidence()
            verdict_result = self.verdict_engine.evaluate_verdict(question, all_evidence)

            status = "READY_FOR_VERDICT" if any(t.llm_action.get("action") == "CONCLUDE" for t in trace) else "MAX_STEPS_REACHED"

            result_dict = {
                "status": status,
                "completed": True,
                "workflow_reused": wf_reused,
                "verdict": verdict_result.verdict.value,
                "explanation": verdict_result.explanation,
                "conditions": verdict_result.conditions,
                "evidence": [e.to_dict() for e in verdict_result.evidence],
                "next_action": verdict_result.next_action,
                "confidence": verdict_result.confidence,
                "source_url": verdict_result.source_url or current_url,
                "source_title": verdict_result.source_title or current_title,
                "final_url": current_url,
                "recovery_state": self.recovery_manager.state.to_dict(),
                "trace": [t.to_dict() for t in trace]
            }

            # 6. Explore -> Learn: Save workflow if investigation succeeded and was not just a replay
            if not wf_reused and all_evidence:
                print("[MEMORY] Saving successful workflow...")
                learned_wf = self.memory_manager.learn_from_investigation(
                    start_url=start_url,
                    question=question,
                    trace=[t.to_dict() for t in trace],
                    verdict_data=result_dict
                )
                if learned_wf:
                    print(f"[MEMORY] Workflow learned: '{learned_wf.workflow_id}' -> Saved to persistent memory.")


            return result_dict

        finally:
            if session_id:
                logger.info(f"[AGENT] Closing session [{session_id}]")
                self.client.close_session(session_id)
