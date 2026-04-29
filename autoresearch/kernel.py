from __future__ import annotations

import json
from pathlib import Path

from autoresearch.agents import MockAgent
from autoresearch.artifacts import ArtifactStore
from autoresearch.ledger import append_record
from autoresearch.plugins import (
    EvidenceChecker,
    append_checker_result,
    decision_from_checker,
)
from autoresearch.reports import write_final_report
from autoresearch.schemas import (
    AcceptanceCriteria,
    CheckerInput,
    CheckerSpec,
    MessageEnvelope,
    PluginSpec,
    ValidationError,
)


class RunControllerKernel:
    def __init__(self, run_dir: Path, run_id: str):
        self.run_dir = run_dir
        self.run_id = run_id
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.ledger_path = self.run_dir / "task_ledger.jsonl"
        self.checker_results_path = self.run_dir / "checker_results.jsonl"
        self.store = ArtifactStore(run_dir)
        self._write_bootstrap_files()

    def run_task(
        self,
        agent: MockAgent,
        checker: EvidenceChecker | None = None,
    ) -> dict[str, str]:
        envelope = self._message_envelope(agent.agent_id)

        # Validate required checkers and plugins before dispatch
        checker_specs = self._read_checker_registry()
        self._validate_required_checkers(checker_specs, envelope.checker_ids)
        plugin_specs = self._read_plugin_registry()
        self._validate_required_plugins(plugin_specs)
        self._validate_registry_bindings(
            checker_specs, plugin_specs, envelope.checker_ids
        )

        append_record(
            self.ledger_path,
            {"state": "DISPATCHED", "task_id": envelope.task_id},
        )

        result, staged, events = agent.run(envelope, self.store)
        for event in events:
            append_record(
                self.ledger_path,
                {
                    "state": "TASK_EVENT",
                    "task_id": result.task_id,
                    "event": event.to_dict(),
                },
            )

        append_record(
            self.ledger_path,
            {
                "state": "SUBMITTED",
                "task_id": result.task_id,
                "result": result.to_dict(),
            },
        )

        committed = [self.store.commit(item) for item in staged]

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

        if checker is not None:
            checker_result = checker.run(checker_input)
        else:
            checker_spec = checker_specs.get("evidence_checker")
            checker_version = checker_spec.version if checker_spec else "1.0.0"
            checker_result = EvidenceChecker(checker_version).run(checker_input)
        append_checker_result(self.checker_results_path, checker_result)
        evidence_spec = checker_specs.get("evidence_checker")
        owner_plugin_id = (
            evidence_spec.owner_plugin_id
            if evidence_spec
            else "checker_plugin"
        )
        decision = decision_from_checker(checker_result, plugin_id=owner_plugin_id)
        append_record(
            self.ledger_path,
            {
                "state": "CHECKER_VALIDATED",
                "task_id": result.task_id,
                "decision": decision.to_dict(),
            },
        )

        task_status = "ACCEPTED" if decision.decision == "pass" else "REJECTED"
        append_record(
            self.ledger_path,
            {"state": task_status, "task_id": result.task_id},
        )
        write_final_report(
            self.run_dir / "final_report.md",
            accepted_claims=result.claims if task_status == "ACCEPTED" else [],
            evidence_ids=result.evidence_ids if task_status == "ACCEPTED" else [],
            artifact_ids=(
                [artifact.artifact_id for artifact in committed]
                if task_status == "ACCEPTED"
                else []
            ),
        )
        self._write_run_state(task_status)
        return {"task_status": task_status}

    def _validate_required_checkers(
        self,
        specs: dict[str, CheckerSpec],
        required_ids: list[str],
    ) -> None:
        for checker_id in required_ids:
            spec = specs.get(checker_id)
            if spec is None:
                raise ValidationError(
                    f"required checker {checker_id!r} not found in checker_registry.json"
                )
            if not spec.required:
                raise ValidationError(
                    f"required checker {checker_id!r} is marked required=False"
                )

    def _message_envelope(self, receiver: str) -> MessageEnvelope:
        return MessageEnvelope(
            run_id=self.run_id,
            task_id="task-001",
            parent_task_id=None,
            idempotency_key="idem-task-001",
            sender="RunController",
            receiver=receiver,
            schema_version="0.7.0",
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
        (self.run_dir / "run_manifest.md").write_text(
            "# Phase 1 Run\n", encoding="utf-8"
        )

        plugin_spec = PluginSpec(
            plugin_id="checker_plugin",
            owner="autoresearch",
            hooks=["after_task_submission"],
            required=True,
            timeout_seconds=30,
            on_execution_failure="fail_closed",
        )
        (self.run_dir / "plugin_registry.json").write_text(
            json.dumps(
                {plugin_spec.plugin_id: plugin_spec.to_dict()},
                sort_keys=True,
                indent=2,
            ),
            encoding="utf-8",
        )

        checker_spec = CheckerSpec(
            checker_id="evidence_checker",
            version="1.0.0",
            owner_plugin_id="checker_plugin",
            checker_type="deterministic",
            applies_to=["claims"],
            required=True,
            input_schema_version="0.6.1",
            output_schema_version="0.6.1",
            timeout_seconds=30,
            retry_policy="none",
            on_execution_failure="block",
        )
        (self.run_dir / "checker_registry.json").write_text(
            json.dumps(
                {checker_spec.checker_id: checker_spec.to_dict()},
                sort_keys=True,
                indent=2,
            ),
            encoding="utf-8",
        )

    def _read_checker_registry(self) -> dict[str, CheckerSpec]:
        registry_path = self.run_dir / "checker_registry.json"
        if not registry_path.exists():
            raise ValidationError(
                "checker_registry.json is missing"
            )
        raw = json.loads(registry_path.read_text(encoding="utf-8"))
        return {
            checker_id: CheckerSpec.from_dict(spec)
            for checker_id, spec in raw.items()
        }

    def _read_plugin_registry(self) -> dict[str, PluginSpec]:
        registry_path = self.run_dir / "plugin_registry.json"
        if not registry_path.exists():
            raise ValidationError(
                "plugin_registry.json is missing"
            )
        raw = json.loads(registry_path.read_text(encoding="utf-8"))
        return {
            plugin_id: PluginSpec.from_dict(spec)
            for plugin_id, spec in raw.items()
        }

    def _validate_required_plugins(
        self,
        specs: dict[str, PluginSpec],
    ) -> None:
        if not specs:
            raise ValidationError(
                "plugin_registry.json is empty"
            )
        for plugin_id, spec in specs.items():
            if spec.required and not spec.hooks:
                raise ValidationError(
                    f"required plugin {plugin_id!r} has no hooks registered"
                )

    def _validate_registry_bindings(
        self,
        checker_specs: dict[str, CheckerSpec],
        plugin_specs: dict[str, PluginSpec],
        required_checker_ids: list[str],
    ) -> None:
        # Check that every required=True checker in the registry is listed
        for checker_id, spec in checker_specs.items():
            if spec.required and checker_id not in required_checker_ids:
                raise ValidationError(
                    f"required checker {checker_id!r} in checker_registry.json "
                    f"is not listed in envelope checker_ids"
                )

        for checker_id in required_checker_ids:
            spec = checker_specs.get(checker_id)
            if spec is None:
                continue  # caught by _validate_required_checkers
            owner_id = spec.owner_plugin_id
            if owner_id not in plugin_specs:
                raise ValidationError(
                    f"checker {checker_id!r} references owner_plugin_id "
                    f"{owner_id!r} which is not in plugin_registry.json"
                )
            owner = plugin_specs[owner_id]
            if spec.required and not owner.required:
                raise ValidationError(
                    f"required checker {checker_id!r} is owned by plugin "
                    f"{owner_id!r} which is marked required=False. "
                    f"A required checker's owner plugin must also be required."
                )
            if not owner.hooks:
                raise ValidationError(
                    f"plugin {owner_id!r} (owner of checker {checker_id!r}) "
                    f"has no hooks registered"
                )
            if "after_task_submission" not in owner.hooks:
                raise ValidationError(
                    f"plugin {owner_id!r} (owner of checker {checker_id!r}) "
                    f"must register hook 'after_task_submission'"
                )
            if (
                spec.on_execution_failure == "block"
                and owner.on_execution_failure == "ignore"
            ):
                raise ValidationError(
                    f"checker {checker_id!r} on_execution_failure=block "
                    f"conflicts with owner plugin {owner_id!r} "
                    f"on_execution_failure=ignore"
                )

    def _write_run_state(self, task_status: str) -> None:
        ledger_offset = (
            self.ledger_path.stat().st_size
            if self.ledger_path.exists()
            else 0
        )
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
            "last_ledger_offset": ledger_offset,
            "updated_at": "phase1",
        }
        (self.run_dir / "run_state.json").write_text(
            json.dumps(payload, sort_keys=True, indent=2), encoding="utf-8"
        )
