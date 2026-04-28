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
