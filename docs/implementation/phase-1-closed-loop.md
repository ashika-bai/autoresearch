# Phase 1 Closed Loop Implementation

Status: implemented local baseline.
Version: 0.7.0.
Date: 2026-04-29.

## Purpose

This document describes what the current code implements. It is intentionally narrower than the full v2 architecture: Phase 1 proves that a task can move through dispatch, agent submission, artifact commit, checker validation, kernel evidence gating, final acceptance or rejection, and report generation without giving the agent authority to accept its own work.

## Implemented Modules

### `autoresearch.schemas`

Defines the structured contracts used across the local control plane:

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
- `RunState`

These objects are the communication boundary between modules. Agent output, checker output, plugin decisions, artifact metadata, and run state are serialized through these schemas rather than free-form dictionaries.

### `autoresearch.kernel`

`RunControllerKernel` is the Phase 1 orchestration kernel. It owns:

- run package bootstrap for new local runs;
- required plugin and checker registry validation;
- task dispatch and ledger writes;
- agent output validation;
- artifact commit coordination;
- checker input construction and checker result validation;
- plugin decision conversion;
- kernel evidence re-verification;
- terminal task state writes;
- final report generation;
- cached terminal-state handling for repeated task calls;
- existing-run integrity checks before resume.

The kernel is the only module that can write `ACCEPTED` or `REJECTED` task states.

### `autoresearch.agents`

`MockAgent` is the deterministic Phase 1 agent. It receives one `MessageEnvelope`, writes one staged JSON artifact, emits task events, and returns one `TaskResult`.

The mock agent can submit work but cannot:

- write checker results;
- commit artifacts directly;
- update run state;
- accept or reject its own task;
- publish final report claims.

### `autoresearch.artifacts`

`ArtifactStore` owns the artifact boundary:

- staged JSON writes go under `artifacts/staging`;
- committed artifacts go under `artifacts/committed`;
- artifact IDs are derived from `task_id:filename`;
- path traversal in task IDs and filenames is rejected;
- staging reads by downstream consumers are rejected;
- commit reads the staged content, verifies the expected hash, writes a committed copy, and updates `artifact_registry.json`;
- committed reads verify that the path is registered and that content still matches the registry hash;
- commit protocol events are appended to `protocols.jsonl`.

### `autoresearch.plugins`

`EvidenceChecker` is the deterministic Phase 1 checker. It receives a `CheckerInput`, computes an input hash, and returns a structured `CheckerResult`.

It blocks when:

- evidence is missing;
- evidence IDs do not point to produced artifacts;
- committed evidence artifacts cannot be read;
- a claimed statement is not present in evidence artifact content;
- checker execution is configured to fail.

`decision_from_checker` converts a `CheckerResult` into a `PluginDecision` used by the kernel.

### `autoresearch.ledger`

The ledger module appends JSONL records and reads them back in order. Phase 1 uses `task_ledger.jsonl` for:

- dispatch records;
- task event records;
- submitted task results;
- checker decisions;
- kernel evidence gate decisions;
- terminal task states.

The kernel replays this ledger for cached terminal task state and checks for conflicting terminal states.

### `autoresearch.reports`

The report writer creates `final_report.md`. Accepted reports include only accepted claims, evidence IDs, and committed artifact IDs. Rejected runs write a report with no publishable claims.

## Runtime Data Flow

Phase 1 runs one deterministic task through this sequence:

```text
RunControllerKernel
  -> MessageEnvelope
  -> MockAgent
  -> TaskEvent records
  -> TaskResult
  -> staged artifact
  -> ArtifactStore.commit
  -> artifact_registry.json
  -> CheckerInput
  -> EvidenceChecker
  -> CheckerResult
  -> checker_results.jsonl
  -> PluginDecision
  -> task_ledger.jsonl
  -> kernel evidence gate
  -> ACCEPTED or REJECTED
  -> final_report.md
  -> run_state.json
```

## Communication Details

### Kernel to Agent

The kernel sends a `MessageEnvelope` containing:

- `run_id`
- `task_id`
- `sender`
- `receiver`
- expected artifact names
- acceptance criteria
- required checker IDs
- idempotency key

The mock agent reads only this envelope and the artifact store interface.

### Agent to Kernel

The agent returns:

- ordered `TaskEvent` objects;
- a `TaskResult`;
- staged artifact handles.

The kernel validates that:

- result run, task, and agent IDs match the envelope;
- staged artifact IDs match expected artifacts;
- `TaskResult.produced_artifacts` matches staged artifacts;
- `TaskResult.task_event_ids` matches emitted event types;
- staged artifact ownership matches the task.

Only after these checks does the kernel write task events and the submitted result to the ledger.

### Kernel to Artifact Store

The kernel commits staged artifacts through `ArtifactStore.commit`. Commit performs path checks, hash checks, registry writes, and protocol records before returning immutable `Artifact` metadata.

Downstream logic reads artifacts only through committed paths. Reads from staging, unregistered paths, non-committed paths, or hash-mismatched committed files fail.

### Kernel to Checker

The kernel builds `CheckerInput` from:

- run and task IDs;
- committed artifact IDs;
- evidence IDs from the task result;
- claims from the task result;
- acceptance criteria;
- source task event IDs.

The checker returns a `CheckerResult`. The kernel validates that:

- checker, run, and task IDs match the input;
- `input_hash` matches the serialized checker input;
- artifact and evidence IDs are in the allowed sets;
- pass results cover all produced artifacts and input evidence;
- checker version and failure policy match the registry;
- pass results contain no findings, required actions, affected claims, or reviewer requirement.

### Checker to Plugin Decision

`decision_from_checker` maps checker output into a `PluginDecision`:

- pass becomes `pass` only when the result is clean;
- execution failure blocks;
- blocking findings block;
- warning findings warn;
- other inconclusive outcomes block unless explicitly represented otherwise.

The kernel records the plugin decision in the task ledger.

### Kernel Evidence Gate

Even after a checker pass, the kernel re-reads committed artifact content and verifies that every task result claim exists in committed artifact claims. If any claim is missing, the kernel writes a `kernel.evidence_gate` checker result, records a gate decision, and rejects the task.

The gate result input hash binds:

- task result claims;
- evidence IDs;
- committed artifact IDs;
- committed artifact hashes.

### Terminal State and Resume

The kernel writes `ACCEPTED` only after checker pass and kernel evidence verification. Any non-pass decision results in `REJECTED`.

For existing runs, bootstrap is fail-closed when critical files are missing:

- `plugin_registry.json`
- `checker_registry.json`
- `artifact_registry.json`
- `task_ledger.jsonl`

When `run_task` is called for a task that already has a terminal ledger state, the kernel:

- validates registries first;
- detects conflicting `ACCEPTED` and `REJECTED` terminal states;
- for cached `ACCEPTED`, derives expected artifact IDs from the last `SUBMITTED` ledger record;
- verifies each expected artifact exists in `artifact_registry.json`;
- verifies each artifact owner matches the task;
- verifies each committed artifact path and hash through `read_committed_json`;
- returns the cached terminal state without appending duplicate ledger records.

## Run Package

A Phase 1 run package contains:

```text
run_manifest.md
plugin_registry.json
checker_registry.json
task_ledger.jsonl
checker_results.jsonl
artifact_registry.json
protocols.jsonl
run_state.json
final_report.md
artifacts/
  staging/
  committed/
```

## Implemented Acceptance Behavior

Supported claim path:

```text
claim in TaskResult
  -> evidence ID references committed artifact
  -> artifact content includes the claim
  -> checker passes
  -> kernel evidence gate passes
  -> task ACCEPTED
  -> final report cites claim, evidence, and artifact
```

Unsupported claim path:

```text
missing evidence or claim not in artifact
  -> checker blocks or kernel evidence gate blocks
  -> task REJECTED
  -> final report contains no publishable claims
```

Failure path:

```text
required checker fails
  -> CheckerResult execution_status is failed
  -> PluginDecision blocks
  -> task REJECTED
```

## Current Verification

The current local verification commands are:

```bash
python -m unittest discover -s tests -v
python3 scripts/check_docs.py
```

At the time this document was written, the unit suite covered the Phase 1 closed loop, artifact store, checker plugin, ledger helpers, schema validation, and mock agent behavior.

## Current Limits

Phase 1 intentionally does not implement:

- real LLM-backed agents;
- multiple L2 or L3 roles;
- routed cross-lead feedback;
- budget exhaustion;
- task leases;
- external jobs;
- user waivers;
- hosted branch protection;
- full AuditLead review.

These features are planned as additive layers over the existing kernel, schema, artifact, checker, and ledger contracts.
