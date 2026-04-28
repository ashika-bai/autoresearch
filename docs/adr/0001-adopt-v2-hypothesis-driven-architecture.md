# ADR 0001: Adopt v2 Hypothesis-Driven Architecture

Date: 2026-04-28.
Status: accepted.

## Context

The initial design focused on reliable agent-to-agent communication in a three-layer hierarchy. That was necessary but insufficient. A system can communicate cleanly while still producing weak research: it may copy low-trust papers, hide failed attempts, skip baselines, or let agents self-approve plausible but unsupported claims.

The project goal is broader: reliable, traceable, verifiable automated research and innovation by agent teams.

## Decision

Adopt Autoresearch v2 as the architecture baseline.

Key decisions:

- Add a non-LLM RunController that owns state transitions, task acceptance, gates, budgets, retries, and artifact registration.
- Add IdeaLead and AuditLead as first-class L2 roles.
- Treat papers as low-trust claim sources until checked.
- Make Hypothesis, Evidence, Artifact, and CriticalFinding core data objects.
- Require user-visible review packets at research gates.
- Make Git permissions and protected documents part of the reliability boundary.

## Consequences

Benefits:

- The system can explore hypotheses instead of only reproducing papers.
- Final claims become traceable to evidence and artifacts.
- Agent shortcut behavior has explicit prompt, schema, checker, and review defenses.
- Users can inspect process reliability before trusting results.

Costs:

- More control-plane complexity.
- More documents and gates before final publication.
- Some fast experiments will be blocked until protocol and evidence metadata exist.

## Alternatives Considered

### Keep the original three-L2 design

Rejected because it treats innovation and auditing as side effects of research, implementation, and validation. That makes paper reproduction the default path.

### Add only a stronger Reviewer

Rejected because review at the end cannot recover missing provenance, unregistered protocols, or hidden failed attempts.

### Let agents coordinate freely through a shared memory

Rejected because free coordination makes auditability and authority boundaries harder to enforce.
