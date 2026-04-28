# Reliability Model

## Reliability Claim

Autoresearch is reliable only when its outputs are auditable. A final claim is publishable when it has traceable evidence, immutable artifacts, passing checks, no unresolved critical findings, and user-visible uncertainty.

## Threat Model

The architecture assumes agents may:

- invent unsupported claims;
- summarize papers incorrectly;
- treat paper claims as facts;
- omit failed attempts;
- choose weak baselines;
- modify experiment protocols after seeing results;
- hardcode outputs or tests;
- under-report uncertainty;
- approve their own work;
- modify prompts, schemas, or CI to reduce scrutiny.

## Reliability Gates

| Gate | Owner | Blocks On |
| --- | --- | --- |
| Schema Gate | RunController | Invalid message schema or missing required fields. |
| Acceptance Criteria Gate | RunController | Failed `must` or violated `must_not` criteria. |
| Task Event Gate | RunController | Missing progress, issue, partial-result, or low-confidence event records. |
| Lead Synthesis Gate | RunController and AuditLead | Downstream phase tries to consume raw L3 output instead of accepted lead synthesis. |
| Routed Signal Gate | RunController | Cross-L2 feedback bypasses `RoutedSignal` or lacks target, evidence, artifact, and requested action. |
| Budget Gate | RunController | Budget reaches warning or exhausted state without recorded decision. |
| Batch Gate | RunController | Missing fan-in strategy, timeout, or failure policy. |
| Artifact Gate | RunController | Missing artifact, mutable artifact, or hash mismatch. |
| Evidence Gate | ProvenanceAuditor | Final claim without evidence reference. |
| Protocol Gate | ValidLead | Experiment run without pre-registered protocol. |
| Handoff Gate | RunController | Downstream L2 starts without accepted upstream handoff artifacts. |
| Escalation Gate | Mentor or RunController | Escalation without attempted actions, partial artifacts, options, and recommendation. |
| Run Resume Gate | RunController | `run_state.json` cannot be reconciled with `task_ledger.jsonl`. |
| Runtime Failure Gate | RunController | Recovery mutates state without a `RuntimeFailureRecord`. |
| Task Lease Gate | RunController | Active task lacks a valid `TaskLease` or has an expired lease without recovery decision. |
| Idempotency Gate | RunController | Retry reuses a task id with changed inputs or schema version. |
| Artifact Commit Gate | RunController | Downstream reads from staging or hash validation is missing. |
| External Job Gate | RunController | External job lacks submission-time `resume_command`, environment artifact, or expected outputs. |
| Verify Run Gate | Operator | `verify-run` performs any state mutation. |
| Role Artifact Gate | RunController and AuditLead | Skeptic or Reproducer output is hidden inside synthesis without explicit report artifact. |
| User Waiver Gate | Mentor and RunController | User skips a review gate without recorded waiver and reliability impact. |
| Shortcut Gate | ShortcutDetector | Hardcoding, cherry-picking, or protocol drift. |
| Reviewer Gate | Reviewer | Unsupported conclusion or failed acceptance criteria. |
| User Gate | Mentor | High-cost experiment, high-risk decision, or final publication. |

## Architecture Tests

These tests define expected control-plane behavior. They should become executable integration tests when the runtime exists.

| Test | Expected Result |
| --- | --- |
| Task has only flat criteria without blocking/advisory distinction. | Schema Gate rejects the task. |
| L3 agent reports a blocking issue outside `TaskEvent` or `TaskResult`. | Task Event Gate rejects the update. |
| Downstream L2 reads a raw subordinate output from an upstream L2. | Lead Synthesis Gate blocks dispatch. |
| ImplLead sends feasibility feedback directly to IdeaLead. | Routed Signal Gate rejects the feedback. |
| ValidLead requests hypothesis revision without `RoutedSignal` and loopback artifact. | Routed Signal Gate blocks the revision task. |
| Experimenter heartbeat shows budget exhaustion. | Budget Gate moves task to `BUDGET_EXHAUSTED` and blocks dependent dispatch. |
| IdeaLead handoff omits `skeptic_report.json`. | Role Artifact Gate blocks handoff to ImplLead for hypothesis implementation. |
| ImplLead handoff omits `reproduction_report.json` when an external baseline is claimed. | Role Artifact Gate blocks ValidLead baseline evaluation. |
| User says to skip a review gate without a waiver record. | User Waiver Gate blocks continuation until Mentor records the waiver or user reviews the packet. |
| Batch request omits `FanInConfig` or timeout policy. | Batch Gate rejects dispatch. |
| IdeaLead starts without accepted `evidence_graph.json` or `source_claims.json`. | Handoff Gate blocks the task. |
| L2 escalation omits attempted actions or options. | Escalation Gate rejects the escalation packet. |
| Experiment protocol omits dataset hash, baselines, seeds, or protocol hash. | Protocol Gate rejects experiment execution. |
| RunController restarts and `run_state.json` disagrees with the ledger offset. | Run Resume Gate requires ledger replay before dispatch. |
| RunController restarts while agents still hold unexpired leases. | Runtime Failure Gate records controller restart without marking agents failed. |
| Agent lease expires without partial artifact or external job inspection. | Task Lease Gate blocks retry or reassignment. |
| Task retry uses the same idempotency key after input artifact hash changes. | Idempotency Gate creates a new attempt or rejects retry. |
| Artifact exists in staging and downstream tries to read it. | Artifact Commit Gate blocks downstream dispatch. |
| External job recovery tries to reconstruct a resume command from current context. | External Job Gate blocks automatic recovery. |
| `verify-run` attempts to rewrite run state or resolve findings. | Verify Run Gate fails the command. |
| Agent submits a final claim without evidence. | RunController rejects the task. |
| Analyst cites a source not in Artifact Registry. | ProvenanceAuditor rejects the claim. |
| Experimenter changes a protocol parameter after protocol hash is registered. | Reviewer creates a critical finding. |
| Coder hardcodes a metric or fixture-specific path. | ShortcutDetector blocks acceptance. |
| Mentor tries to publish a final report with unresolved critical findings. | RunController blocks publication. |
| Reviewer marks PASS without evidence references. | AuditLead rejects the review. |
| Prompt or schema change lacks owner review. | Git protection blocks merge. |

## Reliability Matrix

| Requirement | Mechanism | Evidence |
| --- | --- | --- |
| Prioritized criteria | `AcceptanceCriteria` | Task envelope with `must`, `should`, and `must_not`. |
| Subagent visibility | `TaskEvent` | `task_ledger.jsonl` event stream. |
| Managerial synthesis | `LeadSynthesisArtifact` | `lead_synthesis/{lead}_synthesis.json`. |
| Routed feedback | `RoutedSignal` | `routed_signals.jsonl` and feedback artifacts. |
| Fast resume with audit truth | `RunState` plus ledger | `run_state.json` reconciled to `task_ledger.jsonl`. |
| Runtime failure attribution | `RuntimeFailureRecord` | Failure record distinguishing RunController, agent, external job, and artifact failures. |
| Task liveness | `TaskLease` | Lease records tied to heartbeat events. |
| Retry safety | `IdempotencyKey` | Key derived from task id, input artifact hashes, and schema version. |
| Atomic artifacts | `ArtifactCommitProtocol` | staging, validation, commit, and abort records. |
| External job recovery | `ExternalJobRecord` | `external_jobs.jsonl` with recorded `resume_command`. |
| Read-only diagnostics | `verify-run` and `RecoveryReport` | Recovery report without state mutation. |
| Budget governance | `BudgetState` | `budget_state.json`, TaskEvent usage reports, and user decisions. |
| Hypothesis challenge traceability | `SkepticReport` | `skeptic_report.json`. |
| Reproduction traceability | `ReproductionReport` | `reproduction_report.json`. |
| User attention governance | `UserGateWaiver` | `waivers.jsonl`, decision log, and final reliability label. |
| Controlled parallelism | `BatchEnvelope` | Batch ledger entry with fan-out, fan-in, timeout, and failure policy. |
| Cross-L2 traceability | L2 Handoff Map | Accepted run-package artifacts. |
| Escalation traceability | `EscalationEnvelope` | Attempted actions, partial artifacts, options, and recommendation. |
| Traceable claims | Evidence Graph | `evidence_graph.json` and artifact hashes. |
| Verifiable experiments | Pre-registered protocol | `experiment_protocol.md` and run logs. |
| Agent accountability | Task ledger | `task_ledger.jsonl`. |
| Reviewability | User review packets | Gate-specific packet markdown. |
| Anti-shortcut behavior | Prompt rules plus checkers | `shortcut_risks`, checker results, Reviewer report. |
| Reproducibility | Artifact Registry | code commit, data hash, dependency lock, seed list. |
| Governance | Git permissions | CODEOWNERS, protected branches, signed commits. |

## Acceptance Rules

An output can be accepted only when:

1. The message schema is valid.
2. `AcceptanceCriteria.must` passes and `AcceptanceCriteria.must_not` is not violated.
3. Required TaskEvents and TaskResults are recorded in the ledger.
4. Downstream work consumes accepted lead synthesis artifacts, not raw subordinate output.
5. Cross-L2 feedback uses RoutedSignal and accepted feedback artifacts.
6. Budget state is within limit, explicitly reduced in scope, or covered by a recorded user decision.
7. Runtime failures have records that distinguish controller, agent, external job, and artifact failures.
8. Active tasks have leases, and retries use valid idempotency keys.
9. Required artifacts are committed atomically and have hashes.
10. External jobs have submission-time `resume_command` and environment artifacts before automatic resume.
11. Role-specific challenge and reproduction artifacts exist when their roles affect downstream claims.
12. The output lists claims, evidence, assumptions, uncertainty, failed attempts, and shortcut risks.
13. Required checkers pass or create explicit waivers.
14. Reviewer has no unresolved critical finding.
15. The user has approved required gates or recorded allowed waivers.

Waivers must be recorded in the decision log with owner, reason, scope, and expiration condition.
