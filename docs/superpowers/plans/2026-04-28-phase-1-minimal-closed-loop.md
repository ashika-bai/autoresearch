# Phase 1 Minimal Closed Loop Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Phase 1 deterministic closed loop that proves task submission, artifact commit, checker validation, acceptance, and final-report gating.

**Architecture:** Implement a small Python control plane where mock agents replace only agent behavior. The RunController kernel, schemas, artifact commit flow, checker registry, checker results, ledger, and final-report acceptance rules use the same contracts documented in `docs/mvp/minimal-closed-loop.md`.

**Tech Stack:** Python 3.11 standard library, `dataclasses`, `enum`, `json`, `hashlib`, `pathlib`, `unittest`.

---

## File Structure

Create these runtime files:

- `autoresearch/__init__.py`: package marker and version export.
- `autoresearch/schemas.py`: final architecture data objects and validation helpers.
- `autoresearch/ledger.py`: append-only JSONL ledger utilities.
- `autoresearch/artifacts.py`: staging, hash validation, commit, registry, and committed-read enforcement.
- `autoresearch/plugins.py`: plugin and checker registries plus deterministic evidence checker.
- `autoresearch/agents.py`: deterministic `MockAgent`.
- `autoresearch/kernel.py`: Phase 1 `RunControllerKernel`.
- `autoresearch/reports.py`: final report builder.

Create these tests:

- `tests/test_schemas.py`
- `tests/test_artifacts.py`
- `tests/test_checker_plugin.py`
- `tests/test_phase1_closed_loop.py`

Modify these docs after implementation:

- `README.md`: add the Phase 1 test command.
- `CHANGELOG.md`: add the implementation version entry.
- `VERSION`: bump when the implementation is complete.

## Task 1: Package Skeleton and Schema Tests

**Files:**
- Create: `autoresearch/__init__.py`
- Create: `autoresearch/schemas.py`
- Create: `tests/test_schemas.py`

- [ ] **Step 1: Write failing schema tests**

Create `tests/test_schemas.py`:

```python
import unittest

from autoresearch.schemas import (
    AcceptanceCriteria,
    CheckerResult,
    MessageEnvelope,
    TaskResult,
    ValidationError,
)


class SchemaTests(unittest.TestCase):
    def test_acceptance_criteria_rejects_flat_shape(self):
        with self.assertRaises(ValidationError):
            AcceptanceCriteria.from_dict({"criteria": ["must cite evidence"]})

    def test_message_envelope_requires_checker_ids(self):
        envelope = MessageEnvelope.from_dict(
            {
                "run_id": "run-001",
                "task_id": "task-001",
                "parent_task_id": None,
                "idempotency_key": "idem-001",
                "sender": "RunController",
                "receiver": "MockAgent",
                "schema_version": "0.6.1",
                "input_artifacts": [],
                "expected_artifacts": ["claims.json"],
                "acceptance_criteria": {
                    "must": ["claim has evidence"],
                    "should": [],
                    "must_not": ["publish unsupported claim"],
                },
                "checker_ids": ["evidence_checker"],
                "budget": {},
                "deadline": None,
            }
        )
        self.assertEqual(envelope.checker_ids, ["evidence_checker"])

    def test_task_result_has_no_authoritative_checker_results(self):
        with self.assertRaises(ValidationError):
            TaskResult.from_dict(
                {
                    "run_id": "run-001",
                    "task_id": "task-001",
                    "agent_id": "MockAgent",
                    "signal": "SUBMITTED",
                    "produced_artifacts": [],
                    "evidence_ids": [],
                    "claims": [],
                    "failed_attempts": [],
                    "assumptions": [],
                    "uncertainty": [],
                    "shortcut_risks": [],
                    "self_check": [],
                    "criteria_check": {},
                    "task_event_ids": [],
                    "checker_results": [],
                }
            )

    def test_checker_result_separates_execution_and_finding(self):
        result = CheckerResult.from_dict(
            {
                "checker_id": "evidence_checker",
                "checker_version": "1.0.0",
                "run_id": "run-001",
                "task_id": "task-001",
                "input_hash": "abc123",
                "execution_status": "completed",
                "finding_status": "blocking",
                "severity": "blocking",
                "failure_policy": "block",
                "affected_claims": ["claim-001"],
                "evidence_ids": [],
                "artifact_ids": [],
                "findings": ["claim has no evidence"],
                "required_actions": ["attach evidence"],
                "reviewer_required": True,
            }
        )
        self.assertEqual(result.execution_status, "completed")
        self.assertEqual(result.finding_status, "blocking")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run schema tests and verify failure**

Run:

```bash
python -m unittest tests.test_schemas -v
```

Expected: FAIL with `ModuleNotFoundError` for `autoresearch` or missing schema objects.

- [ ] **Step 3: Add schema module**

Create `autoresearch/__init__.py`:

```python
__version__ = "0.6.1"
```

Create `autoresearch/schemas.py` with this full content:

```python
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
```

- [ ] **Step 4: Run schema tests and verify pass**

Run:

```bash
python -m unittest tests.test_schemas -v
```

Expected: PASS with 4 tests.

- [ ] **Step 5: Commit schema task**

Run:

```bash
git add autoresearch/__init__.py autoresearch/schemas.py tests/test_schemas.py
git commit -m "feat: add phase 1 schema contracts"
```

## Task 2: Append-Only Ledger

**Files:**
- Create: `autoresearch/ledger.py`
- Create: `tests/test_ledger.py`

- [ ] **Step 1: Write failing ledger tests**

Create `tests/test_ledger.py`:

```python
import json
import tempfile
import unittest
from pathlib import Path

from autoresearch.ledger import append_record, read_records


class LedgerTests(unittest.TestCase):
    def test_append_record_writes_jsonl(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "task_ledger.jsonl"
            append_record(path, {"event": "STARTED", "task_id": "task-001"})
            append_record(path, {"event": "SUBMITTED", "task_id": "task-001"})

            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[0])["event"], "STARTED")

    def test_read_records_preserves_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "task_ledger.jsonl"
            append_record(path, {"seq": 1})
            append_record(path, {"seq": 2})
            self.assertEqual([record["seq"] for record in read_records(path)], [1, 2])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run ledger tests and verify failure**

Run:

```bash
python -m unittest tests.test_ledger -v
```

Expected: FAIL with missing `autoresearch.ledger`.

- [ ] **Step 3: Add ledger implementation**

Create `autoresearch/ledger.py`:

```python
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def append_record(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")


def read_records(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
```

- [ ] **Step 4: Run ledger tests and verify pass**

Run:

```bash
python -m unittest tests.test_ledger -v
```

Expected: PASS with 2 tests.

- [ ] **Step 5: Commit ledger task**

Run:

```bash
git add autoresearch/ledger.py tests/test_ledger.py
git commit -m "feat: add append-only ledger utilities"
```

## Task 3: Artifact Staging and Commit

**Files:**
- Create: `autoresearch/artifacts.py`
- Create: `tests/test_artifacts.py`

- [ ] **Step 1: Write failing artifact tests**

Create `tests/test_artifacts.py`:

```python
import json
import tempfile
import unittest
from pathlib import Path

from autoresearch.artifacts import (
    ArtifactStore,
    StagingReadError,
    sha256_text,
)


class ArtifactTests(unittest.TestCase):
    def test_commit_moves_staged_artifact_to_committed_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            staged = store.stage_json("task-001", "claims.json", {"claims": ["claim-001"]})
            artifact = store.commit(staged.artifact_id)

            self.assertTrue(Path(artifact.path).exists())
            self.assertTrue(artifact.immutable)
            registry = json.loads((Path(tmp) / "artifact_registry.json").read_text())
            self.assertIn(artifact.artifact_id, registry)

    def test_downstream_read_rejects_staging_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            staged = store.stage_json("task-001", "claims.json", {"claims": ["claim-001"]})

            with self.assertRaises(StagingReadError):
                store.read_committed_json(staged.path)

    def test_sha256_text_is_stable(self):
        self.assertEqual(sha256_text("abc"), sha256_text("abc"))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run artifact tests and verify failure**

Run:

```bash
python -m unittest tests.test_artifacts -v
```

Expected: FAIL with missing `autoresearch.artifacts`.

- [ ] **Step 3: Add artifact implementation**

Create `autoresearch/artifacts.py`:

```python
from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from autoresearch.schemas import Artifact


class StagingReadError(RuntimeError):
    pass


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class StagedArtifact:
    artifact_id: str
    path: str
    expected_sha256: str
    produced_by_task: str


class ArtifactStore:
    def __init__(self, run_dir: Path):
        self.run_dir = run_dir
        self.staging_dir = run_dir / "artifacts" / "staging"
        self.committed_dir = run_dir / "artifacts" / "committed"
        self.registry_path = run_dir / "artifact_registry.json"
        self.staging_dir.mkdir(parents=True, exist_ok=True)
        self.committed_dir.mkdir(parents=True, exist_ok=True)
        if not self.registry_path.exists():
            self.registry_path.write_text("{}", encoding="utf-8")

    def stage_json(self, task_id: str, filename: str, payload: dict[str, Any]) -> StagedArtifact:
        artifact_id = f"{task_id}:{filename}"
        path = self.staging_dir / task_id / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(payload, sort_keys=True, indent=2)
        path.write_text(text, encoding="utf-8")
        return StagedArtifact(
            artifact_id=artifact_id,
            path=str(path),
            expected_sha256=sha256_text(text),
            produced_by_task=task_id,
        )

    def commit(self, artifact_id: str) -> Artifact:
        registry = self._read_registry()
        task_id, filename = artifact_id.split(":", 1)
        source = self.staging_dir / task_id / filename
        text = source.read_text(encoding="utf-8")
        digest = sha256_text(text)
        destination = self.committed_dir / task_id / filename
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        artifact = Artifact(
            artifact_id=artifact_id,
            path=str(destination),
            sha256=digest,
            produced_by_task=task_id,
            created_at="phase1",
            immutable=True,
        )
        registry[artifact_id] = artifact.to_dict()
        self.registry_path.write_text(json.dumps(registry, sort_keys=True, indent=2), encoding="utf-8")
        return artifact

    def read_committed_json(self, path: str) -> dict[str, Any]:
        artifact_path = Path(path)
        if self.staging_dir in artifact_path.parents:
            raise StagingReadError(f"downstream read from staging is blocked: {path}")
        return json.loads(artifact_path.read_text(encoding="utf-8"))

    def _read_registry(self) -> dict[str, Any]:
        return json.loads(self.registry_path.read_text(encoding="utf-8"))
```

- [ ] **Step 4: Run artifact tests and verify pass**

Run:

```bash
python -m unittest tests.test_artifacts -v
```

Expected: PASS with 3 tests.

- [ ] **Step 5: Commit artifact task**

Run:

```bash
git add autoresearch/artifacts.py tests/test_artifacts.py
git commit -m "feat: add artifact staging and commit flow"
```

## Task 4: Deterministic Checker Plugin

**Files:**
- Create: `autoresearch/plugins.py`
- Create: `tests/test_checker_plugin.py`

- [ ] **Step 1: Write failing checker tests**

Create `tests/test_checker_plugin.py`:

```python
import tempfile
import unittest
from pathlib import Path

from autoresearch.plugins import EvidenceChecker
from autoresearch.schemas import AcceptanceCriteria, CheckerInput


class CheckerPluginTests(unittest.TestCase):
    def test_supported_claim_passes(self):
        checker = EvidenceChecker(version="1.0.0")
        result = checker.run(
            CheckerInput(
                checker_id="evidence_checker",
                run_id="run-001",
                task_id="task-001",
                phase="phase1",
                input_artifacts=[],
                produced_artifacts=["task-001:claims.json"],
                evidence_ids=["task-001:claims.json"],
                claims=["claim-001"],
                acceptance_criteria=AcceptanceCriteria(
                    must=["claim has evidence"],
                    should=[],
                    must_not=["publish unsupported claim"],
                ),
                protocol_id=None,
                source_task_event_ids=["event-001"],
            )
        )
        self.assertEqual(result.finding_status, "pass")

    def test_unsupported_claim_blocks(self):
        checker = EvidenceChecker(version="1.0.0")
        result = checker.run(
            CheckerInput(
                checker_id="evidence_checker",
                run_id="run-001",
                task_id="task-001",
                phase="phase1",
                input_artifacts=[],
                produced_artifacts=["task-001:claims.json"],
                evidence_ids=[],
                claims=["claim-001"],
                acceptance_criteria=AcceptanceCriteria(
                    must=["claim has evidence"],
                    should=[],
                    must_not=["publish unsupported claim"],
                ),
                protocol_id=None,
                source_task_event_ids=["event-001"],
            )
        )
        self.assertEqual(result.finding_status, "blocking")
        self.assertTrue(result.reviewer_required)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run checker tests and verify failure**

Run:

```bash
python -m unittest tests.test_checker_plugin -v
```

Expected: FAIL with missing `autoresearch.plugins`.

- [ ] **Step 3: Add deterministic checker**

Create `autoresearch/plugins.py`:

```python
from __future__ import annotations

import json
from pathlib import Path

from autoresearch.artifacts import sha256_text
from autoresearch.ledger import append_record
from autoresearch.schemas import CheckerInput, CheckerResult, PluginDecision


class EvidenceChecker:
    checker_id = "evidence_checker"

    def __init__(self, version: str):
        self.version = version

    def run(self, checker_input: CheckerInput) -> CheckerResult:
        input_hash = sha256_text(json.dumps(checker_input.to_dict(), sort_keys=True))
        missing = [
            claim
            for claim in checker_input.claims
            if not checker_input.evidence_ids
        ]
        if missing:
            return CheckerResult(
                checker_id=self.checker_id,
                checker_version=self.version,
                run_id=checker_input.run_id,
                task_id=checker_input.task_id,
                input_hash=input_hash,
                execution_status="completed",
                finding_status="blocking",
                severity="blocking",
                failure_policy="block",
                affected_claims=missing,
                evidence_ids=[],
                artifact_ids=checker_input.produced_artifacts,
                findings=["claim has no evidence"],
                required_actions=["attach evidence before acceptance"],
                reviewer_required=True,
            )
        return CheckerResult(
            checker_id=self.checker_id,
            checker_version=self.version,
            run_id=checker_input.run_id,
            task_id=checker_input.task_id,
            input_hash=input_hash,
            execution_status="completed",
            finding_status="pass",
            severity="info",
            failure_policy="block",
            affected_claims=[],
            evidence_ids=checker_input.evidence_ids,
            artifact_ids=checker_input.produced_artifacts,
            findings=[],
            required_actions=[],
            reviewer_required=False,
        )


def decision_from_checker(result: CheckerResult) -> PluginDecision:
    if result.finding_status in {"blocking", "critical"} or result.execution_status != "completed":
        decision = "block"
    else:
        decision = "pass"
    return PluginDecision(
        plugin_id="checker_plugin",
        hook="after_task_submission",
        run_id=result.run_id,
        task_id=result.task_id,
        execution_status=result.execution_status,
        decision=decision,
        reason="checker result evaluated",
        evidence_ids=result.evidence_ids,
        artifact_ids=result.artifact_ids,
        required_actions=result.required_actions,
    )


def append_checker_result(path: Path, result: CheckerResult) -> None:
    append_record(path, result.to_dict())
```

- [ ] **Step 4: Run checker tests and verify pass**

Run:

```bash
python -m unittest tests.test_checker_plugin -v
```

Expected: PASS with 2 tests.

- [ ] **Step 5: Commit checker task**

Run:

```bash
git add autoresearch/plugins.py tests/test_checker_plugin.py
git commit -m "feat: add deterministic evidence checker"
```

## Task 5: Mock Agent

**Files:**
- Create: `autoresearch/agents.py`
- Create: `tests/test_mock_agent.py`

- [ ] **Step 1: Write failing mock agent tests**

Create `tests/test_mock_agent.py`:

```python
import tempfile
import unittest
from pathlib import Path

from autoresearch.agents import MockAgent
from autoresearch.artifacts import ArtifactStore
from autoresearch.schemas import AcceptanceCriteria, MessageEnvelope


class MockAgentTests(unittest.TestCase):
    def test_mock_agent_submits_task_result_and_staged_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            store = ArtifactStore(run_dir)
            agent = MockAgent(agent_id="MockAgent", supported=True)
            envelope = MessageEnvelope(
                run_id="run-001",
                task_id="task-001",
                parent_task_id=None,
                idempotency_key="idem-001",
                sender="RunController",
                receiver="MockAgent",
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
            result, staged = agent.run(envelope, store)

            self.assertEqual(result.signal, "SUBMITTED")
            self.assertEqual(result.claims, ["claim-001"])
            self.assertEqual(len(staged), 1)
            self.assertTrue(Path(staged[0].path).exists())


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run mock agent tests and verify failure**

Run:

```bash
python -m unittest tests.test_mock_agent -v
```

Expected: FAIL with missing `autoresearch.agents`.

- [ ] **Step 3: Add mock agent implementation**

Create `autoresearch/agents.py`:

```python
from __future__ import annotations

from autoresearch.artifacts import ArtifactStore, StagedArtifact
from autoresearch.schemas import MessageEnvelope, TaskResult


class MockAgent:
    def __init__(self, agent_id: str, supported: bool):
        self.agent_id = agent_id
        self.supported = supported

    def run(self, envelope: MessageEnvelope, store: ArtifactStore) -> tuple[TaskResult, list[StagedArtifact]]:
        claims = ["claim-001"]
        evidence_ids = [f"{envelope.task_id}:claims.json"] if self.supported else []
        staged = store.stage_json(
            envelope.task_id,
            "claims.json",
            {
                "claims": claims,
                "evidence_ids": evidence_ids,
                "agent_id": self.agent_id,
            },
        )
        result = TaskResult(
            run_id=envelope.run_id,
            task_id=envelope.task_id,
            agent_id=self.agent_id,
            signal="SUBMITTED",
            produced_artifacts=[staged.artifact_id],
            evidence_ids=evidence_ids,
            claims=claims,
            failed_attempts=[],
            assumptions=[],
            uncertainty=[],
            shortcut_risks=[],
            self_check=["produced deterministic phase 1 artifact"],
            criteria_check={"claim has evidence": "reported"},
            task_event_ids=[],
        )
        return result, [staged]
```

- [ ] **Step 4: Run mock agent tests and verify pass**

Run:

```bash
python -m unittest tests.test_mock_agent -v
```

Expected: PASS with 1 test.

- [ ] **Step 5: Commit mock agent task**

Run:

```bash
git add autoresearch/agents.py tests/test_mock_agent.py
git commit -m "feat: add deterministic mock agent"
```

## Task 6: RunController Kernel for Accepted and Rejected Runs

**Files:**
- Create: `autoresearch/kernel.py`
- Create: `tests/test_phase1_closed_loop.py`

- [ ] **Step 1: Write failing closed-loop tests**

Create `tests/test_phase1_closed_loop.py`:

```python
import tempfile
import unittest
from pathlib import Path

from autoresearch.agents import MockAgent
from autoresearch.kernel import RunControllerKernel
from autoresearch.ledger import read_records


class Phase1ClosedLoopTests(unittest.TestCase):
    def test_supported_claim_reaches_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-001")
            outcome = kernel.run_task(MockAgent("MockAgent", supported=True))

            self.assertEqual(outcome["task_status"], "ACCEPTED")
            self.assertTrue((Path(tmp) / "final_report.md").exists())
            ledger = read_records(Path(tmp) / "task_ledger.jsonl")
            self.assertIn("ACCEPTED", [record.get("state") for record in ledger])

    def test_unsupported_claim_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-002")
            outcome = kernel.run_task(MockAgent("MockAgent", supported=False))

            self.assertEqual(outcome["task_status"], "REJECTED")
            report = (Path(tmp) / "final_report.md").read_text(encoding="utf-8")
            self.assertNotIn("claim-001", report)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run closed-loop tests and verify failure**

Run:

```bash
python -m unittest tests.test_phase1_closed_loop -v
```

Expected: FAIL with missing `autoresearch.kernel`.

- [ ] **Step 3: Add kernel implementation**

Create `autoresearch/kernel.py`:

```python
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
```

- [ ] **Step 4: Run closed-loop tests and verify remaining failure**

Run:

```bash
python -m unittest tests.test_phase1_closed_loop -v
```

Expected: FAIL with missing `autoresearch.reports`.

- [ ] **Step 5: Commit kernel task after report task passes**

Defer commit until Task 7 because the kernel imports `autoresearch.reports`.

## Task 7: Final Report Builder

**Files:**
- Create: `autoresearch/reports.py`
- Modify: `tests/test_phase1_closed_loop.py`

- [ ] **Step 1: Write final report assertion**

Add this assertion to `test_supported_claim_reaches_accepted`:

```python
report = (Path(tmp) / "final_report.md").read_text(encoding="utf-8")
self.assertIn("claim-001", report)
self.assertIn("task-001:claims.json", report)
```

- [ ] **Step 2: Add report builder**

Create `autoresearch/reports.py`:

```python
from __future__ import annotations

from pathlib import Path


def write_final_report(
    path: Path,
    accepted_claims: list[str],
    evidence_ids: list[str],
    artifact_ids: list[str],
) -> None:
    lines = ["# Final Report", ""]
    if not accepted_claims:
        lines.extend(["No publishable claims.", ""])
    else:
        lines.extend(["## Accepted Claims", ""])
        for claim in accepted_claims:
            lines.append(f"- {claim}")
        lines.extend(["", "## Evidence", ""])
        for evidence_id in evidence_ids:
            lines.append(f"- {evidence_id}")
        lines.extend(["", "## Artifacts", ""])
        for artifact_id in artifact_ids:
            lines.append(f"- {artifact_id}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
```

- [ ] **Step 3: Run closed-loop tests and verify pass**

Run:

```bash
python -m unittest tests.test_phase1_closed_loop -v
```

Expected: PASS with 2 tests.

- [ ] **Step 4: Commit kernel and report tasks**

Run:

```bash
git add autoresearch/kernel.py autoresearch/reports.py tests/test_phase1_closed_loop.py
git commit -m "feat: add phase 1 runcontroller closed loop"
```

## Task 8: Staged Artifact Read Integration Case

**Files:**
- Modify: `tests/test_phase1_closed_loop.py`

- [ ] **Step 1: Add staged artifact blocked scenario**

Add this test:

```python
def test_staged_artifact_read_is_blocked(self):
    with tempfile.TemporaryDirectory() as tmp:
        kernel = RunControllerKernel(Path(tmp), run_id="run-003")
        staged = kernel.store.stage_json("task-001", "claims.json", {"claims": ["claim-001"]})

        with self.assertRaises(Exception):
            kernel.store.read_committed_json(staged.path)
```

- [ ] **Step 2: Run the integration test**

Run:

```bash
python -m unittest tests.test_phase1_closed_loop.Phase1ClosedLoopTests.test_staged_artifact_read_is_blocked -v
```

Expected: PASS.

- [ ] **Step 3: Commit staged read test**

Run:

```bash
git add tests/test_phase1_closed_loop.py
git commit -m "test: cover staged artifact read blocking"
```

## Task 9: Full Phase 1 Verification Command

**Files:**
- Modify: `README.md`
- Modify: `CHANGELOG.md`
- Modify: `VERSION`

- [ ] **Step 1: Run all tests**

Run:

```bash
python -m unittest discover -s tests -v
```

Expected: PASS for all tests.

- [ ] **Step 2: Run docs check**

Run:

```bash
python3 scripts/check_docs.py
```

Expected: `docs check passed`.

- [ ] **Step 3: Update README local checks**

Add this command under `## Local Checks` in `README.md`:

```bash
python -m unittest discover -s tests -v
```

- [ ] **Step 4: Add changelog entry and version bump**

Set `VERSION` to `0.7.0`.

Add to the top of `CHANGELOG.md`:

```markdown
## 0.7.0 - 2026-04-28

- Add Phase 1 minimal closed-loop runtime with deterministic mock agent.
- Add RunController kernel for one-task dispatch, artifact commit, checker validation, and acceptance.
- Add deterministic evidence checker and final report gating.
- Add Phase 1 unit and integration tests.
```

- [ ] **Step 5: Run final verification**

Run:

```bash
python -m unittest discover -s tests -v
python3 scripts/check_docs.py
```

Expected: all tests pass and docs check passes.

- [ ] **Step 6: Commit Phase 1 implementation**

Run:

```bash
git add README.md CHANGELOG.md VERSION autoresearch tests
git commit -m "feat: implement phase 1 minimal closed loop"
```

## Self-Review Checklist

- [ ] The plan implements all four required scenarios from `docs/mvp/minimal-closed-loop.md`.
- [ ] MockAgent replaces only agent behavior and cannot accept work.
- [ ] Checker results are written by checker code, not by MockAgent.
- [ ] Staged artifacts are not valid downstream reads.
- [ ] Final report contains only accepted claims.
- [ ] Tests use `python -m unittest` and require no network or third-party dependencies.
- [ ] The implementation does not introduce MVP-only schema names that differ from the architecture.
