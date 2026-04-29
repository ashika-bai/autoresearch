import tempfile
import unittest
from pathlib import Path

from autoresearch.agents import IdeaLeadMockAgent, ResearchLeadMockAgent
from autoresearch.artifacts import ArtifactStore
from autoresearch.schemas import AcceptanceCriteria, MessageEnvelope


def envelope(task_id, receiver, input_artifacts, expected_artifacts):
    return MessageEnvelope(
        run_id="run-001",
        task_id=task_id,
        parent_task_id=None,
        idempotency_key=f"idem-{task_id}",
        sender="RunController",
        receiver=receiver,
        schema_version="0.8.0",
        input_artifacts=input_artifacts,
        expected_artifacts=expected_artifacts,
        acceptance_criteria=AcceptanceCriteria(
            must=["produce accepted synthesis"],
            should=[],
            must_not=["treat unverified paper claims as facts"],
        ),
        checker_ids=["phase2_synthesis_integrity_checker"],
        budget={},
        deadline=None,
    )


class Phase2AgentTests(unittest.TestCase):
    def test_research_lead_outputs_phase2_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            agent = ResearchLeadMockAgent("ResearchLead")
            env = envelope(
                "research-task",
                "ResearchLead",
                [],
                [
                    "source_claims.json",
                    "evidence_graph.json",
                    "lead_synthesis/research_synthesis.json",
                ],
            )

            result, staged, events = agent.run(env, store)

            self.assertEqual(result.signal, "SUBMITTED")
            self.assertEqual(
                set(result.produced_artifacts),
                {
                    "research-task:source_claims.json",
                    "research-task:evidence_graph.json",
                    "research-task:lead_synthesis/research_synthesis.json",
                },
            )
            self.assertEqual([event.event_type for event in events], ["STARTED", "SUBMITTED"])
            self.assertEqual(len(staged), 3)

    def test_idea_lead_reads_committed_research_synthesis_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            staged = store.stage_json(
                "research-task",
                "lead_synthesis/research_synthesis.json",
                {
                    "claims": ["research-synthesis-accepted"],
                    "lead_synthesis": {
                        "run_id": "run-001",
                        "lead_id": "ResearchLead",
                        "phase": "phase2",
                        "input_task_ids": ["research-task"],
                        "accepted_artifacts": ["research-task:source_claims.json"],
                        "rejected_artifacts": [],
                        "claims": ["research-synthesis-accepted"],
                        "assumptions": ["paper claims are low trust"],
                        "unresolved_issues": ["claim-002 needs more evidence"],
                        "downstream_requirements": ["preserve uncertainty"],
                        "recommended_next_tasks": ["generate hypotheses"],
                        "reviewer_notes": ["research synthesis accepted"],
                        "rejected_claims": ["claim-003"],
                        "low_confidence_findings": ["claim-002"],
                        "checker_required_actions": ["attach independent evidence for claim-002"],
                    },
                },
            )
            committed = store.commit(staged)
            agent = IdeaLeadMockAgent("IdeaLead")
            env = envelope(
                "idea-task",
                "IdeaLead",
                [committed.artifact_id],
                [
                    "hypothesis_registry.json",
                    "mechanism_designs.json",
                    "lead_synthesis/idea_synthesis.json",
                ],
            )

            result, staged_outputs, events = agent.run(env, store)

            self.assertEqual(result.signal, "SUBMITTED")
            self.assertEqual(
                set(result.produced_artifacts),
                {
                    "idea-task:hypothesis_registry.json",
                    "idea-task:mechanism_designs.json",
                    "idea-task:lead_synthesis/idea_synthesis.json",
                },
            )
            self.assertEqual([event.event_type for event in events], ["STARTED", "SUBMITTED"])
            self.assertEqual(len(staged_outputs), 3)


if __name__ == "__main__":
    unittest.main()
