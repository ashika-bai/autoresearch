# Phase 2 Single Research Workflow Design

Status: design ready for implementation planning.
Date: 2026-04-29.
Scope: deterministic local Phase 2 workflow.

## Purpose

Phase 2 extends the implemented Phase 1 control plane into a deterministic two-lead research workflow:

```text
ResearchLead -> lead_synthesis/research_synthesis.json -> IdeaLead -> lead_synthesis/idea_synthesis.json
```

The goal is to prove that downstream work consumes accepted lead synthesis and accepted handoff artifacts instead of raw subordinate output. Phase 2 must preserve rejected claims, low-confidence findings, and checker `required_actions` so future revision loops can create new attempts without reconstructing context from prose.

## Current Baseline

The current implementation is a Phase 1 local baseline:

- `RunControllerKernel.run_task()` dispatches one deterministic task to one `MockAgent`.
- `MessageEnvelope`, `TaskEvent`, `TaskResult`, `Artifact`, `CheckerInput`, `CheckerResult`, `PluginDecision`, and `RunState` are executable dataclass contracts.
- `ArtifactStore` owns staging, commit, registry, hash validation, and committed-read enforcement.
- `EvidenceChecker` validates claim evidence against committed artifacts.
- The kernel validates agent output, checker output, plugin registry bindings, artifact integrity, terminal-state idempotency, and final report publication.
- Tests and docs checks pass for Phase 1.

Phase 2 must build on these contracts. It must not introduce a workflow path that bypasses the kernel, the artifact store, the checker registry, checker result validation, or accepted terminal task states.

## Goals

- Add a deterministic ResearchLead task that produces accepted source claims, an evidence graph, and a research lead synthesis artifact.
- Add a deterministic IdeaLead task that consumes accepted ResearchLead synthesis and produces accepted hypotheses, mechanism designs, and idea synthesis.
- Add Phase 2 schemas for source claims, evidence records, hypotheses, mechanism designs, and lead synthesis artifacts.
- Add a Handoff Gate that blocks IdeaLead dispatch unless required ResearchLead handoff artifacts are accepted and committed.
- Add a Lead Synthesis Gate that blocks downstream consumption of raw subordinate output or missing synthesis artifacts.
- Preserve rejected claims, low-confidence findings, and checker `required_actions` in accepted synthesis artifacts.
- Keep automatic revision task creation explicitly deferred.
- Preserve Phase 1 audit behavior: ledger records, checker results, artifact registry, committed artifact hashes, run state, idempotent terminal task handling, and fail-closed existing-run checks.

## Non-Goals

- No LLM-backed agents.
- No automatic revision loop or task creation from rejected claims.
- No ImplLead, ValidLead, AuditLead, protocol, experiment, or publication gate implementation.
- No batch execution, parallel fan-out, leases, external jobs, budget enforcement, or hosted Git governance.
- No final claim publication beyond the local report behavior needed to summarize accepted Phase 2 handoffs.

## Architecture

Phase 2 should extend the current kernel rather than wrap it with a separate control plane. The kernel needs a reusable internal task execution path that accepts a task specification:

- `task_id`
- `receiver`
- `input_artifacts`
- `expected_artifacts`
- `acceptance_criteria`
- `checker_ids`
- phase label

Each task still follows the Phase 1 acceptance path:

```text
MessageEnvelope
  -> deterministic agent
  -> TaskEvent records
  -> TaskResult
  -> staged artifacts
  -> committed artifacts
  -> CheckerInput
  -> CheckerResult
  -> PluginDecision
  -> kernel evidence and synthesis gates
  -> ACCEPTED or REJECTED terminal state
  -> run_state.json update
```

The public Phase 2 entry point should orchestrate two tasks in order:

```text
research-task
  expected:
    source_claims.json
    evidence_graph.json
    lead_synthesis/research_synthesis.json

idea-task
  input:
    research-task:lead_synthesis/research_synthesis.json
  expected:
    hypothesis_registry.json
    mechanism_designs.json
    lead_synthesis/idea_synthesis.json
```

The kernel remains the only authority that can mark either task `ACCEPTED` or `REJECTED`.

## Components

### Schemas

`autoresearch.schemas` should add deterministic Phase 2 dataclasses:

- `SourceClaim`
- `EvidenceRecord`
- `EvidenceGraph`
- `Hypothesis`
- `MechanismDesign`
- `LeadSynthesisArtifact`

These contracts should use explicit required fields and literal status validation. They should remain JSON-serializable through `to_dict()` and loadable through `from_dict()`.

`SourceClaim` should separate source claims from verified facts:

```text
claim_id
source_id
source_type: paper | code | experiment | review | user_input
statement
status: proposed | rejected | low_confidence | verified
evidence_ids
required_actions
```

`EvidenceRecord` should record trust level without converting paper claims into facts:

```text
evidence_id
source_type: paper | code | experiment | review | user_input
artifact_id
claim_ids
trust_level: unverified | weak | moderate | strong | disputed
notes
```

`EvidenceGraph` should bind claims, evidence, artifacts, and trust propagation rules:

```text
graph_id
run_id
source_claim_artifact_id
evidence_artifact_ids
evidence_records
nodes
edges
```

Each node should use this structure:

```text
node_id
node_type: claim | evidence | artifact | source
ref_id
label
status
trust_level: unverified | weak | moderate | strong | disputed | none
```

Each edge should use this structure:

```text
edge_id
from_node_id
to_node_id
edge_type: supports | disputes | cites | derived_from | requires_action
claim_id
evidence_id
trust_level: unverified | weak | moderate | strong | disputed | none
required_actions
```

Trust cascade is deterministic:

- `supports` and `disputes` edges must reference an existing claim node and evidence node.
- A support edge's `trust_level` must match the referenced `EvidenceRecord.trust_level`.
- A claim's effective trust is the highest trust level among support edges for that claim, using `unverified < weak < moderate < strong`.
- Any `disputes` edge with `trust_level` `disputed` makes the claim disputed regardless of support edges.
- A source claim can have status `verified` only when the graph contains at least one support edge for that claim whose referenced evidence record has `trust_level` `moderate` or `strong`, and the claim has no disputed edge.
- Claims without moderate or strong support must remain `proposed`, `low_confidence`, or `rejected`; disputed evidence must be represented by a disputed edge and preserved in synthesis unresolved issues.
- `SourceClaim.evidence_ids` must match evidence IDs present in the graph for that claim.
- `requires_action` edges preserve checker or reviewer actions and must be copied into the relevant lead synthesis artifact.

`Hypothesis` should follow the v2 architecture:

```text
hypothesis_id
statement
source: paper | combination | first_principles | failure_analysis | user_hint
expected_mechanism
novelty_claim
testable_predictions
minimal_experiment
falsification_criteria
evidence_for
evidence_against
status: proposed | testing | supported | falsified | abandoned | low_confidence | rejected
```

`MechanismDesign` should bind hypotheses to candidate mechanisms and falsification checks:

```text
mechanism_id
hypothesis_id
description
design_steps
required_inputs
expected_outputs
falsification_checks
risks
```

`LeadSynthesisArtifact` should make accepted handoff content explicit:

```text
run_id
lead_id
phase
input_task_ids
accepted_artifacts
rejected_artifacts
claims
assumptions
unresolved_issues
downstream_requirements
recommended_next_tasks
reviewer_notes
rejected_claims
low_confidence_findings
checker_required_actions
```

### Agents

`autoresearch.agents` should keep the Phase 1 `MockAgent` and add deterministic Phase 2 lead agents:

- `ResearchLeadMockAgent`
- `IdeaLeadMockAgent`

`ResearchLeadMockAgent` writes three committed-intended JSON artifacts:

- `source_claims.json`
- `evidence_graph.json`
- `lead_synthesis/research_synthesis.json`

Its deterministic output must include:

- at least one paper-derived claim with `trust_level` `unverified`;
- at least one rejected or low-confidence claim;
- at least one checker required action preserved in research synthesis;
- claims that are represented in committed artifact content so the existing evidence checker can verify acceptance.

`IdeaLeadMockAgent` must read only committed input artifacts through `ArtifactStore.read_committed_json()`. It must not read from staging. It writes:

- `hypothesis_registry.json`
- `mechanism_designs.json`
- `lead_synthesis/idea_synthesis.json`

Its deterministic output must include:

- at least one hypothesis not directly copied from a single paper method;
- evidence references back to ResearchLead handoff artifacts;
- rejected or low-confidence input context preserved in idea synthesis;
- downstream requirements for Phase 3, without dispatching Phase 3 tasks.

### Artifact Store

Phase 2 artifacts must continue to use `ArtifactStore`. The store should support safe relative artifact filenames such as `lead_synthesis/research_synthesis.json` while still rejecting path traversal and absolute paths.

The artifact ID format should remain deterministic:

```text
{task_id}:{relative_artifact_path}
```

Committed artifacts with subdirectories must remain registered in `artifact_registry.json` and validated by committed reads.

### Kernel Gates

The kernel should add two Phase 2 gates.

The Handoff Gate blocks IdeaLead dispatch when:

- `lead_synthesis/research_synthesis.json` is missing;
- required ResearchLead handoff artifacts are not committed;
- required ResearchLead handoff artifacts are not accepted in `run_state.accepted_handoffs`;
- IdeaLead input includes raw subordinate or non-synthesis ResearchLead artifacts where synthesis is required;
- a committed input artifact fails registry or hash validation.

The Lead Synthesis Gate blocks accepted synthesis when:

- a required synthesis artifact is missing from produced artifacts;
- the synthesis artifact omits rejected artifacts, rejected claims, low-confidence findings, or checker `required_actions` from the accepted inputs;
- the synthesis converts a paper-derived source claim into a verified claim when `evidence_graph.json` has no support edge for that claim whose referenced `EvidenceRecord.trust_level` is `moderate` or `strong`, or when the claim has a disputed edge;
- the synthesis artifact's `accepted_artifacts` or `rejected_artifacts` reference artifact IDs outside the task's committed input and output sets.

### Phase 2 Checker Coverage

`evidence_checker` remains a basic artifact evidence checker. In Phase 2 it verifies only that `TaskResult.claims` are present in committed produced artifact content and that evidence artifact IDs are committed and readable. It does not validate graph topology, trust cascade, synthesis preservation, or cross-task hypothesis references.

Phase 2 therefore adds deterministic checker contracts:

- `phase2_graph_integrity_checker`: validates `source_claims.json` and `evidence_graph.json` against `SourceClaim`, `EvidenceRecord`, and `EvidenceGraph`; enforces graph node and edge references; enforces trust cascade; blocks paper-derived claims marked `verified` without moderate or strong supporting evidence.
- `phase2_synthesis_integrity_checker`: validates `LeadSynthesisArtifact`; verifies accepted and rejected artifact references; verifies rejected claims, low-confidence findings, and checker `required_actions` are preserved.
- `phase2_hypothesis_reference_checker`: validates `hypothesis_registry.json`, `mechanism_designs.json`, and `lead_synthesis/idea_synthesis.json`; verifies every hypothesis `evidence_for` and `evidence_against` claim reference exists in accepted ResearchLead `source_claims.json`; verifies mechanism designs reference existing hypotheses.

The Phase 1 checker remains active where its semantics fit. Phase 2 checkers add stricter graph, synthesis, and cross-task reference semantics; they do not replace artifact commit validation or checker result validation.

## Data Flow

### ResearchLead Task

The kernel builds a `MessageEnvelope`:

```text
task_id: research-task
receiver: ResearchLeadMockAgent
phase: phase2
input_artifacts: []
expected_artifacts:
  - source_claims.json
  - evidence_graph.json
  - lead_synthesis/research_synthesis.json
checker_ids:
  - evidence_checker
  - phase2_graph_integrity_checker
  - phase2_synthesis_integrity_checker
```

ResearchLead emits TaskEvents and returns a TaskResult. The kernel validates:

- emitted event metadata matches the envelope;
- staged artifacts match all expected artifact IDs;
- TaskResult produced artifacts match staged artifacts;
- TaskResult event IDs match emitted event types;
- TaskResult claims exist in committed artifact content;
- evidence checker output is valid and clean for acceptance;
- graph integrity checker output is valid and clean for acceptance;
- synthesis integrity checker output is valid and clean for acceptance;
- synthesis preserves required rejected, low-confidence, and required-action content.

If accepted, `run_state.json` records the accepted ResearchLead handoff artifact IDs.

### IdeaLead Task

The kernel builds a second `MessageEnvelope` only after the ResearchLead task is accepted:

```text
task_id: idea-task
receiver: IdeaLeadMockAgent
phase: phase2
input_artifacts:
  - research-task:lead_synthesis/research_synthesis.json
expected_artifacts:
  - hypothesis_registry.json
  - mechanism_designs.json
  - lead_synthesis/idea_synthesis.json
checker_ids:
  - phase2_hypothesis_reference_checker
  - phase2_synthesis_integrity_checker
```

Before dispatch, the Handoff Gate validates accepted ResearchLead synthesis and committed input integrity. IdeaLead then produces its artifacts. The Lead Synthesis Gate validates the idea synthesis before the kernel accepts the task.

If accepted, `run_state.json` records the accepted IdeaLead synthesis artifact.

## Error Handling

All Phase 2 failures are fail-closed:

- Missing ResearchLead synthesis blocks IdeaLead dispatch.
- Unaccepted ResearchLead synthesis blocks IdeaLead dispatch.
- Raw ResearchLead artifact consumption blocks IdeaLead dispatch when synthesis is required.
- Paper-derived claims marked `verified` without moderate or strong supporting evidence in `evidence_graph.json`, or with a disputed edge, block synthesis acceptance.
- Hypotheses referencing claim IDs not present in accepted ResearchLead `source_claims.json` block IdeaLead acceptance.
- Missing rejected claims, low-confidence findings, or checker `required_actions` block synthesis acceptance.
- Missing expected artifacts block task acceptance.
- Artifact registry, committed path, or hash mismatch blocks dispatch or acceptance.
- Checker execution failure blocks acceptance under the existing failure policy.
- Existing accepted task replay verifies expected artifacts, owner task, committed paths, and hashes before returning cached terminal state.

Rejected tasks remain visible in the ledger and should not be deleted or rewritten.

## Run Package

An accepted Phase 2 run package must include the Phase 1 files plus these committed artifacts:

```text
artifacts/committed/research-task/source_claims.json
artifacts/committed/research-task/evidence_graph.json
artifacts/committed/research-task/lead_synthesis/research_synthesis.json
artifacts/committed/idea-task/hypothesis_registry.json
artifacts/committed/idea-task/mechanism_designs.json
artifacts/committed/idea-task/lead_synthesis/idea_synthesis.json
```

The package must also include registry and audit records for these artifacts:

```text
artifact_registry.json
task_ledger.jsonl
checker_results.jsonl
protocols.jsonl
run_state.json
final_report.md
```

`run_state.json` should use `current_phase` `phase2` for the Phase 2 workflow and include accepted handoff artifact IDs in `accepted_handoffs`.

## Testing Strategy

Phase 2 should be implemented with focused tests before implementation code.

Schema tests:

- `SourceClaim` rejects missing required fields.
- `EvidenceRecord` rejects unsupported trust levels.
- `EvidenceGraph` rejects edges that reference missing nodes.
- `EvidenceGraph` rejects source claims marked `verified` when the graph lacks a moderate or strong support edge for that claim.
- `Hypothesis` rejects unsupported source and status values.
- `LeadSynthesisArtifact` preserves rejected claims, low-confidence findings, and checker required actions.

Artifact tests:

- `ArtifactStore.stage_json()` accepts safe nested filenames such as `lead_synthesis/research_synthesis.json`.
- Path traversal remains rejected for nested artifact names.
- Committed nested artifacts are registered, hash-checked, and readable through committed paths only.

Kernel tests:

- Accepted Phase 2 happy path produces all ResearchLead and IdeaLead artifacts.
- IdeaLead dispatch is blocked when research synthesis is missing.
- IdeaLead dispatch is blocked when research synthesis is not accepted.
- IdeaLead dispatch is blocked when it tries to consume raw ResearchLead output where synthesis is required.
- Lead Synthesis Gate blocks paper-derived claims marked `verified` when `evidence_graph.json` lacks a moderate or strong support edge for that claim or includes a disputed edge for that claim.
- Lead Synthesis Gate blocks synthesis that drops rejected claims.
- Lead Synthesis Gate blocks synthesis that drops low-confidence findings.
- Lead Synthesis Gate blocks synthesis that drops checker required actions.
- Hypothesis reference checker blocks a hypothesis that references a claim ID absent from accepted ResearchLead `source_claims.json`.
- Hypothesis reference checker blocks a mechanism design that references a missing hypothesis ID.
- Accepted Phase 2 re-run returns cached terminal state only after artifact integrity checks pass.

Verification commands:

```bash
python -m unittest discover -s tests -v
python3 scripts/check_docs.py
```

## Documentation Updates

After implementation, update:

- `README.md` with the Phase 2 runtime summary and test command.
- `docs/implementation/phase-2-single-research-workflow.md` with implemented modules, data flow, gates, and run package shape.
- `docs/roadmap/implementation-plan.md` current status from planned to implemented local baseline.
- `docs/roadmap/phase-gates.md` only if implementation reveals a gate clarification.
- `CHANGELOG.md` and `VERSION` according to `docs/VERSIONING.md`.

## Acceptance Criteria

Phase 2 is complete when:

- A deterministic Phase 2 run accepts ResearchLead and IdeaLead tasks.
- IdeaLead cannot consume raw ResearchLead subordinate output directly.
- Unsupported paper claims remain unverified unless evidence changes their trust level.
- Rejected hypotheses, rejected claims, and low-confidence findings remain visible in synthesis.
- Checker `required_actions` for rejected claims remain visible in synthesis.
- Automatic revision task creation is explicitly deferred.
- Missing synthesis artifacts block downstream dispatch.
- Existing Phase 1 tests still pass.
- Phase 2 integration tests and `scripts/check_docs.py` pass.
