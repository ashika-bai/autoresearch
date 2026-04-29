import unittest

from autoresearch.schemas import (
    EvidenceGraph,
    EvidenceRecord,
    Hypothesis,
    LeadSynthesisArtifact,
    MechanismDesign,
    SourceClaim,
    ValidationError,
)


class Phase2SchemaTests(unittest.TestCase):
    def test_source_claim_rejects_missing_required_fields(self):
        with self.assertRaisesRegex(ValidationError, "SourceClaim missing required keys"):
            SourceClaim.from_dict(
                {
                    "claim_id": "claim-001",
                    "source_id": "paper-001",
                    "source_type": "paper",
                    "statement": "paper says the method improves recall",
                    "status": "proposed",
                    "evidence_ids": ["evidence-001"],
                }
            )

    def test_evidence_record_rejects_unknown_trust_level(self):
        with self.assertRaisesRegex(ValidationError, "EvidenceRecord.trust_level"):
            EvidenceRecord.from_dict(
                {
                    "evidence_id": "evidence-001",
                    "source_type": "paper",
                    "artifact_id": "research-task:source_claims.json",
                    "claim_ids": ["claim-001"],
                    "trust_level": "certain",
                    "notes": ["paper claim is not independently checked"],
                }
            )

    def test_evidence_graph_rejects_edge_with_missing_node(self):
        with self.assertRaisesRegex(ValidationError, "missing graph node"):
            EvidenceGraph.from_dict(
                {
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
                            "trust_level": "weak",
                            "notes": ["paper-only support"],
                        }
                    ],
                    "nodes": [
                        {
                            "node_id": "claim-node-001",
                            "node_type": "claim",
                            "ref_id": "claim-001",
                            "label": "paper claim",
                            "status": "proposed",
                            "trust_level": "weak",
                        }
                    ],
                    "edges": [
                        {
                            "edge_id": "edge-001",
                            "from_node_id": "missing-evidence-node",
                            "to_node_id": "claim-node-001",
                            "edge_type": "supports",
                            "claim_id": "claim-001",
                            "evidence_id": "evidence-001",
                            "trust_level": "weak",
                            "required_actions": [],
                        }
                    ],
                }
            )

    def test_evidence_graph_rejects_verified_claim_without_moderate_support(self):
        with self.assertRaisesRegex(ValidationError, "verified claim"):
            EvidenceGraph.from_dict(
                {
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
                            "trust_level": "weak",
                            "notes": ["paper-only support"],
                        }
                    ],
                    "nodes": [
                        {
                            "node_id": "claim-node-001",
                            "node_type": "claim",
                            "ref_id": "claim-001",
                            "label": "paper claim",
                            "status": "verified",
                            "trust_level": "weak",
                        },
                        {
                            "node_id": "evidence-node-001",
                            "node_type": "evidence",
                            "ref_id": "evidence-001",
                            "label": "paper evidence",
                            "status": "available",
                            "trust_level": "weak",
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
                            "trust_level": "weak",
                            "required_actions": [],
                        }
                    ],
                }
            )

    def test_hypothesis_rejects_unknown_source(self):
        with self.assertRaisesRegex(ValidationError, "Hypothesis.source"):
            Hypothesis.from_dict(
                {
                    "hypothesis_id": "hyp-001",
                    "statement": "combine retrieval and calibration",
                    "source": "rumor",
                    "expected_mechanism": "better filtering of weak evidence",
                    "novelty_claim": "not copied from one paper",
                    "testable_predictions": ["precision should improve"],
                    "minimal_experiment": "run deterministic smoke evaluation",
                    "falsification_criteria": ["precision does not change"],
                    "evidence_for": ["claim-001"],
                    "evidence_against": [],
                    "status": "proposed",
                }
            )

    def test_lead_synthesis_preserves_review_context(self):
        artifact = LeadSynthesisArtifact.from_dict(
            {
                "run_id": "run-001",
                "lead_id": "ResearchLead",
                "phase": "phase2",
                "input_task_ids": ["research-task"],
                "accepted_artifacts": [
                    "research-task:source_claims.json",
                    "research-task:evidence_graph.json",
                ],
                "rejected_artifacts": [],
                "claims": ["research-synthesis-accepted"],
                "assumptions": ["paper claims are unverified until supported"],
                "unresolved_issues": ["claim-002 needs independent evidence"],
                "downstream_requirements": ["IdeaLead must not treat claim-002 as verified"],
                "recommended_next_tasks": ["generate hypotheses from verified and weak evidence"],
                "reviewer_notes": ["checker required action preserved"],
                "rejected_claims": ["claim-003"],
                "low_confidence_findings": ["claim-002"],
                "checker_required_actions": ["attach independent evidence for claim-002"],
            }
        )

        self.assertEqual(artifact.rejected_claims, ["claim-003"])
        self.assertEqual(artifact.low_confidence_findings, ["claim-002"])
        self.assertEqual(
            artifact.checker_required_actions,
            ["attach independent evidence for claim-002"],
        )

    def test_mechanism_design_rejects_missing_required_fields(self):
        with self.assertRaisesRegex(ValidationError, "MechanismDesign missing required keys"):
            MechanismDesign.from_dict(
                {
                    "mechanism_id": "mechanism-001",
                    "hypothesis_id": "hyp-001",
                    "description": "calibrate weak evidence before use",
                }
            )


    def test_evidence_graph_rejects_supports_edge_from_non_evidence_node(self):
        with self.assertRaisesRegex(ValidationError, "from_node must be evidence type"):
            EvidenceGraph.from_dict(
                {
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
                            "trust_level": "weak",
                            "notes": ["paper-only support"],
                        }
                    ],
                    "nodes": [
                        {
                            "node_id": "claim-node-001",
                            "node_type": "claim",
                            "ref_id": "claim-001",
                            "label": "paper claim",
                            "status": "proposed",
                            "trust_level": "weak",
                        },
                        {
                            "node_id": "source-node-001",
                            "node_type": "source",
                            "ref_id": "paper-001",
                            "label": "paper source",
                            "status": "available",
                            "trust_level": "weak",
                        },
                    ],
                    "edges": [
                        {
                            "edge_id": "edge-001",
                            "from_node_id": "source-node-001",
                            "to_node_id": "claim-node-001",
                            "edge_type": "supports",
                            "claim_id": "claim-001",
                            "evidence_id": "evidence-001",
                            "trust_level": "weak",
                            "required_actions": [],
                        }
                    ],
                }
            )


if __name__ == "__main__":
    unittest.main()
