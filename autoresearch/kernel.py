from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from autoresearch.agents import IdeaLeadMockAgent, MockAgent, ResearchLeadMockAgent
from autoresearch.artifacts import ArtifactStore, RestrictedArtifactStore
from autoresearch.ledger import append_record
from autoresearch.plugins import (
    EvidenceChecker,
    Phase2GraphIntegrityChecker,
    Phase2HypothesisReferenceChecker,
    Phase2SynthesisIntegrityChecker,
    append_checker_result,
    decision_from_checker,
)
from autoresearch.reports import write_final_report
from autoresearch.schemas import (
    AcceptanceCriteria,
    CheckerInput,
    CheckerResult,
    CheckerSpec,
    MessageEnvelope,
    PluginSpec,
    ValidationError,
)


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    parent_task_id: str | None
    receiver: str
    phase: str
    checker_scope: str
    input_artifacts: list[str]
    expected_artifacts: list[str]
    acceptance_criteria: AcceptanceCriteria
    checker_ids: list[str]


class RunControllerKernel:
    def __init__(self, run_dir: Path, run_id: str):
        self.run_dir = run_dir.resolve()
        self.run_id = run_id
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.ledger_path = self.run_dir / "task_ledger.jsonl"
        self.checker_results_path = self.run_dir / "checker_results.jsonl"
        self._write_bootstrap_files()
        self.store = ArtifactStore(self.run_dir)

    def run_task(
        self,
        agent: MockAgent,
        checker: EvidenceChecker | None = None,
    ) -> dict[str, str]:
        if checker is not None:
            return self._run_phase1_task_with_checker_override(agent, checker)
        return self._run_task_spec(agent, self._phase1_task_spec(agent.agent_id))

    def run_phase2_workflow(
        self,
        research_agent: ResearchLeadMockAgent | None = None,
        idea_agent: IdeaLeadMockAgent | None = None,
    ) -> dict[str, str]:
        self._ensure_phase2_registries()
        research_agent = research_agent or ResearchLeadMockAgent("ResearchLead")
        idea_agent = idea_agent or IdeaLeadMockAgent("IdeaLead")

        research = self._run_task_spec(
            research_agent,
            self._phase2_research_task_spec(),
        )
        if research["task_status"] != "ACCEPTED":
            return {
                "research_status": research["task_status"],
                "idea_status": "BLOCKED",
            }
        idea_spec = self._phase2_idea_task_spec()
        self._validate_phase2_handoff(idea_spec.input_artifacts)
        idea = self._run_task_spec(idea_agent, idea_spec)
        return {
            "research_status": research["task_status"],
            "idea_status": idea["task_status"],
        }

    def _run_phase1_task_with_checker_override(
        self, agent: MockAgent, checker: EvidenceChecker
    ) -> dict[str, str]:
        envelope = self._message_envelope(agent.agent_id)

        # Validate required checkers and plugins before dispatch
        checker_specs = self._read_checker_registry()
        self._validate_required_checkers(checker_specs, envelope.checker_ids)
        plugin_specs = self._read_plugin_registry()
        self._validate_required_plugins(plugin_specs)
        self._validate_registry_bindings(
            checker_specs, plugin_specs, envelope.checker_ids, "claims"
        )

        # Idempotency: if task already has a terminal state, return it
        # (only after registry integrity has been confirmed)
        existing = self._check_existing_task_state(envelope.task_id)
        if existing is not None:
            if existing["task_status"] == "ACCEPTED":
                self._verify_existing_artifacts(envelope.task_id)
            return existing

        append_record(
            self.ledger_path,
            {"state": "DISPATCHED", "task_id": envelope.task_id},
        )

        result, staged, events = agent.run(envelope, self.store)
        self._validate_agent_output(result, staged, events, envelope, agent)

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
            checker_result = checker.run(checker_input, store=self.store)
        else:
            checker_spec = checker_specs.get("evidence_checker")
            checker_version = checker_spec.version if checker_spec else "1.0.0"
            checker_result = EvidenceChecker(checker_version).run(
                checker_input, store=self.store
            )
        self._validate_checker_result(checker_result, checker_input, checker_specs)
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

        # Kernel re-verification: claims must exist in committed artifact content
        if decision.decision == "pass":
            missing = self._verify_claims_in_artifacts(
                result.claims, committed
            )
            if missing:
                from autoresearch.artifacts import sha256_text

                gate_input = json.dumps(
                    {
                        "claims": result.claims,
                        "evidence_ids": result.evidence_ids,
                        "artifacts": [
                            {
                                "artifact_id": a.artifact_id,
                                "sha256": a.sha256,
                            }
                            for a in committed
                        ],
                    },
                    sort_keys=True,
                )
                gate_result = CheckerResult(
                    checker_id="kernel.evidence_gate",
                    checker_version="0.7.0",
                    run_id=self.run_id,
                    task_id=result.task_id,
                    input_hash=sha256_text(gate_input),
                    execution_status="completed",
                    finding_status="blocking",
                    severity="blocking",
                    failure_policy="block",
                    affected_claims=missing,
                    evidence_ids=result.evidence_ids,
                    artifact_ids=[a.artifact_id for a in committed],
                    findings=[
                        f"claim {c!r} not found in committed artifacts"
                        for c in missing
                    ],
                    required_actions=["publish only claims from artifacts"],
                    reviewer_required=True,
                )
                append_checker_result(
                    self.checker_results_path, gate_result
                )
                decision = decision_from_checker(
                    gate_result, plugin_id="kernel.evidence_gate"
                )
                append_record(
                    self.ledger_path,
                    {
                        "state": "KERNEL_EVIDENCE_GATE",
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
        return self._message_envelope_from_spec(self._phase1_task_spec(receiver))

    def _message_envelope_from_spec(self, spec: TaskSpec) -> MessageEnvelope:
        return MessageEnvelope(
            run_id=self.run_id,
            task_id=spec.task_id,
            parent_task_id=spec.parent_task_id,
            idempotency_key=f"idem-{spec.task_id}",
            sender="RunController",
            receiver=spec.receiver,
            schema_version="0.8.0",
            input_artifacts=list(spec.input_artifacts),
            expected_artifacts=list(spec.expected_artifacts),
            acceptance_criteria=spec.acceptance_criteria,
            checker_ids=list(spec.checker_ids),
            budget={},
            deadline=None,
        )

    def _phase1_task_spec(self, receiver: str) -> TaskSpec:
        return TaskSpec(
            task_id="task-001",
            parent_task_id=None,
            receiver=receiver,
            phase="phase1",
            checker_scope="claims",
            input_artifacts=[],
            expected_artifacts=["claims.json"],
            acceptance_criteria=AcceptanceCriteria(
                must=["claim has evidence"],
                should=[],
                must_not=["publish unsupported claim"],
            ),
            checker_ids=["evidence_checker"],
        )

    def _phase2_research_task_spec(self) -> TaskSpec:
        return TaskSpec(
            task_id="research-task",
            parent_task_id=None,
            receiver="ResearchLead",
            phase="phase2",
            checker_scope="phase2_research",
            input_artifacts=[],
            expected_artifacts=[
                "source_claims.json",
                "evidence_graph.json",
                "lead_synthesis/research_synthesis.json",
            ],
            acceptance_criteria=AcceptanceCriteria(
                must=["produce accepted research synthesis"],
                should=[],
                must_not=["treat unverified paper claims as facts"],
            ),
            checker_ids=[
                "evidence_checker",
                "phase2_graph_integrity_checker",
                "phase2_synthesis_integrity_checker",
            ],
        )

    def _phase2_idea_task_spec(self) -> TaskSpec:
        return TaskSpec(
            task_id="idea-task",
            parent_task_id="research-task",
            receiver="IdeaLead",
            phase="phase2",
            checker_scope="phase2_idea",
            input_artifacts=["research-task:lead_synthesis/research_synthesis.json"],
            expected_artifacts=[
                "hypothesis_registry.json",
                "mechanism_designs.json",
                "lead_synthesis/idea_synthesis.json",
            ],
            acceptance_criteria=AcceptanceCriteria(
                must=["produce accepted idea synthesis"],
                should=[],
                must_not=["consume raw ResearchLead output directly"],
            ),
            checker_ids=[
                "phase2_hypothesis_reference_checker",
                "phase2_synthesis_integrity_checker",
            ],
        )

    def _check_existing_task_state(
        self, task_id: str
    ) -> dict[str, str] | None:
        from autoresearch.ledger import read_records

        records = read_records(self.ledger_path)
        last_accepted: int | None = None
        last_rejected: int | None = None
        for idx, record in enumerate(records):
            if record.get("task_id") != task_id:
                continue
            state = record.get("state")
            if state == "ACCEPTED":
                last_accepted = idx
            elif state == "REJECTED":
                last_rejected = idx

        if last_accepted is not None and last_rejected is not None:
            raise ValidationError(
                f"task {task_id!r} has conflicting terminal states "
                f"(ACCEPTED at line {last_accepted}, "
                f"REJECTED at line {last_rejected})"
            )
        if last_accepted is not None:
            return {"task_status": "ACCEPTED"}
        if last_rejected is not None:
            return {"task_status": "REJECTED"}
        return None

    def _verify_existing_artifacts(self, task_id: str) -> None:
        """Verify committed artifacts from the last SUBMITTED record still exist
        in the registry with correct produced_by_task and matching hashes."""
        from autoresearch.ledger import read_records

        # Find expected artifact IDs from the last SUBMITTED record
        expected_ids: list[str] = []
        records = read_records(self.ledger_path)
        for record in records:
            if record.get("task_id") != task_id:
                continue
            if record.get("state") == "SUBMITTED":
                result = record.get("result", {})
                expected_ids = list(result.get("produced_artifacts", []))

        if not expected_ids:
            raise ValidationError(
                f"cannot verify artifacts for {task_id!r}: "
                f"no SUBMITTED record found in ledger"
            )

        registry = self.store._read_registry()
        for artifact_id in expected_ids:
            entry = registry.get(artifact_id)
            if entry is None:
                raise ValidationError(
                    f"accepted artifact {artifact_id!r} is missing "
                    f"from artifact_registry.json"
                )
            if entry.get("produced_by_task") != task_id:
                raise ValidationError(
                    f"accepted artifact {artifact_id!r} "
                    f"produced_by_task {entry.get('produced_by_task')!r} "
                    f"does not match expected {task_id!r}"
                )
            try:
                self.store.read_committed_json(entry["path"])
            except Exception as e:
                raise ValidationError(
                    f"accepted artifact {artifact_id!r} integrity "
                    f"check failed: {e}"
                ) from e

    def _run_has_existing_state(self) -> bool:
        markers = [
            self.run_dir / "run_manifest.md",
            self.run_dir / "task_ledger.jsonl",
            self.run_dir / "artifact_registry.json",
            self.run_dir / "run_state.json",
        ]
        return any(m.exists() for m in markers)

    def _write_bootstrap_files(self) -> None:
        has_state = self._run_has_existing_state()
        manifest = self.run_dir / "run_manifest.md"
        plugin_registry = self.run_dir / "plugin_registry.json"
        checker_registry = self.run_dir / "checker_registry.json"
        artifact_registry = self.run_dir / "artifact_registry.json"
        task_ledger = self.run_dir / "task_ledger.jsonl"

        if has_state:
            missing = []
            for path in [
                plugin_registry,
                checker_registry,
                artifact_registry,
                task_ledger,
            ]:
                if not path.exists():
                    missing.append(str(path.relative_to(self.run_dir)))
            if missing:
                raise ValidationError(
                    f"existing run is missing files: {', '.join(missing)}"
                )
            return

        if not manifest.exists():
            manifest.write_text("# Phase 1 Run\n", encoding="utf-8")

        if not plugin_registry.exists():
            plugin_spec = PluginSpec(
                plugin_id="checker_plugin",
                owner="autoresearch",
                hooks=["after_task_submission"],
                required=True,
                timeout_seconds=30,
                on_execution_failure="fail_closed",
            )
            plugin_registry.write_text(
                json.dumps(
                    {plugin_spec.plugin_id: plugin_spec.to_dict()},
                    sort_keys=True,
                    indent=2,
                ),
                encoding="utf-8",
            )

        if not checker_registry.exists():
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
            checker_registry.write_text(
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
        specs: dict[str, CheckerSpec] = {}
        for key, spec_dict in raw.items():
            spec = CheckerSpec.from_dict(spec_dict)
            if key != spec.checker_id:
                raise ValidationError(
                    f"checker_registry.json key {key!r} does not match "
                    f"CheckerSpec.checker_id {spec.checker_id!r}"
                )
            specs[key] = spec
        return specs

    def _read_plugin_registry(self) -> dict[str, PluginSpec]:
        registry_path = self.run_dir / "plugin_registry.json"
        if not registry_path.exists():
            raise ValidationError(
                "plugin_registry.json is missing"
            )
        raw = json.loads(registry_path.read_text(encoding="utf-8"))
        specs: dict[str, PluginSpec] = {}
        for key, spec_dict in raw.items():
            spec = PluginSpec.from_dict(spec_dict)
            if key != spec.plugin_id:
                raise ValidationError(
                    f"plugin_registry.json key {key!r} does not match "
                    f"PluginSpec.plugin_id {spec.plugin_id!r}"
                )
            specs[key] = spec
        return specs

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
        checker_scope: str,
    ) -> None:
        for checker_id, spec in checker_specs.items():
            applies_to_scope = checker_scope in spec.applies_to
            if spec.required and applies_to_scope and checker_id not in required_checker_ids:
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

    def _validate_agent_output(
        self,
        result,
        staged: list,
        events: list,
        envelope: MessageEnvelope,
        agent: MockAgent,
    ) -> None:
        if result.run_id != envelope.run_id:
            raise ValidationError(
                f"TaskResult.run_id {result.run_id!r} "
                f"does not match envelope.run_id {envelope.run_id!r}"
            )
        if result.task_id != envelope.task_id:
            raise ValidationError(
                f"TaskResult.task_id {result.task_id!r} "
                f"does not match envelope.task_id {envelope.task_id!r}"
            )
        if result.agent_id != envelope.receiver:
            raise ValidationError(
                f"TaskResult.agent_id {result.agent_id!r} "
                f"does not match envelope.receiver {envelope.receiver!r}"
            )

        expected_ids = {
            f"{envelope.task_id}:{name}"
            for name in envelope.expected_artifacts
        }
        staged_ids = {s.artifact_id for s in staged}
        if staged_ids != expected_ids:
            raise ValidationError(
                f"staged artifact ids {sorted(staged_ids)} "
                f"do not match envelope.expected_artifacts {sorted(expected_ids)}"
            )
        result_ids = set(result.produced_artifacts)
        if staged_ids != result_ids:
            raise ValidationError(
                f"TaskResult.produced_artifacts {sorted(result_ids)} "
                f"does not match staged artifact ids {sorted(staged_ids)}"
            )

        event_types = [e.event_type for e in events]
        if result.task_event_ids != event_types:
            raise ValidationError(
                f"TaskResult.task_event_ids {result.task_event_ids} "
                f"does not match emitted event types {event_types}"
            )

        for item in staged:
            if item.produced_by_task != envelope.task_id:
                raise ValidationError(
                    f"StagedArtifact.produced_by_task {item.produced_by_task!r} "
                    f"does not match envelope.task_id {envelope.task_id!r}"
                )

        for event in events:
            if event.run_id != envelope.run_id:
                raise ValidationError(
                    f"TaskEvent.run_id {event.run_id!r} "
                    f"does not match envelope.run_id {envelope.run_id!r}"
                )
            if event.task_id != envelope.task_id:
                raise ValidationError(
                    f"TaskEvent.task_id {event.task_id!r} "
                    f"does not match envelope.task_id {envelope.task_id!r}"
                )
            if event.agent_id != agent.agent_id:
                raise ValidationError(
                    f"TaskEvent.agent_id {event.agent_id!r} "
                    f"does not match agent.agent_id {agent.agent_id!r}"
                )

    def _validate_phase2_handoff(self, input_artifacts: list[str]) -> None:
        required = "research-task:lead_synthesis/research_synthesis.json"
        if required not in input_artifacts:
            raise ValidationError("IdeaLead dispatch requires accepted research synthesis")
        for artifact_id in input_artifacts:
            if artifact_id != required:
                raise ValidationError(
                    f"IdeaLead attempted raw ResearchLead artifact consumption: {artifact_id!r}"
                )
        state = self._read_run_state_payload()
        accepted_handoffs = set(state.get("accepted_handoffs", []))
        if required not in accepted_handoffs:
            raise ValidationError(
                f"research synthesis {required!r} is committed but not accepted"
            )
        path = self.store.committed_path_for(required)
        if path is None:
            raise ValidationError(
                f"research synthesis {required!r} is missing from artifact registry"
            )
        self.store.read_committed_json(path)

    def _validate_checker_result(
        self,
        result,
        checker_input: CheckerInput,
        checker_specs: dict[str, "CheckerSpec"],
    ) -> None:
        from autoresearch.artifacts import sha256_text
        import json

        if result.checker_id != checker_input.checker_id:
            raise ValidationError(
                f"CheckerResult.checker_id {result.checker_id!r} "
                f"does not match CheckerInput.checker_id "
                f"{checker_input.checker_id!r}"
            )
        if result.run_id != checker_input.run_id:
            raise ValidationError(
                f"CheckerResult.run_id {result.run_id!r} "
                f"does not match CheckerInput.run_id "
                f"{checker_input.run_id!r}"
            )
        if result.task_id != checker_input.task_id:
            raise ValidationError(
                f"CheckerResult.task_id {result.task_id!r} "
                f"does not match CheckerInput.task_id "
                f"{checker_input.task_id!r}"
            )

        expected_input_hash = sha256_text(
            json.dumps(checker_input.to_dict(), sort_keys=True)
        )
        if result.input_hash != expected_input_hash:
            raise ValidationError(
                f"CheckerResult.input_hash {result.input_hash!r} "
                f"does not match expected hash {expected_input_hash[:12]}..."
            )

        produced_set = set(checker_input.produced_artifacts)
        result_artifact_set = set(result.artifact_ids)
        if not result_artifact_set.issubset(produced_set):
            raise ValidationError(
                f"CheckerResult.artifact_ids {sorted(result_artifact_set)} "
                f"references artifacts not in produced_artifacts "
                f"{sorted(produced_set)}"
            )
        if result.finding_status == "pass" and result_artifact_set != produced_set:
            raise ValidationError(
                f"CheckerResult.artifact_ids {sorted(result_artifact_set)} "
                f"does not match produced_artifacts {sorted(produced_set)} "
                f"(required for pass)"
            )

        evidence_set = set(checker_input.evidence_ids)
        result_evidence_set = set(result.evidence_ids)
        if not result_evidence_set.issubset(evidence_set):
            raise ValidationError(
                f"CheckerResult.evidence_ids {sorted(result_evidence_set)} "
                f"references evidence not in CheckerInput.evidence_ids "
                f"{sorted(evidence_set)}"
            )
        if result.finding_status == "pass" and result_evidence_set != evidence_set:
            raise ValidationError(
                f"CheckerResult.evidence_ids {sorted(result_evidence_set)} "
                f"does not match CheckerInput.evidence_ids "
                f"{sorted(evidence_set)} (required for pass)"
            )

        spec = checker_specs.get(checker_input.checker_id)
        if spec is not None:
            if result.failure_policy != spec.on_execution_failure:
                raise ValidationError(
                    f"CheckerResult.failure_policy "
                    f"{result.failure_policy!r} does not match "
                    f"CheckerSpec.on_execution_failure "
                    f"{spec.on_execution_failure!r}"
                )
            if result.checker_version != spec.version:
                raise ValidationError(
                    f"CheckerResult.checker_version "
                    f"{result.checker_version!r} does not match "
                    f"CheckerSpec.version {spec.version!r}"
                )

        # Pass result must be genuinely clean
        if result.finding_status == "pass":
            if result.reviewer_required:
                raise ValidationError(
                    "CheckerResult.finding_status='pass' but "
                    "reviewer_required=True"
                )
            if result.affected_claims:
                raise ValidationError(
                    "CheckerResult.finding_status='pass' but "
                    "affected_claims is non-empty"
                )
            if result.findings:
                raise ValidationError(
                    "CheckerResult.finding_status='pass' but "
                    "findings is non-empty"
                )
            if result.required_actions:
                raise ValidationError(
                    "CheckerResult.finding_status='pass' but "
                    "required_actions is non-empty"
                )

    def _verify_claims_in_artifacts(self, claims, committed):
        """Verify all claims exist in at least one committed artifact."""
        all_artifact_claims: set[str] = set()
        for artifact in committed:
            try:
                data = self.store.read_committed_json(artifact.path)
                if isinstance(data, dict):
                    all_artifact_claims.update(data.get("claims", []))
            except Exception:
                pass
        return [c for c in claims if c not in all_artifact_claims]

    def _write_run_state(self, task_status: str) -> None:
        self._write_run_state_for_task(
            task_status=task_status,
            current_phase="phase1",
            blocked_tasks=[] if task_status == "ACCEPTED" else ["task-001"],
            accepted_handoffs=[],
        )

    def _write_run_state_for_task(
        self,
        task_status: str,
        current_phase: str,
        blocked_tasks: list[str],
        accepted_handoffs: list[str],
    ) -> None:
        existing = self._read_run_state_payload()
        merged_handoffs = sorted(
            set(existing.get("accepted_handoffs", [])) | set(accepted_handoffs)
        )
        ledger_offset = (
            self.ledger_path.stat().st_size
            if self.ledger_path.exists()
            else 0
        )
        payload = {
            "run_id": self.run_id,
            "status": "completed" if task_status == "ACCEPTED" else "blocked",
            "current_phase": current_phase,
            "active_tasks": [],
            "blocked_tasks": blocked_tasks,
            "accepted_handoffs": merged_handoffs,
            "open_routed_signals": existing.get("open_routed_signals", []),
            "unresolved_critical_findings": existing.get("unresolved_critical_findings", []),
            "budget_states": existing.get("budget_states", []),
            "open_waivers": existing.get("open_waivers", []),
            "active_leases": existing.get("active_leases", []),
            "external_jobs": existing.get("external_jobs", []),
            "last_failure_records": existing.get("last_failure_records", []),
            "last_ledger_offset": ledger_offset,
            "updated_at": current_phase,
        }
        (self.run_dir / "run_state.json").write_text(
            json.dumps(payload, sort_keys=True, indent=2),
            encoding="utf-8",
        )

    def _read_run_state_payload(self) -> dict[str, Any]:
        path = self.run_dir / "run_state.json"
        if not path.exists():
            return {}
        return json.loads(path.read_text(encoding="utf-8"))

    def _ensure_phase2_registries(self) -> None:
        plugin_specs = self._read_plugin_registry()
        phase2_plugin = PluginSpec(
            plugin_id="phase2_checker_plugin",
            owner="autoresearch",
            hooks=["after_task_submission"],
            required=True,
            timeout_seconds=30,
            on_execution_failure="fail_closed",
        )
        plugin_specs[phase2_plugin.plugin_id] = phase2_plugin
        (self.run_dir / "plugin_registry.json").write_text(
            json.dumps(
                {key: spec.to_dict() for key, spec in plugin_specs.items()},
                sort_keys=True,
                indent=2,
            ),
            encoding="utf-8",
        )

        checker_specs = self._read_checker_registry()
        checker_specs["phase2_graph_integrity_checker"] = CheckerSpec(
            checker_id="phase2_graph_integrity_checker",
            version="1.0.0",
            owner_plugin_id="phase2_checker_plugin",
            checker_type="deterministic",
            applies_to=["phase2_research"],
            required=True,
            input_schema_version="0.8.0",
            output_schema_version="0.8.0",
            timeout_seconds=30,
            retry_policy="none",
            on_execution_failure="block",
        )
        checker_specs["phase2_synthesis_integrity_checker"] = CheckerSpec(
            checker_id="phase2_synthesis_integrity_checker",
            version="1.0.0",
            owner_plugin_id="phase2_checker_plugin",
            checker_type="deterministic",
            applies_to=["phase2_research", "phase2_idea"],
            required=True,
            input_schema_version="0.8.0",
            output_schema_version="0.8.0",
            timeout_seconds=30,
            retry_policy="none",
            on_execution_failure="block",
        )
        checker_specs["phase2_hypothesis_reference_checker"] = CheckerSpec(
            checker_id="phase2_hypothesis_reference_checker",
            version="1.0.0",
            owner_plugin_id="phase2_checker_plugin",
            checker_type="deterministic",
            applies_to=["phase2_idea"],
            required=True,
            input_schema_version="0.8.0",
            output_schema_version="0.8.0",
            timeout_seconds=30,
            retry_policy="none",
            on_execution_failure="block",
        )
        (self.run_dir / "checker_registry.json").write_text(
            json.dumps(
                {key: spec.to_dict() for key, spec in checker_specs.items()},
                sort_keys=True,
                indent=2,
            ),
            encoding="utf-8",
        )

    def _run_checker(
        self,
        checker_id: str,
        checker_input: CheckerInput,
        checker_specs: dict[str, CheckerSpec],
    ) -> CheckerResult:
        checker_spec = checker_specs[checker_id]
        if checker_id == "evidence_checker":
            return EvidenceChecker(checker_spec.version).run(
                checker_input,
                store=self.store,
            )
        if checker_id == "phase2_graph_integrity_checker":
            return Phase2GraphIntegrityChecker(checker_spec.version).run(
                checker_input,
                store=self.store,
            )
        if checker_id == "phase2_synthesis_integrity_checker":
            return Phase2SynthesisIntegrityChecker(checker_spec.version).run(
                checker_input,
                store=self.store,
            )
        if checker_id == "phase2_hypothesis_reference_checker":
            return Phase2HypothesisReferenceChecker(checker_spec.version).run(
                checker_input,
                store=self.store,
            )
        raise ValidationError(f"no deterministic checker implementation for {checker_id!r}")

    def _run_task_spec(self, agent: Any, spec: TaskSpec) -> dict[str, str]:
        envelope = self._message_envelope_from_spec(spec)
        checker_specs = self._read_checker_registry()
        self._validate_required_checkers(checker_specs, envelope.checker_ids)
        plugin_specs = self._read_plugin_registry()
        self._validate_required_plugins(plugin_specs)
        self._validate_registry_bindings(
            checker_specs,
            plugin_specs,
            envelope.checker_ids,
            spec.checker_scope,
        )

        existing = self._check_existing_task_state(envelope.task_id)
        if existing is not None:
            if existing["task_status"] == "ACCEPTED":
                self._verify_existing_artifacts(envelope.task_id)
            return existing

        append_record(
            self.ledger_path,
            {
                "state": "DISPATCHED",
                "task_id": envelope.task_id,
                "phase": spec.phase,
                "input_artifacts": envelope.input_artifacts,
                "expected_artifacts": envelope.expected_artifacts,
            },
        )
        restricted_store = RestrictedArtifactStore(
            self.store, envelope.task_id, envelope.input_artifacts
        )
        result, staged, events = agent.run(envelope, restricted_store)
        self._validate_agent_output(result, staged, events, envelope, agent)
        allowed_evidence = set(envelope.input_artifacts) | set(result.produced_artifacts)
        outside_evidence = sorted(set(result.evidence_ids) - allowed_evidence)
        if outside_evidence:
            raise ValidationError(
                f"TaskResult.evidence_ids references artifacts outside "
                f"allowed input/output set: {outside_evidence}"
            )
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
        committed_ids = [artifact.artifact_id for artifact in committed]
        final_decision = None
        for checker_id in envelope.checker_ids:
            checker_input = CheckerInput(
                checker_id=checker_id,
                run_id=self.run_id,
                task_id=result.task_id,
                phase=spec.phase,
                input_artifacts=envelope.input_artifacts,
                produced_artifacts=committed_ids,
                evidence_ids=result.evidence_ids,
                claims=result.claims,
                acceptance_criteria=envelope.acceptance_criteria,
                protocol_id=None,
                source_task_event_ids=result.task_event_ids,
            )
            checker_result = self._run_checker(
                checker_id,
                checker_input,
                checker_specs,
            )
            self._validate_checker_result(
                checker_result,
                checker_input,
                checker_specs,
            )
            append_checker_result(self.checker_results_path, checker_result)
            checker_spec = checker_specs[checker_id]
            decision = decision_from_checker(
                checker_result,
                plugin_id=checker_spec.owner_plugin_id,
            )
            append_record(
                self.ledger_path,
                {
                    "state": "CHECKER_VALIDATED",
                    "task_id": result.task_id,
                    "checker_id": checker_id,
                    "decision": decision.to_dict(),
                },
            )
            if decision.decision != "pass":
                final_decision = decision
                break
            final_decision = decision

        if final_decision is not None and final_decision.decision == "pass":
            missing = self._verify_claims_in_artifacts(result.claims, committed)
            if missing:
                final_decision = self._record_kernel_evidence_gate(
                    result,
                    committed,
                    missing,
                )

        task_status = (
            "ACCEPTED"
            if final_decision is not None and final_decision.decision == "pass"
            else "REJECTED"
        )
        append_record(
            self.ledger_path,
            {"state": task_status, "task_id": result.task_id, "phase": spec.phase},
        )
        write_final_report(
            self.run_dir / "final_report.md",
            accepted_claims=result.claims if task_status == "ACCEPTED" else [],
            evidence_ids=result.evidence_ids if task_status == "ACCEPTED" else [],
            artifact_ids=committed_ids if task_status == "ACCEPTED" else [],
        )
        self._write_run_state_for_task(
            task_status=task_status,
            current_phase=spec.phase,
            blocked_tasks=[] if task_status == "ACCEPTED" else [spec.task_id],
            accepted_handoffs=committed_ids if task_status == "ACCEPTED" else [],
        )
        return {"task_status": task_status}

    def _record_kernel_evidence_gate(self, result, committed, missing):
        from autoresearch.artifacts import sha256_text

        gate_input = json.dumps(
            {
                "claims": result.claims,
                "evidence_ids": result.evidence_ids,
                "artifacts": [
                    {
                        "artifact_id": a.artifact_id,
                        "sha256": a.sha256,
                    }
                    for a in committed
                ],
            },
            sort_keys=True,
        )
        gate_result = CheckerResult(
            checker_id="kernel.evidence_gate",
            checker_version="0.7.0",
            run_id=self.run_id,
            task_id=result.task_id,
            input_hash=sha256_text(gate_input),
            execution_status="completed",
            finding_status="blocking",
            severity="blocking",
            failure_policy="block",
            affected_claims=missing,
            evidence_ids=result.evidence_ids,
            artifact_ids=[a.artifact_id for a in committed],
            findings=[
                f"claim {c!r} not found in committed artifacts"
                for c in missing
            ],
            required_actions=["publish only claims from artifacts"],
            reviewer_required=True,
        )
        append_checker_result(
            self.checker_results_path, gate_result
        )
        decision = decision_from_checker(
            gate_result, plugin_id="kernel.evidence_gate"
        )
        append_record(
            self.ledger_path,
            {
                "state": "KERNEL_EVIDENCE_GATE",
                "task_id": result.task_id,
                "decision": decision.to_dict(),
            },
        )
        return decision
