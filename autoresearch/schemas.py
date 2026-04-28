from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


class ValidationError(ValueError):
    pass


def require_keys(data: dict[str, Any], keys: list[str], object_name: str) -> None:
    missing = [key for key in keys if key not in data]
    if missing:
        raise ValidationError(f"{object_name} missing required keys: {', '.join(missing)}")


def reject_keys(data: dict[str, Any], keys: list[str], object_name: str) -> None:
    present = [key for key in keys if key in data]
    if present:
        raise ValidationError(f"{object_name} contains forbidden keys: {', '.join(present)}")


def require_literal(value: str, allowed: set[str], field_name: str) -> str:
    if value not in allowed:
        raise ValidationError(f"{field_name} must be one of {sorted(allowed)}, got {value!r}")
    return value


@dataclass(frozen=True)
class AcceptanceCriteria:
    must: list[str]
    should: list[str]
    must_not: list[str]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AcceptanceCriteria":
        require_keys(data, ["must", "should", "must_not"], "AcceptanceCriteria")
        return cls(
            must=list(data["must"]),
            should=list(data["should"]),
            must_not=list(data["must_not"]),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MessageEnvelope:
    run_id: str
    task_id: str
    parent_task_id: str | None
    idempotency_key: str
    sender: str
    receiver: str
    schema_version: str
    input_artifacts: list[str]
    expected_artifacts: list[str]
    acceptance_criteria: AcceptanceCriteria
    checker_ids: list[str]
    budget: dict[str, Any]
    deadline: str | None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MessageEnvelope":
        require_keys(
            data,
            [
                "run_id",
                "task_id",
                "parent_task_id",
                "idempotency_key",
                "sender",
                "receiver",
                "schema_version",
                "input_artifacts",
                "expected_artifacts",
                "acceptance_criteria",
                "checker_ids",
                "budget",
                "deadline",
            ],
            "MessageEnvelope",
        )
        if not data["checker_ids"]:
            raise ValidationError("MessageEnvelope checker_ids cannot be empty")
        return cls(
            run_id=str(data["run_id"]),
            task_id=str(data["task_id"]),
            parent_task_id=data["parent_task_id"],
            idempotency_key=str(data["idempotency_key"]),
            sender=str(data["sender"]),
            receiver=str(data["receiver"]),
            schema_version=str(data["schema_version"]),
            input_artifacts=list(data["input_artifacts"]),
            expected_artifacts=list(data["expected_artifacts"]),
            acceptance_criteria=AcceptanceCriteria.from_dict(data["acceptance_criteria"]),
            checker_ids=list(data["checker_ids"]),
            budget=dict(data["budget"]),
            deadline=data["deadline"],
        )

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["acceptance_criteria"] = self.acceptance_criteria.to_dict()
        return data


@dataclass(frozen=True)
class TaskEvent:
    run_id: str
    task_id: str
    agent_id: str
    manager_id: str
    event_type: str
    summary: str
    progress: float | None
    produced_artifacts: list[str]
    evidence_ids: list[str]
    issue: dict[str, Any] | None
    requested_action: str | None
    downstream_notes: list[str]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TaskEvent":
        require_keys(
            data,
            [
                "run_id",
                "task_id",
                "agent_id",
                "manager_id",
                "event_type",
                "summary",
                "progress",
                "produced_artifacts",
                "evidence_ids",
                "issue",
                "requested_action",
                "downstream_notes",
            ],
            "TaskEvent",
        )
        event_type = require_literal(
            data["event_type"],
            {
                "STARTED",
                "HEARTBEAT",
                "PROGRESS",
                "PARTIAL_RESULT",
                "ISSUE_FOUND",
                "BUDGET_WARNING",
                "SUBMITTED",
                "BLOCKED",
                "NEED_CLARIFY",
                "OUT_OF_SCOPE",
                "LOW_CONFIDENCE",
            },
            "TaskEvent.event_type",
        )
        return cls(
            run_id=str(data["run_id"]),
            task_id=str(data["task_id"]),
            agent_id=str(data["agent_id"]),
            manager_id=str(data["manager_id"]),
            event_type=event_type,
            summary=str(data["summary"]),
            progress=data["progress"],
            produced_artifacts=list(data["produced_artifacts"]),
            evidence_ids=list(data["evidence_ids"]),
            issue=data["issue"],
            requested_action=data["requested_action"],
            downstream_notes=list(data["downstream_notes"]),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TaskResult:
    run_id: str
    task_id: str
    agent_id: str
    signal: str
    produced_artifacts: list[str]
    evidence_ids: list[str]
    claims: list[str]
    failed_attempts: list[str]
    assumptions: list[str]
    uncertainty: list[str]
    shortcut_risks: list[str]
    self_check: list[str]
    criteria_check: dict[str, str]
    task_event_ids: list[str]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TaskResult":
        reject_keys(data, ["checker_results"], "TaskResult")
        require_keys(
            data,
            [
                "run_id",
                "task_id",
                "agent_id",
                "signal",
                "produced_artifacts",
                "evidence_ids",
                "claims",
                "failed_attempts",
                "assumptions",
                "uncertainty",
                "shortcut_risks",
                "self_check",
                "criteria_check",
                "task_event_ids",
            ],
            "TaskResult",
        )
        signal = require_literal(
            data["signal"],
            {
                "SUBMITTED",
                "BLOCKED",
                "BUDGET_EXHAUSTED",
                "NEED_CLARIFY",
                "OUT_OF_SCOPE",
                "LOW_CONFIDENCE",
            },
            "TaskResult.signal",
        )
        return cls(
            run_id=str(data["run_id"]),
            task_id=str(data["task_id"]),
            agent_id=str(data["agent_id"]),
            signal=signal,
            produced_artifacts=list(data["produced_artifacts"]),
            evidence_ids=list(data["evidence_ids"]),
            claims=list(data["claims"]),
            failed_attempts=list(data["failed_attempts"]),
            assumptions=list(data["assumptions"]),
            uncertainty=list(data["uncertainty"]),
            shortcut_risks=list(data["shortcut_risks"]),
            self_check=list(data["self_check"]),
            criteria_check=dict(data["criteria_check"]),
            task_event_ids=list(data["task_event_ids"]),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Artifact:
    artifact_id: str
    path: str
    sha256: str
    produced_by_task: str
    created_at: str
    immutable: bool

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Artifact":
        require_keys(data, ["artifact_id", "path", "sha256", "produced_by_task", "created_at", "immutable"], "Artifact")
        return cls(
            artifact_id=str(data["artifact_id"]),
            path=str(data["path"]),
            sha256=str(data["sha256"]),
            produced_by_task=str(data["produced_by_task"]),
            created_at=str(data["created_at"]),
            immutable=bool(data["immutable"]),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ArtifactCommitProtocol:
    artifact_id: str
    staging_path: str
    committed_path: str
    expected_sha256: str
    status: str

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ArtifactCommitProtocol":
        require_keys(data, ["artifact_id", "staging_path", "committed_path", "expected_sha256", "status"], "ArtifactCommitProtocol")
        status = require_literal(data["status"], {"staging", "validated", "committed", "aborted"}, "ArtifactCommitProtocol.status")
        return cls(
            artifact_id=str(data["artifact_id"]),
            staging_path=str(data["staging_path"]),
            committed_path=str(data["committed_path"]),
            expected_sha256=str(data["expected_sha256"]),
            status=status,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PluginSpec:
    plugin_id: str
    owner: str
    hooks: list[str]
    required: bool
    timeout_seconds: int
    on_execution_failure: str

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PluginSpec":
        require_keys(data, ["plugin_id", "owner", "hooks", "required", "timeout_seconds", "on_execution_failure"], "PluginSpec")
        failure = require_literal(
            data["on_execution_failure"],
            {"fail_closed", "record_uncertainty", "require_review", "ignore"},
            "PluginSpec.on_execution_failure",
        )
        return cls(
            plugin_id=str(data["plugin_id"]),
            owner=str(data["owner"]),
            hooks=list(data["hooks"]),
            required=bool(data["required"]),
            timeout_seconds=int(data["timeout_seconds"]),
            on_execution_failure=failure,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PluginDecision:
    plugin_id: str
    hook: str
    run_id: str
    task_id: str | None
    execution_status: str
    decision: str
    reason: str
    evidence_ids: list[str]
    artifact_ids: list[str]
    required_actions: list[str]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PluginDecision":
        require_keys(
            data,
            ["plugin_id", "hook", "run_id", "task_id", "execution_status", "decision", "reason", "evidence_ids", "artifact_ids", "required_actions"],
            "PluginDecision",
        )
        execution_status = require_literal(data["execution_status"], {"completed", "failed", "timed_out", "skipped"}, "PluginDecision.execution_status")
        decision = require_literal(data["decision"], {"pass", "warn", "block", "critical", "require_review"}, "PluginDecision.decision")
        return cls(
            plugin_id=str(data["plugin_id"]),
            hook=str(data["hook"]),
            run_id=str(data["run_id"]),
            task_id=data["task_id"],
            execution_status=execution_status,
            decision=decision,
            reason=str(data["reason"]),
            evidence_ids=list(data["evidence_ids"]),
            artifact_ids=list(data["artifact_ids"]),
            required_actions=list(data["required_actions"]),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CheckerSpec:
    checker_id: str
    version: str
    owner_plugin_id: str
    checker_type: str
    applies_to: list[str]
    required: bool
    input_schema_version: str
    output_schema_version: str
    timeout_seconds: int
    retry_policy: str
    on_execution_failure: str

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CheckerSpec":
        require_keys(
            data,
            [
                "checker_id",
                "version",
                "owner_plugin_id",
                "checker_type",
                "applies_to",
                "required",
                "input_schema_version",
                "output_schema_version",
                "timeout_seconds",
                "retry_policy",
                "on_execution_failure",
            ],
            "CheckerSpec",
        )
        checker_type = require_literal(data["checker_type"], {"deterministic", "llm", "hybrid"}, "CheckerSpec.checker_type")
        retry_policy = require_literal(data["retry_policy"], {"none", "retry_once", "retry_with_backoff"}, "CheckerSpec.retry_policy")
        failure = require_literal(data["on_execution_failure"], {"block", "record_uncertainty", "require_review", "allow_waiver"}, "CheckerSpec.on_execution_failure")
        return cls(
            checker_id=str(data["checker_id"]),
            version=str(data["version"]),
            owner_plugin_id=str(data["owner_plugin_id"]),
            checker_type=checker_type,
            applies_to=list(data["applies_to"]),
            required=bool(data["required"]),
            input_schema_version=str(data["input_schema_version"]),
            output_schema_version=str(data["output_schema_version"]),
            timeout_seconds=int(data["timeout_seconds"]),
            retry_policy=retry_policy,
            on_execution_failure=failure,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CheckerInput:
    checker_id: str
    run_id: str
    task_id: str
    phase: str
    input_artifacts: list[str]
    produced_artifacts: list[str]
    evidence_ids: list[str]
    claims: list[str]
    acceptance_criteria: AcceptanceCriteria
    protocol_id: str | None
    source_task_event_ids: list[str]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CheckerInput":
        require_keys(
            data,
            ["checker_id", "run_id", "task_id", "phase", "input_artifacts", "produced_artifacts", "evidence_ids", "claims", "acceptance_criteria", "protocol_id", "source_task_event_ids"],
            "CheckerInput",
        )
        return cls(
            checker_id=str(data["checker_id"]),
            run_id=str(data["run_id"]),
            task_id=str(data["task_id"]),
            phase=str(data["phase"]),
            input_artifacts=list(data["input_artifacts"]),
            produced_artifacts=list(data["produced_artifacts"]),
            evidence_ids=list(data["evidence_ids"]),
            claims=list(data["claims"]),
            acceptance_criteria=AcceptanceCriteria.from_dict(data["acceptance_criteria"]),
            protocol_id=data["protocol_id"],
            source_task_event_ids=list(data["source_task_event_ids"]),
        )

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["acceptance_criteria"] = self.acceptance_criteria.to_dict()
        return data


@dataclass(frozen=True)
class CheckerResult:
    checker_id: str
    checker_version: str
    run_id: str
    task_id: str
    input_hash: str
    execution_status: str
    finding_status: str
    severity: str
    failure_policy: str
    affected_claims: list[str]
    evidence_ids: list[str]
    artifact_ids: list[str]
    findings: list[str]
    required_actions: list[str]
    reviewer_required: bool

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CheckerResult":
        require_keys(
            data,
            [
                "checker_id",
                "checker_version",
                "run_id",
                "task_id",
                "input_hash",
                "execution_status",
                "finding_status",
                "severity",
                "failure_policy",
                "affected_claims",
                "evidence_ids",
                "artifact_ids",
                "findings",
                "required_actions",
                "reviewer_required",
            ],
            "CheckerResult",
        )
        execution_status = require_literal(data["execution_status"], {"completed", "failed", "timed_out", "skipped"}, "CheckerResult.execution_status")
        finding_status = require_literal(data["finding_status"], {"pass", "warning", "blocking", "critical", "inconclusive"}, "CheckerResult.finding_status")
        severity = require_literal(data["severity"], {"info", "warning", "blocking", "critical"}, "CheckerResult.severity")
        failure_policy = require_literal(data["failure_policy"], {"block", "record_uncertainty", "require_review", "allow_waiver"}, "CheckerResult.failure_policy")
        return cls(
            checker_id=str(data["checker_id"]),
            checker_version=str(data["checker_version"]),
            run_id=str(data["run_id"]),
            task_id=str(data["task_id"]),
            input_hash=str(data["input_hash"]),
            execution_status=execution_status,
            finding_status=finding_status,
            severity=severity,
            failure_policy=failure_policy,
            affected_claims=list(data["affected_claims"]),
            evidence_ids=list(data["evidence_ids"]),
            artifact_ids=list(data["artifact_ids"]),
            findings=list(data["findings"]),
            required_actions=list(data["required_actions"]),
            reviewer_required=bool(data["reviewer_required"]),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RunState:
    run_id: str
    status: str
    current_phase: str
    active_tasks: list[str]
    blocked_tasks: list[str]
    accepted_handoffs: list[str]
    open_routed_signals: list[str]
    unresolved_critical_findings: list[str]
    budget_states: list[str]
    open_waivers: list[str]
    active_leases: list[str]
    external_jobs: list[str]
    last_failure_records: list[str]
    last_ledger_offset: int
    updated_at: str

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RunState":
        require_keys(
            data,
            [
                "run_id",
                "status",
                "current_phase",
                "active_tasks",
                "blocked_tasks",
                "accepted_handoffs",
                "open_routed_signals",
                "unresolved_critical_findings",
                "budget_states",
                "open_waivers",
                "active_leases",
                "external_jobs",
                "last_failure_records",
                "last_ledger_offset",
                "updated_at",
            ],
            "RunState",
        )
        status = require_literal(data["status"], {"active", "waiting_for_user", "blocked", "budget_exhausted", "terminated", "completed"}, "RunState.status")
        return cls(
            run_id=str(data["run_id"]),
            status=status,
            current_phase=str(data["current_phase"]),
            active_tasks=list(data["active_tasks"]),
            blocked_tasks=list(data["blocked_tasks"]),
            accepted_handoffs=list(data["accepted_handoffs"]),
            open_routed_signals=list(data["open_routed_signals"]),
            unresolved_critical_findings=list(data["unresolved_critical_findings"]),
            budget_states=list(data["budget_states"]),
            open_waivers=list(data["open_waivers"]),
            active_leases=list(data["active_leases"]),
            external_jobs=list(data["external_jobs"]),
            last_failure_records=list(data["last_failure_records"]),
            last_ledger_offset=int(data["last_ledger_offset"]),
            updated_at=str(data["updated_at"]),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
