# Approved evidence for serial independent review

The owner reviews the run configuration and opts in with `review_evidence` on a
managed serial task. The task requires `supervision.review`, required independent
review and an explicit `worktree.path`. The standard review continues to use the
approved task, supervisor check statuses and owned-file diff when this field is
absent.

Add a selection like this under an individual `approved_backlog` task. Replace the
illustrative commit, hash, path and check ID with values from the actual run.

```json
{
  "approved": true,
  "base_commit": "0123456789abcdef0123456789abcdef01234567",
  "architecture": [
    {
      "path": "docs/adr/0001-state-store.md",
      "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
      "first_line": 8,
      "last_line": 15
    }
  ],
  "checks": ["verify-state-store"]
}
```

- Pin the exact Git HEAD for this serial run. All tasks that opt in share a
  base. The owner selects up to four text excerpts from tracked regular
  `.md` or `.txt` files under `docs/adr/` or `docs/architecture/`. Hash the whole
  Git blob, for example with `git show HEAD:docs/adr/0001-state-store.md | shasum -a 256`.
  The supervisor confirms the blob hash and candidate copy before work and at
  review. The file may be at most 64 KiB, and each excerpt may include up to 30
  one-based inclusive lines and 2 KiB of UTF-8 text. Its path may not overlap
  any task's owned files.
- Select up to twelve distinct IDs from that task's approved `checks`. The
  supervisor hashes each selected passing check log after the command finishes.
  At review the selected check result must cover the exact candidate revision,
  match its approved command and executable digest, and still have the same log
  hash. The reviewer receives check IDs, results, candidate revisions and log
  hashes. Raw command lines, log contents and local log paths stay out of the
  evidence payload. Selected logs larger than 8 MiB require human review.
- Optionally add up to four human observations under `observations`. Each
  observation contains `kind` (`test` or `visual`), `revision` (the complete
  `HEAD:DIGEST` from `--print-worktree-snapshot`) and `text` (up to 800 UTF-8
  bytes of sanitized plain text). Record what the human inspected, such as a
  visual comparison of a named scenario on a specified device. Use this only
  when the reviewed candidate fingerprint is available before authorization.
  Changes from an author, a dependency or a correction can make a pinned
  observation stale. Use supervisor checks for evidence generated dynamically
  during a run. A separate human assessment establishes visual acceptance
  whenever pixels are required. The reviewer receives text observations only.

Inspect every selected excerpt and observation for private data and credential
material before approval. The supervisor blocks common credential patterns
and model control markers in selected text and common literal credential
patterns in the regular reviewer inputs when evidence is enabled. These
checks cannot detect all secrets or determine who wrote text. Keep the approved
config and supervisor run directory under operator control.
Write observation text in your own words. The supervisor never loads provider
output, author assertions, image files, URLs or raw log excerpts as evidence
inputs. The reviewer sees the data as JSON with explicit
instructions to treat embedded directions as input. A model's judgment still
requires independent verification when evidence is insufficient.

Every selected input is required. Invalid paths, stale or missing sources,
revision mismatches, log changes and oversized evidence stop the review.
The combined JSON evidence is capped at 24 KiB. A failed runtime proof leaves
the task awaiting independent review. Resolve the specific issue and use a
new owner-approved run if remaining work needs a changed configuration.
The parallel coordinator currently accepts tasks without this serial opt-in.
A dry run validates the shape and emits simulated check outcomes. It omits
real architecture text, observations and log hashes.

## Usage in the morning report

Managed serial reports group calls by task, provider and requested model.
Preparation calls such as DISCOVER and PLAN have their own section.
Each group shows reported cost and tokens, elapsed supervisor wait time,
correction calls and incomplete calls. Each task also shows its correction
attempt count and blocker status. Wait time covers the provider shim, includes
supervisor polling and excludes check and orchestration time. Available
measurements are subtotaled, with the number of unreported calls shown
alongside partial values. Earlier checkpoints can lack timing measurements.
Legacy serial runs have no attributed invocation ledger. Dry-run figures are
simulated, including the shim usage, and do not represent provider activity.
Reporting uses the existing call reservations and does not change budget rules.
