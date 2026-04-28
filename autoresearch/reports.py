from __future__ import annotations

from pathlib import Path


def write_final_report(
    path: Path,
    accepted_claims: list[str],
    evidence_ids: list[str],
    artifact_ids: list[str],
) -> None:
    lines = ["# Final Report", ""]
    if not accepted_claims:
        lines.extend(["No publishable claims.", ""])
    else:
        lines.extend(["## Accepted Claims", ""])
        for claim in accepted_claims:
            lines.append(f"- {claim}")
        lines.extend(["", "## Evidence", ""])
        for evidence_id in evidence_ids:
            lines.append(f"- {evidence_id}")
        lines.extend(["", "## Artifacts", ""])
        for artifact_id in artifact_ids:
            lines.append(f"- {artifact_id}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
