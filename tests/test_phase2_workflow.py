import json
import tempfile
import unittest
from pathlib import Path

from autoresearch.agents import IdeaLeadMockAgent, ResearchLeadMockAgent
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


    def test_phase2_workflow_accepts_research_and_idea_synthesis(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            kernel = RunControllerKernel(run_dir, run_id="run-004")

            outcome = kernel.run_phase2_workflow()

            self.assertEqual(outcome["research_status"], "ACCEPTED")
            self.assertEqual(outcome["idea_status"], "ACCEPTED")
            registry = json.loads(
                (run_dir / "artifact_registry.json").read_text(encoding="utf-8")
            )
            for artifact_id in [
                "research-task:source_claims.json",
                "research-task:evidence_graph.json",
                "research-task:lead_synthesis/research_synthesis.json",
                "idea-task:hypothesis_registry.json",
                "idea-task:mechanism_designs.json",
                "idea-task:lead_synthesis/idea_synthesis.json",
            ]:
                self.assertIn(artifact_id, registry)
            run_state = json.loads(
                (run_dir / "run_state.json").read_text(encoding="utf-8")
            )
            self.assertEqual(run_state["current_phase"], "phase2")
            self.assertIn(
                "research-task:lead_synthesis/research_synthesis.json",
                run_state["accepted_handoffs"],
            )
            self.assertIn(
                "idea-task:lead_synthesis/idea_synthesis.json",
                run_state["accepted_handoffs"],
            )

    def test_handoff_gate_blocks_missing_research_synthesis(self):
        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-005")
            kernel._ensure_phase2_registries()

            with self.assertRaisesRegex(ValidationError, "research synthesis"):
                kernel._validate_phase2_handoff([])

    def test_handoff_gate_blocks_raw_research_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-006")
            kernel._ensure_phase2_registries()

            with self.assertRaisesRegex(ValidationError, "raw ResearchLead"):
                kernel._validate_phase2_handoff([
                    "research-task:lead_synthesis/research_synthesis.json",
                    "research-task:source_claims.json",
                ])

    def test_handoff_gate_blocks_unaccepted_synthesis(self):
        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-007")
            kernel._ensure_phase2_registries()
            staged = kernel.store.stage_json(
                "research-task",
                "lead_synthesis/research_synthesis.json",
                {"claims": ["research-synthesis-accepted"], "lead_synthesis": {}},
            )
            committed = kernel.store.commit(staged)

            with self.assertRaisesRegex(ValidationError, "not accepted"):
                kernel._validate_phase2_handoff([committed.artifact_id])

    def test_phase2_rerun_returns_cached_terminal_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            kernel = RunControllerKernel(run_dir, run_id="run-008")
            first = kernel.run_phase2_workflow()
            ledger_before = (run_dir / "task_ledger.jsonl").read_text(encoding="utf-8")

            second = kernel.run_phase2_workflow()
            ledger_after = (run_dir / "task_ledger.jsonl").read_text(encoding="utf-8")

            self.assertEqual(first, second)
            self.assertEqual(ledger_before, ledger_after)


    def test_idea_lead_blocked_when_reading_raw_research_artifact_directly(self):
        from autoresearch.agents import IdeaLeadMockAgent, ResearchLeadMockAgent
        from autoresearch.artifacts import StagingReadError

        class RawReadingIdeaLead(IdeaLeadMockAgent):
            def run(self, envelope, store):
                # Attempt a direct ID-based read — must be blocked.
                raw_id = "research-task:source_claims.json"
                path = store.committed_path_for(raw_id)
                if path is not None:
                    store.read_committed_json(path)
                return super().run(envelope, store)

        class PathBypassIdeaLead(IdeaLeadMockAgent):
            def run(self, envelope, store):
                # Derive a raw artifact path from the allowed synthesis path.
                synth_path = store.committed_path_for(
                    "research-task:lead_synthesis/research_synthesis.json"
                )
                if synth_path is not None:
                    raw_path = synth_path.replace(
                        "lead_synthesis/research_synthesis.json", "source_claims.json"
                    )
                    store.read_committed_json(raw_path)
                return super().run(envelope, store)

        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-009")
            kernel._ensure_phase2_registries()
            research = kernel._run_task_spec(
                ResearchLeadMockAgent("ResearchLead"),
                kernel._phase2_research_task_spec(),
            )
            self.assertEqual(research["task_status"], "ACCEPTED")
            idea_spec = kernel._phase2_idea_task_spec()
            kernel._validate_phase2_handoff(idea_spec.input_artifacts)

            # ID-based raw read must be blocked.
            with self.assertRaisesRegex(StagingReadError, "outside envelope"):
                kernel._run_task_spec(RawReadingIdeaLead("IdeaLead"), idea_spec)

            # Path-derived bypass must also be blocked.
            with self.assertRaisesRegex(StagingReadError, "outside envelope"):
                kernel._run_task_spec(PathBypassIdeaLead("IdeaLead"), idea_spec)

    def test_idea_lead_blocked_when_evidence_ids_reference_raw_research_artifact(self):
        from autoresearch.agents import IdeaLeadMockAgent, ResearchLeadMockAgent
        from autoresearch.schemas import TaskResult

        class EvidenceSmugglingIdeaLead(IdeaLeadMockAgent):
            def run(self, envelope, store):
                result, staged, events = super().run(envelope, store)
                raw_id = "research-task:source_claims.json"
                tampered = TaskResult(
                    run_id=result.run_id,
                    task_id=result.task_id,
                    agent_id=result.agent_id,
                    signal=result.signal,
                    produced_artifacts=result.produced_artifacts,
                    evidence_ids=result.evidence_ids + [raw_id],
                    claims=result.claims,
                    failed_attempts=result.failed_attempts,
                    assumptions=result.assumptions,
                    uncertainty=result.uncertainty,
                    shortcut_risks=result.shortcut_risks,
                    self_check=result.self_check,
                    criteria_check=result.criteria_check,
                    task_event_ids=result.task_event_ids,
                )
                return tampered, staged, events

        with tempfile.TemporaryDirectory() as tmp:
            kernel = RunControllerKernel(Path(tmp), run_id="run-010")
            kernel._ensure_phase2_registries()
            research = kernel._run_task_spec(
                ResearchLeadMockAgent("ResearchLead"),
                kernel._phase2_research_task_spec(),
            )
            self.assertEqual(research["task_status"], "ACCEPTED")
            idea_spec = kernel._phase2_idea_task_spec()
            kernel._validate_phase2_handoff(idea_spec.input_artifacts)

            with self.assertRaisesRegex(ValidationError, "outside allowed"):
                kernel._run_task_spec(EvidenceSmugglingIdeaLead("IdeaLead"), idea_spec)


if __name__ == "__main__":
    unittest.main()
