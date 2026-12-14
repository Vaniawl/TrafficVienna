"""Deterministic policy and data-only worktree inputs for managed supervisor runs."""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import stat
import subprocess
import unicodedata
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from _review_evidence import validate_selection

TASK_CONTRACT_FIELDS = {"depends_on", "owned_files", "checks", "implementation_model", "reasoning_effort",
                        "review_evidence"}
REVIEW_PAYLOAD_LIMIT = 96 * 1024
UNSAFE_FILE_MODE = stat.S_IWGRP | stat.S_IWOTH | stat.S_ISUID | stat.S_ISGID | stat.S_ISVTX


def path_within(path: Path, parent: Path) -> bool:
    """Compare resolved ancestry by identity, including paths not created yet."""
    path, parent = path.resolve(), parent.resolve()
    if path.is_relative_to(parent):
        return True
    missing = []
    for ancestor in (parent, *parent.parents):
        try:
            target = ancestor.stat()
            break
        except (FileNotFoundError, NotADirectoryError):
            missing.append(unicodedata.normalize("NFC", ancestor.name).casefold())
    else:
        raise ValueError("Could not verify the containment boundary.")
    for ancestor in (path, *path.parents):
        try:
            current = ancestor.stat()
        except (FileNotFoundError, NotADirectoryError):
            continue
        if os.path.samestat(current, target):
            suffix = path.relative_to(ancestor).parts[:len(missing)]
            normalized = tuple(unicodedata.normalize("NFC", part).casefold() for part in suffix)
            return normalized == tuple(reversed(missing))
        if missing:
            # With a future boundary, both paths must share their deepest
            # existing ancestor before their prospective names can alias.
            return False
    return False


def protected_path(path: str) -> bool:
    """Apply the security policy's credential path restrictions at any depth."""
    parts = (part.casefold() for part in PurePosixPath(path).parts)
    return any(part.startswith(".env") or part in {"secrets", "credentials"} for part in parts)


def config_problem(cfg: dict) -> str | None:
    tasks = cfg["approved_backlog"]
    dependencies = {item["id"]: set(item.get("depends_on", [])) for item in tasks}
    if len(dependencies) != len(tasks):
        return "Duplicate task ID in approved_backlog"
    if "supervision" not in cfg:
        if any(TASK_CONTRACT_FIELDS.intersection(task) for task in tasks):
            return "Managed task metadata requires an explicit supervision object"
        return None
    if cfg["provider"] not in {"claude", "codex"}:
        return "Managed runs require Claude or Codex for enforceable read-only author phases"
    if "max_provider_calls" not in cfg["budget"]:
        return "Managed runs require budget.max_provider_calls for every provider"
    if "max_cost_usd" in cfg["budget"] and (cfg["provider"] != "claude" or "review" in cfg["supervision"]):
        return "Managed runs may set a cost cap only when every invocation reports cost (Claude only)"
    owners: dict[str, str] = {}
    selections = {}
    for task in tasks:
        task_id = task["id"]
        if not task.get("owned_files") or not task.get("checks"):
            return f"Managed task {task_id} requires owned_files and approved checks"
        if "reasoning_effort" in task and cfg["provider"] != "codex":
            return f"Task {task_id} can set reasoning_effort only for Codex"
        unknown = dependencies[task_id] - dependencies.keys()
        if len(task.get("depends_on", [])) != len(dependencies[task_id]):
            return f"Task {task_id} has duplicate dependencies"
        if unknown:
            return f"Task {task_id} has unknown dependencies: {', '.join(sorted(unknown))}"
        for path in task["owned_files"]:
            parsed = PurePosixPath(path)
            if (parsed.is_absolute() or parsed.as_posix() != path or not parsed.parts
                    or any(part.casefold() in {"..", ".git"} for part in parsed.parts)
                    or any(c in path for c in "\\*?[\x00\n\r")):
                return f"Task {task_id} has an invalid exact owned file path: {path!r}"
            if protected_path(path):
                return f"Task {task_id} cannot own a protected credential path"
            # Catch ambiguous ownership/ancestor paths and case-folded aliases on Mac.
            key = unicodedata.normalize("NFC", path).casefold()
            if key in owners or any(key.startswith(other + "/") or other.startswith(key + "/") for other in owners):
                return f"Owned paths overlap at {task_id}:{path}"
            owners[key] = task_id
        if len({check["id"] for check in task["checks"]}) != len(task["checks"]):
            return f"Task {task_id} has duplicate check IDs"
        for check in task["checks"]:
            command = check["argv"]
            if not Path(command[0]).is_absolute() or any("\x00" in arg for arg in command):
                return f"Task {task_id} check {check['id']} needs an absolute executable and literal argv"
        if "review_evidence" in task:
            if not cfg["worktree"].get("path"):
                return "Review evidence requires an explicit serial worktree.path"
            if not cfg["supervision"].get("review") or task.get("independent_review") == "routine":
                return f"Task {task_id} review evidence requires an authorized independent reviewer"
            selections[task_id] = task
    bases = {task["review_evidence"]["base_commit"] for task in selections.values()}
    if len(bases) > 1:
        return "Serial review evidence must share a single approved base commit"
    for task_id, task in selections.items():
        try:
            validate_selection(task["review_evidence"], {check["id"] for check in task["checks"]},
                               set(owners))
        except ValueError as error:
            return f"Task {task_id}: {error}"
    unresolved = dependencies.copy()
    while unresolved:
        ready = {task for task, required in unresolved.items() if not required.intersection(unresolved)}
        if not ready:
            return f"Task dependency cycle: {', '.join(sorted(unresolved))}"
        unresolved = {task: required for task, required in unresolved.items() if task not in ready}
    return None


def git(root: Path, *args: str) -> bytes:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1")
    return subprocess.check_output(["git", "-C", str(root), "-c", "core.fsmonitor=false",
                                    "-c", "core.hooksPath=/dev/null", *args], env=env, timeout=60)


def managed_status(root: Path) -> bytes:
    """Check checkout cleanliness without executing configured filter drivers."""
    names = git(root, "config", "--includes", "--null", "--name-only", "--list").split(b"\0")
    drivers = {os.fsdecode(name.rsplit(b".", 1)[0]) for name in names
               if name.startswith(b"filter.") and name.count(b".") >= 2}
    overrides = [
        argument
        for driver in sorted(drivers)
        for setting in ("clean=", "process=", "smudge=", "required=false")
        for argument in ("-c", f"{driver}.{setting}")
    ]
    # Check populated submodules separately so their own config cannot bypass
    # the filter overrides via a recursive Git status invocation.
    status = git(root, *overrides, "status", "--porcelain", "--untracked-files=all", "--ignore-submodules=dirty")
    if status:
        return status
    for entry in git(root, "ls-files", "--stage", "-z").split(b"\0"):
        if not entry.startswith(b"160000 "):
            continue
        _, _, name = entry.partition(b"\t")
        submodule = root / os.fsdecode(name)
        if submodule.resolve() != submodule or not path_within(submodule, root) or submodule == root:
            raise ValueError("Cannot verify a managed submodule through a symbolic link or external path.")
        if (submodule / ".git").exists() and managed_status(submodule):
            return b"Dirty submodule: " + name
    return b""


def file_digest(path: Path) -> str:
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
            raise ValueError(f"Expected a regular file without hard links: {path}")
        digest = hashlib.sha256()
        remaining = metadata.st_size
        while remaining:
            chunk = stream.read(min(remaining, 1024 * 1024))
            if not chunk:
                raise ValueError(f"File changed during scan: {path}")
            digest.update(chunk)
            remaining -= len(chunk)
        if stream.read(1) or os.fstat(descriptor).st_mtime_ns != metadata.st_mtime_ns:
            raise ValueError(f"File changed during scan: {path}")
        return digest.hexdigest()


@dataclass(frozen=True)
class ScopeSnapshot:
    head: str
    git_control: str
    files: dict[str, str]
    directories: dict[str, tuple[int, int, int]]

    @property
    def revision(self) -> str:
        data = json.dumps([self.git_control, self.files, self.directories], sort_keys=True, ensure_ascii=True)
        return f"{self.head}:{hashlib.sha256(data.encode()).hexdigest()}"

    def changed_paths(self, other: ScopeSnapshot) -> set[str]:
        return {name for name in self.files.keys() | other.files.keys()
                if self.files.get(name) != other.files.get(name)}

    def file_permissions(self, name: str) -> int:
        return stat.S_IMODE(int(self.files.get(name, "0:").split(":", 1)[0], 8))

    def unexpected_directories(self, other: ScopeSnapshot, writable: set[str]) -> set[str]:
        changed = {name for name in self.directories.keys() | other.directories.keys()
                   if self.directories.get(name) != other.directories.get(name)}
        added = (other.files.keys() - self.files.keys()) & writable
        removed = (self.files.keys() - other.files.keys()) & writable
        needed_additions = {str(parent) for name in added for parent in PurePosixPath(name).parents}
        needed_removals = {str(parent) for name in removed for parent in PurePosixPath(name).parents}
        return (changed - (needed_additions - self.directories.keys())
                - (needed_removals - other.directories.keys()))


def scan_worktree(root: Path) -> ScopeSnapshot:
    # No gitignore/exclude rules come from the candidate. A link is data and is
    # never followed. The linked worktree's .git pointer is immutable file data too.
    if root.is_symlink():
        raise ValueError("The candidate worktree root changed to a symbolic link")
    root = root.resolve()
    if not root.is_dir():
        raise ValueError("The candidate worktree root is no longer a directory")

    def walk_error(exc):
        raise exc

    files = {}
    directories = {}
    for directory, subdirs, names in os.walk(root, followlinks=False, onerror=walk_error):
        parent = Path(directory)
        metadata = parent.lstat()
        if not stat.S_ISDIR(metadata.st_mode) or parent.resolve() != parent:
            raise ValueError(f"Directory changed to a symbolic link during scan: {parent}")
        directories[parent.relative_to(root).as_posix()] = (
            stat.S_IMODE(metadata.st_mode), metadata.st_dev, metadata.st_ino)
        for name in list(subdirs):
            if (parent / name).is_symlink():
                subdirs.remove(name)
                names.append(name)
        for name in names:
            path = parent / name
            relative = path.relative_to(root).as_posix()
            metadata = path.lstat()
            mode = metadata.st_mode
            if protected_path(relative):
                # Detect persistent changes without loading credential contents.
                content = f"metadata:{metadata.st_dev}:{metadata.st_ino}:{metadata.st_size}:" \
                          f"{metadata.st_mtime_ns}:{metadata.st_ctime_ns}"
            elif stat.S_ISREG(mode):
                content = file_digest(path)
            elif stat.S_ISLNK(mode):
                content = f"link:{os.readlink(path)}"
            else:
                raise ValueError(f"Cannot capture special file: {path}")
            files[relative] = f"{mode:o}:{content}"
    head = git(root, "rev-parse", "--verify", "HEAD").decode().strip()
    branch = git(root, "symbolic-ref", "-q", "HEAD")
    index = git(root, "ls-files", "-v", "--stage", "-z")
    control = hashlib.sha256(branch + b"\0" + index).hexdigest()
    return ScopeSnapshot(head, control, files, directories)


def approved_executable(check: dict, root: Path) -> Path:
    executable = Path(check["argv"][0])
    resolved = executable.resolve(strict=True)
    if (path_within(resolved, root) or resolved != executable
            or not resolved.is_file() or not os.access(resolved, os.X_OK)):
        raise ValueError("Check executable must be an executable regular file outside the candidate worktree")
    if file_digest(resolved) != check["sha256"]:
        raise ValueError("Check executable SHA-256 differs from the approved configuration")
    return resolved


def pin_executable(check: dict, root: Path, directory: Path) -> Path:
    source = approved_executable(check, root)
    pinned = directory / "approved-check"
    descriptor = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream, pinned.open("xb") as output:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("Check executable changed before it could be pinned")
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            output.write(block)
    if file_digest(pinned) != check["sha256"]:
        raise ValueError("Check executable changed before it could be pinned")
    pinned.chmod(0o700)
    return pinned


def review_diff(root: Path, snapshot: ScopeSnapshot, owned_files: list[str],
                initial_modes: list[str] | None = None) -> str:
    """Use Git's immutable HEAD blobs and candidate bytes as data, without executing diff drivers."""
    if any(protected_path(name) for name in owned_files):
        raise ValueError("Automatic review cannot read protected credential paths")
    changes = []
    for index, name in enumerate(owned_files):
        path = root / name
        base = git(root, "ls-tree", "-l", "-z", snapshot.head, "--", f":(literal){name}")
        before, before_mode = b"", "absent"
        if base:
            metadata = base.split(b"\t", 1)[0].split()
            if metadata[1] != b"blob" or metadata[0] == b"120000" or int(metadata[3]) > REVIEW_PAYLOAD_LIMIT:
                raise ValueError(f"Cannot automatically review non-text or oversized base file {name}")
            before_mode = f"{stat.S_IMODE(int(metadata[0], 8)):04o}"
            before = git(root, "cat-file", "blob", metadata[2].decode())
        if initial_modes is not None:
            before_mode = initial_modes[index]
        after, after_mode = b"", "absent"
        if name in snapshot.files:
            if path.parent.resolve() != path.parent or path.is_symlink():
                raise ValueError(f"Cannot automatically review symbolic-link file {name}")
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(descriptor, "rb") as stream:
                metadata = os.fstat(descriptor)
                if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
                    raise ValueError(f"Cannot automatically review non-regular or hard-linked file {name}")
                permissions = stat.S_IMODE(metadata.st_mode)
                if permissions & UNSAFE_FILE_MODE:
                    raise ValueError(f"Cannot automatically review unsafe file permissions for {name}")
                after = stream.read(REVIEW_PAYLOAD_LIMIT + 1)
            if len(after) > REVIEW_PAYLOAD_LIMIT:
                raise ValueError(f"Cannot automatically review oversized candidate file {name}")
            if f"{metadata.st_mode:o}:{hashlib.sha256(after).hexdigest()}" != snapshot.files[name]:
                raise ValueError(f"Candidate file differs from its reviewed snapshot: {name}")
            after_mode = f"{permissions:04o}"
        if before == after and before_mode == after_mode:
            continue
        if b"\x00" in before or b"\x00" in after:
            raise ValueError(f"Cannot automatically review binary file {name}")
        # Include final newline information independently of unified-diff rendering.
        try:
            lines = list(difflib.unified_diff(before.decode().splitlines(keepends=True),
                                              after.decode().splitlines(keepends=True),
                                              fromfile=f"a/{name}", tofile=f"b/{name}"))
        except UnicodeDecodeError as exc:
            raise ValueError(f"Cannot automatically review non-UTF-8 file {name}") from exc
        changes.append({"path": name, "before_mode": before_mode, "after_mode": after_mode,
                        "before_final_newline": before.endswith(b"\n"),
                        "after_final_newline": after.endswith(b"\n"), "diff": lines})
    payload = json.dumps(changes, indent=2, ensure_ascii=True)
    if len(payload) > REVIEW_PAYLOAD_LIMIT:
        raise ValueError("Task diff exceeds the automatic review payload limit")
    return payload
