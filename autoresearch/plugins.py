from __future__ import annotations

import json
from pathlib import Path

from autoresearch.artifacts import sha256_text
from autoresearch.ledger import append_record
from autoresearch.schemas import CheckerInput, CheckerResult, PluginDecision


class EvidenceChecker:
    checker_id = "evidence_checker"

    def __init__(self, version: str, fail_execution: bool = False):
        self.version = version
        self.fail_execution = fail_execution

    def run(
        self,
        checker_input: CheckerInput,
        store: object | None = None,
    ) -> CheckerResult:
        input_hash = sha256_text(json.dumps(checker_input.to_dict(), sort_keys=True))

        if self.fail_execution:
            return CheckerResult(
                checker_id=self.checker_id,
                checker_version=self.version,
                run_id=checker_input.run_id,
                task_id=checker_input.task_id,
                input_hash=input_hash,
                execution_status="failed",
                finding_status="inconclusive",
                severity="critical",
                failure_policy="block",
                affected_claims=[],
                evidence_ids=checker_input.evidence_ids,
                artifact_ids=checker_input.produced_artifacts,
                findings=["checker execution failed"],
                required_actions=["retry checker or escalate to reviewer"],
                reviewer_required=True,
            )

        produced_set = set(checker_input.produced_artifacts)
        bogus_evidence = [
            eid for eid in checker_input.evidence_ids if eid not in produced_set
        ]

        if not checker_input.evidence_ids:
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
                affected_claims=list(checker_input.claims),
                evidence_ids=[],
                artifact_ids=checker_input.produced_artifacts,
                findings=["claim has no evidence"],
                required_actions=["attach evidence before acceptance"],
                reviewer_required=True,
            )

        if bogus_evidence:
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
                affected_claims=list(checker_input.claims),
                evidence_ids=[],
                artifact_ids=checker_input.produced_artifacts,
                findings=[
                    f"evidence {eid!r} not found in committed artifacts"
                    for eid in bogus_evidence
                ],
                required_actions=["attach valid evidence before acceptance"],
                reviewer_required=True,
            )

        # Verify each claim exists in at least one evidence artifact
        if store is not None:
            all_artifact_claims: set[str] = set()
            for eid in checker_input.evidence_ids:
                artifact_path = store.committed_path_for(eid)
                if artifact_path is None:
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
                        affected_claims=list(checker_input.claims),
                        evidence_ids=[],
                        artifact_ids=checker_input.produced_artifacts,
                        findings=[
                            f"evidence artifact {eid!r} not in registry"
                        ],
                        required_actions=[
                            "ensure evidence artifacts are committed"
                        ],
                        reviewer_required=True,
                    )
                try:
                    artifact_data = store.read_committed_json(
                        artifact_path
                    )
                    if isinstance(artifact_data, dict):
                        all_artifact_claims.update(
                            artifact_data.get("claims", [])
                        )
                except Exception:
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
                        affected_claims=list(checker_input.claims),
                        evidence_ids=[],
                        artifact_ids=checker_input.produced_artifacts,
                        findings=[
                            f"cannot read evidence artifact {eid!r}"
                        ],
                        required_actions=[
                            "ensure evidence artifacts are committed"
                        ],
                        reviewer_required=True,
                    )

            missing_claims = [
                c for c in checker_input.claims
                if c not in all_artifact_claims
            ]
            if missing_claims:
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
                    affected_claims=missing_claims,
                    evidence_ids=[],
                    artifact_ids=checker_input.produced_artifacts,
                    findings=[
                        f"claim {c!r} not found in evidence artifacts"
                        for c in missing_claims
                    ],
                    required_actions=[
                        "publish only claims that exist in evidence artifacts"
                    ],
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


def decision_from_checker(
    result: CheckerResult,
    plugin_id: str = "checker_plugin",
) -> PluginDecision:
    if result.execution_status != "completed":
        decision = "block"
    elif result.finding_status == "pass":
        if result.reviewer_required or result.findings or result.required_actions:
            decision = "require_review"
        else:
            decision = "pass"
    elif result.failure_policy == "block":
        decision = "block"
    elif result.finding_status == "warning":
        decision = "warn"
    else:
        # inconclusive, blocking, critical with non-block failure_policy
        decision = "block"
    return PluginDecision(
        plugin_id=plugin_id,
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
