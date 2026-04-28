# Autoresearch Agent - Architecture Design

Superseded by `docs/architecture/v2.md`.

This document records the initial v1 design. The active architecture baseline is v2, which adds hypothesis-driven exploration, RunController-managed acceptance, evidence tracking, Reviewer blocking authority, prompt controls against shortcut behavior, and Git governance.

## Overview

A multi-agent system that simulates an academic ML/DL research team. A Mentor agent (L1) interfaces with the user, decomposes research requirements, and distributes work through structured, validated communication channels to a hierarchy of specialist agents. The system focuses on **reliable agent-to-agent communication** through Pydantic schemas, acceptance criteria, and structured escalation protocols.

## Three-Layer Hierarchy

```
Layer 1 (Strategy):   Mentor           — 1 agent, user-facing, only talks to L2
Layer 2 (Tactical):   ResearchLead, ImplLead, ValidLead  — manage execution agents
Layer 3 (Execution):  Searcher, Analyst, Planner, Coder, Experimenter, Reviewer
```

### Management Tree (not mesh)

```
                          Mentor (L1)
                             │
            ┌────────────────┼────────────────┐
            │                │                │
            ▼                ▼                ▼
      ResearchLead      ImplLead         ValidLead       (L2)
            │                │                │
      ┌─────┴─────┐    ┌─────┴─────┐    ┌─────┴─────┐
      ▼           ▼    ▼           ▼    ▼           ▼
   Searcher  Analyst  Planner   Coder  Experimenter Reviewer  (L3)
```

### L2 Responsibilities

| L2 Role | Subordinates | Responsibility |
|---------|-------------|----------------|
| ResearchLead | Searcher, Analyst | Coverage and depth of literature review |
| ImplLead | Planner, Coder | Feasibility assessment, method selection, implementation correctness |
| ValidLead | Experimenter, Reviewer | Experimental integrity, cross-role consistency verification |

### Authority Rules

- L2 manages its own L3 agents (fan-out, fan-in, retry, reassign)
- L2 digests L3 escalations; only uploads to Mentor when L2 cannot resolve
- L3 never communicates with non-manager L2
- L3 never communicates with other L3 directly
- Mentor never communicates with L3 directly (no skip-level)
- User only talks to Mentor

## Communication Protocol

### Allowed Paths (Whitelist)

```
 Sender        → Receiver        Allowed?
─────────────────────────────────────────
 L2            → subordinate L3   ✅ via TaskTicket
 L3            → manager L2       ✅ via TaskResult (5 signals)
 L2            → Mentor           ✅ summary / unresolvable escalation
 Mentor        → L2               ✅ phase goal + constraints
 L2 ↔ peer L2                     ✅ via Knowledge Base only (no direct messages)
 L3 ↔ non-manager L2              ❌
 L3 ↔ other L3                    ❌
 Mentor → L3                      ❌
 L3 → Mentor                      ❌
 User → L3/L2                     ❌ (only to Mentor)
```

### Downstream: TaskTicket

```python
class AcceptanceCriteria(BaseModel):
    must: list[str]       # Non-negotiable requirements
    should: list[str]     # Desired but not blocking
    must_not: list[str]   # Absolute prohibitions

class TaskTicket(BaseModel):
    task_id: str
    role: str             # Target role: searcher | analyst | planner | coder | experimenter | reviewer
    instruction: str
    context: list[str]    # References (paper IDs, analysis report IDs, plan IDs)
    acceptance_criteria: AcceptanceCriteria
    output_schema: str    # Pydantic model name for output validation
    priority: int         # 1 (low) - 5 (urgent)
```

### Upstream: TaskResult

```python
class EscalationOption(BaseModel):
    label: str
    description: str
    consequence: str

class EscalationTicket(BaseModel):
    signal_type: Literal["BLOCKED", "NEED_CLARIFY", "OUT_OF_SCOPE", "LOW_CONFIDENCE"]
    cause: str                          # Root cause in one sentence
    attempted_actions: list[str]        # What was already tried
    request: str                        # What the upstream must provide
    options: list[EscalationOption]     # Choices for upstream decision
    partial_output: Optional[dict]      # Completed partial work, not to be discarded

class TaskResult(BaseModel):
    task_id: str
    agent_id: str
    signal: Literal["DONE", "BLOCKED", "NEED_CLARIFY", "OUT_OF_SCOPE", "LOW_CONFIDENCE"]
    output: Optional[dict]              # Required for DONE and LOW_CONFIDENCE
    escalation: Optional[EscalationTicket]  # Required for non-DONE signals
```

### Five Signal Types

| Signal | Meaning | Trigger | Required Fields |
|--------|---------|---------|----------------|
| DONE | Task completed, self-check passed | All `must` criteria satisfied | `output` |
| BLOCKED | External condition unmet, beyond agent's control | Missing data, API down, paper missing key info | `escalation.cause`, `escalation.request` |
| NEED_CLARIFY | Task description ambiguous | Contradictory acceptance criteria, multiple paper interpretations | `escalation.options` |
| OUT_OF_SCOPE | Task does not belong to this agent | Exceeds role definition, needs different domain knowledge | `escalation.cause`, suggestion for reassignment |
| LOW_CONFIDENCE | Completed but uncertain | Output meets `must` but feels fragile | `output` + `escalation.cause` |

### Signal Handling Rules (Enforced by Message Bus, Not Convention)

```
DONE            → Write to Knowledge Base, notify manager
BLOCKED         → L2 judges: can resolve → modify Ticket → reissue; cannot → escalate to Mentor
NEED_CLARIFY    → Forward to whoever can answer (may be user via Mentor)
OUT_OF_SCOPE    → L2 evaluates: reassign to different role, or terminate with reason
LOW_CONFIDENCE  → Write to Knowledge Base with ⚠ flag, Reviewer prioritizes
```

Each non-DONE signal MUST be handled by the receiving agent via the corresponding branch. The Message Bus enforces this in code.

## Escalation Chain (Level-by-Level, No Skip)

```
L3 sends non-DONE TaskResult
    │
    ▼
L2 evaluates:
  ├─ L2 can resolve → modify TaskTicket → reissue to L3
  ├─ L2 cannot resolve → wrap into L2-level Escalation → upload to Mentor
  └─ Whole approach is blocked → recommend Mentor terminate this research direction
    │
    ▼
Mentor evaluates:
  ├─ Can resolve → modify phase goal → reissue to L2
  └─ Cannot resolve → escalate to User with specific cause and options
```

**Escalation packaging rule:** When L2 escalates to Mentor, it MUST include:
  - Original L3 EscalationTicket (no context loss)
  - What L2 already attempted
  - L2's recommendation (reassign / change approach / terminate)

## Fan-Out and Fan-In (Parallelization)

### BatchTicket

```python
class ParallelismConfig(BaseModel):
    max_parallel: int = 3
    timeout_seconds: int = 600
    on_agent_failure: Literal["reassign", "skip", "abort_batch"] = "reassign"

class FanInConfig(BaseModel):
    aggregator: str       # Role that merges results
    strategy: Literal["merge_all", "best_of_n", "vote"]

class BatchTicket(BaseModel):
    batch_id: str
    fan_out: list[TaskTicket]
    fan_in: FanInConfig
    parallelism: ParallelismConfig
```

### Fan-In Strategies

| Strategy | Behavior | Use Case |
|----------|----------|---------|
| merge_all | Collect all results, deduplicate, merge | Paper analysis, literature review |
| best_of_n | Select single best result | Method selection, implementation alternatives |
| vote | Score/rank multiple results | Quality assessment, disputed judgments |

## Six Agent Roles

### Role Definitions (Standardized YAML Template)

Each role is defined with a uniform structure. Adding a new role = fill template + attach to L2 + insert into pipeline.

```yaml
role_id: "searcher"
layer: 3
manager: "research_lead"
peers: ["analyst"]
capabilities:
  - arxiv_search
  - semantic_scholar_search
  - deduplication
acceptance_criteria_template:
  must:
    - "return >= {min_papers} papers"
    - "each paper has title, abstract, url, year"
    - "include only peer-reviewed or arxiv sources"
  must_not:
    - "include blog posts, news articles, non-academic sources"
---
role_id: "analyst"
layer: 3
manager: "research_lead"
peers: ["searcher"]
input: paper full text
output: structured analysis report
acceptance_criteria_template:
  must:
    - "describe methodology in own words"
    - "list strengths and weaknesses"
    - "assess relevance to project goal"
    - "extract key equations/pseudocode if present"
  must_not:
    - "paraphrase abstract without analysis"
    - "omit limitations mentioned in the paper"
---
role_id: "planner"
layer: 3
manager: "impl_lead"
peers: ["coder"]
input: analysis reports from Analyst
output: implementation plan + feasibility assessment
acceptance_criteria_template:
  must:
    - "assess feasibility of each method in current project context (data, dependencies, compute)"
    - "recommend one method with justification"
    - "output executable step checklist with per-phase deliverables"
    - "flag risks and unknowns (e.g., unreported hyperparameters)"
  should:
    - "provide fallback plan if primary method fails"
    - "estimate workload per phase"
    - "define verification protocol: how to know implementation is correct"
  must_not:
    - "restate Analyst's analysis without feasibility judgment"
    - "produce vague plans (e.g., 'tune hyperparameters' without specifying which and ranges)"
    - "ignore gap between paper requirements and project reality"
---
role_id: "coder"
layer: 3
manager: "impl_lead"
peers: ["planner"]
input: implementation plan from Planner
output: runnable code + unit tests
acceptance_criteria_template:
  must:
    - "code runs without errors"
    - "all unit tests pass"
    - "dependencies declared"
    - "interfaces match plan specification"
  must_not:
    - "hardcode paths"
    - "leave edge cases unhandled"
    - "deviate from plan without flagging"
---
role_id: "experimenter"
layer: 3
manager: "valid_lead"
peers: ["reviewer"]
input: code from Coder + experiment protocol from Planner
output: experiment report + metrics
acceptance_criteria_template:
  must:
    - "follow experiment protocol exactly"
    - "report all specified metrics"
    - "include baselines defined in protocol"
    - "run all ablation studies specified"
  must_not:
    - "cherry-pick results"
    - "silently modify protocol parameters"
---
role_id: "reviewer"
layer: 3
manager: "valid_lead"
peers: ["experimenter"]
input: entire pipeline output (tickets + results from all roles)
output: verification report with PASS/FAIL per criterion
acceptance_criteria_template:
  must:
    - "check all role-level acceptance criteria across the pipeline"
    - "verify implementation matches paper method (spot-check key modules)"
    - "verify ablation conclusions are logically consistent"
    - "output explicit PASS/FAIL + per-item checklist"
  must_not:
    - "repeat Experimenter's numbers without analysis"
    - "give vague judgments without specific evidence"
```

### L2 Role Definitions

```yaml
role_id: "research_lead"
layer: 2
manager: "mentor"
subordinates: ["searcher", "analyst"]
peers: ["impl_lead", "valid_lead"]
fan_out_strategy: "per_paper"
fan_in_strategy: "merge_all"
---
role_id: "impl_lead"
layer: 2
manager: "mentor"
subordinates: ["planner", "coder"]
peers: ["research_lead", "valid_lead"]
fan_out_strategy: "manual"   # Planner: fan out by method, Coder: by module
fan_in_strategy: "best_of_n"
---
role_id: "valid_lead"
layer: 2
manager: "mentor"
subordinates: ["experimenter", "reviewer"]
peers: ["research_lead", "impl_lead"]
fan_out_strategy: "single"   # Typically single-agent, not fanned out
fan_in_strategy: "merge_all"
```

### Mentor (L1)

```yaml
role_id: "mentor"
layer: 1
manager: null           # Only User above
subordinates: ["research_lead", "impl_lead", "valid_lead"]
peers: []
responsibilities:
  - parse user intent, decompose into research phases
  - create phase goals and constraints for L2 agents
  - receive L2 summaries and escalations
  - report final results to user
  - handle only escalations L2 cannot resolve
prohibitions:
  - never directly execute search/analysis/planning/coding/experiment/review
  - never talk directly to L3 agents
  - never forward raw L3 output to user without synthesis
```

## Experiment Protocol

Defined by Planner as part of the implementation plan. Experimenter executes against it. Reviewer verifies compliance.

```python
class ExperimentProtocol(BaseModel):
    metrics: list[str]                  # ["accuracy", "f1", "throughput"]
    dataset_split: str                  # "train 80% / val 10% / test 10%"
    baselines: list[str]                # ["method_A_vanilla", "existing_best"]
    ablation: list[str]                 # ["remove_attention", "change_embed_dim"]
    hardware: str                       # "1x A100 40GB"
    expected_runtime: str               # "~2h per run"
    success_threshold: str              # "f1 > 0.85 on test"
    seeds: list[int]                    # [42, 123, 456] for reproducibility
    output_artifacts: list[str]         # ["model_checkpoint.pt", "training_curves.png"]
```

## Complete Pipeline

Note: The pipeline shows **data flow** (sequential handoffs between L2 domains). The management tree (Section 2) shows **authority** (who manages whom). These are different views. L2 agents are peers in authority but sequential in data flow.

```
User Intent
    │
    ▼
Mentor: decompose → phase goals
    │
    ▼
ResearchLead: fan out Searcher → collect papers → fan out Analyst → analysis reports
    │  (output written to Knowledge Base: papers/, analysis/)
    ▼
ImplLead: reads analysis/ → Planner → feasibility + plan (incl. ExperimentProtocol) → Coder → code
    │  (output written to Knowledge Base: plans/, code/)
    ▼
ValidLead: reads plans/ + code/ → Experimenter → run protocol → metrics → Reviewer → verification
    │  (output written to Knowledge Base: experiments/, reviews/)
    ▼
Mentor: reads all Knowledge Base → synthesize → user report
```

**Pipeline control flow:**
- Each phase can fan-out multiple L3 agents in parallel
- Planners can recommend termination if no method is feasible (stops pipeline before coding)
- Each phase writes to Knowledge Base; downstream phases read from it
- Acceptance criteria travel with every TaskTicket

## Shared Knowledge Base

The only cross-role information exchange medium. L2 peers coordinate through it. L3 agents never read/write arbitrary data — only through structured schemas.

### Structure

```
papers/           # Raw paper metadata + full text (vector DB + JSON)
analysis/         # Analyst reports (structured, per paper)
plans/            # Implementation plans (per method/approach)
code/             # Git repos, one per implementation attempt
experiments/      # Experiment logs, metrics, protocol compliance records
reviews/          # Reviewer verification reports
tasks/            # TaskTicket/TaskResult ledger (SQLite, task_id indexed)
```

## Extending the System

Adding a new role (e.g., DataEngineer between Coder and Experimenter):

1. Define role in YAML:
```yaml
role_id: "data_engineer"
layer: 3
manager: "impl_lead"
peers: ["coder", "experimenter"]
acceptance_criteria_template: { ... }
```

2. Update ImplLead subordinates list: `["planner", "coder", "data_engineer"]`

3. Insert into pipeline: `Planner → Coder → DataEngineer → Experimenter → Reviewer`

No other roles affected.

## Open-Source References

| Component | Reference | Usage |
|-----------|-----------|-------|
| Role-based orchestration | CrewAI | Hierarchical workflows, role goal/backstory pattern |
| Structured state management | LangGraph | TypedDict state, conditional branching, audit trail |
| Claude Code as execution backend | Claude Agent SDK (Anthropic) | Pydantic output_format, parallel subagent dispatch |
| Shared memory / RAG | AgentNet (NeurIPS 2025) | Per-agent RAG memory, decentralized coordination |
| Persistent agent memory | Anthropic Long-Running Claude (March 2026) | CHANGELOG.md pattern, test oracles, git as coordination anchor |
| Multi-agent orchestration reference | orchestrator-agents-skill (PyPI) | Agent definition format, routing logic |
| Personalized research group | freephdlabor (arxiv:2510.15624) | End-to-end scientific research automation |

## Implementation Roadmap

### Phase 1: Single-Line Prototype (1-2 weeks)
- Implement serial pipeline: Searcher → Analyst → Planner → Coder → Experimenter → Reviewer
- Use CrewAI for role definitions and sequential workflow
- Acceptance criteria as Python function checks (hard-coded)
- Knowledge Base as local JSON files
- Goal: validate the pipeline makes sense end-to-end

### Phase 2: Structured Communication (2-3 weeks)
- Migrate to LangGraph for state management
- All messages become Pydantic schemas (TaskTicket, TaskResult, EscalationTicket, BatchTicket)
- Implement Message Bus with schema validation
- Introduce L2 management layer (ResearchLead, ImplLead, ValidLead)
- Signal handling rules enforced in code
- Knowledge Base upgrade: vector DB for papers (ChromaDB or LanceDB)

### Phase 3: Parallelization + Claude Code Integration (2 weeks)
- Implement fan-out/fan-in with BatchTicket
- Integrate Claude Agent SDK as Coder's execution backend
- Add timeout, retry, and reassign logic
- Experimenter toolchain: MLflow/WandB logging, Docker sandbox
- Full pipeline integration test with a real ML paper
