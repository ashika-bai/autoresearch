from __future__ import annotations

from autoresearch.artifacts import ArtifactStore, StagedArtifact
from autoresearch.schemas import MessageEnvelope, TaskResult


class MockAgent:
    def __init__(self, agent_id: str, supported: bool):
        self.agent_id = agent_id
        self.supported = supported

    def run(self, envelope: MessageEnvelope, store: ArtifactStore) -> tuple[TaskResult, list[StagedArtifact]]:
        claims = ["claim-001"]
        evidence_ids = [f"{envelope.task_id}:claims.json"] if self.supported else []
        staged = store.stage_json(
            envelope.task_id,
            "claims.json",
            {
                "claims": claims,
                "evidence_ids": evidence_ids,
                "agent_id": self.agent_id,
            },
        )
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
            task_event_ids=[],
        )
        return result, [staged]
