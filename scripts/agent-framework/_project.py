"""Validated project-owned adapter and team settings."""
from __future__ import annotations

import re
import json
import hashlib
from pathlib import Path
from _lib import REPO_ROOT


# Provider folders are filtered only while exporting a new product. A normal
# render continues to use manifest provenance for every stale-file removal.
PROVIDER_EXPORT_PATHS = {
    "claude": ("CLAUDE.md", ".claude"),
    "codex": (".codex",),
    "jetbrains": (".aiassistant",),
    "kimi": (".kimi-code",),
    "opencode": ("opencode.json", ".opencode"),
}
PROVIDERS = tuple(PROVIDER_EXPORT_PATHS)
# Incoming framework releases advertise this version before their updater can run.
PROVIDER_SELECTION_VERSION = 1
COMPACT_EXPORT_VERSION = 1
COMPACT_PROFILE = "compact-apple"
COMPACT_OMITTED_SKILLS = frozenset({
    "appium", "finmatics", "jira", "playwright", "rest-openapi", "sap-s4hana",
    "selenium", "servicenow", "sql-database-design", "tricentis-qtest",
    "tricentis-tosca", "uipath", "worksoft-certify", "zephyr-scale",
})
COMPACT_OMITTED_PATHS = (
    "agent-framework/design-system/brand",
    "agent-framework/design-system/generated",
    *(f"agent-framework/canonical/skills/{skill}" for skill in sorted(COMPACT_OMITTED_SKILLS)),
)


def normalize_providers(selection: object) -> tuple[str, ...]:
    if not isinstance(selection, list) or not selection:
        raise ValueError("agent_framework.providers must be a non-empty list of provider IDs")
    for provider in selection:
        if not isinstance(provider, str) or provider not in PROVIDER_EXPORT_PATHS:
            raise ValueError(f"Unknown agent provider {provider!r}; choose from {', '.join(PROVIDERS)}")
    return tuple(provider for provider in PROVIDERS if provider in selection)


def excluded_provider_paths(providers: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(path for provider, paths in PROVIDER_EXPORT_PATHS.items()
                 if provider not in providers for path in paths)


def framework_options(root: Path) -> dict:
    import yaml

    path = root / "project.yaml"
    if not path.exists():
        return {}
    try:
        project = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid project.yaml: {exc}") from exc
    if isinstance(project, dict):
        framework = project.get("agent_framework")
        if isinstance(framework, dict):
            return framework
    return {}


def provider_options(root: Path = REPO_ROOT) -> tuple[str, ...] | None:
    """Read the explicit provider selection; omission renders all adapters."""
    framework = framework_options(root)
    return normalize_providers(framework["providers"]) if "providers" in framework else None


def compact_export(root: Path = REPO_ROOT) -> bool:
    framework = framework_options(root)
    if "payload_profile" not in framework:
        return False
    if framework["payload_profile"] != COMPACT_PROFILE:
        raise ValueError(f"agent_framework.payload_profile must be {COMPACT_PROFILE!r}")
    return True


def supports_provider_selection(root: Path) -> bool:
    settings = root / "scripts/agent-framework/_project.py"
    return settings.is_file() and (
        f"PROVIDER_SELECTION_VERSION = {PROVIDER_SELECTION_VERSION}"
        in settings.read_text(encoding="utf-8").splitlines()
    )


def supports_compact_export(root: Path) -> bool:
    settings = root / "scripts/agent-framework/_project.py"
    return settings.is_file() and (
        f"COMPACT_EXPORT_VERSION = {COMPACT_EXPORT_VERSION}"
        in settings.read_text(encoding="utf-8").splitlines()
    )


def opencode_options(role_ids: set[str]) -> tuple[bool, dict[str, str]]:
    import yaml

    path = REPO_ROOT / "project.yaml"
    project = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    if project is None:
        project = {}
    if not isinstance(project, dict):
        raise SystemExit("project.yaml must contain a mapping")
    framework = project.get("agent_framework", {})
    if framework is None:
        framework = {}
    if not isinstance(framework, dict):
        raise SystemExit("agent_framework must contain a mapping")
    options = framework.get("opencode", {})
    if not isinstance(options, dict) or set(options) - {"preserve_project_config", "role_aliases"}:
        raise SystemExit("agent_framework.opencode has unknown or invalid options")
    preserve = options.get("preserve_project_config", False)
    aliases = options.get("role_aliases", {})
    if type(preserve) is not bool or not isinstance(aliases, dict):
        raise SystemExit("OpenCode preservation must be boolean and role_aliases a mapping")
    for role, name in aliases.items():
        if role not in role_ids or not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
            raise SystemExit("OpenCode aliases require a known role and a safe output ID")
    names = [aliases.get(role, role) for role in role_ids]
    if len(names) != len(set(names)) or set(names) & {"af-supervised-writer", "af-supervised-readonly"}:
        raise SystemExit("OpenCode role aliases collide with another generated agent")
    if preserve:
        config = REPO_ROOT / "opencode.json"
        if config.is_symlink() or not config.is_file():
            raise SystemExit("OpenCode preservation requires an existing regular opencode.json")
        try:
            data = json.loads(config.read_text(encoding="utf-8"))
        except (ValueError, UnicodeError) as exc:
            raise SystemExit("Preserved opencode.json must contain valid UTF-8 JSON") from exc
        if not isinstance(data, dict):
            raise SystemExit("Preserved opencode.json must contain a JSON object")
        manifest_path = REPO_ROOT / "agent-framework/generated-manifest.json"
        prior = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        for name in ("af-supervised-writer", "af-supervised-readonly"):
            rel = f".opencode/agents/{name}.md"
            profile = REPO_ROOT / rel
            if any(parent.is_symlink() for parent in (REPO_ROOT / ".opencode", profile.parent, profile)):
                raise SystemExit("Preserved OpenCode mode refuses symlinked reserved profiles")
            if not profile.exists():
                continue
            entry = prior.get("files", {}).get(rel, {})
            if (not profile.is_file() or entry.get("mode") != "full"
                    or entry.get("sha256") != hashlib.sha256(profile.read_bytes()).hexdigest()):
                raise SystemExit("Preserved OpenCode mode refuses unowned or modified reserved profiles")
    return preserve, aliases


def team_options(root=None) -> dict | None:
    """Return validated opt-in team settings; omission preserves legacy behavior."""
    import yaml

    path = (root or REPO_ROOT) / "project.yaml"
    project = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    if project is None:
        project = {}
    if not isinstance(project, dict):
        raise SystemExit("project.yaml must contain a mapping")
    framework = project.get("agent_framework", {})
    if framework is None:
        framework = {}
    if not isinstance(framework, dict):
        raise SystemExit("agent_framework must contain a mapping")
    if "team" not in framework:
        return None
    team = framework["team"]
    if not isinstance(team, dict) or set(team) - {"default_mode", "max_parallel_workers", "codex_model_routing"}:
        raise SystemExit("agent_framework.team has unknown or invalid options")
    mode = team.get("default_mode", "advise")
    workers = team.get("max_parallel_workers", 3)
    model_routing = team.get("codex_model_routing", False)
    if mode not in ("advise", "execute"):
        raise SystemExit("agent_framework.team.default_mode must be advise or execute")
    if type(workers) is not int or not 1 <= workers <= 3:
        raise SystemExit("agent_framework.team.max_parallel_workers must be an integer from 1 to 3")
    if type(model_routing) is not bool:
        raise SystemExit("agent_framework.team.codex_model_routing must be a boolean")
    return {"default_mode": mode, "max_parallel_workers": workers, "codex_model_routing": model_routing}
