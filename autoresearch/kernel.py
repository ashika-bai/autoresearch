from __future__ import annotations

import json
from pathlib import Path

from autoresearch.agents import MockAgent
from autoresearch.artifacts import ArtifactStore
from autoresearch.ledger import append_record
from autoresearch.plugins import EvidenceChecker, append_checker_result, decision_from_checker
from autoresearch.reports import write_final_report
from autoresearch.schemas import AcceptanceCriteria, CheckerInput, MessageEnvelope


class RunControllerKernel:
    def __init__(self, run_dir: Path, run_id: str):
        self.run_dir = run_dir
        self.run_id = run_id
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.ledger_path = self.run_dir / "task_ledger.jsonl"
        self.checker_results_path = self.run_dir / "checker_results.jsonl"
        self.store = ArtifactStore(run_dir)
        self._write_bootstrap_files()

    def run_task(self, agent: MockAgent) -> dict[str, str]:
        envelope = self._message_envelope(agent.agent_id)
        append_record(self.ledger_path, {"state": "DISPATCHED", "task_id": envelope.task_id})
        result, staged = agent.run(envelope, self.store)
        append_record(self.ledger_path, {"state": "SUBMITTED", "task_id": result.task_id, "result": result.to_dict()})

        committed = [self.store.commit(item.artifact_id) for item in staged]
        checker_input = CheckerInput(
            checker_id="evidence_checker",
            run_id=self.run_id,
            task_id=result.task_id,
            phase="phase1",
            input_artifacts=[],
            produced_artifacts=[artifact.artifact_id for artifact in committed],
            evidence_ids=result.evidence_ids,
            claims=result.claims,
            acceptance_criteria=envelope.acceptance_criteria,
            protocol_id=None,
            source_task_event_ids=result.task_event_ids,
        )
        checker_result = EvidenceChecker("1.0.0").run(checker_input)
        append_checker_result(self.checker_results_path, checker_result)
        decision = decision_from_checker(checker_result)
        append_record(self.ledger_path, {"state": "CHECKER_VALIDATED", "task_id": result.task_id, "decision": decision.to_dict()})

        task_status = "ACCEPTED" if decision.decision == "pass" else "REJECTED"
        append_record(self.ledger_path, {"state": task_status, "task_id": result.task_id})
        write_final_report(
            self.run_dir / "final_report.md",
            accepted_claims=result.claims if task_status == "ACCEPTED" else [],
            evidence_ids=result.evidence_ids if task_status == "ACCEPTED" else [],
            artifact_ids=[artifact.artifact_id for artifact in committed] if task_status == "ACCEPTED" else [],
        )
        self._write_run_state(task_status)
        return {"task_status": task_status}

    def _message_envelope(self, receiver: str) -> MessageEnvelope:
        return MessageEnvelope(
            run_id=self.run_id,
            task_id="task-001",
            parent_task_id=None,
            idempotency_key="idem-task-001",
            sender="RunController",
            receiver=receiver,
            schema_version="0.6.1",
            input_artifacts=[],
            expected_artifacts=["claims.json"],
            acceptance_criteria=AcceptanceCriteria(
                must=["claim has evidence"],
                should=[],
                must_not=["publish unsupported claim"],
            ),
            checker_ids=["evidence_checker"],
            budget={},
            deadline=None,
        )

    def _write_bootstrap_files(self) -> None:
        (self.run_dir / "run_manifest.md").write_text("# Phase 1 Run\n", encoding="utf-8")
        (self.run_dir / "plugin_registry.json").write_text(json.dumps({"checker_plugin": {"required": True}}, indent=2), encoding="utf-8")
        (self.run_dir / "checker_registry.json").write_text(json.dumps({"evidence_checker": {"required": True}}, indent=2), encoding="utf-8")

    def _write_run_state(self, task_status: str) -> None:
        payload = {
            "run_id": self.run_id,
            "status": "completed" if task_status == "ACCEPTED" else "blocked",
            "current_phase": "phase1",
            "active_tasks": [],
            "blocked_tasks": [] if task_status == "ACCEPTED" else ["task-001"],
            "accepted_handoffs": [],
            "open_routed_signals": [],
            "unresolved_critical_findings": [],
            "budget_states": [],
            "open_waivers": [],
            "active_leases": [],
            "external_jobs": [],
            "last_failure_records": [],
            "last_ledger_offset": 0,
            "updated_at": "phase1",
        }
        (self.run_dir / "run_state.json").write_text(json.dumps(payload, sort_keys=True, indent=2), encoding="utf-8")
