"""Framework payload paths and committed export provenance."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath

APPLE_SOURCE_URL = "https://github.com/Vaniawl/ios-starter.git"

PAYLOAD_MANIFEST = "agent-framework/.framework-payload.json"
SOURCE_MARKER = "agent-framework/.framework-source"
GENERATED_MANIFEST = "agent-framework/generated-manifest.json"

# Framework payload: template-owned content with no project-specific parts. Directories
# are copied recursively. `generated-manifest.json`, `runs/`, and the review reports are
# deliberately absent — see the safety contract above.
PAYLOAD = [
    "agent-framework/canonical",
    "agent-framework/catalogs",
    "agent-framework/schemas",
    "agent-framework/providers",
    "agent-framework/design-system",
    "agent-framework/evals/rubrics.md",
    "agent-framework/evals/apple-team-scenarios.yaml",
    "agent-framework/evals/APPLE-TEAM.md",
    "agent-framework/templates",
    # Public trust anchor for template tag signatures. framework-update.yml imports it
    # before `git verify-tag`, because a hosted runner starts with an empty keyring and
    # verification would otherwise fail closed on every update forever (ADR 0001
    # decisions 2/4). Public key material only — never the private half.
    "agent-framework/trust",
    "agent-framework/VERSION",
    "agent-framework/README.md",
    "agent-framework/CONTEXT.md",
    # Framework reference documentation. `provider-research.md` is also read by eval
    # E11 (dated-source discipline); the review/verification reports are template
    # process artifacts and are deliberately NOT shipped to adopting repositories.
    "agent-framework/reports/migration-guide.md",
    "agent-framework/reports/provider-research.md",
    "agent-framework/reports/release-notes-v1.1.0.md",
    "scripts/agent-framework",
    "scripts/validate-repository.sh",
    "scripts/ci.sh",
    # Cited by the delegation policy and both lifecycle workflows (parallel writers
    # must use isolated worktrees) — validate.py fails if canonical cites it and it
    # is missing, so it is part of the payload, not optional tooling.
    "scripts/create-worktree.sh",
    "tests/agent-framework",
]
PAYLOAD_EXCLUDE_DIRS = {"__pycache__", "runs", ".git", ".pytest_cache"}
PAYLOAD_EXCLUDE_SUFFIXES = (".pyc", ".pyo")

# Scaffold files: shipped by the template but commonly customized downstream. Same
# provenance rule as payload files, tracked separately so a customized CI workflow is
# reported instead of overwritten.
SCAFFOLD_FILES = {
    ".github/workflows/quality.yml": ".github/workflows/quality.yml",
    ".github/workflows/framework-update.yml": "agent-framework/templates/framework-update.yml",
    ".github/workflows/ios-starter-framework-update.yml": "agent-framework/templates/ios-starter-framework-update.yml",
}

# Products may extend these shared entrypoints with their own build and CI gates.
# Keep those overrides outside managed ownership until explicitly adopted.
PROJECT_BUILD_GATES = {"scripts/ci.sh", "scripts/validate-repository.sh"}
SCAFFOLD_PROVENANCE = "template-hashes-v1"

def payload_files(source: Path, *, roots: list[str] | None = None) -> dict[str, Path]:
    """Map repo-relative path -> absolute source path for every payload file."""
    found: dict[str, Path] = {}
    for entry in (PAYLOAD if roots is None else roots):
        src = source / entry
        if src.is_file():
            found[entry] = src
        elif src.is_dir():
            for f in sorted(src.rglob("*")):
                if not f.is_file():
                    continue
                if set(f.relative_to(src).parts) & PAYLOAD_EXCLUDE_DIRS:
                    continue
                if f.name.endswith(PAYLOAD_EXCLUDE_SUFFIXES):
                    continue
                found[f.relative_to(source).as_posix()] = f
    return found


def payload_path(relative: str) -> bool:
    path = PurePosixPath(relative)
    return (
        relative == path.as_posix()
        and not path.is_absolute()
        and ".." not in path.parts
        and not set(path.parts) & PAYLOAD_EXCLUDE_DIRS
        and not relative.endswith(PAYLOAD_EXCLUDE_SUFFIXES)
        and any(relative == entry or relative.startswith(entry + "/") for entry in PAYLOAD)
    )


def snapshot_payload(root: Path, commit: str) -> dict:
    """Hash a product tree immediately after extraction from its source archive."""
    scaffold = {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                for name in SCAFFOLD_FILES if (root / name).is_file()}
    return {
        "framework_version": (root / "agent-framework/VERSION").read_text().strip(),
        "template": "ios-starter",
        "source_url": APPLE_SOURCE_URL,
        "source_commit": commit,
        "export_commit": commit,
        "files": {name: hashlib.sha256(path.read_bytes()).hexdigest()
                  for name, path in sorted(payload_files(root).items())},
        "scaffold_provenance": SCAFFOLD_PROVENANCE,
        "scaffold": dict(sorted(scaffold.items())),
    }


def write_export_baseline(root: Path, commit: str) -> None:
    data = snapshot_payload(root, commit)
    (root / PAYLOAD_MANIFEST).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
