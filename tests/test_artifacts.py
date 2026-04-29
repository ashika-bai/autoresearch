import json
import os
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

    def test_read_rejects_non_committed_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            # Write an arbitrary JSON file outside committed dir
            arbitrary = Path(tmp) / "run_manifest.md"
            arbitrary.write_text('{"key": "value"}', encoding="utf-8")

            with self.assertRaises(StagingReadError):
                store.read_committed_json(str(arbitrary))

    def test_read_rejects_unregistered_committed_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            # Commit a real artifact so registry exists
            staged = store.stage_json(
                "task-001", "claims.json", {"claims": ["claim-001"]}
            )
            store.commit(staged)

            # Create a file in committed dir that's not in the registry
            unregistered = (
                Path(tmp) / "artifacts" / "committed" / "unregistered.json"
            )
            unregistered.parent.mkdir(parents=True, exist_ok=True)
            unregistered.write_text('{"fake": true}', encoding="utf-8")

            with self.assertRaises(StagingReadError):
                store.read_committed_json(str(unregistered))

    def test_read_rejects_tampered_committed_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            staged = store.stage_json(
                "task-001", "claims.json", {"claims": ["claim-001"]}
            )
            artifact = store.commit(staged)

            # Tamper with the committed file
            Path(artifact.path).write_text('{"tampered": true}', encoding="utf-8")

            with self.assertRaises(HashMismatchError):
                store.read_committed_json(artifact.path)

    def test_relative_run_dir_commit_and_read(self):
        """ArtifactStore with relative run_dir resolves paths correctly."""
        original_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                os.chdir(tmp)
                store = ArtifactStore(Path("runs/r1"))
                staged = store.stage_json(
                    "task-001", "claims.json", {"claims": ["claim-001"]}
                )
                artifact = store.commit(staged)
                data = store.read_committed_json(artifact.path)
                self.assertEqual(data["claims"], ["claim-001"])
            finally:
                os.chdir(original_cwd)

    def test_stage_json_rejects_parent_traversal_in_filename(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            with self.assertRaises(ValueError):
                store.stage_json(
                    "task-001", "../../../run_manifest.md",
                    {"claims": ["claim-001"]},
                )

    def test_stage_json_accepts_slash_in_nested_filename(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            staged = store.stage_json(
                "task-001", "subdir/claims.json",
                {"claims": ["claim-001"]},
            )
            self.assertIn("subdir/claims.json", staged.artifact_id)
            self.assertTrue(Path(staged.path).exists())

    def test_stage_json_rejects_traversal_in_task_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            with self.assertRaises(ValueError):
                store.stage_json(
                    "../task-001", "claims.json",
                    {"claims": ["claim-001"]},
                )

    def test_commit_rejects_traversal_in_artifact_id_filename(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            staged = store.stage_json(
                "task-001", "claims.json", {"claims": ["claim-001"]}
            )
            # Forge a StagedArtifact with a traversal artifact_id
            from autoresearch.artifacts import StagedArtifact
            forged = StagedArtifact(
                artifact_id="task-001:../../../run_manifest.md",
                path=staged.path,
                expected_sha256=staged.expected_sha256,
                produced_by_task="task-001",
            )
            with self.assertRaises(ValueError):
                store.commit(forged)

    def test_commit_rejects_produced_by_task_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))
            staged = store.stage_json(
                "task-001", "claims.json", {"claims": ["claim-001"]}
            )
            from autoresearch.artifacts import StagedArtifact
            forged = StagedArtifact(
                artifact_id="task-002:claims.json",
                path=staged.path,
                expected_sha256=staged.expected_sha256,
                produced_by_task="task-001",
            )
            with self.assertRaises(ValueError):
                store.commit(forged)

    def test_stage_json_accepts_safe_nested_artifact_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))

            staged = store.stage_json(
                "research-task",
                "lead_synthesis/research_synthesis.json",
                {"claims": ["research-synthesis-accepted"]},
            )
            artifact = store.commit(staged)

            self.assertEqual(
                artifact.artifact_id,
                "research-task:lead_synthesis/research_synthesis.json",
            )
            data = store.read_committed_json(artifact.path)
            self.assertEqual(data["claims"], ["research-synthesis-accepted"])

    def test_stage_json_rejects_nested_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp))

            with self.assertRaises(ValueError):
                store.stage_json("research-task", "lead_synthesis/../claims.json", {})

            with self.assertRaises(ValueError):
                store.stage_json("research-task", "/absolute/claims.json", {})

            with self.assertRaises(ValueError):
                store.stage_json("research-task", "lead_synthesis\\claims.json", {})


if __name__ == "__main__":
    unittest.main()
