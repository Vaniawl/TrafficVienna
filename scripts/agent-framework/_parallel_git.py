"""Git and exact snapshot operations for the parallel-session coordinator."""
from __future__ import annotations

import errno
import hashlib
import os
import stat
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from _supervisor_scope import ScopeSnapshot, UNSAFE_FILE_MODE, path_within

FILE_CONTENT_LIMIT = 1024 * 1024
SESSION_CONTENT_LIMIT = 8 * 1024 * 1024
PATCH_LIMIT = 32 * 1024 * 1024


def git(root: Path, *args: str, data: bytes | None = None, limit: int | None = None) -> bytes:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0")
    command = ["git", "-C", str(root), "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", *args]
    with tempfile.TemporaryFile() as output:
        result = subprocess.run(command, input=data, stdout=output, stderr=subprocess.DEVNULL,
                                timeout=30, check=False, env=env)
        if result.returncode:
            raise ValueError(f"git {args[0]} exited {result.returncode} in {root}")
        if limit is not None and output.tell() > limit:
            raise ValueError(f"git {args[0]} output exceeds the {limit}-byte limit")
        output.seek(0)
        return output.read()


def require_external_roots(repo: Path, runs: Path, worktrees: Path) -> None:
    entries = git(repo, "worktree", "list", "--porcelain", "-z").split(b"\0")
    protected = {Path(os.fsdecode(entry[len(b"worktree "):])).resolve()
                 for entry in entries if entry.startswith(b"worktree ")}
    protected.update(Path(name).resolve() for name in ("/tmp", "/var/tmp", tempfile.gettempdir()))
    if any(path_within(root, path) for root in (runs, worktrees) for path in protected):
        raise ValueError("Runs and worktree directories must be outside existing checkouts and provider-writable temporary directories")
    if path_within(runs, worktrees) or path_within(worktrees, runs):
        raise ValueError("Runs and worktree roots must be separate, non-nested directories")


def add_worktree(repo: Path, path: Path, branch: str, commit: str) -> None:
    # Evaluate attributes in the destination's effective Git configuration, which
    # may differ from the primary checkout because of Git includeIf settings.
    git(repo, "worktree", "add", "--no-checkout", "-b", branch, str(path), commit)
    if git(path, "rev-parse", "HEAD").decode().strip() != commit:
        raise ValueError(f"Unexpected base commit in {path}")
    git(path, "read-tree", commit)
    reject_checkout_filters(path)
    git(path, "checkout-index", "--all", "--index")
    if git(path, "status", "--porcelain", "--untracked-files=all"):
        raise ValueError(f"Fresh worktree is dirty at {path}")


def reject_checkout_filters(path: Path) -> None:
    names = git(path, "config", "--includes", "--null", "--name-only", "--list").split(b"\0")
    drivers = {key[7:].rsplit(b".", 1)[0] for key in names if key.startswith(b"filter.")
               and key.rsplit(b".", 1)[-1] in {b"clean", b"smudge", b"process"}}
    if not drivers:
        return
    tracked = git(path, "ls-files", "-z")
    attributes = git(path, "check-attr", "--cached", "-z", "--stdin", "filter", data=tracked).split(b"\0")
    if drivers.intersection(attributes[2::3]):
        raise ValueError(f"An effective Git checkout filter applies to tracked files in {path}")


@dataclass(frozen=True)
class FileChange:
    name: str
    contents: bytes | None
    permissions: int = 0

    @property
    def snapshot_entry(self) -> str | None:
        if self.contents is None:
            return None
        mode = stat.S_IFREG | self.permissions
        return f"{mode:o}:{hashlib.sha256(self.contents).hexdigest()}"


def capture_changes(root: Path, before: ScopeSnapshot, after: ScopeSnapshot,
                    owned: set[str], remaining_bytes: int) -> tuple[list[FileChange], int]:
    changed = before.changed_paths(after)
    if (before.head != after.head or before.git_control != after.git_control
            or changed - owned or before.unexpected_directories(after, owned)):
        raise ValueError(f"Child {root.name} changed its Git control or worktree outside owned paths")
    result = []
    initial_limit = remaining_bytes

    def reserve(name: str, size: int) -> None:
        nonlocal remaining_bytes
        if size > FILE_CONTENT_LIMIT:
            raise ValueError(f"Candidate file exceeds the {FILE_CONTENT_LIMIT}-byte limit: {name}")
        if size > remaining_bytes:
            raise ValueError(f"Candidate exceeds the {SESSION_CONTENT_LIMIT}-byte cumulative content limit")
        remaining_bytes -= size

    for name in sorted(changed):
        baseline = git(root, "ls-tree", "-l", "-z", before.head, "--", f":(literal){name}")
        if baseline:
            mode, kind, _, size = baseline.split(b"\t", 1)[0].split()
            if kind != b"blob" or mode not in {b"100644", b"100755"}:
                raise ValueError(f"Cannot integrate a non-regular baseline file: {name}")
            reserve(name, int(size))
        if name not in after.files:
            result.append(FileChange(name, None))
            continue
        path = root / name
        if path.parent.resolve() != path.parent:
            raise ValueError("Candidate path crossed a directory link")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            meta = os.fstat(stream.fileno())
            permissions = stat.S_IMODE(meta.st_mode)
            if (not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1
                    or permissions & UNSAFE_FILE_MODE or permissions not in {0o644, 0o755}):
                raise ValueError(f"Candidate cannot be represented in Git with the exact checked permissions: {name}")
            reserve(name, meta.st_size)
            contents = stream.read(meta.st_size + 1)
            if len(contents) != meta.st_size:
                raise ValueError(f"Candidate file size changed during capture: {name}")
        change = FileChange(name, contents, permissions)
        if change.snapshot_entry != after.files[name]:
            raise ValueError(f"Candidate bytes no longer match their verified snapshot: {name}")
        result.append(change)
    return result, initial_limit - remaining_bytes


def stage_changes(root: Path, before: ScopeSnapshot, changes: list[FileChange],
                  candidate_bases: dict[str, str | None]) -> None:
    for change in changes:
        parent = (root / change.name).parent
        if before.files.get(change.name) != candidate_bases[change.name] or parent.resolve() != parent:
            raise ValueError(f"Integration base conflicts with the checked candidate at {change.name}")
    entries = bytearray()
    parents_of_deleted = set()
    for change in changes:
        name, path = change.name, root / change.name
        if change.contents is None:
            path.unlink()
            parents_of_deleted.update(root / parent for parent in Path(name).parents if parent != Path("."))
            git_mode, blob = "0", "0" * len(before.head)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            flags = os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK
            flags |= os.O_EXCL if name not in before.files else 0
            fd = os.open(path, flags, change.permissions)
            with os.fdopen(fd, "wb") as stream:
                meta = os.fstat(stream.fileno())
                if (not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1
                        or (name in before.files and stat.S_IMODE(meta.st_mode) != before.file_permissions(name))):
                    raise ValueError(f"Unsafe integration target at {name}")
                stream.truncate(0)
                stream.write(change.contents)
                os.fchmod(stream.fileno(), change.permissions)
            blob = git(root, "hash-object", "-w", "--stdin", data=change.contents).decode().strip()
            git_mode = "100755" if change.permissions == 0o755 else "100644"
        entries.extend(f"{git_mode} {blob}\t".encode() + os.fsencode(name) + b"\0")
    for parent in sorted(parents_of_deleted, key=lambda path: len(path.parts), reverse=True):
        try:
            parent.rmdir()
        except OSError as error:
            if error.errno not in {errno.ENOTEMPTY, errno.EEXIST}:
                raise
    if entries:
        git(root, "update-index", "-z", "--index-info", data=bytes(entries))
        # A combined check may invoke Git against this newly staged tree. Refuse
        # any attributes introduced by candidates before running approved checks.
        reject_checkout_filters(root)


def checkpoint_commit(root: Path, tree: str, parent: str, run_id: str) -> str:
    # Produce a baseline object for dependent worktrees without advancing any ref.
    return git(root, "-c", "user.name=Agent Framework",
               "-c", "user.email=agent-framework@localhost", "commit-tree", "--no-gpg-sign", tree, "-p", parent,
               "-m", f"Parallel integration checkpoint for {run_id}").decode().strip()
