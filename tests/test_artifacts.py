import json
import tempfile
import unittest
from pathlib import Path

from autoresearch.artifacts import (
    ArtifactStore,
    HashMismatchError,
    StagingReadError,
    sha256_text,
)


class ArtifactTests(unittest.TestCase):
    def test_commit_moves_staged_artifact_to_committed_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            staged = store.stage_json(
                "task-001", "claims.json", {"claims": ["claim-001"]}
            )
            artifact = store.commit(staged)

            self.assertTrue(Path(artifact.path).exists())
            self.assertTrue(artifact.immutable)
            registry = json.loads(
                (Path(tmp) / "artifact_registry.json").read_text()
            )
            self.assertIn(artifact.artifact_id, registry)

    def test_downstream_read_rejects_staging_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            staged = store.stage_json(
                "task-001", "claims.json", {"claims": ["claim-001"]}
            )

            with self.assertRaises(StagingReadError):
                store.read_committed_json(staged.path)

    def test_sha256_text_is_stable(self):
        self.assertEqual(sha256_text("abc"), sha256_text("abc"))

    def test_commit_rejects_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            staged = store.stage_json(
                "task-001", "claims.json", {"claims": ["claim-001"]}
            )
            # Tamper with the staged file
            Path(staged.path).write_text("tampered content", encoding="utf-8")

            with self.assertRaises(HashMismatchError):
                store.commit(staged)

    def test_commit_writes_protocol_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            staged = store.stage_json(
                "task-001", "claims.json", {"claims": ["claim-001"]}
            )
            store.commit(staged)

            protocols = [
                json.loads(line)
                for line in (Path(tmp) / "protocols.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
            ]
            statuses = [p["status"] for p in protocols]
            self.assertIn("staging", statuses)
            self.assertIn("validated", statuses)
            self.assertIn("committed", statuses)


if __name__ == "__main__":
    unittest.main()
