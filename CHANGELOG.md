# Changelog

## 0.3.0 - 2026-04-28

- Add `TaskEvent` for L3 progress, partial results, issue reporting, and low-confidence updates to owning L2 managers.
- Add `LeadSynthesisArtifact` so downstream L2 agents consume accepted lead synthesis instead of raw subordinate output.
- Add `RoutedSignal` for cross-L2 feedback, loopback requests, revision requests, and authority-boundary escalation through RunController.
- Add lead synthesis, routed feedback, and run resume states to the task state model.
- Add `run_state.json`, `routed_signals.jsonl`, `lead_synthesis/`, and `feedback/` to the run package.
- Extend the reliability model, prompt strategy, review packet, and documentation gate for routed feedback and lead synthesis.

## 0.2.0 - 2026-04-28

- Restore structured `AcceptanceCriteria` with `must`, `should`, and `must_not`.
- Add `BatchEnvelope`, `ParallelismConfig`, `FanInConfig`, and explicit fan-in strategies.
- Define the L2 Handoff Map and run-package data flow between ResearchLead, IdeaLead, ImplLead, ValidLead, AuditLead, and Mentor.
- Restore level-by-level escalation through `EscalationEnvelope` and escalation state transitions.
- Add a structured `ExperimentProtocol` schema for pre-registered experiments.
- Add a full system role tree showing L2 and L3 responsibilities.
- Extend the run review packet with criteria, handoff, and escalation sections.
- Extend the local documentation gate to enforce the executable control contracts.

## 0.1.0 - 2026-04-28

- Establish v2 hypothesis-driven architecture baseline.
- Add reliability model, prompt strategy, Git permission model, and review packet template.
- Add local documentation validation script.
