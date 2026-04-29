# ADR 0006: Add Kernel Plugin Boundary and Checker Contract

Date: 2026-04-28.
Status: accepted.

## Context

Version 0.5.0 added operational recovery, but two implementation risks remained in the active architecture.

First, the RunController owned too many responsibilities. It was the authority for state transitions, routing, artifacts, budgets, leases, idempotency, external jobs, checker validation, review gates, recovery, and publication eligibility. That made the architecture vulnerable to a single large control object during implementation.

Second, checker output was represented as `checker_results: list[dict]` inside `TaskResult`. That contradicted the architecture's own reliability model. A free-form dictionary cannot enforce checker contracts, and an agent-authored checker result creates a self-approval path.

## Decision

Split the RunController into a narrow non-LLM kernel plus registered control plugins.

The kernel owns:

- typed message routing;
- state transition authority;
- task ledger append and reconciliation;
- artifact registry updates and committed-artifact visibility;
- plugin hook execution;
- state snapshots and recovery coordination.

Plugins own policy-specific logic, including checker execution, budget governance, lease expiry policy, external job handling, review gates, shortcut detection, provenance checks, and publication policy. Plugins return typed `PluginDecision` records. They cannot mutate run state directly.

Add an executable checker contract:

- `CheckerSpec` defines registered checker identity, type, applicability, schema versions, required status, timeout, retry policy, and execution-failure policy.
- `CheckerInput` defines the task, artifacts, claims, evidence, acceptance criteria, protocol, and source events passed to a checker.
- `CheckerResult` defines execution status separately from finding status, severity, failure policy, affected claims, evidence, artifacts, findings, required actions, and reviewer requirement.

Remove authoritative checker results from agent-authored `TaskResult`. Checkers write `CheckerResult` records to `checker_results.jsonl` after task submission or before publication. `MessageEnvelope.checker_ids` must resolve through `checker_registry.json`.

## Consequences

Benefits:

- RunController implementation can stay small and testable.
- Policy logic can evolve as plugins without weakening the kernel boundary.
- Checker results become schema-valid, auditable, and independent from agent submissions.
- Checker execution failures can be handled differently from actual checker findings.
- The MVP can run all plugins in one process while preserving the long-term authority boundary.

Costs:

- Runtime implementations need a plugin registry and hook runner before full gate enforcement.
- Checker authors must define explicit schemas and failure policies.
- Review packets and tests must surface plugin and checker status.

## Alternatives Considered

### Keep all policy inside RunController

Rejected because it would turn the control plane into a single broad implementation object and make isolated testing harder.

### Keep checker results inside TaskResult

Rejected because agents should not emit authoritative validation records for their own work.

### Use free-form checker output until runtime implementation

Rejected because checker contracts affect acceptance semantics and must be defined before the first runtime prototype.
