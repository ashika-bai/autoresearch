# Git Permission Model

## Principle

Git is a safety boundary. Agents may create scoped work, but they cannot directly change protected branches, approve their own work, or weaken prompts, schemas, CI, or review rules without owner review.

## Roles

| Role | Permission | Notes |
| --- | --- | --- |
| User/Admin | Repository admin and final release authority. | Human-owned. |
| Mentor | Read, create issues, create PR descriptions. | No direct code or protected doc writes. |
| RunController Bot | Create branches, open PRs, update status checks. | Cannot bypass protected branches. |
| Coder Agent | Push to scoped task branches. | Cannot merge. |
| Experimenter Agent | Write experiment metadata and artifact references. | Large artifacts stay outside Git. |
| Reviewer | Read and request changes. | Cannot modify reviewed artifacts. |
| AuditLead | Read and set blocking review status. | Can block, cannot merge. |
| CI Bot | Run checks and publish status. | Cannot modify project content. |
| Release Bot | Tag and release after human approval. | Uses protected release workflow. |

## Branch Model

```text
main
design/{topic}
run/{run_id}/mentor
agent/{run_id}/{task_id}
review/{run_id}
release/{version}
```

`main` and `release/*` are protected. All changes enter through pull requests.

## Protected Branch Rules

Protected branches require:

- no direct push;
- no force push;
- no branch deletion;
- pull request review before merge;
- passing documentation checks;
- review from code owners for protected paths;
- signed commits when the hosting provider supports it;
- human approval for high-risk changes.

## Protected Paths

These paths are part of the reliability boundary:

- `.github/`
- `scripts/check_docs.py`
- `docs/architecture/`
- `docs/adr/`
- `docs/templates/`
- `VERSION`
- `CHANGELOG.md`

## Merge Rules

- Implementers cannot merge their own work.
- Reviewers cannot directly edit artifacts they are reviewing.
- Reviewer critical findings block publication and merge.
- Prompt, schema, checker, and CI changes require AuditLead or human owner review.
- High-cost experiment approval must be recorded before execution.

## Local Repository Setup

This repository starts with local Git. If it is later pushed to GitHub or another host, configure branch protection and code owners to match this document.
