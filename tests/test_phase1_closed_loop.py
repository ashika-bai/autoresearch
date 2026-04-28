import tempfile
import unittest
from pathlib import Path

from autoresearch.agents import MockAgent
from autoresearch.kernel import RunControllerKernel
from autoresearch.ledger import read_records


class Phase1ClosedLoopTests(unittest.TestCase):
    def test_supported_claim_reaches_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-001")
            outcome = kernel.run_task(MockAgent("MockAgent", supported=True))

            self.assertEqual(outcome["task_status"], "ACCEPTED")
            self.assertTrue((Path(tmp) / "final_report.md").exists())
            ledger = read_records(Path(tmp) / "task_ledger.jsonl")
            self.assertIn("ACCEPTED", [record.get("state") for record in ledger])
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
            staged = kernel.store.stage_json("task-001", "claims.json", {"claims": ["claim-001"]})

            with self.assertRaises(Exception):
                kernel.store.read_committed_json(staged.path)


if __name__ == "__main__":
    unittest.main()
