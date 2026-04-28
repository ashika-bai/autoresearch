import unittest

from autoresearch.schemas import (
    AcceptanceCriteria,
    CheckerResult,
    MessageEnvelope,
    TaskResult,
    ValidationError,
)


class SchemaTests(unittest.TestCase):
    def test_acceptance_criteria_rejects_flat_shape(self):
        with self.assertRaises(ValidationError):
            AcceptanceCriteria.from_dict({"criteria": ["must cite evidence"]})

    def test_message_envelope_requires_checker_ids(self):
        envelope = MessageEnvelope.from_dict(
            {
                "run_id": "run-001",
                "task_id": "task-001",
                "parent_task_id": None,
                "idempotency_key": "idem-001",
                "sender": "RunController",
                "receiver": "MockAgent",
                "schema_version": "0.6.1",
                "input_artifacts": [],
                "expected_artifacts": ["claims.json"],
                "acceptance_criteria": {
                    "must": ["claim has evidence"],
                    "should": [],
                    "must_not": ["publish unsupported claim"],
                },
                "checker_ids": ["evidence_checker"],
                "budget": {},
                "deadline": None,
            }
        )
        self.assertEqual(envelope.checker_ids, ["evidence_checker"])

    def test_task_result_has_no_authoritative_checker_results(self):
        with self.assertRaises(ValidationError):
            TaskResult.from_dict(
                {
                    "run_id": "run-001",
                    "task_id": "task-001",
                    "agent_id": "MockAgent",
                    "signal": "SUBMITTED",
                    "produced_artifacts": [],
                    "evidence_ids": [],
                    "claims": [],
                    "failed_attempts": [],
                    "assumptions": [],
                    "uncertainty": [],
                    "shortcut_risks": [],
                    "self_check": [],
                    "criteria_check": {},
                    "task_event_ids": [],
                    "checker_results": [],
                }
            )

    def test_checker_result_separates_execution_and_finding(self):
        result = CheckerResult.from_dict(
            {
                "checker_id": "evidence_checker",
                "checker_version": "1.0.0",
                "run_id": "run-001",
                "task_id": "task-001",
                "input_hash": "abc123",
                "execution_status": "completed",
                "finding_status": "blocking",
                "severity": "blocking",
                "failure_policy": "block",
                "affected_claims": ["claim-001"],
                "evidence_ids": [],
                "artifact_ids": [],
                "findings": ["claim has no evidence"],
                "required_actions": ["attach evidence"],
                "reviewer_required": True,
            }
        )
        self.assertEqual(result.execution_status, "completed")
        self.assertEqual(result.finding_status, "blocking")


if __name__ == "__main__":
    unittest.main()
