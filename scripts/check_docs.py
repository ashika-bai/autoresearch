#!/usr/bin/env python3
"""Validate required governance documents for the Autoresearch repository."""

from __future__ import annotations

import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "README.md",
    "VERSION",
    "CHANGELOG.md",
    "docs/VERSIONING.md",
    "docs/architecture/v2.md",
    "docs/architecture/reliability-model.md",
    "docs/architecture/git-permissions.md",
    "docs/architecture/prompt-strategy.md",
    "docs/adr/0001-adopt-v2-hypothesis-driven-architecture.md",
    "docs/adr/0002-restore-executable-control-contracts.md",
    "docs/adr/0003-add-routed-feedback-and-lead-synthesis.md",
    "docs/adr/0004-add-budget-role-artifacts-and-user-gate-waivers.md",
    "docs/adr/0005-add-operational-recovery-contract.md",
    "docs/templates/run-review-packet.md",
    ".github/CODEOWNERS",
    ".github/pull_request_template.md",
    ".github/workflows/docs-check.yml",
]

FORBIDDEN_PLACEHOLDERS = [
    re.compile(r"\bTODO\b", re.IGNORECASE),
    re.compile(r"\bTBD\b", re.IGNORECASE),
    re.compile(r"\bFIXME\b", re.IGNORECASE),
    re.compile(r"<[^>\n]+>"),
]

REQUIRED_ARCHITECTURE_TERMS = [
    "RunController",
    "IdeaLead",
    "AuditLead",
    "AcceptanceCriteria",
    "BatchEnvelope",
    "ParallelismConfig",
    "FanInConfig",
    "evidence_weighted_merge",
    "L2 Handoff Map",
    "EscalationEnvelope",
    "ESCALATED_TO_L2",
    "TaskEvent",
    "LeadSynthesisArtifact",
    "RoutedSignal",
    "run_state.json",
    "routed_signals.jsonl",
    "LEAD_SYNTHESIS_ACCEPTED",
    "ROUTED_TO_TARGET_LEAD",
    "BUDGET_EXHAUSTED",
    "BudgetState",
    "skeptic_report.json",
    "reproduction_report.json",
    "UserGateWaiver",
    "waivers.jsonl",
    "RuntimeFailureRecord",
    "TaskLease",
    "IdempotencyKey",
    "ArtifactCommitProtocol",
    "ExternalJobRecord",
    "resume_command",
    "verify-run",
    "RecoveryReport",
    "external_jobs.jsonl",
    "operator_actions.jsonl",
    "ExperimentProtocol",
    "Hypothesis",
    "Evidence",
    "Artifact",
    "CriticalFinding",
]


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    sys.exit(1)


def check_required_files() -> None:
    missing = [path for path in REQUIRED_FILES if not (ROOT / path).is_file()]
    if missing:
        fail("missing required files: " + ", ".join(missing))


def check_version() -> None:
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        fail(f"VERSION must use MAJOR.MINOR.PATCH, got {version!r}")
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    if f"## {version} " not in changelog:
        fail(f"CHANGELOG.md does not contain an entry for {version}")


def check_placeholders() -> None:
    checked_suffixes = {".md", ".yml", ".yaml"}
    for path in ROOT.rglob("*"):
        if not path.is_file() or ".git" in path.parts:
            continue
        if path.suffix not in checked_suffixes and path.name not in {"VERSION", "CODEOWNERS"}:
            continue
        text = path.read_text(encoding="utf-8")
        for pattern in FORBIDDEN_PLACEHOLDERS:
            match = pattern.search(text)
            if match:
                rel = path.relative_to(ROOT)
                fail(f"placeholder-like text {match.group(0)!r} found in {rel}")


def check_architecture_terms() -> None:
    text = (ROOT / "docs/architecture/v2.md").read_text(encoding="utf-8")
    missing = [term for term in REQUIRED_ARCHITECTURE_TERMS if term not in text]
    if missing:
        fail("architecture is missing required terms: " + ", ".join(missing))


def main() -> None:
    check_required_files()
    check_version()
    check_placeholders()
    check_architecture_terms()
    print("docs check passed")


if __name__ == "__main__":
    main()
