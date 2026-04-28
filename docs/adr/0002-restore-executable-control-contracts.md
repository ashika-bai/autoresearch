# ADR 0002: Restore Executable Control Contracts

Date: 2026-04-28.
Status: accepted.

## Context

The first v2 baseline improved the research model by adding hypothesis-driven exploration, RunController acceptance, Evidence Graphs, AuditLead, and prompt controls. It also removed or blurred several executable contracts from the initial design:

- acceptance criteria were flattened into a single list;
- fan-out and fan-in were not specified;
- L2 handoff artifacts were implied but not defined;
- escalation handling was not migrated into the v2 state machine;
- experiment protocol requirements were mentioned but not represented as a schema;
- the complete L2 and L3 role tree was not visible in one place.

These gaps would make the architecture harder to implement and harder for users to audit.

## Decision

Restore explicit executable contracts in the active v2 architecture.

Changes:

- `AcceptanceCriteria` again has `must`, `should`, and `must_not`.
- `MessageEnvelope` uses structured `AcceptanceCriteria`.
- `BatchEnvelope`, `ParallelismConfig`, and `FanInConfig` define parallel dispatch and fan-in.
- Fan-in strategies include `evidence_weighted_merge`, `conflict_report`, and `adversarial_review`.
- The L2 Handoff Map defines run-package artifacts passed between L2 agents.
- `EscalationEnvelope` defines level-by-level escalation packets.
- The task state machine includes escalation transitions up to user decision.
- `ExperimentProtocol` defines required experiment fields before execution.
- The system role tree shows all L2 and L3 roles.

## Consequences

Benefits:

- Agents can distinguish blocking requirements from advisory requirements.
- Parallel work is auditable and reproducible.
- Cross-L2 data flow is explicit.
- Blocked work preserves context and attempted actions.
- Experiments can be validated against a concrete schema.
- Users and reviewers can inspect the full team topology quickly.

Costs:

- More schema surface area to implement.
- More validation logic in RunController.
- More review packet fields to keep synchronized.

## Alternatives Considered

### Keep v2 concept-level only

Rejected because the project goal is reliable, traceable, and verifiable execution. Conceptual architecture is not enough.

### Add these details later during implementation

Rejected because these contracts shape every runtime component. Deferring them would invite inconsistent implementations.

### Keep flat criteria and rely on Reviewer judgment

Rejected because blocking requirements must be machine-visible before review.
