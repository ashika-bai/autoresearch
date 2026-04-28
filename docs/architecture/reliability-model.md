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
| Batch Gate | RunController | Missing fan-in strategy, timeout, or failure policy. |
| Artifact Gate | RunController | Missing artifact, mutable artifact, or hash mismatch. |
| Evidence Gate | ProvenanceAuditor | Final claim without evidence reference. |
| Protocol Gate | ValidLead | Experiment run without pre-registered protocol. |
| Handoff Gate | RunController | Downstream L2 starts without accepted upstream handoff artifacts. |
| Escalation Gate | Mentor or RunController | Escalation without attempted actions, partial artifacts, options, and recommendation. |
| Shortcut Gate | ShortcutDetector | Hardcoding, cherry-picking, or protocol drift. |
| Reviewer Gate | Reviewer | Unsupported conclusion or failed acceptance criteria. |
| User Gate | Mentor | High-cost experiment, high-risk decision, or final publication. |

## Architecture Tests

These tests define expected control-plane behavior. They should become executable integration tests when the runtime exists.

| Test | Expected Result |
| --- | --- |
| Task has only flat criteria without blocking/advisory distinction. | Schema Gate rejects the task. |
| Batch request omits `FanInConfig` or timeout policy. | Batch Gate rejects dispatch. |
| IdeaLead starts without accepted `evidence_graph.json` or `source_claims.json`. | Handoff Gate blocks the task. |
| L2 escalation omits attempted actions or options. | Escalation Gate rejects the escalation packet. |
| Experiment protocol omits dataset hash, baselines, seeds, or protocol hash. | Protocol Gate rejects experiment execution. |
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
3. Required artifacts exist and have hashes.
4. The output lists claims, evidence, assumptions, uncertainty, failed attempts, and shortcut risks.
5. Required checkers pass or create explicit waivers.
6. Reviewer has no unresolved critical finding.
7. The user has approved required gates.

Waivers must be recorded in the decision log with owner, reason, scope, and expiration condition.
