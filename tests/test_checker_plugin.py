import unittest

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
        self.assertEqual(result.execution_status, "completed")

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

    def test_bogus_evidence_blocks(self):
        checker = EvidenceChecker(version="1.0.0")
        result = checker.run(
            CheckerInput(
                checker_id="evidence_checker",
                run_id="run-001",
                task_id="task-001",
                phase="phase1",
                input_artifacts=[],
                produced_artifacts=["task-001:claims.json"],
                evidence_ids=["bogus:evidence"],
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
        self.assertIn("bogus:evidence", result.findings[0])

    def test_execution_failure_blocks(self):
        checker = EvidenceChecker(version="1.0.0", fail_execution=True)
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
        self.assertEqual(result.execution_status, "failed")
        self.assertEqual(result.finding_status, "inconclusive")
        self.assertTrue(result.reviewer_required)


if __name__ == "__main__":
    unittest.main()
