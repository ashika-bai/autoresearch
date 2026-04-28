import tempfile
import unittest
from pathlib import Path

from autoresearch.agents import MockAgent
from autoresearch.artifacts import ArtifactStore
from autoresearch.schemas import AcceptanceCriteria, MessageEnvelope


class MockAgentTests(unittest.TestCase):
    def test_mock_agent_submits_task_result_and_staged_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            store = ArtifactStore(run_dir)
            agent = MockAgent(agent_id="MockAgent", supported=True)
            envelope = MessageEnvelope(
                run_id="run-001",
                task_id="task-001",
                parent_task_id=None,
                idempotency_key="idem-001",
                sender="RunController",
                receiver="MockAgent",
                schema_version="0.6.1",
                input_artifacts=[],
                expected_artifacts=["claims.json"],
                acceptance_criteria=AcceptanceCriteria(
                    must=["claim has evidence"],
                    should=[],
                    must_not=["publish unsupported claim"],
                ),
                checker_ids=["evidence_checker"],
                budget={},
                deadline=None,
            )
            result, staged = agent.run(envelope, store)

            self.assertEqual(result.signal, "SUBMITTED")
            self.assertEqual(result.claims, ["claim-001"])
            self.assertEqual(len(staged), 1)
            self.assertTrue(Path(staged[0].path).exists())


if __name__ == "__main__":
    unittest.main()
