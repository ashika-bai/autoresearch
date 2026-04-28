import json
import tempfile
import unittest
from pathlib import Path

from autoresearch.agents import MockAgent
from autoresearch.kernel import RunControllerKernel
from autoresearch.ledger import read_records
from autoresearch.plugins import EvidenceChecker
from autoresearch.schemas import ValidationError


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

    def test_checker_execution_failure_blocks_through_kernel(self):
        """Scenario 3: failing checker injected into kernel blocks acceptance."""
        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-006")
            outcome = kernel.run_task(
                MockAgent("MockAgent", supported=True),
                checker=EvidenceChecker("1.0.0", fail_execution=True),
            )

            self.assertEqual(outcome["task_status"], "REJECTED")

            # Verify failed checker result written to checker_results.jsonl
            checker_results = read_records(
                Path(tmp) / "checker_results.jsonl"
            )
            self.assertTrue(len(checker_results) > 0)
            self.assertEqual(
                checker_results[0]["execution_status"], "failed"
            )

            # Verify block decision in task ledger
            task_ledger = read_records(Path(tmp) / "task_ledger.jsonl")
            decisions = [
                r.get("decision", {}).get("decision")
                for r in task_ledger
                if r.get("state") == "CHECKER_VALIDATED"
            ]
            self.assertIn("block", decisions)

            # Verify REJECTED in ledger
            states = [r.get("state") for r in task_ledger]
            self.assertIn("REJECTED", states)

    def test_missing_plugin_registry_blocks_run(self):
        """Plugin Registry Gate: missing plugin_registry.json blocks before dispatch."""
        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-007")
            (Path(tmp) / "plugin_registry.json").unlink()

            with self.assertRaises(ValidationError):
                kernel.run_task(MockAgent("MockAgent", supported=True))

            # Verify no ledger entries were written (gate blocked before dispatch)
            ledger = read_records(Path(tmp) / "task_ledger.jsonl")
            self.assertEqual(
                len(ledger), 0,
                "plugin gate must block before DISPATCHED is written"
            )
            # Verify no artifacts were committed
            registry_path = Path(tmp) / "artifact_registry.json"
            registry = (
                json.loads(registry_path.read_text(encoding="utf-8"))
                if registry_path.exists()
                else {}
            )
            self.assertEqual(
                len(registry), 0,
                "plugin gate must block before artifact commit"
            )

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
