# Versioning Policy

This project uses semantic versioning for architecture and governance artifacts.

## Version Format

`MAJOR.MINOR.PATCH`

- `MAJOR`: incompatible changes to core invariants, trust model, or Git authority model.
- `MINOR`: new roles, gates, schemas, review packets, or reliability checks that preserve existing invariants.
- `PATCH`: clarifications, typo fixes, or non-behavioral documentation changes.

## Version Sources

- `VERSION` stores the current project version.
- `CHANGELOG.md` records user-visible changes.
- ADRs in `docs/adr/` record architecture decisions that affect system behavior.

## Release Rules

Before a version bump:

1. Run `python3 scripts/check_docs.py`.
2. Add or update an ADR for architecture-significant changes.
3. Update `CHANGELOG.md`.
4. Commit the documentation and version change together.

## Protected Artifacts

Changes to these paths require explicit review in the Git permission model:

- `docs/architecture/`
- `docs/adr/`
- `docs/templates/`
- `scripts/check_docs.py`
- `.github/`
- `VERSION`
- `CHANGELOG.md`
