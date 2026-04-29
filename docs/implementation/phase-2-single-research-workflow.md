# Phase 2 Single Research Workflow Implementation

Status: implemented local baseline.
Version: 0.8.0.
Date: 2026-04-29.

## Purpose

Phase 2 extends the Phase 1 deterministic control plane into a two-lead research workflow. ResearchLead produces accepted source claims, an evidence graph, and research synthesis. IdeaLead consumes only accepted research synthesis and produces hypotheses, mechanism designs, and idea synthesis.

## Implemented Modules

### `autoresearch.schemas`

Adds `SourceClaim`, `EvidenceRecord`, `EvidenceGraph`, `EvidenceGraphNode`, `EvidenceGraphEdge`, `Hypothesis`, `MechanismDesign`, and `LeadSynthesisArtifact`.

### `autoresearch.agents`

Adds deterministic `ResearchLeadMockAgent` and `IdeaLeadMockAgent`. These agents produce JSON artifacts through the artifact store and cannot accept their own work.

### `autoresearch.plugins`

Adds `Phase2GraphIntegrityChecker`, `Phase2SynthesisIntegrityChecker`, and `Phase2HypothesisReferenceChecker`.

### `autoresearch.kernel`

Adds reusable task specs, scoped checker validation, Phase 2 registry setup, the Handoff Gate, and `run_phase2_workflow()`.

## Runtime Data Flow

```text
RunControllerKernel
  -> ResearchLeadMockAgent
  -> source_claims.json
  -> evidence_graph.json
  -> lead_synthesis/research_synthesis.json
  -> accepted handoff
  -> IdeaLeadMockAgent
  -> hypothesis_registry.json
  -> mechanism_designs.json
  -> lead_synthesis/idea_synthesis.json
```

## Gates

- Handoff Gate blocks IdeaLead unless accepted research synthesis exists.
- Graph Integrity Checker blocks invalid evidence graphs and verified paper claims without moderate or strong support.
- Synthesis Integrity Checker blocks dropped rejected claims, low-confidence findings, and checker required actions.
- Hypothesis Reference Checker blocks hypotheses that reference missing source claims and mechanisms that reference missing hypotheses.

## Current Verification

```bash
python -m unittest discover -s tests -v
python3 scripts/check_docs.py
```
