# ADR 0003: Add Routed Feedback and Lead Synthesis

Date: 2026-04-28.
Status: accepted.

## Context

Version 0.2.0 restored executable control contracts for acceptance criteria, batch execution, L2 handoffs, escalation, and experiment protocols. It still left three execution gaps:

- failed experiments could loop back conceptually, but loopback requests had no artifact or schema;
- L2 agents had no structured path for peer feedback, such as feasibility feedback from ImplLead to IdeaLead;
- RunController resume depended on replaying `task_ledger.jsonl` from the beginning.

The system also needed an explicit path for L3 agents to report progress, partial results, and issues to their owning L2, and for L2 managers to turn subordinate output into accepted downstream handoffs.

## Decision

Add three control contracts:

- `TaskEvent` for L3-to-L2 progress, issue, partial-result, and low-confidence reporting through RunController.
- `LeadSynthesisArtifact` for L2 managers to synthesize subordinate outputs before downstream L2 consumption.
- `RoutedSignal` for cross-L2 feedback, loopback, revision requests, and authority-boundary escalation through RunController.

Add run-package files:

- `run_state.json` for fast RunController resume;
- `routed_signals.jsonl` for routed feedback audit history;
- `lead_synthesis/` for accepted L2 synthesis artifacts;
- `feedback/` for feasibility feedback, falsification reports, and revision requests.

## Consequences

Benefits:

- L3 completion status and problems are visible to the owning L2 without direct cross-role messaging.
- Downstream phases consume L2 synthesis instead of raw L3 output.
- Failed experiments and infeasible hypotheses can route back upstream without making Mentor an execution router.
- RunController can resume quickly while preserving ledger-based auditability.

Costs:

- More state transitions and artifacts to validate.
- L2 managers must produce synthesis artifacts before downstream dispatch.
- Runtime implementations need routing rules for target-lead selection and blocking signals.

## Alternatives Considered

### Let L2 agents communicate directly

Rejected because it creates a third communication path outside RunController and Run Package governance.

### Route all L2 feedback through Mentor

Rejected because Mentor should remain user-facing and strategic, not an execution router.

### Use only EscalationEnvelope for all feedback

Rejected because routine feedback and loopback requests are not always authority-boundary escalations. `RoutedSignal` handles ordinary structured routing, while `EscalationEnvelope` remains for unresolved or human-authority decisions.
