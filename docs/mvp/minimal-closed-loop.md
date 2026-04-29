# Minimal Closed Loop Design

Status: Phase 1 implemented local baseline.
Version: 0.7.0.
Date: 2026-04-29.

## Purpose

The minimal closed loop is the first executable slice of Autoresearch. It proves that the control-plane contracts can accept or reject work without relying on real LLM agents.

The MVP is a strict subset of the final architecture. Mock agents replace only agent behavior. The RunController kernel, artifact commit protocol, checker registry, checker result contract, ledger, and acceptance semantics must use the same contracts as later phases.

The Phase 1 implementation is present in `autoresearch/` and is described in `docs/implementation/phase-1-closed-loop.md`.

## Goal

Run one deterministic task from dispatch to final report:

```text
run_manifest.md
  -> MessageEnvelope
  -> MockAgent
  -> TaskResult and staged artifact
  -> ArtifactCommitProtocol
  -> checker_registry.json
  -> CheckerResult
  -> PluginDecision
  -> ACCEPTED or REJECTED
  -> final_report.md
```

## Included Components

### RunController Kernel

Responsibilities:

- create a run package;
- dispatch one `MessageEnvelope`;
- record `TaskEvent` and `TaskResult`;
- validate state transitions;
- execute plugin hooks;
- write `run_state.json`;
- append to `task_ledger.jsonl`;
- maintain `artifact_registry.json`;
- expose only committed artifacts.

### MockAgent

Responsibilities:

- consume one `MessageEnvelope`;
- emit deterministic `TaskEvent` records;
- write deterministic staged artifacts;
- submit one `TaskResult`.

MockAgent cannot:

- mark a task accepted;
- write `CheckerResult`;
- mutate `run_state.json`;
- write directly to committed artifact paths;
- publish a final report.

### Artifact Commit Flow

Artifact flow:

```text
staging artifact
  -> schema validation
  -> hash validation
  -> registry update
  -> committed artifact
```

Downstream reads are allowed only from committed artifact paths.

### Checker Plugin

Phase 1 uses one deterministic checker plugin.

Responsibilities:

- read `CheckerSpec` from `checker_registry.json`;
- build `CheckerInput` from task result, artifacts, claims, evidence, and criteria;
- write `CheckerResult` to `checker_results.jsonl`;
- return `PluginDecision` to the kernel.

The checker must support these outcomes:

- pass for a supported claim with evidence;
- blocking for a claim without evidence;
- execution failure following registered failure policy.

### Final Report Builder

Responsibilities:

- read accepted claims only;
- require evidence references;
- require committed artifact references;
- exclude rejected or blocked claims;
- include uncertainty and failed attempts when present.

The final report builder is not allowed to inspect raw staged artifacts or raw subordinate output as accepted knowledge.

## Run Package

Phase 1 creates this minimum package:

```text
runs/{run_id}/
  run_state.json
  run_manifest.md
  plugin_registry.json
  checker_registry.json
  task_ledger.jsonl
  checker_results.jsonl
  artifact_registry.json
  artifacts/
    staging/
    committed/
  final_report.md
```

## Minimum Data Objects

Phase 1 must use these final architecture contracts:

- `RunState`
- `MessageEnvelope`
- `AcceptanceCriteria`
- `TaskEvent`
- `TaskResult`
- `Artifact`
- `ArtifactCommitProtocol`
- `PluginSpec`
- `PluginDecision`
- `CheckerSpec`
- `CheckerInput`
- `CheckerResult`

Fields may be unused only when the schema allows an empty list or null value. Field names and ownership must not be renamed for the MVP.

## Required Scenarios

### Scenario 1: Supported Claim Accepted

Input:

- task asks MockAgent to produce one claim;
- staged artifact includes the claim;
- evidence ID references the committed artifact;
- checker finds evidence for the claim.

Expected result:

- artifact commits successfully;
- checker writes `finding_status: pass`;
- plugin decision is `pass`;
- task reaches `ACCEPTED`;
- final report cites the claim.

### Scenario 2: Unsupported Claim Blocked

Input:

- task asks MockAgent to produce one claim;
- staged artifact includes the claim;
- evidence ID is missing or does not point to a registered artifact.

Expected result:

- checker writes `finding_status: blocking`;
- plugin decision is `block`;
- task does not reach `ACCEPTED`;
- final report excludes the claim.

### Scenario 3: Checker Execution Failure

Input:

- checker is registered as required;
- checker execution fails or times out;
- failure policy is `block`.

Expected result:

- checker result records `execution_status: failed` or `timed_out`;
- plugin decision is `block`;
- task does not reach `ACCEPTED`;
- ledger records the failure separately from a finding.

### Scenario 4: Staged Artifact Read Blocked

Input:

- downstream step tries to read from `artifacts/staging/`.

Expected result:

- Artifact Gate blocks the read;
- ledger records the blocked attempt;
- no downstream accepted output is produced from the staged artifact.

## Acceptance Gates

Phase 1 implements these gates:

| Gate | Required Behavior |
| --- | --- |
| Schema Gate | Reject invalid envelopes, task results, plugin decisions, checker specs, and checker results. |
| Plugin Registry Gate | Reject required missing or schema-invalid plugins. |
| Artifact Gate | Reject missing, mutable, uncommitted, or hash-mismatched artifacts. |
| Checker Registry Gate | Reject missing, disabled, or schema-invalid checker references. |
| Checker Result Gate | Block acceptance on failed required checkers or blocking findings. |
| Evidence Gate | Block final claims without evidence and committed artifact references. |

Reviewer Gate is represented by a deterministic publication check in Phase 1. A full AuditLead reviewer is added in Phase 4.

## Excluded From Phase 1

- real LLM agents;
- multi-role L2 workflow;
- batch fan-out and fan-in;
- routed feedback loopbacks;
- budget exhaustion;
- task leases and reassignment;
- idempotent retries;
- external jobs;
- user waivers;
- hosted Git branch protection.

These features are excluded because they are additive to the control-plane contracts. They must not require replacing the kernel, artifact, checker, or ledger contracts created in Phase 1.

## Expansion Path

| Phase 1 Element | Later Expansion |
| --- | --- |
| MockAgent | LLM agent adapter or tool-backed role agent. |
| Single task | L2 and L3 workflow graph. |
| Single deterministic checker | Checker plugin set with deterministic, LLM, and hybrid checkers. |
| Single committed artifact | Full run package with synthesis, feedback, protocols, and results. |
| Deterministic publication check | AuditLead Reviewer, ProvenanceAuditor, and ShortcutDetector. |
| Local run package | External jobs, recovery records, and hosted governance. |

## Non-Negotiable Rules

- Do not let MockAgent accept its own work.
- Do not let MockAgent write checker results.
- Do not let tests move tasks directly to `ACCEPTED`.
- Do not read staged artifacts downstream.
- Do not publish claims without evidence.
- Do not store checker results as free-form dictionaries.
- Do not add MVP-only schema names that differ from the final architecture.

## Implemented Completion State

Phase 1 currently implements:

- deterministic accepted and rejected task paths;
- required plugin and checker registry validation;
- structured checker input and checker result validation;
- staged to committed artifact flow with hash verification;
- downstream staging-read blocking;
- checker and kernel evidence gates;
- final report generation from accepted claims only;
- existing-run fail-closed checks for critical package files;
- cached terminal task idempotency without duplicate ledger appends;
- cached accepted artifact integrity verification from ledger and registry state.

## Completion Definition

Phase 1 is complete when the four required scenarios pass, the run package is inspectable from disk, and `final_report.md` can be explained entirely from ledger entries, checker results, artifact registry records, and evidence references.
