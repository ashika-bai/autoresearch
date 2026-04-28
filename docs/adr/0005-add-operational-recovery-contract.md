# ADR 0005: Add Operational Recovery Contract

Date: 2026-04-28.
Status: accepted.

## Context

Version 0.4.0 added governance for budgets, role-specific artifacts, and user gate waivers. The architecture still needed a concrete operational recovery contract. Without it, a runtime implementation could:

- treat a RunController restart as agent failure and rerun work incorrectly;
- reconstruct external job resume commands from current context instead of using submission-time facts;
- diagnose run health through commands that accidentally mutate state;
- expose partially written artifacts to downstream phases;
- retry tasks without a stable idempotency key.

## Decision

Add Operational Recovery Contract to the active architecture.

The contract introduces:

- `RuntimeFailureRecord` to distinguish RunController, agent, external job, and artifact commit failures.
- `TaskLease` for active task liveness and heartbeat expiry.
- `IdempotencyKey` for safe retries.
- `ArtifactCommitProtocol` for staging, validation, commit, and abort.
- `ExternalJobRecord` with submission-time `command`, `resume_command`, `cancel_command`, working directory, environment artifact, inputs, and expected outputs.
- `OperatorAction` for auditable operator commands.
- `RecoveryReport` and read-only `autoresearch verify-run`.

## Consequences

Benefits:

- RunController restarts no longer imply agent failure.
- External job recovery uses recorded facts rather than reconstructed guesses.
- Operators can diagnose run health without changing run state.
- Downstream phases cannot consume partial artifacts.
- Retries are safer and auditable.

Costs:

- Runtime implementation must maintain leases, job records, operator logs, and artifact commit records.
- Recovery logic becomes a first-class subsystem rather than a small startup hook.
- More failure-injection tests are required before trusting long-running runs.

## Alternatives Considered

### Infer failure type from current task status

Rejected because task status alone cannot distinguish controller downtime from agent failure.

### Rebuild resume commands during recovery

Rejected because environment variables, working directories, code revisions, and data versions may have changed.

### Make verify-run auto-repair problems

Rejected because diagnostics and repair need separate authority. `verify-run` must be read-only so it is safe for users and operators to run at any time.
