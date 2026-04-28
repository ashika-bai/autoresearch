# Autoresearch

Autoresearch is a design-stage project for reliable, traceable, and verifiable agent teams that can run automated research and innovation workflows.

The current baseline is the v2 architecture:

- Research is hypothesis-driven, not paper-driven.
- Papers are treated as low-trust claim sources until independently checked.
- Agents can submit work, but the RunController, checkers, and Reviewer decide whether work is accepted.
- Every final claim must trace to evidence, artifacts, and review status.
- Git is part of the safety boundary: agents work on scoped branches and cannot merge their own work.

## Document Map

- `docs/architecture/v2.md` - system architecture.
- `docs/architecture/reliability-model.md` - reliability invariants, gates, and architecture tests.
- `docs/architecture/git-permissions.md` - Git permissions and branch protection model.
- `docs/architecture/prompt-strategy.md` - prompt strategy against shortcut behavior.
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
