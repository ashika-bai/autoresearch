# Phase Gates

Status: active planning baseline.
Version: 0.7.0.
Date: 2026-04-29.

## Purpose

Phase gates define when an implementation phase can start, when it can finish, and what evidence must exist before downstream work depends on it.

## Global Gate Rules

- A phase cannot complete unless its artifacts are committed, hashed, and listed in the relevant registry.
- A phase cannot complete with unresolved blocking or critical checker findings.
- A phase cannot complete if a required plugin is missing, disabled, or schema-invalid.
- A phase cannot hand off raw subordinate output where accepted synthesis is required.
- A phase cannot publish user-facing claims without evidence references.
- Waivers may reduce user attention requirements only where the architecture marks the gate as waivable.

## Phase Gate Table

| Phase | Entry Conditions | Exit Evidence | Blocks On |
| --- | --- | --- | --- |
| 0 Contract Freeze | v2 architecture accepted. | Required schema list, roadmap docs, passing docs check. | Missing schema ownership, missing checker contract, missing plugin boundary. |
| 1 Minimal Closed Loop | Phase 0 complete. | Deterministic run package with accepted and rejected task cases. | Kernel bypass, staged artifact reads, missing checker registry, unsupported final claim. |
| 2 Single Research Workflow | Phase 1 complete. | Source claims, evidence graph, hypothesis registry, lead synthesis artifacts. | Raw L3 consumption, unverified paper claims treated as facts, missing synthesis. |
| 3 Implementation and Validation Chain | Phase 1 complete and Phase 2 synthesis available for validation scenarios. | Implementation plan, code artifact refs, experiment protocol, result artifact. | Missing protocol hash, missing data hash, missing baselines, protocol drift. |
| 4 Audit and Publication Gate | Phase 2 and Phase 3 outputs available. | Reviewer report, critical findings, audit synthesis, publication decision. | Unresolved critical finding, missing evidence chain, reviewer self-edit. |
| 5 LLM Agent Adapter | Phase 1 complete and schemas stable. | LLM adapter records, prompt versions, parsed task results, replay fixtures. | Invalid schema output, agent self-approval, hidden prompt version. |
| 6 Operational Runtime | Phase 1 complete and kernel interfaces stable. | Lease records, idempotency keys, runtime failure records, external job records, recovery reports. | Unsafe retry, missing resume command, mutating verify-run. |
| 7 Production Governance | Prior phase artifacts available for hosted enforcement. | Protected branches, CODEOWNERS enforcement, CI checks, release workflow. | Direct protected pushes, missing owner review, failing architecture tests. |

## Phase 0 Gate

Entry evidence:

- `docs/architecture/v2.md` identifies the active architecture version.
- `docs/adr/` records architecture-significant decisions.

Exit evidence:

- `scripts/check_docs.py` passes.
- `docs/roadmap/implementation-plan.md` exists.
- `docs/roadmap/phase-gates.md` exists.
- `docs/mvp/minimal-closed-loop.md` exists.

Blocking failures:

- Any required schema is unnamed or ownerless.
- Checker results can be agent-authored.
- Plugin decisions can mutate run state directly.

## Phase 1 Gate

Entry evidence:

- Phase 0 exit evidence is present.
- The minimal closed-loop design identifies included and excluded runtime features.

Exit evidence:

- A run package contains `run_state.json`, `run_manifest.md`, `plugin_registry.json`, `checker_registry.json`, `task_ledger.jsonl`, `checker_results.jsonl`, `artifact_registry.json`, and `final_report.md`.
- At least one accepted task and one rejected task are represented in the ledger.
- Final report references only accepted claims with evidence.

Blocking failures:

- A task moves to `ACCEPTED` without a valid `CheckerResult`.
- A final report cites an unsupported claim.
- Downstream code reads from staging.
- A mock agent updates run state directly.

## Phase 2 Gate

Entry evidence:

- Phase 1 exit evidence is present.

Exit evidence:

- `source_claims.json` separates source claims from verified facts.
- `evidence_graph.json` records trust levels.
- `hypothesis_registry.json` records proposed, rejected, and low-confidence hypotheses.
- Checker `required_actions` for rejected claims are preserved in accepted synthesis.
- `lead_synthesis/research_synthesis.json` and `lead_synthesis/idea_synthesis.json` are accepted.

Blocking failures:

- IdeaLead consumes raw ResearchLead subordinate output.
- A paper-derived claim is treated as verified without evidence.
- Rejected or low-confidence hypotheses disappear from synthesis.
- Checker `required_actions` for rejected claims disappear from synthesis.

## Phase 3 Gate

Entry evidence:

- Phase 1 exit evidence is present.
- Phase 2 synthesis exists for any hypothesis being implemented.

Exit evidence:

- `implementation_plan.md` lists implementation scope and verification criteria.
- `code_artifacts.json` records code references and dependency locks.
- `experiment_protocol.md` records protocol hash, dataset hash, seeds, baselines, metrics, and code commit.
- `experiment_results.json` records metrics and failed runs.

Blocking failures:

- Experiment execution starts without an accepted protocol.
- Protocol fields change after registration without a protocol-change record.
- Baseline-dependent claims lack reproduction evidence.

## Phase 4 Gate

Entry evidence:

- Accepted validation synthesis exists.

Exit evidence:

- `reviewer_report.md` covers claims, evidence, criteria, protocols, and conclusions.
- `critical_findings.json` lists unresolved and resolved critical findings.
- `lead_synthesis/audit_synthesis.json` is accepted.
- `final_report.md` lists evidence, uncertainty, failed attempts, and reliability status.

Blocking failures:

- Any critical finding remains unresolved.
- Reviewer marks pass without evidence references.
- AuditLead edits artifacts it reviews.

## Phase 5 Gate

Entry evidence:

- Phase 1 control-plane contracts are stable.

Exit evidence:

- LLM adapter records prompt version, model identity, input artifact references, and parsed output.
- Invalid model output creates a schema rejection or low-confidence result.
- Replay fixtures reproduce control-plane decisions.

Blocking failures:

- LLM output bypasses schema validation.
- LLM output is accepted without checker and reviewer paths.
- Prompt versions are missing from LLM checker or agent records.

## Phase 6 Gate

Entry evidence:

- Kernel transition and ledger interfaces are stable.

Exit evidence:

- Active tasks have `TaskLease` records.
- Retries use `IdempotencyKey`.
- Recovery writes `RuntimeFailureRecord`.
- External jobs record submit, resume, cancel, working directory, environment, inputs, and expected outputs.
- `verify-run` emits `RecoveryReport` without mutation.

Blocking failures:

- Controller restart is interpreted as agent failure without evidence.
- Retry overwrites a prior attempt after input hashes change.
- External job recovery reconstructs resume commands from current context.
- Diagnostics mutate run state.

## Phase 7 Gate

Entry evidence:

- Governance docs and checks are stable enough for hosted enforcement.

Exit evidence:

- Protected branches reject direct pushes.
- CODEOWNERS require review on protected paths.
- CI runs documentation and architecture tests.
- Release process records version, changelog, and approval.

Blocking failures:

- Protected path change merges without owner review.
- Implementer merges their own work.
- Release lacks review status or version trace.
