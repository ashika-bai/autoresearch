# ADR 0004: Add Budget State, Role Artifacts, and User Gate Waivers

Date: 2026-04-28.
Status: accepted.

## Context

Version 0.3.0 added routed feedback, lead synthesis, and run-state checkpoints. Three governance gaps remained:

- budget exhaustion was represented only as a budget field, not as a control-plane state;
- Skeptic and Reproducer had important reliability responsibilities but no explicit handoff artifacts;
- user review gates were defined as if every gate always required active user attention, without a policy for intentional user waiver.

These gaps affect reliability, user trust, and operational control.

## Decision

Add explicit governance contracts:

- `BudgetState`, `BUDGET_EXHAUSTED`, `budget_state.json`, and budget-related state transitions.
- `SkepticReport` written to `skeptic_report.json`.
- `ReproductionReport` written to `reproduction_report.json`.
- `UserGateWaiver` written to `waivers.jsonl` and decision log.

Rules:

- RunController, not an LLM agent, determines budget exhaustion.
- Budget exhaustion blocks dependent dispatch until the user increases budget, reduces scope, or terminates.
- Skeptic and Reproducer outputs must be explicit artifacts when their roles affect downstream claims.
- Users may waive intermediate attention gates, but cannot waive schema, artifact, evidence, budget accounting, protocol, or Reviewer checks.
- Critical finding gates and final publication gates are non-waivable by default.

## Consequences

Benefits:

- Resource exhaustion becomes auditable and recoverable.
- Hypothesis attacks and reproduction attempts are visible to implementers, validators, reviewers, and users.
- Users can reduce interaction overhead while final reports still disclose reliability impact.

Costs:

- More artifacts in each run package.
- RunController needs budget accounting and waiver policy checks.
- Reviewer must inspect role-specific reports when they affect final claims.

## Alternatives Considered

### Treat budget exhaustion as BLOCKED

Rejected because budget exhaustion is a control-plane boundary, not an agent-discovered external blocker.

### Keep Skeptic and Reproducer output inside lead synthesis

Rejected because their outputs are high-value reliability evidence and need direct artifact references.

### Make every user gate hard-blocking

Rejected because users should be able to manage attention. Waivers preserve auditability without pretending review occurred.
