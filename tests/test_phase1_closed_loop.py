import tempfile
import unittest
from pathlib import Path

from autoresearch.agents import MockAgent
from autoresearch.kernel import RunControllerKernel
from autoresearch.ledger import read_records
from autoresearch.plugins import EvidenceChecker, decision_from_checker
from autoresearch.schemas import (
    AcceptanceCriteria,
    CheckerInput,
)


class Phase1ClosedLoopTests(unittest.TestCase):
    def test_supported_claim_reaches_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-001")
            outcome = kernel.run_task(MockAgent("MockAgent", supported=True))

            self.assertEqual(outcome["task_status"], "ACCEPTED")
            self.assertTrue((Path(tmp) / "final_report.md").exists())
            ledger = read_records(Path(tmp) / "task_ledger.jsonl")
            self.assertIn(
                "ACCEPTED", [record.get("state") for record in ledger]
            )
            report = (Path(tmp) / "final_report.md").read_text(encoding="utf-8")
            self.assertIn("claim-001", report)
            self.assertIn("task-001:claims.json", report)

    def test_unsupported_claim_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-002")
            outcome = kernel.run_task(MockAgent("MockAgent", supported=False))

            self.assertEqual(outcome["task_status"], "REJECTED")
            report = (Path(tmp) / "final_report.md").read_text(encoding="utf-8")
            self.assertNotIn("claim-001", report)

    def test_staged_artifact_read_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-003")
            staged = kernel.store.stage_json(
                "task-001", "claims.json", {"claims": ["claim-001"]}
            )

            with self.assertRaises(Exception):
                kernel.store.read_committed_json(staged.path)

    def test_checker_execution_failure_blocks_acceptance(self):
        """Scenario 3: required checker execution failure with block policy."""
        checker = EvidenceChecker(version="1.0.0", fail_execution=True)
        result = checker.run(
            CheckerInput(
                checker_id="evidence_checker",
                run_id="run-004",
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
        decision = decision_from_checker(result)
        self.assertEqual(decision.decision, "block")

    def test_task_events_recorded_in_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-005")
            kernel.run_task(MockAgent("MockAgent", supported=True))

            ledger = read_records(Path(tmp) / "task_ledger.jsonl")
            event_types = [
                record.get("event", {}).get("event_type")
                for record in ledger
                if record.get("state") == "TASK_EVENT"
            ]
            self.assertIn("STARTED", event_types)
            self.assertIn("SUBMITTED", event_types)


if __name__ == "__main__":
    unittest.main()
