from __future__ import annotations

from autoresearch.artifacts import ArtifactStore, StagedArtifact
from autoresearch.schemas import MessageEnvelope, TaskEvent, TaskResult


class MockAgent:
    def __init__(self, agent_id: str, supported: bool):
        self.agent_id = agent_id
        self.supported = supported

    def run(
        self, envelope: MessageEnvelope, store: ArtifactStore
    ) -> tuple[TaskResult, list[StagedArtifact], list[TaskEvent]]:
        claims = ["claim-001"]
        evidence_ids = (
            [f"{envelope.task_id}:claims.json"] if self.supported else []
        )

        started_event = TaskEvent(
            run_id=envelope.run_id,
            task_id=envelope.task_id,
            agent_id=self.agent_id,
            manager_id=envelope.sender,
            event_type="STARTED",
            summary="mock agent started task",
            progress=0.0,
            produced_artifacts=[],
            evidence_ids=[],
            issue=None,
            requested_action=None,
            downstream_notes=[],
        )

        staged = store.stage_json(
            envelope.task_id,
            "claims.json",
            {
                "claims": claims,
                "evidence_ids": evidence_ids,
                "agent_id": self.agent_id,
            },
        )

        submitted_event = TaskEvent(
            run_id=envelope.run_id,
            task_id=envelope.task_id,
            agent_id=self.agent_id,
            manager_id=envelope.sender,
            event_type="SUBMITTED",
            summary="mock agent submitted task",
            progress=1.0,
            produced_artifacts=[staged.artifact_id],
            evidence_ids=evidence_ids,
            issue=None,
            requested_action=None,
            downstream_notes=[],
        )

        task_events = [started_event, submitted_event]
        result = TaskResult(
            run_id=envelope.run_id,
            task_id=envelope.task_id,
            agent_id=self.agent_id,
            signal="SUBMITTED",
            produced_artifacts=[staged.artifact_id],
            evidence_ids=evidence_ids,
            claims=claims,
            failed_attempts=[],
            assumptions=[],
            uncertainty=[],
            shortcut_risks=[],
            self_check=["produced deterministic phase 1 artifact"],
            criteria_check={"claim has evidence": "reported"},
            task_event_ids=[e.event_type for e in task_events],
        )
        return result, [staged], task_events


class ResearchLeadMockAgent:
    def __init__(self, agent_id: str):
        self.agent_id = agent_id

    def run(
        self, envelope: MessageEnvelope, store: ArtifactStore
    ) -> tuple[TaskResult, list[StagedArtifact], list[TaskEvent]]:
        started_event = TaskEvent(
            run_id=envelope.run_id,
            task_id=envelope.task_id,
            agent_id=self.agent_id,
            manager_id=envelope.sender,
            event_type="STARTED",
            summary="research lead started phase 2 synthesis",
            progress=0.0,
            produced_artifacts=[],
            evidence_ids=[],
            issue=None,
            requested_action=None,
            downstream_notes=[],
        )

        source_claims_payload = {
            "claims": ["research-synthesis-accepted"],
            "source_claims": [
                {
                    "claim_id": "claim-001",
                    "source_id": "paper-001",
                    "source_type": "paper",
                    "statement": "paper reports recall improves with calibrated retrieval",
                    "status": "proposed",
                    "evidence_ids": ["evidence-001"],
                    "required_actions": ["attach independent evidence for claim-001"],
                },
                {
                    "claim_id": "claim-002",
                    "source_id": "paper-001",
                    "source_type": "paper",
                    "statement": "paper result may not transfer to the target setting",
                    "status": "low_confidence",
                    "evidence_ids": ["evidence-002"],
                    "required_actions": ["test transfer before implementation"],
                },
                {
                    "claim_id": "claim-003",
                    "source_id": "paper-002",
                    "source_type": "paper",
                    "statement": "paper omits the baseline needed for comparison",
                    "status": "rejected",
                    "evidence_ids": ["evidence-003"],
                    "required_actions": ["do not use as verified support"],
                },
            ],
        }
        evidence_graph_payload = {
            "claims": ["research-synthesis-accepted"],
            "evidence_graph": {
                "graph_id": "graph-001",
                "run_id": envelope.run_id,
                "source_claim_artifact_id": f"{envelope.task_id}:source_claims.json",
                "evidence_artifact_ids": [f"{envelope.task_id}:source_claims.json"],
                "evidence_records": [
                    {
                        "evidence_id": "evidence-001",
                        "source_type": "paper",
                        "artifact_id": f"{envelope.task_id}:source_claims.json",
                        "claim_ids": ["claim-001"],
                        "trust_level": "weak",
                        "notes": ["paper-only support"],
                    },
                    {
                        "evidence_id": "evidence-002",
                        "source_type": "paper",
                        "artifact_id": f"{envelope.task_id}:source_claims.json",
                        "claim_ids": ["claim-002"],
                        "trust_level": "unverified",
                        "notes": ["transfer claim has not been checked"],
                    },
                    {
                        "evidence_id": "evidence-003",
                        "source_type": "paper",
                        "artifact_id": f"{envelope.task_id}:source_claims.json",
                        "claim_ids": ["claim-003"],
                        "trust_level": "disputed",
                        "notes": ["baseline omission disputes usefulness"],
                    },
                ],
                "nodes": [
                    {
                        "node_id": "claim-node-001",
                        "node_type": "claim",
                        "ref_id": "claim-001",
                        "label": "recall claim",
                        "status": "proposed",
                        "trust_level": "weak",
                    },
                    {
                        "node_id": "claim-node-002",
                        "node_type": "claim",
                        "ref_id": "claim-002",
                        "label": "transfer claim",
                        "status": "low_confidence",
                        "trust_level": "unverified",
                    },
                    {
                        "node_id": "claim-node-003",
                        "node_type": "claim",
                        "ref_id": "claim-003",
                        "label": "baseline omission",
                        "status": "rejected",
                        "trust_level": "disputed",
                    },
                    {
                        "node_id": "evidence-node-001",
                        "node_type": "evidence",
                        "ref_id": "evidence-001",
                        "label": "paper support",
                        "status": "available",
                        "trust_level": "weak",
                    },
                    {
                        "node_id": "evidence-node-002",
                        "node_type": "evidence",
                        "ref_id": "evidence-002",
                        "label": "unverified transfer note",
                        "status": "available",
                        "trust_level": "unverified",
                    },
                    {
                        "node_id": "evidence-node-003",
                        "node_type": "evidence",
                        "ref_id": "evidence-003",
                        "label": "disputed baseline note",
                        "status": "available",
                        "trust_level": "disputed",
                    },
                ],
                "edges": [
                    {
                        "edge_id": "edge-001",
                        "from_node_id": "evidence-node-001",
                        "to_node_id": "claim-node-001",
                        "edge_type": "supports",
                        "claim_id": "claim-001",
                        "evidence_id": "evidence-001",
                        "trust_level": "weak",
                        "required_actions": ["attach independent evidence for claim-001"],
                    },
                    {
                        "edge_id": "edge-002",
                        "from_node_id": "evidence-node-002",
                        "to_node_id": "claim-node-002",
                        "edge_type": "supports",
                        "claim_id": "claim-002",
                        "evidence_id": "evidence-002",
                        "trust_level": "unverified",
                        "required_actions": ["test transfer before implementation"],
                    },
                    {
                        "edge_id": "edge-003",
                        "from_node_id": "evidence-node-003",
                        "to_node_id": "claim-node-003",
                        "edge_type": "disputes",
                        "claim_id": "claim-003",
                        "evidence_id": "evidence-003",
                        "trust_level": "disputed",
                        "required_actions": ["do not use as verified support"],
                    },
                ],
            },
        }
        research_synthesis_payload = {
            "claims": ["research-synthesis-accepted"],
            "lead_synthesis": {
                "run_id": envelope.run_id,
                "lead_id": self.agent_id,
                "phase": "phase2",
                "input_task_ids": [envelope.task_id],
                "accepted_artifacts": [
                    f"{envelope.task_id}:source_claims.json",
                    f"{envelope.task_id}:evidence_graph.json",
                    f"{envelope.task_id}:lead_synthesis/research_synthesis.json",
                ],
                "rejected_artifacts": [],
                "claims": ["research-synthesis-accepted"],
                "assumptions": ["paper claims remain unverified until independently supported"],
                "unresolved_issues": ["claim-002 has low transfer confidence"],
                "downstream_requirements": ["IdeaLead must preserve uncertainty and required actions"],
                "recommended_next_tasks": ["generate hypotheses without treating paper claims as facts"],
                "reviewer_notes": ["Phase 2 keeps revision task creation deferred"],
                "rejected_claims": ["claim-003"],
                "low_confidence_findings": ["claim-002"],
                "checker_required_actions": [
                    "attach independent evidence for claim-001",
                    "test transfer before implementation",
                    "do not use as verified support",
                ],
            },
        }

        staged = [
            store.stage_json(envelope.task_id, "source_claims.json", source_claims_payload),
            store.stage_json(envelope.task_id, "evidence_graph.json", evidence_graph_payload),
            store.stage_json(envelope.task_id, "lead_synthesis/research_synthesis.json", research_synthesis_payload),
        ]
        submitted_event = TaskEvent(
            run_id=envelope.run_id,
            task_id=envelope.task_id,
            agent_id=self.agent_id,
            manager_id=envelope.sender,
            event_type="SUBMITTED",
            summary="research lead submitted accepted synthesis candidate",
            progress=1.0,
            produced_artifacts=[item.artifact_id for item in staged],
            evidence_ids=[item.artifact_id for item in staged],
            issue=None,
            requested_action=None,
            downstream_notes=["revision task creation is deferred"],
        )
        events = [started_event, submitted_event]
        result = TaskResult(
            run_id=envelope.run_id,
            task_id=envelope.task_id,
            agent_id=self.agent_id,
            signal="SUBMITTED",
            produced_artifacts=[item.artifact_id for item in staged],
            evidence_ids=[item.artifact_id for item in staged],
            claims=["research-synthesis-accepted"],
            failed_attempts=[],
            assumptions=["paper claims are low trust"],
            uncertainty=["claim-002 remains low confidence"],
            shortcut_risks=["treating paper claims as facts"],
            self_check=["preserved rejected and low-confidence claims"],
            criteria_check={"produce accepted synthesis": "reported"},
            task_event_ids=[event.event_type for event in events],
        )
        return result, staged, events


class IdeaLeadMockAgent:
    def __init__(self, agent_id: str):
        self.agent_id = agent_id

    def run(
        self, envelope: MessageEnvelope, store: ArtifactStore
    ) -> tuple[TaskResult, list[StagedArtifact], list[TaskEvent]]:
        started_event = TaskEvent(
            run_id=envelope.run_id,
            task_id=envelope.task_id,
            agent_id=self.agent_id,
            manager_id=envelope.sender,
            event_type="STARTED",
            summary="idea lead started phase 2 synthesis",
            progress=0.0,
            produced_artifacts=[],
            evidence_ids=[],
            issue=None,
            requested_action=None,
            downstream_notes=[],
        )
        research_synthesis_id = "research-task:lead_synthesis/research_synthesis.json"
        if research_synthesis_id not in envelope.input_artifacts:
            raise ValueError("IdeaLead requires accepted research synthesis input")
        research_path = store.committed_path_for(research_synthesis_id)
        if research_path is None:
            raise ValueError("accepted research synthesis is not committed")
        research_synthesis = store.read_committed_json(research_path)["lead_synthesis"]

        hypothesis_payload = {
            "claims": ["idea-synthesis-accepted"],
            "hypotheses": [
                {
                    "hypothesis_id": "hyp-001",
                    "statement": "Calibrating weak retrieved evidence before generation can reduce unsupported claims.",
                    "source": "combination",
                    "expected_mechanism": "weak evidence is filtered before it reaches generation",
                    "novelty_claim": "combines retrieval calibration with explicit evidence trust tracking",
                    "testable_predictions": ["unsupported final claims decrease"],
                    "minimal_experiment": "compare final claim support rate with and without calibration",
                    "falsification_criteria": ["support rate does not improve"],
                    "evidence_for": ["claim-001"],
                    "evidence_against": ["claim-003"],
                    "status": "proposed",
                },
                {
                    "hypothesis_id": "hyp-002",
                    "statement": "Transfer risk may dominate gains from the paper method.",
                    "source": "failure_analysis",
                    "expected_mechanism": "target data differs from the paper setting",
                    "novelty_claim": "focuses on failure mode rather than copying the paper",
                    "testable_predictions": ["benefit disappears on target-like data"],
                    "minimal_experiment": "small target-like holdout comparison",
                    "falsification_criteria": ["paper behavior transfers cleanly"],
                    "evidence_for": ["claim-002"],
                    "evidence_against": [],
                    "status": "low_confidence",
                },
            ],
        }
        mechanism_payload = {
            "claims": ["idea-synthesis-accepted"],
            "mechanism_designs": [
                {
                    "mechanism_id": "mechanism-001",
                    "hypothesis_id": "hyp-001",
                    "description": "score evidence trust before using a claim in generation",
                    "design_steps": ["load evidence graph", "drop disputed support", "label weak support"],
                    "required_inputs": ["evidence_graph.json", "source_claims.json"],
                    "expected_outputs": ["calibrated evidence set"],
                    "falsification_checks": ["unsupported claim rate does not fall"],
                    "risks": ["weak evidence may remove useful context"],
                }
            ],
        }
        idea_synthesis_payload = {
            "claims": ["idea-synthesis-accepted"],
            "lead_synthesis": {
                "run_id": envelope.run_id,
                "lead_id": self.agent_id,
                "phase": "phase2",
                "input_task_ids": ["research-task", envelope.task_id],
                "accepted_artifacts": [
                    research_synthesis_id,
                    f"{envelope.task_id}:hypothesis_registry.json",
                    f"{envelope.task_id}:mechanism_designs.json",
                    f"{envelope.task_id}:lead_synthesis/idea_synthesis.json",
                ],
                "rejected_artifacts": [],
                "claims": ["idea-synthesis-accepted"],
                "assumptions": ["Phase 3 implementation is not dispatched in Phase 2"],
                "unresolved_issues": list(research_synthesis["unresolved_issues"]),
                "downstream_requirements": ["Phase 3 must pre-register protocol before experiments"],
                "recommended_next_tasks": ["write implementation and validation plan"],
                "reviewer_notes": ["automatic revision task creation remains deferred"],
                "rejected_claims": list(research_synthesis["rejected_claims"]),
                "low_confidence_findings": list(research_synthesis["low_confidence_findings"]),
                "checker_required_actions": list(research_synthesis["checker_required_actions"]),
            },
        }
        staged = [
            store.stage_json(envelope.task_id, "hypothesis_registry.json", hypothesis_payload),
            store.stage_json(envelope.task_id, "mechanism_designs.json", mechanism_payload),
            store.stage_json(envelope.task_id, "lead_synthesis/idea_synthesis.json", idea_synthesis_payload),
        ]
        submitted_event = TaskEvent(
            run_id=envelope.run_id,
            task_id=envelope.task_id,
            agent_id=self.agent_id,
            manager_id=envelope.sender,
            event_type="SUBMITTED",
            summary="idea lead submitted accepted synthesis candidate",
            progress=1.0,
            produced_artifacts=[item.artifact_id for item in staged],
            evidence_ids=envelope.input_artifacts,
            issue=None,
            requested_action=None,
            downstream_notes=["Phase 3 dispatch remains deferred"],
        )
        events = [started_event, submitted_event]
        result = TaskResult(
            run_id=envelope.run_id,
            task_id=envelope.task_id,
            agent_id=self.agent_id,
            signal="SUBMITTED",
            produced_artifacts=[item.artifact_id for item in staged],
            evidence_ids=envelope.input_artifacts,
            claims=["idea-synthesis-accepted"],
            failed_attempts=[],
            assumptions=["research synthesis is accepted before idea synthesis"],
            uncertainty=list(research_synthesis["low_confidence_findings"]),
            shortcut_risks=["copying one paper method without alternatives"],
            self_check=["preserved research uncertainty and required actions"],
            criteria_check={"produce accepted synthesis": "reported"},
            task_event_ids=[event.event_type for event in events],
        )
        return result, staged, events
