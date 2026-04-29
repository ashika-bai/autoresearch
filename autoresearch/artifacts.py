from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from autoresearch.ledger import append_record
from autoresearch.schemas import Artifact, ArtifactCommitProtocol


class StagingReadError(RuntimeError):
    pass


class HashMismatchError(RuntimeError):
    pass


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate_task_id(task_id: str) -> None:
    if ".." in task_id or "/" in task_id or "\\" in task_id:
        raise ValueError(
            f"task_id {task_id!r} contains path traversal characters"
        )


def validate_artifact_filename(filename: str) -> PurePosixPath:
    if "\\" in filename:
        raise ValueError(
            f"filename {filename!r} contains path traversal characters"
        )
    pure = PurePosixPath(filename)
    if pure.is_absolute() or not pure.parts:
        raise ValueError(f"filename {filename!r} must be relative")
    if any(part in {"", ".", ".."} for part in pure.parts):
        raise ValueError(
            f"filename {filename!r} contains path traversal characters"
        )
    return pure


@dataclass(frozen=True)
class StagedArtifact:
    artifact_id: str
    path: str
    expected_sha256: str
    produced_by_task: str


class ArtifactStore:
    def __init__(self, run_dir: Path):
        self.run_dir = run_dir.resolve()
        self.staging_dir = self.run_dir / "artifacts" / "staging"
        self.committed_dir = self.run_dir / "artifacts" / "committed"
        self.registry_path = self.run_dir / "artifact_registry.json"
        self.protocols_path = self.run_dir / "protocols.jsonl"
        self.staging_dir.mkdir(parents=True, exist_ok=True)
        self.committed_dir.mkdir(parents=True, exist_ok=True)
        if not self.registry_path.exists():
            self.registry_path.write_text("{}", encoding="utf-8")

    def stage_json(self, task_id: str, filename: str, payload: dict[str, Any]) -> StagedArtifact:
        validate_task_id(task_id)
        safe_filename = validate_artifact_filename(filename)
        artifact_id = f"{task_id}:{safe_filename.as_posix()}"
        path = (self.staging_dir / task_id / Path(*safe_filename.parts)).resolve()
        if self.staging_dir not in path.parents and path != self.staging_dir:
            raise ValueError(
                f"staged path {path} escapes staging directory {self.staging_dir}"
            )
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(payload, sort_keys=True, indent=2)
        path.write_text(text, encoding="utf-8")
        staged = StagedArtifact(
            artifact_id=artifact_id,
            path=str(path),
            expected_sha256=sha256_text(text),
            produced_by_task=task_id,
        )
        self._write_protocol(
            staged.artifact_id, staged.path, "", staged.expected_sha256, "staging"
        )
        return staged

    def commit(self, staged: StagedArtifact) -> Artifact:
        # Validate artifact_id components have no path traversal
        if ":" not in staged.artifact_id:
            raise ValueError(
                f"artifact_id {staged.artifact_id!r} missing ':' separator"
            )
        task_id, filename = staged.artifact_id.split(":", 1)
        validate_task_id(task_id)
        safe_filename = validate_artifact_filename(filename)
        if staged.produced_by_task != task_id:
            raise ValueError(
                f"staged.produced_by_task {staged.produced_by_task!r} "
                f"does not match task_id {task_id!r} from artifact_id"
            )

        # Validate source is under staging/{task_id}/
        source = Path(staged.path).resolve()
        expected_staging = (self.staging_dir / task_id).resolve()
        if expected_staging not in source.parents and source != expected_staging:
            raise ValueError(
                f"commit source {source} is not under "
                f"staging directory for task {task_id!r}"
            )

        text = source.read_text(encoding="utf-8")
        digest = sha256_text(text)

        if digest != staged.expected_sha256:
            self._write_protocol(
                staged.artifact_id, staged.path, "", staged.expected_sha256, "aborted"
            )
            raise HashMismatchError(
                f"hash mismatch for {staged.artifact_id}: "
                f"expected {staged.expected_sha256[:12]}..., got {digest[:12]}..."
            )

        self._write_protocol(
            staged.artifact_id, staged.path, "", staged.expected_sha256, "validated"
        )

        registry = self._read_registry()
        destination = (self.committed_dir / task_id / Path(*safe_filename.parts)).resolve()
        if self.committed_dir not in destination.parents and destination != self.committed_dir:
            raise ValueError(
                f"commit destination {destination} escapes committed directory"
            )
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)

        artifact = Artifact(
            artifact_id=staged.artifact_id,
            path=str(destination),
            sha256=digest,
            produced_by_task=task_id,
            created_at="phase1",
            immutable=True,
        )
        registry[staged.artifact_id] = artifact.to_dict()
        self.registry_path.write_text(
            json.dumps(registry, sort_keys=True, indent=2), encoding="utf-8"
        )

        self._write_protocol(
            staged.artifact_id,
            staged.path,
            str(destination),
            staged.expected_sha256,
            "committed",
        )
        return artifact

    def read_committed_json(self, path: str) -> dict[str, Any]:
        artifact_path = Path(path).resolve()
        if self.staging_dir in artifact_path.parents:
            raise StagingReadError(
                f"downstream read from staging is blocked: {path}"
            )
        if self.committed_dir not in artifact_path.parents:
            raise StagingReadError(
                f"downstream read from non-committed path is blocked: {path}"
            )

        # Find the registered entry for this path
        registry = self._read_registry()
        registered_entry = None
        for entry in registry.values():
            if str(Path(entry["path"]).resolve()) == str(artifact_path):
                registered_entry = entry
                break

        if registered_entry is None:
            raise StagingReadError(
                f"downstream read from unregistered artifact is blocked: {path}"
            )

        text = artifact_path.read_text(encoding="utf-8")
        if sha256_text(text) != registered_entry["sha256"]:
            raise HashMismatchError(
                f"committed artifact {registered_entry['artifact_id']} "
                f"has been tampered: "
                f"expected sha256 {registered_entry['sha256'][:12]}..."
            )

        return json.loads(text)

    def _read_registry(self) -> dict[str, Any]:
        return json.loads(self.registry_path.read_text(encoding="utf-8"))

    def committed_path_for(self, artifact_id: str) -> str | None:
        """Return the committed path for an artifact ID, or None if not found."""
        registry = self._read_registry()
        entry = registry.get(artifact_id)
        return entry["path"] if entry else None

    def _write_protocol(
        self,
        artifact_id: str,
        staging_path: str,
        committed_path: str,
        expected_sha256: str,
        status: str,
    ) -> None:
        protocol = ArtifactCommitProtocol(
            artifact_id=artifact_id,
            staging_path=staging_path,
            committed_path=committed_path,
            expected_sha256=expected_sha256,
            status=status,
        )
        append_record(self.protocols_path, protocol.to_dict())


class RestrictedArtifactStore:
    """ArtifactStore wrapper that restricts committed reads to allowed artifact IDs.

    Agents receive this restricted view so they cannot read committed artifacts
    outside their envelope.input_artifacts. Staging is allowed for the current
    task_id only.
    """

    def __init__(self, store: ArtifactStore, task_id: str, allowed_read_ids: list[str]):
        self._store = store
        self._task_id = task_id
        self._allowed = set(allowed_read_ids)

    def stage_json(self, task_id: str, filename: str, payload: dict[str, Any]) -> StagedArtifact:
        if task_id != self._task_id:
            raise ValueError(
                f"agent may only stage artifacts for task {self._task_id!r}, "
                f"not {task_id!r}"
            )
        return self._store.stage_json(task_id, filename, payload)

    def committed_path_for(self, artifact_id: str) -> str | None:
        if artifact_id not in self._allowed:
            raise StagingReadError(
                f"agent may not read committed artifact {artifact_id!r} "
                f"outside envelope.input_artifacts"
            )
        return self._store.committed_path_for(artifact_id)

    def read_committed_json(self, path: str) -> dict[str, Any]:
        # Resolve the path to its registered artifact_id and verify it's allowed.
        # The underlying store already maps path -> registry entry; we repeat the
        # lookup here so we can gate on artifact_id before delegating the read.
        from pathlib import Path as _Path
        artifact_path = _Path(path).resolve()
        registry = self._store._read_registry()
        for entry in registry.values():
            if str(_Path(entry["path"]).resolve()) == str(artifact_path):
                artifact_id = entry["artifact_id"]
                if artifact_id not in self._allowed:
                    raise StagingReadError(
                        f"agent may not read committed artifact {artifact_id!r} "
                        f"outside envelope.input_artifacts"
                    )
                break
        return self._store.read_committed_json(path)
