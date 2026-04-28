import tempfile
import unittest
from pathlib import Path

from autoresearch.plugins import EvidenceChecker
from autoresearch.schemas import AcceptanceCriteria, CheckerInput


class CheckerPluginTests(unittest.TestCase):
    def test_supported_claim_passes(self):
        checker = EvidenceChecker(version="1.0.0")
        result = checker.run(
            CheckerInput(
                checker_id="evidence_checker",
                run_id="run-001",
                task_id="task-001",
                phase="phase1",
                input_artifacts=[],
                produced_artifacts=["task-001:claims.json"],
                evidence_ids=["task-001:claims.json"],
                claims=["claim-001"],
                acceptance_criteria=AcceptanceCriteria(
                    must=["claim has evidence"],
                    should=[],
                    must_not=["publish unsupported claim"],
                ),
                protocol_id=None,
                source_task_event_ids=["event-001"],
            )
        )
        self.assertEqual(result.finding_status, "pass")

    def test_unsupported_claim_blocks(self):
        checker = EvidenceChecker(version="1.0.0")
        result = checker.run(
            CheckerInput(
                checker_id="evidence_checker",
                run_id="run-001",
                task_id="task-001",
                phase="phase1",
                input_artifacts=[],
                produced_artifacts=["task-001:claims.json"],
                evidence_ids=[],
                claims=["claim-001"],
                acceptance_criteria=AcceptanceCriteria(
                    must=["claim has evidence"],
                    should=[],
                    must_not=["publish unsupported claim"],
                ),
                protocol_id=None,
                source_task_event_ids=["event-001"],
            )
        )
        self.assertEqual(result.finding_status, "blocking")
        self.assertTrue(result.reviewer_required)


if __name__ == "__main__":
    unittest.main()
