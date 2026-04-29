# Changelog

## 0.8.0 - 2026-04-29

- Add deterministic Phase 2 ResearchLead to IdeaLead workflow.
- Add Phase 2 schemas for source claims, evidence graphs, hypotheses, mechanism designs, and lead synthesis artifacts.
- Add Phase 2 graph, synthesis, and hypothesis reference checkers.
- Add Handoff Gate and Lead Synthesis Gate enforcement for accepted synthesis consumption.
- Preserve rejected claims, low-confidence findings, and checker required actions in synthesis artifacts.

## 0.7.0 - 2026-04-28

- Add Phase 1 minimal closed-loop runtime with deterministic mock agent.
- Add RunController kernel for one-task dispatch, artifact commit, checker validation, and acceptance.
- Add deterministic evidence checker and final report gating.
- Add Phase 1 unit and integration tests.

## 0.5.0 - 2026-04-28

- Add Operational Recovery Contract covering runtime failure attribution, task leases, idempotency keys, artifact commit protocol, external job records, and read-only diagnostics.
- Add `RuntimeFailureRecord` to distinguish RunController restart or crash from agent lease expiry, agent process loss, external job loss, and artifact commit interruption.
- Add `TaskLease`, `IdempotencyKey`, and `ArtifactCommitProtocol` for safe retry and atomic artifact visibility.
- Add `ExternalJobRecord` with submission-time `resume_command`; recovery cannot reconstruct resume commands from current context.
- Add read-only `autoresearch verify-run` diagnostics and `RecoveryReport`.
- Extend review packets, reliability gates, prompt rules, and documentation checks for operational recovery.

## 0.4.0 - 2026-04-28

- Add budget exhaustion governance through `BudgetState`, `BUDGET_EXHAUSTED`, `budget_state.json`, and budget gate checks.
- Add explicit `skeptic_report.json` and `reproduction_report.json` artifacts for Skeptic and Reproducer outputs.
- Add `UserGateWaiver` and `waivers.jsonl` so users can waive intermediate attention gates without waiving reliability checks.
- Extend the review packet with budget, role-specific report, and waiver sections.
- Extend reliability and prompt governance for budget accounting, role artifacts, and waiver handling.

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
