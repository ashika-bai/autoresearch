import json
import tempfile
import unittest
from pathlib import Path

from autoresearch.artifacts import (
    ArtifactStore,
    StagingReadError,
    sha256_text,
)


class ArtifactTests(unittest.TestCase):
    def test_commit_moves_staged_artifact_to_committed_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            staged = store.stage_json("task-001", "claims.json", {"claims": ["claim-001"]})
            artifact = store.commit(staged.artifact_id)

            self.assertTrue(Path(artifact.path).exists())
            self.assertTrue(artifact.immutable)
            registry = json.loads((Path(tmp) / "artifact_registry.json").read_text())
            self.assertIn(artifact.artifact_id, registry)

    def test_downstream_read_rejects_staging_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            staged = store.stage_json("task-001", "claims.json", {"claims": ["claim-001"]})

            with self.assertRaises(StagingReadError):
                store.read_committed_json(staged.path)

    def test_sha256_text_is_stable(self):
        self.assertEqual(sha256_text("abc"), sha256_text("abc"))


if __name__ == "__main__":
    unittest.main()
