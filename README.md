# Autoresearch

Autoresearch is a design-stage project for reliable, traceable, and verifiable agent teams that can run automated research and innovation workflows.

The current baseline is the v2 architecture, with the Phase 1 minimal closed loop implemented locally:

- Research is hypothesis-driven, not paper-driven.
- Papers are treated as low-trust claim sources until independently checked.
- Agents can submit work, but the RunController, checkers, and Reviewer decide whether work is accepted.
- Every final claim must trace to evidence, artifacts, and review status.
- Git is part of the safety boundary: agents work on scoped branches and cannot merge their own work.

## Current Implementation

Phase 1 implements a deterministic local control-plane slice:

- `RunControllerKernel` dispatches one task, records ledger events, commits artifacts, runs checker validation, applies the kernel evidence gate, and writes the final report.
- `MockAgent` produces deterministic `TaskEvent`, `TaskResult`, and staged artifact output. It cannot accept its own work.
- `ArtifactStore` moves JSON artifacts from staging to committed storage, records artifact hashes, blocks downstream staging reads, and detects committed artifact tampering.
- `EvidenceChecker` validates claim evidence against committed artifacts and returns structured `CheckerResult` records.
- `task_ledger.jsonl`, `checker_results.jsonl`, `artifact_registry.json`, and `run_state.json` form the local audit package for replay and inspection.

Implemented safety behavior includes schema validation, registry validation, artifact path and hash checks, checker input hash validation, kernel-level claim re-verification, cached task idempotency, and fail-closed existing-run recovery checks.

- Phase 2 adds a deterministic ResearchLead to IdeaLead workflow. ResearchLead produces source claims, an evidence graph, and research synthesis; IdeaLead consumes accepted research synthesis and produces hypotheses, mechanism designs, and idea synthesis.

## Document Map

- `docs/architecture/v2.md` - system architecture.
- `docs/architecture/reliability-model.md` - reliability invariants, gates, and architecture tests.
- `docs/architecture/git-permissions.md` - Git permissions and branch protection model.
- `docs/architecture/prompt-strategy.md` - prompt strategy against shortcut behavior.
- `docs/implementation/phase-1-closed-loop.md` - implemented Phase 1 modules, data flow, and audit behavior.
- `docs/implementation/phase-2-single-research-workflow.md` - implemented Phase 2 workflow, handoff gates, and synthesis behavior.
- `docs/mvp/minimal-closed-loop.md` - minimal closed-loop design and completion definition.
- `docs/roadmap/implementation-plan.md` - phased implementation plan.
- `docs/roadmap/phase-gates.md` - phase entry and exit gates.
- `docs/adr/0001-adopt-v2-hypothesis-driven-architecture.md` - baseline architecture decision.
- `docs/templates/run-review-packet.md` - user review packet template.
- `docs/VERSIONING.md` - versioning policy.

## Local Checks

Run the documentation gate before committing:

```bash
python3 scripts/check_docs.py
```

Run the Phase 1 test suite:

```bash
python -m unittest discover -s tests -v
```

## Version

The project version is stored in `VERSION`. Changes are recorded in `CHANGELOG.md`.
