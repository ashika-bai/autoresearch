import tempfile
import unittest
from pathlib import Path

from autoresearch.artifacts import ArtifactStore
from autoresearch.plugins import (
    Phase2GraphIntegrityChecker,
    Phase2HypothesisReferenceChecker,
    Phase2SynthesisIntegrityChecker,
)
from autoresearch.schemas import AcceptanceCriteria, CheckerInput


def checker_input(checker_id, produced, evidence=None, inputs=None):
    return CheckerInput(
        checker_id=checker_id,
        run_id="run-001",
        task_id="research-task" if "graph" in checker_id or "synthesis" in checker_id else "idea-task",
        phase="phase2",
        input_artifacts=inputs or [],
        produced_artifacts=produced,
        evidence_ids=evidence or produced,
        claims=["research-synthesis-accepted"],
        acceptance_criteria=AcceptanceCriteria(
            must=["produce accepted synthesis"],
            should=[],
            must_not=["treat unverified paper claims as facts"],
        ),
        protocol_id=None,
        source_task_event_ids=["STARTED", "SUBMITTED"],
    )


def valid_source_claims():
    return {
        "claims": ["research-synthesis-accepted"],
        "source_claims": [
            {
                "claim_id": "claim-001",
                "source_id": "paper-001",
                "source_type": "paper",
                "statement": "paper-only support",
                "status": "proposed",
                "evidence_ids": ["evidence-001"],
                "required_actions": ["attach independent evidence for claim-001"],
            }
        ],
    }


def valid_graph_payload(trust_level="weak", claim_status="proposed"):
    return {
        "claims": ["research-synthesis-accepted"],
        "evidence_graph": {
            "graph_id": "graph-001",
            "run_id": "run-001",
            "source_claim_artifact_id": "research-task:source_claims.json",
            "evidence_artifact_ids": ["research-task:source_claims.json"],
            "evidence_records": [
                {
                    "evidence_id": "evidence-001",
                    "source_type": "paper",
                    "artifact_id": "research-task:source_claims.json",
                    "claim_ids": ["claim-001"],
                    "trust_level": trust_level,
                    "notes": ["paper support"],
                }
            ],
            "nodes": [
                {
                    "node_id": "claim-node-001",
                    "node_type": "claim",
                    "ref_id": "claim-001",
                    "label": "claim",
                    "status": claim_status,
                    "trust_level": trust_level,
                },
                {
                    "node_id": "evidence-node-001",
                    "node_type": "evidence",
                    "ref_id": "evidence-001",
                    "label": "evidence",
                    "status": "available",
                    "trust_level": trust_level,
                },
            ],
            "edges": [
                {
                    "edge_id": "edge-001",
                    "from_node_id": "evidence-node-001",
                    "to_node_id": "claim-node-001",
                    "edge_type": "supports",
                    "claim_id": "claim-001",
                    "evidence_id": "evidence-001",
                    "trust_level": trust_level,
                    "required_actions": ["attach independent evidence for claim-001"],
                }
            ],
        },
    }


def valid_synthesis_payload():
    return {
        "claims": ["research-synthesis-accepted"],
        "lead_synthesis": {
            "run_id": "run-001",
            "lead_id": "ResearchLead",
            "phase": "phase2",
            "input_task_ids": ["research-task"],
            "accepted_artifacts": [
                "research-task:source_claims.json",
                "research-task:evidence_graph.json",
                "research-task:lead_synthesis/research_synthesis.json",
            ],
            "rejected_artifacts": [],
            "claims": ["research-synthesis-accepted"],
            "assumptions": ["paper claims are low trust"],
            "unresolved_issues": ["claim-001 needs independent evidence"],
            "downstream_requirements": ["preserve uncertainty"],
            "recommended_next_tasks": ["generate hypotheses"],
            "reviewer_notes": ["required action preserved"],
            "rejected_claims": [],
            "low_confidence_findings": ["claim-001"],
            "checker_required_actions": ["attach independent evidence for claim-001"],
        },
    }


class Phase2CheckerTests(unittest.TestCase):
    def test_graph_checker_blocks_verified_claim_without_moderate_support(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            source = store.commit(store.stage_json("research-task", "source_claims.json", valid_source_claims()))
            graph = store.commit(
                store.stage_json(
                    "research-task",
                    "evidence_graph.json",
                    valid_graph_payload(trust_level="weak", claim_status="verified"),
                )
            )
            result = Phase2GraphIntegrityChecker("1.0.0").run(
                checker_input(
                    "phase2_graph_integrity_checker",
                    [source.artifact_id, graph.artifact_id],
                ),
                store=store,
            )
            self.assertEqual(result.finding_status, "blocking")
            self.assertIn("verified", result.findings[0])

    def test_synthesis_checker_blocks_missing_required_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            source = store.commit(store.stage_json("research-task", "source_claims.json", valid_source_claims()))
            graph = store.commit(store.stage_json("research-task", "evidence_graph.json", valid_graph_payload()))
            payload = valid_synthesis_payload()
            payload["lead_synthesis"]["checker_required_actions"] = []
            synth = store.commit(
                store.stage_json("research-task", "lead_synthesis/research_synthesis.json", payload)
            )
            result = Phase2SynthesisIntegrityChecker("1.0.0").run(
                checker_input(
                    "phase2_synthesis_integrity_checker",
                    [source.artifact_id, graph.artifact_id, synth.artifact_id],
                ),
                store=store,
            )
            self.assertEqual(result.finding_status, "blocking")
            self.assertIn("required actions", result.findings[0])

    def test_hypothesis_reference_checker_blocks_missing_claim_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            source = store.commit(store.stage_json("research-task", "source_claims.json", valid_source_claims()))
            research_synthesis = store.commit(
                store.stage_json(
                    "research-task",
                    "lead_synthesis/research_synthesis.json",
                    {
                        "claims": ["research-synthesis-accepted"],
                        "lead_synthesis": {
                            **valid_synthesis_payload()["lead_synthesis"],
                            "accepted_artifacts": [source.artifact_id],
                        },
                    },
                )
            )
            hyp = store.commit(
                store.stage_json(
                    "idea-task",
                    "hypothesis_registry.json",
                    {
                        "claims": ["idea-synthesis-accepted"],
                        "hypotheses": [
                            {
                                "hypothesis_id": "hyp-001",
                                "statement": "bad reference",
                                "source": "combination",
                                "expected_mechanism": "missing claim id",
                                "novelty_claim": "test",
                                "testable_predictions": ["prediction"],
                                "minimal_experiment": "experiment",
                                "falsification_criteria": ["criterion"],
                                "evidence_for": ["claim-X"],
                                "evidence_against": [],
                                "status": "proposed",
                            }
                        ],
                    },
                )
            )
            mechanisms = store.commit(
                store.stage_json(
                    "idea-task",
                    "mechanism_designs.json",
                    {
                        "claims": ["idea-synthesis-accepted"],
                        "mechanism_designs": [
                            {
                                "mechanism_id": "mechanism-001",
                                "hypothesis_id": "hyp-001",
                                "description": "design",
                                "design_steps": ["step"],
                                "required_inputs": ["input"],
                                "expected_outputs": ["output"],
                                "falsification_checks": ["check"],
                                "risks": ["risk"],
                            }
                        ],
                    },
                )
            )
            idea_synthesis = store.commit(
                store.stage_json("idea-task", "lead_synthesis/idea_synthesis.json", valid_synthesis_payload())
            )
            result = Phase2HypothesisReferenceChecker("1.0.0").run(
                checker_input(
                    "phase2_hypothesis_reference_checker",
                    [hyp.artifact_id, mechanisms.artifact_id, idea_synthesis.artifact_id],
                    inputs=[research_synthesis.artifact_id],
                ),
                store=store,
            )
            self.assertEqual(result.finding_status, "blocking")
            self.assertIn("claim-X", result.findings[0])


    def test_graph_checker_blocks_verified_claim_with_proposed_graph_node(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            claims = valid_source_claims()
            claims["source_claims"][0]["status"] = "verified"
            source = store.commit(store.stage_json("research-task", "source_claims.json", claims))
            # Graph node status is "proposed" (not "verified") but claim says "verified"
            graph = store.commit(
                store.stage_json(
                    "research-task",
                    "evidence_graph.json",
                    valid_graph_payload(trust_level="moderate", claim_status="proposed"),
                )
            )
            result = Phase2GraphIntegrityChecker("1.0.0").run(
                checker_input(
                    "phase2_graph_integrity_checker",
                    [source.artifact_id, graph.artifact_id],
                ),
                store=store,
            )
            self.assertEqual(result.finding_status, "blocking")
            self.assertIn("verified", result.findings[0])

    def test_synthesis_checker_blocks_missing_graph_edge_required_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            source = store.commit(store.stage_json("research-task", "source_claims.json", valid_source_claims()))
            graph_payload = valid_graph_payload()
            graph_payload["evidence_graph"]["edges"][0]["required_actions"] = ["graph-specific action"]
            graph = store.commit(store.stage_json("research-task", "evidence_graph.json", graph_payload))
            payload = valid_synthesis_payload()
            # synthesis only has the source claim action, not the graph edge action
            payload["lead_synthesis"]["checker_required_actions"] = ["attach independent evidence for claim-001"]
            synth = store.commit(
                store.stage_json("research-task", "lead_synthesis/research_synthesis.json", payload)
            )
            result = Phase2SynthesisIntegrityChecker("1.0.0").run(
                checker_input(
                    "phase2_synthesis_integrity_checker",
                    [source.artifact_id, graph.artifact_id, synth.artifact_id],
                ),
                store=store,
            )
            self.assertEqual(result.finding_status, "blocking")
            self.assertIn("graph-specific action", str(result.findings))


if __name__ == "__main__":
    unittest.main()
