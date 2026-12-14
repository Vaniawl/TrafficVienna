# Supervised worktree pilot

Use a disposable linked worktree. The pilot writes two Markdown files and checks
one exact line in each. The second task requires the first task to pass its approved
check and independent review.

From the trusted checkout, copy the checker into a private directory outside the
candidate worktree. Set up a reviewed local configuration with its actual path and
hash. Replace `PILOT_WORKTREE` with your clean linked worktree and update the branch
in the example configuration if it differs.

```sh
export PILOT_WORKTREE=/absolute/path/to/linked-worktree
mkdir -p "$HOME/.local/state/ios-starter-supervisor"
export PILOT_CONTROL="$(mktemp -d "$HOME/.local/state/ios-starter-supervisor/pilot.XXXXXX")"
export PILOT_EXAMPLE=agent-framework/canonical/workflows/autonomous-session/example
install -m 700 "$PILOT_EXAMPLE/check-pilot-file.sh" "$PILOT_CONTROL/check-pilot-file.sh"
python3 - <<'PY'
import hashlib
import json
import os
from pathlib import Path

example = Path(os.environ['PILOT_EXAMPLE'])
control = Path(os.environ['PILOT_CONTROL']).resolve()
checker = control / 'check-pilot-file.sh'
config = json.loads((example / 'run.json').read_text())
config['worktree']['path'] = str(Path(os.environ['PILOT_WORKTREE']).resolve())
for task in config['approved_backlog']:
    for check in task['checks']:
        check['argv'][0] = str(checker)
        check['sha256'] = hashlib.sha256(checker.read_bytes()).hexdigest()
(control / 'run.json').write_text(json.dumps(config, indent=2) + '\n')
PY
python3 scripts/agent-framework/run-autonomous-session.py \
  --config "$PILOT_CONTROL/run.json" --runs-dir "$PILOT_CONTROL/runs" --dry-run
```

A successful dry run simulates approval without calling a model or executing the
checker. For an attended real pilot, review the actual worktree, checker, configured
models, limits and Codex offline policy caveats in the workflow. The approval is for
this exact configuration. The control directory must be outside the linked worktree
and provider-writable temporary directories. Set `provider_risk_acknowledged` to `true` only after that
review and explicit approval. Run the same command without `--dry-run` only after
the owner authorizes that real run. Review `morning-report.md`, `run-state.json` and
the exact check logs before using the pilot as release evidence.
