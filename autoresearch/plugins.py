from __future__ import annotations

import json
from pathlib import Path

from autoresearch.artifacts import sha256_text
from autoresearch.ledger import append_record
from autoresearch.schemas import (
    CheckerInput,
    CheckerResult,
    EvidenceGraph,
    Hypothesis,
    LeadSynthesisArtifact,
    MechanismDesign,
    PluginDecision,
    SourceClaim,
)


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


def _checker_input_hash(checker_input: CheckerInput) -> str:
    return sha256_text(json.dumps(checker_input.to_dict(), sort_keys=True))


def _checker_pass(checker_id: str, version: str, checker_input: CheckerInput) -> CheckerResult:
    return CheckerResult(
        checker_id=checker_id,
        checker_version=version,
        run_id=checker_input.run_id,
        task_id=checker_input.task_id,
        input_hash=_checker_input_hash(checker_input),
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


def _checker_block(
    checker_id: str,
    version: str,
    checker_input: CheckerInput,
    findings: list[str],
    required_actions: list[str],
    affected_claims: list[str] | None = None,
) -> CheckerResult:
    return CheckerResult(
        checker_id=checker_id,
        checker_version=version,
        run_id=checker_input.run_id,
        task_id=checker_input.task_id,
        input_hash=_checker_input_hash(checker_input),
        execution_status="completed",
        finding_status="blocking",
        severity="blocking",
        failure_policy="block",
        affected_claims=affected_claims or [],
        evidence_ids=checker_input.evidence_ids,
        artifact_ids=checker_input.produced_artifacts,
        findings=findings,
        required_actions=required_actions,
        reviewer_required=True,
    )


def _read_artifact_by_suffix(store: object, artifact_ids: list[str], suffix: str) -> tuple[str, dict] | None:
    for artifact_id in artifact_ids:
        if not artifact_id.endswith(suffix):
            continue
        path = store.committed_path_for(artifact_id)
        if path is None:
            continue
        return artifact_id, store.read_committed_json(path)
    return None


class Phase2GraphIntegrityChecker:
    checker_id = "phase2_graph_integrity_checker"

    def __init__(self, version: str):
        self.version = version

    def run(self, checker_input: CheckerInput, store: object | None = None) -> CheckerResult:
        if store is None:
            return _checker_block(
                self.checker_id,
                self.version,
                checker_input,
                ["artifact store is required for graph integrity checks"],
                ["run graph checker with committed artifact store"],
            )
        source_item = _read_artifact_by_suffix(store, checker_input.produced_artifacts, "source_claims.json")
        graph_item = _read_artifact_by_suffix(store, checker_input.produced_artifacts, "evidence_graph.json")
        if source_item is None or graph_item is None:
            return _checker_block(
                self.checker_id,
                self.version,
                checker_input,
                ["source_claims.json and evidence_graph.json are required"],
                ["produce required ResearchLead artifacts"],
            )
        source_payload = source_item[1]
        graph_payload = graph_item[1]
        try:
            source_claims = [
                SourceClaim.from_dict(item)
                for item in source_payload["source_claims"]
            ]
            graph = EvidenceGraph.from_dict(graph_payload["evidence_graph"])
        except Exception as exc:
            return _checker_block(
                self.checker_id,
                self.version,
                checker_input,
                [f"graph integrity validation failed: {exc}"],
                ["repair source claims and evidence graph"],
            )
        graph_claim_ids = {
            node.ref_id
            for node in graph.nodes
            if node.node_type == "claim"
        }
        for claim in source_claims:
            if claim.claim_id not in graph_claim_ids:
                return _checker_block(
                    self.checker_id,
                    self.version,
                    checker_input,
                    [f"source claim {claim.claim_id!r} is missing from evidence graph"],
                    ["add source claim to evidence graph"],
                    [claim.claim_id],
                )
            graph_evidence_ids = sorted(set(graph.evidence_ids_for_claim(claim.claim_id)))
            if sorted(claim.evidence_ids) != graph_evidence_ids:
                return _checker_block(
                    self.checker_id,
                    self.version,
                    checker_input,
                    [f"source claim {claim.claim_id!r} evidence_ids do not match evidence graph"],
                    ["align SourceClaim.evidence_ids with EvidenceGraph edges"],
                    [claim.claim_id],
                )
        for claim in source_claims:
            if claim.status == "verified":
                graph_node = next(
                    (node for node in graph.nodes if node.ref_id == claim.claim_id and node.node_type == "claim"),
                    None,
                )
                if graph_node is None or graph_node.status != "verified":
                    return _checker_block(
                        self.checker_id,
                        self.version,
                        checker_input,
                        [f"source claim {claim.claim_id!r} status is verified but graph node status is {graph_node.status if graph_node else 'missing'!r}"],
                        ["align SourceClaim.status with EvidenceGraph node status"],
                        [claim.claim_id],
                    )
        return _checker_pass(self.checker_id, self.version, checker_input)


class Phase2SynthesisIntegrityChecker:
    checker_id = "phase2_synthesis_integrity_checker"

    def __init__(self, version: str):
        self.version = version

    def run(self, checker_input: CheckerInput, store: object | None = None) -> CheckerResult:
        if store is None:
            return _checker_block(
                self.checker_id,
                self.version,
                checker_input,
                ["artifact store is required for synthesis integrity checks"],
                ["run synthesis checker with committed artifact store"],
            )
        synthesis_item = _read_artifact_by_suffix(
            store,
            checker_input.produced_artifacts,
            "lead_synthesis/research_synthesis.json",
        )
        if synthesis_item is None:
            synthesis_item = _read_artifact_by_suffix(
                store,
                checker_input.produced_artifacts,
                "lead_synthesis/idea_synthesis.json",
            )
        if synthesis_item is None:
            return _checker_block(
                self.checker_id,
                self.version,
                checker_input,
                ["lead synthesis artifact is required"],
                ["produce lead synthesis artifact"],
            )
        try:
            synthesis = LeadSynthesisArtifact.from_dict(
                synthesis_item[1]["lead_synthesis"]
            )
        except Exception as exc:
            return _checker_block(
                self.checker_id,
                self.version,
                checker_input,
                [f"lead synthesis validation failed: {exc}"],
                ["repair lead synthesis artifact"],
            )
        allowed_artifacts = set(checker_input.input_artifacts) | set(checker_input.produced_artifacts)
        referenced = set(synthesis.accepted_artifacts) | set(synthesis.rejected_artifacts)
        outside = sorted(referenced - allowed_artifacts)
        if outside:
            return _checker_block(
                self.checker_id,
                self.version,
                checker_input,
                [f"lead synthesis references artifacts outside accepted input/output set: {outside}"],
                ["reference only committed input and output artifacts"],
            )
        required_actions: set[str] = set()
        low_confidence: set[str] = set()
        rejected: set[str] = set()
        source_item = _read_artifact_by_suffix(store, checker_input.produced_artifacts, "source_claims.json")
        if source_item is not None:
            for item in source_item[1].get("source_claims", []):
                claim = SourceClaim.from_dict(item)
                required_actions.update(claim.required_actions)
                if claim.status == "low_confidence":
                    low_confidence.add(claim.claim_id)
                if claim.status == "rejected":
                    rejected.add(claim.claim_id)
        graph_item = _read_artifact_by_suffix(store, checker_input.produced_artifacts, "evidence_graph.json")
        if graph_item is not None:
            try:
                graph = EvidenceGraph.from_dict(graph_item[1]["evidence_graph"])
                required_actions.update(graph.required_actions())
            except Exception:
                pass
        for input_artifact in checker_input.input_artifacts:
            path = store.committed_path_for(input_artifact)
            if path is None:
                continue
            data = store.read_committed_json(path)
            if "lead_synthesis" not in data:
                continue
            upstream = LeadSynthesisArtifact.from_dict(data["lead_synthesis"])
            required_actions.update(upstream.checker_required_actions)
            low_confidence.update(upstream.low_confidence_findings)
            rejected.update(upstream.rejected_claims)
        missing_actions = sorted(required_actions - set(synthesis.checker_required_actions))
        missing_low_confidence = sorted(low_confidence - set(synthesis.low_confidence_findings))
        missing_rejected = sorted(rejected - set(synthesis.rejected_claims))
        if missing_actions or missing_low_confidence or missing_rejected:
            findings = []
            if missing_actions:
                findings.append(f"lead synthesis dropped required actions: {missing_actions}")
            if missing_low_confidence:
                findings.append(f"lead synthesis dropped low-confidence findings: {missing_low_confidence}")
            if missing_rejected:
                findings.append(f"lead synthesis dropped rejected claims: {missing_rejected}")
            return _checker_block(
                self.checker_id,
                self.version,
                checker_input,
                findings,
                ["preserve rejected claims, low-confidence findings, and required actions"],
            )
        return _checker_pass(self.checker_id, self.version, checker_input)


class Phase2HypothesisReferenceChecker:
    checker_id = "phase2_hypothesis_reference_checker"

    def __init__(self, version: str):
        self.version = version

    def run(self, checker_input: CheckerInput, store: object | None = None) -> CheckerResult:
        if store is None:
            return _checker_block(
                self.checker_id,
                self.version,
                checker_input,
                ["artifact store is required for hypothesis reference checks"],
                ["run hypothesis checker with committed artifact store"],
            )
        hypothesis_item = _read_artifact_by_suffix(store, checker_input.produced_artifacts, "hypothesis_registry.json")
        mechanism_item = _read_artifact_by_suffix(store, checker_input.produced_artifacts, "mechanism_designs.json")
        if hypothesis_item is None or mechanism_item is None:
            return _checker_block(
                self.checker_id,
                self.version,
                checker_input,
                ["hypothesis_registry.json and mechanism_designs.json are required"],
                ["produce IdeaLead artifacts"],
            )
        source_claim_ids: set[str] = set()
        for input_artifact in checker_input.input_artifacts:
            path = store.committed_path_for(input_artifact)
            if path is None:
                continue
            data = store.read_committed_json(path)
            if "lead_synthesis" not in data:
                continue
            synthesis = LeadSynthesisArtifact.from_dict(data["lead_synthesis"])
            for artifact_id in synthesis.accepted_artifacts:
                if not artifact_id.endswith("source_claims.json"):
                    continue
                source_path = store.committed_path_for(artifact_id)
                if source_path is None:
                    continue
                source_data = store.read_committed_json(source_path)
                for item in source_data.get("source_claims", []):
                    source_claim_ids.add(SourceClaim.from_dict(item).claim_id)
        try:
            hypotheses = [
                Hypothesis.from_dict(item)
                for item in hypothesis_item[1]["hypotheses"]
            ]
            mechanisms = [
                MechanismDesign.from_dict(item)
                for item in mechanism_item[1]["mechanism_designs"]
            ]
        except Exception as exc:
            return _checker_block(
                self.checker_id,
                self.version,
                checker_input,
                [f"hypothesis reference validation failed: {exc}"],
                ["repair hypothesis or mechanism artifacts"],
            )
        hypothesis_ids = {hypothesis.hypothesis_id for hypothesis in hypotheses}
        for hypothesis in hypotheses:
            missing_claims = sorted(
                (set(hypothesis.evidence_for) | set(hypothesis.evidence_against))
                - source_claim_ids
            )
            if missing_claims:
                return _checker_block(
                    self.checker_id,
                    self.version,
                    checker_input,
                    [f"hypothesis {hypothesis.hypothesis_id!r} references missing claims: {missing_claims}"],
                    ["reference only claims from accepted ResearchLead source_claims.json"],
                    missing_claims,
                )
        for mechanism in mechanisms:
            if mechanism.hypothesis_id not in hypothesis_ids:
                return _checker_block(
                    self.checker_id,
                    self.version,
                    checker_input,
                    [f"mechanism {mechanism.mechanism_id!r} references missing hypothesis {mechanism.hypothesis_id!r}"],
                    ["reference only hypotheses from hypothesis_registry.json"],
                    [mechanism.hypothesis_id],
                )
        return _checker_pass(self.checker_id, self.version, checker_input)
