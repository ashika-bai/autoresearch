# Autoresearch Implementation Plan

Status: Phase 1 and Phase 2 implemented, later phases planned.
Version: 0.7.0.
Date: 2026-04-29.

## Purpose

This plan turns the v2 architecture into an implementation sequence. It prevents the project from treating the minimal closed loop as a disposable demo. Each phase must produce a runnable, testable, and auditable slice of the final architecture.

## Planning Principles

- Build strict subsets of the final architecture, not throwaway prototypes.
- Mock only agent behavior in early phases. Do not mock the RunController kernel, artifact commit protocol, checker contracts, ledger, or acceptance semantics.
- Keep every phase independently runnable and verifiable.
- Add roles, gates, plugins, and runtime features through extension, not replacement of core contracts.
- Prefer deterministic local behavior until the control plane is proven.
- Record failed attempts, uncertainty, and blocked work from the first phase.

## Phase Summary

| Phase | Name | Goal | Primary Proof |
| --- | --- | --- | --- |
| 0 | Contract Freeze | Lock executable schemas and authority boundaries. | Schema review and architecture tests are ready to implement. |
| 1 | Minimal Closed Loop | Prove task submission, artifact commit, checker validation, acceptance, and final-report gating. | Implemented local deterministic run accepts supported claims and rejects unsupported claims. |
| 2 | Single Research Workflow | Add ResearchLead and IdeaLead synthesis over source claims and hypotheses. | Downstream work consumes accepted synthesis instead of raw subordinate output. |
| 3 | Implementation and Validation Chain | Add ImplLead and ValidLead artifacts, protocol handling, and result validation. | Protocol drift and missing baselines block acceptance. |
| 4 | Audit and Publication Gate | Add AuditLead review, provenance audit, shortcut detection, and critical findings. | Final publication blocks on unresolved critical findings. |
| 5 | LLM Agent Adapter | Replace selected mock agents with LLM-backed agents while preserving submission contracts. | LLM output cannot bypass schemas, checkers, artifacts, or review. |
| 6 | Operational Runtime | Add leases, idempotency, recovery, external jobs, and read-only diagnostics. | Interrupted runs recover without corrupting state or replaying unsafe work. |
| 7 | Production Governance | Add hosted Git protections, CI, release workflow, and long-run audit exports. | Protected changes require review and release artifacts are reproducible. |

## Phase 0: Contract Freeze

### Scope

Phase 0 freezes the contracts that all later phases depend on:

- `MessageEnvelope`
- `AcceptanceCriteria`
- `TaskEvent`
- `TaskResult`
- `Artifact`
- `ArtifactCommitProtocol`
- `PluginSpec`
- `PluginDecision`
- `CheckerSpec`
- `CheckerInput`
- `CheckerResult`
- `RunState`
- `CriticalFinding`

### Required Documents

- `docs/architecture/v2.md`
- `docs/architecture/reliability-model.md`
- `docs/architecture/prompt-strategy.md`
- `docs/architecture/git-permissions.md`
- `docs/roadmap/phase-gates.md`
- `docs/mvp/minimal-closed-loop.md`

### Exit Criteria

- All required schemas have named fields and ownership.
- Agent-authored results cannot contain authoritative checker results.
- Plugin decisions cannot mutate run state directly.
- Documentation check passes.
- The architecture tests in the reliability model identify the first integration tests to implement.

## Phase 1: Minimal Closed Loop

### Scope

Phase 1 implements a local deterministic run using one mock agent, one deterministic checker, one task, one committed artifact, and one final report.

### Included

- RunController kernel state transitions for one task.
- `task_ledger.jsonl` append-only event and result records.
- `artifact_registry.json`.
- staging to committed artifact flow.
- `plugin_registry.json`.
- `checker_registry.json`.
- `checker_results.jsonl`.
- deterministic checker execution.
- acceptance or rejection based on schema, artifact, checker, and evidence gates.
- final report generation from accepted claims only.

### Excluded

- Real LLM agents.
- Parallel batches.
- External jobs.
- Lease expiry and reassignment.
- Budget exhaustion.
- User gate waivers.
- Hosted Git enforcement.

### Exit Criteria

- A supported claim with evidence reaches `ACCEPTED`.
- An unsupported claim is blocked before final report publication.
- A blocking checker finding prevents `ACCEPTED`.
- A checker execution failure follows its registered failure policy.
- A staged artifact is never visible to downstream readers.
- The final report cites only accepted claims with evidence references.

### Current Status

Phase 1 is implemented as a local deterministic baseline. The implementation includes schema gates, registry gates, artifact commit and read gates, checker result validation, kernel evidence re-verification, terminal-state idempotency, and existing-run integrity checks. See `docs/implementation/phase-1-closed-loop.md` for module boundaries and runtime communication details.

## Phase 2: Single Research Workflow

### Scope

Phase 2 adds a simplified research path:

```text
ResearchLead -> IdeaLead -> lead_synthesis
```

Mock agents still produce deterministic outputs, but they now create source claims, evidence records, hypotheses, and synthesis artifacts.

Phase 2 does not automatically create revision tasks. It must preserve rejected claims, checker `required_actions`, and low-confidence findings so a later revision loop can create new attempts without reconstructing context from prose.

### Current Status

Phase 2 is implemented as a deterministic local ResearchLead to IdeaLead workflow. It preserves accepted synthesis handoffs, rejected claims, low-confidence findings, and checker required actions. Automatic revision task creation remains deferred.

### Included

- `source_claims.json`
- `evidence_graph.json`
- `hypothesis_registry.json`
- `mechanism_designs.json`
- `lead_synthesis/research_synthesis.json`
- `lead_synthesis/idea_synthesis.json`
- Handoff Gate for ResearchLead to IdeaLead.
- Lead Synthesis Gate for downstream consumption.

### Exit Criteria

- IdeaLead cannot consume raw ResearchLead subordinate output directly.
- Unsupported paper claims remain unverified until evidence changes their trust level.
- Rejected hypotheses and low-confidence findings remain visible in synthesis.
- Checker `required_actions` for rejected claims remain visible in synthesis.
- Automatic revision task creation is explicitly deferred.
- A missing synthesis artifact blocks downstream dispatch.

## Phase 3: Implementation and Validation Chain

### Scope

Phase 3 adds implementation and validation artifacts:

```text
IdeaLead synthesis -> ImplLead -> ValidLead
```

### Included

- `implementation_plan.md`
- `code_artifacts.json`
- `experiment_protocol.md`
- `experiment_results.json`
- `reproduction_report.json` when a baseline or external method is claimed.
- Protocol Gate.
- Artifact Gate for code and result artifacts.
- Checker coverage for missing baselines, missing seeds, missing data hash, and protocol drift.

### Exit Criteria

- Experiments cannot run without a protocol hash, dataset hash, seeds, baseline list, dependency lock, and code commit reference.
- Protocol drift creates a blocking finding.
- Missing reproduction evidence changes trust or blocks baseline-dependent claims.
- Validation output cannot overwrite implementation artifacts under review.

## Phase 4: Audit and Publication Gate

### Scope

Phase 4 adds independent audit and publication control:

```text
ValidLead synthesis -> AuditLead -> Mentor final report
```

### Included

- `reviewer_report.md`
- `critical_findings.json`
- `lead_synthesis/audit_synthesis.json`
- Reviewer Gate.
- Evidence Gate.
- Shortcut Gate.
- final publication decision.

### Exit Criteria

- Every final claim traces to evidence and committed artifacts.
- Critical findings block publication.
- Reviewer cannot edit artifacts being reviewed.
- Shortcut findings for hardcoding, cherry-picking, missing baselines, and unsupported claims are visible in review packets.

## Phase 5: LLM Agent Adapter

### Scope

Phase 5 introduces real LLM-backed agents behind the same role and artifact contracts used by deterministic mock agents.

### Included

- Agent adapter interface.
- Prompt version recording.
- model invocation metadata.
- output parsing into existing schemas.
- deterministic replay fixtures for accepted runs.
- fallback from invalid LLM output to `LOW_CONFIDENCE`, `BLOCKED`, or `NEED_CLARIFY`.

### Exit Criteria

- Invalid LLM output fails schema validation.
- LLM agents cannot mark their own work accepted.
- LLM agents cannot emit authoritative checker results.
- A deterministic replay can reproduce control-plane decisions from recorded artifacts.

## Phase 6: Operational Runtime

### Scope

Phase 6 adds runtime reliability for long-running work.

### Included

- `TaskLease`
- `IdempotencyKey`
- `RuntimeFailureRecord`
- `ExternalJobRecord`
- `OperatorAction`
- `RecoveryReport`
- `autoresearch verify-run`
- external job resume and cancel records.

### Exit Criteria

- RunController restart does not mark active agents as failed.
- Expired leases pause dependent dispatch until recovery inspection completes.
- Retrying a task with changed inputs creates a new attempt.
- External job recovery uses recorded `resume_command`.
- `verify-run` performs no state mutation.

## Phase 7: Production Governance

### Scope

Phase 7 hardens repository and release governance.

### Included

- hosted branch protection for `main` and `release/*`.
- CODEOWNERS enforcement.
- CI documentation checks.
- architecture test suite in CI.
- signed release tags when supported.
- run export packaging.

### Exit Criteria

- Protected docs, schemas, prompts, checkers, and CI changes require owner review.
- Implementers cannot merge their own work.
- Documentation and architecture tests pass before protected merge.
- Release artifacts include version, changelog entry, review status, and run package export.

## Dependency Order

Phase 0 must complete before every implementation phase.
Phase 1 must complete before phases 2 through 6.
Phase 2 and Phase 3 can proceed only after Phase 1 proves the control plane.
Phase 4 depends on Phase 2 and Phase 3 artifacts.
Phase 5 depends on Phase 1 contracts and may start after Phase 2 if LLM research agents are needed early.
Phase 6 depends on Phase 1 and can be developed in parallel with Phases 2 through 4 after the kernel interfaces are stable.
Phase 7 depends on documentation and test artifacts from all earlier phases.

## Non-Negotiable Constraints

- Do not create a prototype path that bypasses the kernel.
- Do not read staged artifacts downstream.
- Do not store checker results as free-form dictionaries.
- Do not allow agents to emit authoritative checker results.
- Do not publish final claims without evidence references.
- Do not treat paper claims as facts before verification.
- Do not make `verify-run` mutate state.

## Versioning Rule

Roadmap-only clarifications use patch versions. Changes to schemas, gates, roles, authority boundaries, or reliability checks use minor versions and require an ADR.
