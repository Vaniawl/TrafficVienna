"""Verify the explicitly selected, data-only inputs for a serial review."""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from pathlib import Path

MAX_ARCHITECTURE = 4
MAX_OBSERVATIONS = 4
MAX_CHECKS = 12
MAX_EXCERPT_LINES = 30
MAX_SOURCE_BYTES = 64 * 1024
MAX_EXCERPT_BYTES = 2 * 1024
MAX_OBSERVATION_BYTES = 800
MAX_LOG_BYTES = 8 * 1024 * 1024
MAX_PAYLOAD_BYTES = 24 * 1024

ARCHITECTURE_PATH = re.compile(
    r"docs/(?:adr|architecture)/(?:[A-Za-z0-9][A-Za-z0-9._-]*/)*[A-Za-z0-9][A-Za-z0-9._-]*\.(?:md|txt)"
)
COMMIT = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
SHA256 = re.compile(r"[0-9a-f]{64}")
SECRET = re.compile(
    r"-----BEGIN [^-\r\n]*PRIVATE KEY-----|"
    r"\b(?:sk-[A-Za-z0-9_-]{16,}|(?:AKIA|ASIA)[A-Z0-9]{16}|gh[pousr]_[A-Za-z0-9]{20,}|"
    r"github_pat_[A-Za-z0-9_]{20,}|xox[baprs]-[A-Za-z0-9-]{12,}|eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)\b|"
    r"\b(?:api[_ -]?key|password|passwd|secret|(?:access|auth|refresh)[_ -]?token)\s*[:=]\s*['\"\x60]?[^\s'\x22\x60]+|"
    r"\bbearer\s+[A-Za-z0-9+/_.=-]{12,}|"
    r"://[^/@\s:]+:[^/@\s]+@|[?&](?:access_token|x-amz-signature|signature)=[^\s&]+",
    re.IGNORECASE,
)
CONTROL_MARKER = re.compile(r"<\|[^\n]*?\|>|\[/?INST\]|</?(?:system|assistant|tool|user)>", re.IGNORECASE)


def _validate_text(text: str, limit: int) -> None:
    if not text.strip() or any(not char.isprintable() and char != "\n" for char in text):
        raise ValueError("Review evidence must contain printable plain text.")
    if len(text.encode("utf-8")) > limit:
        raise ValueError("Review evidence text exceeds its size limit.")
    if SECRET.search(text):
        raise ValueError("Review evidence may contain a credential.")
    if CONTROL_MARKER.search(text):
        raise ValueError("Review evidence contains a model control marker.")


def validate_selection(selection: dict, check_ids: set[str], owned: set[str]) -> None:
    """Validate opt-in details that the supervisor's small schema validator cannot enforce."""
    if selection["approved"] is not True:
        raise ValueError("Independent review evidence requires explicit approval.")
    base = selection["base_commit"]
    if not COMMIT.fullmatch(base):
        raise ValueError("Review evidence needs a full pinned base commit.")
    architecture = selection.get("architecture", [])
    observations = selection.get("observations", [])
    checks = selection.get("checks", [])
    if not (architecture or observations or checks):
        raise ValueError("Select at least one reviewer evidence input.")
    if len(architecture) > MAX_ARCHITECTURE or len(observations) > MAX_OBSERVATIONS or len(checks) > MAX_CHECKS:
        raise ValueError("Too many reviewer evidence inputs.")
    if len(set(checks)) != len(checks) or not set(checks) <= check_ids:
        raise ValueError("Review evidence must select distinct, approved check IDs for this task.")
    sources = set()
    for source in architecture:
        path = source["path"]
        folded = path.casefold()
        if (len(path) > 200 or not ARCHITECTURE_PATH.fullmatch(path)
                or set(folded.split("/")) & {"secrets", "credentials"}
                or any(folded == item or folded.startswith(item + "/") or item.startswith(folded + "/")
                       for item in owned)):
            raise ValueError("Architecture evidence requires an immutable, approved documentation path.")
        if folded in sources or not SHA256.fullmatch(source["sha256"]):
            raise ValueError("Architecture evidence requires distinct paths and full SHA-256 digests.")
        sources.add(folded)
        if not 1 <= source["first_line"] <= source["last_line"] < source["first_line"] + MAX_EXCERPT_LINES:
            raise ValueError("Architecture evidence requires a bounded one-based line range.")
    for item in observations:
        head, _, fingerprint = item["revision"].partition(":")
        if head != base or not SHA256.fullmatch(fingerprint):
            raise ValueError("Review observations must pin an exact candidate revision at the approved base.")
        _validate_text(item["text"], MAX_OBSERVATION_BYTES)


def read_architecture(root, snapshot, selection: dict) -> list[dict]:
    # Local import lets validation share the Git reader without a module initialization cycle.
    from _supervisor_scope import git

    if snapshot.head != selection["base_commit"]:
        raise ValueError("Review evidence base commit differs from the candidate HEAD.")
    results = []
    for source in selection.get("architecture", []):
        name, expected = source["path"], source["sha256"]
        entry = git(root, "ls-tree", "-l", "-z", snapshot.head, "--", f":(literal){name}")
        metadata, separator, raw_path = entry.partition(b"\t")
        fields = metadata.split()
        if (not separator or raw_path != name.encode() + b"\0" or len(fields) != 4
                or fields[:2] != [b"100644", b"blob"] or int(fields[3]) > MAX_SOURCE_BYTES):
            raise ValueError("Pinned architecture source is missing, oversized, or not a regular Git document.")
        raw = git(root, "cat-file", "blob", fields[2].decode("ascii"))
        digest = hashlib.sha256(raw).hexdigest()
        working_mode, _, working_digest = snapshot.files.get(name, "").partition(":")
        if (digest != expected or not re.fullmatch(r"100(?:600|640|644)", working_mode)
                or working_digest != expected):
            raise ValueError("Pinned architecture source differs from its approval or candidate copy.")
        try:
            content = raw.decode("utf-8", errors="strict").split("\n")
        except UnicodeDecodeError:
            raise ValueError("Architecture evidence must be UTF-8.") from None
        if content[-1] == "":
            content.pop()
        first, last = source["first_line"], source["last_line"]
        if last > len(content):
            raise ValueError("The approved architecture excerpt is missing lines.")
        excerpt = "\n".join(content[first - 1:last])
        _validate_text(excerpt, MAX_EXCERPT_BYTES)
        results.append({**source, "excerpt": excerpt})
    return results


def check_log_digest(run_dir: Path, relative: str, prefix: str) -> str:
    """Hash a bounded check log without following symlinks or exporting its bytes."""
    if not re.fullmatch(r"logs/" + re.escape(prefix) + r"[0-9]+\.log", relative):
        raise ValueError("Selected check log has an invalid supervisor log reference.")
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory = os.open(run_dir, directory_flags)
    try:
        logs = os.open("logs", directory_flags, dir_fd=directory)
    finally:
        os.close(directory)
    try:
        descriptor = os.open(relative.removeprefix("logs/"), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                             dir_fd=logs)
        with os.fdopen(descriptor, "rb") as stream:
            metadata = os.fstat(stream.fileno())
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1 or metadata.st_size > MAX_LOG_BYTES:
                raise ValueError("Selected check log has an invalid type or exceeds its size limit.")
            digest = hashlib.sha256()
            remaining = metadata.st_size
            while remaining:
                block = stream.read(min(remaining, 64 * 1024))
                if not block:
                    raise ValueError("Selected check log changed while being digested.")
                digest.update(block)
                remaining -= len(block)
            grew = bool(stream.read(1))
            final = os.fstat(stream.fileno())
            if (grew or final.st_size != metadata.st_size
                    or final.st_mtime_ns != metadata.st_mtime_ns or final.st_ctime_ns != metadata.st_ctime_ns):
                raise ValueError("Selected check log changed while being digested.")
            return digest.hexdigest()
    finally:
        os.close(logs)


def log_prefix(task: dict, check_id: str) -> str:
    return f"check-{task['id']}-{task.get('corrections', 0)}-{check_id}-"


def selected_check_results(run_dir: Path, task: dict, contract: dict, simulated: bool) -> list[dict]:
    selected_ids = set(contract["review_evidence"].get("checks", []))
    revision = task["review_revision"]
    expected_checks = contract["checks"]
    actual_checks = task.get("checks", [])
    if len(actual_checks) != len(expected_checks):
        raise ValueError("Required supervisor checks are missing.")
    selected_checks = []
    for expected, actual in zip(expected_checks, actual_checks):
        valid = all(actual.get(key) == expected[key] for key in ("id", "argv", "sha256"))
        if (not valid or actual.get("revision") != revision
                or actual.get("status") != ("simulated" if simulated else "passed")
                or actual.get("returncode") != (None if simulated else 0)):
            raise ValueError("Supervisor check evidence is stale or differs from the approved validation.")
        if expected["id"] not in selected_ids:
            continue
        item = {"id": actual["id"], "status": actual["status"], "revision": revision, "log_sha256": None}
        if not simulated:
            confirmed = actual.get("log_sha256")
            if not confirmed or not actual.get("log"):
                raise ValueError("Selected check log or its supervisor-recorded digest is missing.")
            try:
                digest = check_log_digest(run_dir, actual["log"], log_prefix(task, actual["id"]))
            except OSError:
                raise ValueError("Selected check log is missing or inaccessible.") from None
            if digest != confirmed:
                raise ValueError("Selected check log differs from its supervisor-recorded digest.")
            item["log_sha256"] = digest
        selected_checks.append(item)
    return selected_checks


def review_payload(cfg: dict, run_dir: Path, root: Path, snapshot, task: dict, contract: dict,
                   diff: str, simulated: bool) -> str:
    """Build the data envelope from approved sources and the current supervisor state."""
    selection = contract["review_evidence"]
    # Reject common literal credential forms in both the opt-in evidence and the
    # normal reviewer inputs. The operator must still review prompts for sensitive data.
    diff_contains_secret = any(
        SECRET.search(change["path"]) or any(SECRET.search(line) for line in change["diff"])
        for change in json.loads(diff)
    )
    if (SECRET.search(contract["task"]) or SECRET.search(cfg["definition_of_done"])
            or diff_contains_secret):
        raise ValueError("Reviewer inputs may contain a credential.")
    revision = task["review_revision"]
    if not simulated and revision != snapshot.revision:
        raise ValueError("Review evidence does not match the candidate snapshot.")
    selected_checks = selected_check_results(run_dir, task, contract, simulated)
    observations = [] if simulated else selection.get("observations", [])
    if any(item["revision"] != revision for item in observations):
        raise ValueError("Approved human observations do not cover the current candidate revision.")
    architecture = [] if simulated else read_architecture(root, snapshot, selection)
    payload = json.dumps({"simulated": simulated, "architecture": architecture, "checks": selected_checks,
                          "human_observations": observations, "pixels_supplied": False}, ensure_ascii=True)
    if len(payload) > MAX_PAYLOAD_BYTES:
        raise ValueError("Selected reviewer evidence exceeds the combined payload limit.")
    return payload
