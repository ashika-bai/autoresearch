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
