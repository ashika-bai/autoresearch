import json
import tempfile
import unittest
from pathlib import Path

from autoresearch.agents import ResearchLeadMockAgent
from autoresearch.kernel import RunControllerKernel
from autoresearch.schemas import ValidationError


class Phase2WorkflowTests(unittest.TestCase):
    def test_phase2_registry_setup_adds_scoped_checkers(self):
        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-001")
            kernel._ensure_phase2_registries()

            registry = json.loads(
                (Path(tmp) / "checker_registry.json").read_text(encoding="utf-8")
            )
            self.assertIn("phase2_graph_integrity_checker", registry)
            self.assertEqual(
                registry["phase2_graph_integrity_checker"]["applies_to"],
                ["phase2_research"],
            )
            self.assertIn("phase2_hypothesis_reference_checker", registry)
            self.assertEqual(
                registry["phase2_hypothesis_reference_checker"]["applies_to"],
                ["phase2_idea"],
            )

    def test_research_task_spec_can_run_without_hypothesis_checker(self):
        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-002")
            kernel._ensure_phase2_registries()
            spec = kernel._phase2_research_task_spec()

            outcome = kernel._run_task_spec(
                ResearchLeadMockAgent("ResearchLead"),
                spec,
            )

            self.assertEqual(outcome["task_status"], "ACCEPTED")

    def test_phase1_extra_required_checker_still_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-003")
            registry = json.loads(
                (Path(tmp) / "checker_registry.json").read_text(encoding="utf-8")
            )
            registry["extra_checker"] = {
                "checker_id": "extra_checker",
                "version": "1.0.0",
                "owner_plugin_id": "checker_plugin",
                "checker_type": "deterministic",
                "applies_to": ["claims"],
                "required": True,
                "input_schema_version": "0.8.0",
                "output_schema_version": "0.8.0",
                "timeout_seconds": 30,
                "retry_policy": "none",
                "on_execution_failure": "block",
            }
            (Path(tmp) / "checker_registry.json").write_text(
                json.dumps(registry, sort_keys=True, indent=2),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValidationError, "extra_checker"):
                kernel.run_task(ResearchLeadMockAgent("ResearchLead"))


if __name__ == "__main__":
    unittest.main()
