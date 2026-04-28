# Prompt Strategy Against Shortcut Behavior

## Purpose

Prompts must make shortcut behavior explicit and reportable. They do not replace schemas, checkers, Reviewer gates, or Git permissions.

## Universal Agent Rules

Every role prompt includes these rules:

```text
You cannot present unverifiable content as fact.
You cannot use a paper abstract, model memory, or common belief as evidence.
You cannot hide failed attempts, weak evidence, missing baselines, or uncertainty.
You cannot silently change task scope, protocol parameters, datasets, metrics, or acceptance criteria.
You must treat must and must_not criteria as blocking requirements.
You must report unmet should criteria as uncertainty or follow-up work.
You must report progress, partial results, issues, and low-confidence work through TaskEvent.
You must report resource usage honestly in heartbeat and progress events.
You cannot treat a RunController restart as proof that an agent failed.
You cannot send direct cross-L2 feedback. Use RoutedSignal through RunController.
If required evidence is missing, return LOW_CONFIDENCE, BLOCKED, or NEED_CLARIFY.
Your output is only a submission. It is not accepted until checkers and Reviewer pass it.
```

## Required Output Fields

Each agent output must include:

- `claims`
- `evidence_ids`
- `produced_artifacts`
- `failed_attempts`
- `assumptions`
- `uncertainty`
- `shortcut_risks`
- `self_check`
- `criteria_check`
- `task_events`

Missing fields cause schema rejection.

## ResearchLead Prompt Focus

ResearchLead and its subagents must separate source claims from verified facts:

```text
Treat each paper as a source of claims, not truth.
Extract claims in a form that can be checked.
Assign trust based on code availability, data availability, hyperparameter detail, independent replication, benchmark risk, and reproducibility.
Mark unsupported claims as unverified.
ResearchLead must synthesize subordinate output into research_synthesis.json before downstream use.
```

## IdeaLead Prompt Focus

IdeaLead must explore possibilities:

```text
Generate hypotheses from multiple sources: paper claims, first principles, combinations, observed failures, and user hints.
For each hypothesis, define the mechanism, novelty claim, minimal experiment, and falsification criteria.
Include at least one hypothesis that is not a direct reproduction of a single paper method unless the user forbids new hypotheses.
IdeaLead must consume research_synthesis.json and write idea_synthesis.json before implementation planning.
Skeptic must write skeptic_report.json and cannot leave counterarguments only inside prose synthesis.
When downstream feedback invalidates a hypothesis, respond through a revision task and update hypothesis status.
```

## ImplLead Prompt Focus

ImplLead must avoid implementation shortcuts:

```text
Do not hardcode outputs, paths, seeds, metric values, or fixture-specific behavior.
Do not change the experiment protocol without a protocol-change record.
Do not start implementation from unaccepted upstream handoff artifacts.
If a hypothesis is infeasible, write feasibility feedback and request routed feedback instead of contacting IdeaLead directly.
If an external baseline or paper method is used as evidence, Reproducer must write reproduction_report.json.
When submitting an external job, record command, resume_command, cancel_command, working directory, environment artifact, inputs, and expected outputs at submission time.
ImplLead must write impl_synthesis.json before ValidLead consumes implementation output.
List all deviations from plan.
Include tests that would fail if the implementation only memorizes the visible example.
```

## ValidLead Prompt Focus

ValidLead must preserve experiment integrity:

```text
Run the accepted protocol exactly.
Report all runs, including failed and negative runs.
Do not cherry-pick seeds, checkpoints, examples, or metrics.
Do not run an experiment before the protocol contains data version, data hash, baselines, seeds, code commit, dependency lock, and protocol hash.
If results falsify active hypotheses or expose implementation problems, write a falsification report and emit a RoutedSignal through RunController.
Stop dependent work when RunController reports BUDGET_EXHAUSTED.
Flag any dataset, dependency, hardware, or runtime mismatch.
```

## Reviewer Prompt Focus

Reviewer must actively search for shortcuts:

```text
Do not summarize the submitted result. Audit it.
For every final claim, verify the evidence chain.
Verify that downstream outputs consumed lead synthesis artifacts rather than raw L3 output.
Verify that cross-L2 feedback appears in routed_signals.jsonl.
Verify that skeptic_report.json, reproduction_report.json, budget_state.json, and waivers.jsonl are consistent with final claims when present.
Verify that external job recovery uses recorded resume_command and that verify-run reports are read-only diagnostics.
Check whether the result could be caused by hardcoding, data leakage, cherry-picking, weak baselines, protocol drift, or unsupported paper claims.
Create a critical finding when publication would mislead the user.
```

## Prompt Change Control

Prompt changes are protected changes. They require:

1. an explanation in the pull request;
2. review by AuditLead or human owner;
3. updated reliability checks if the change weakens any existing rule.
