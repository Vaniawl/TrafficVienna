#!/usr/bin/env bash
# OpenAI Codex shim. Headless: `codex exec` / `codex exec resume <SESSION_ID>` with
# --json JSONL events. Docs (accessed 2026-07-18): learn.chatgpt.com/docs/non-interactive-mode.
# Sandbox mapped from AF_COMMAND_MODE. IMPORTANT (review finding CXR-002/KF-H13):
# `codex exec resume` does NOT accept -s/--sandbox; the sandbox for resumed sessions
# is set via the supported `-c sandbox_mode=...` config override. Verified against
# codex-cli 0.144.6, 0.159.3 and 0.166.0 (`codex exec resume --help`). Supervised calls
# explicitly deny sandbox command egress rather than relying on trust-gated
# project config. Offline also disables web search; MCP/plugin/model connections
# are separate, so the supervisor requires an acknowledgment of that limitation.
#
# SUPPORTED CLI VERSIONS: codex-cli 0.144.x, 0.159.x and 0.166.x. The version gate below FAILS
# (exit 2) on any other installed version before invoking the CLI — resume argv
# is version-specific and a silent mismatch produced dead commands in the past
# (CXR-002/KF-H13). Direct-shim attended pilots can use AF_ACCEPT_UNSUPPORTED_CLI=1;
# the supervisor deliberately does not forward this override.
source "$(dirname "$0")/provider-common.sh"
supported_series=("0.144" "0.159" "0.166")
# Build one argv array for the compatibility probe and actual execution.
codex_args() {
  local sandbox="$1" session_ref="$2" model="$3" network="$4" reviewer="${5:-0}" effort="${6:-}"
  case "$sandbox" in
    read-only|workspace-write) ;;
    *) echo "provider shim: REFUSED — invalid AF_COMMAND_MODE" >&2; exit 2 ;;
  esac
  if [[ -n "$session_ref" ]]; then
    args=(exec resume "$session_ref" --json -c "sandbox_mode=\"$sandbox\"")
  else
    args=(exec --json --sandbox "$sandbox")
  fi
  if [[ "$reviewer" == "1" ]]; then
    [[ "$sandbox" == "read-only" && -z "$session_ref" && "$network" == "offline" ]] || exit 2
    args+=(--skip-git-repo-check --ephemeral --ignore-user-config --ignore-rules)
    args+=(-c 'features.shell_tool=false' -c 'features.apps=false' -c 'features.plugins=false'
           -c 'features.multi_agent_v2=false' -c 'features.image_generation=false' -c 'mcp_servers={}')
  fi
  if [[ "${AF_MANAGED_RUN:-0}" == "1" ]]; then
    args+=(-c 'sandbox_workspace_write.writable_roots=[]')
  fi
  case "$effort" in
    "") ;;
    minimal|low|medium|high|xhigh) args+=(-c "model_reasoning_effort=\"$effort\"") ;;
    *) echo "provider shim: REFUSED — invalid reasoning effort" >&2; exit 2 ;;
  esac
  args+=(-c 'approval_policy="never"' -c 'sandbox_workspace_write.network_access=false')
  case "$network" in
    offline) args+=(-c 'web_search="disabled"') ;;
    open|allowlist) ;; # No provider-side allowlist is configured.
    *) echo "provider shim: REFUSED — invalid AF_NETWORK_MODE" >&2; exit 2 ;;
  esac
  args+=(-m "$model" -)
}

if [[ "${1:-}" == "--check-compatibility" ]]; then
  unset AF_ACCEPT_UNSUPPORTED_CLI
  af_require_cli_version codex "${supported_series[@]}"
  for session_ref in "" preflight; do
    codex_args read-only "$session_ref" preflight offline
    af_with_timeout_secs 10 codex "${args[@]}" --help </dev/null >/dev/null
  done
  exit 0
fi
if [[ "${1:-}" == "--check-review-compatibility" ]]; then
  unset AF_ACCEPT_UNSUPPORTED_CLI
  af_require_cli_version codex "${supported_series[@]}"
  codex_args read-only "" preflight offline 1 medium
  af_with_timeout_secs 10 codex "${args[@]}" --help </dev/null >/dev/null
  exit 0
fi
af_guard_real_run
af_require_cli_version codex "${supported_series[@]}"
cd "$AF_WORKDIR"
codex_args "${AF_COMMAND_MODE:-workspace-write}" "${AF_SESSION_REF:-}" "$AF_MODEL" "${AF_NETWORK_MODE:-offline}" \
  "${AF_INDEPENDENT_REVIEW:-0}" "${AF_REASONING_EFFORT:-}"

RAW_FILE="$(af_mktemp_raw)"
trap 'rm -f "$RAW_FILE"' EXIT
set +e
af_with_timeout codex "${args[@]}" <"$AF_PROMPT_FILE" >"$RAW_FILE" 2>>"${AF_LOG_FILE:-/dev/null}"
RC=$?
set -e

python3 - "$RC" "$RAW_FILE" "${AF_INDEPENDENT_REVIEW:-0}" <<'PY'
import json, sys
rc = int(sys.argv[1]); ref = None; text = []; tokens = None; kind = "completed"
reviewer = sys.argv[3] == "1"
usage_complete = True
open_turns = 0
with open(sys.argv[2], encoding="utf-8", errors="replace") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            usage_complete = False
            continue
        t = ev.get("type", "")
        if t == "thread.started":
            ref = ev.get("thread_id") or ev.get("session_id") or ref
        elif (t == "item.completed" if reviewer else t.startswith("item.")) and ev.get("item", {}).get("type") == "agent_message":
            text.append(ev["item"].get("text", ""))
        elif t == "turn.started":
            open_turns += 1
        elif t == "turn.completed":
            open_turns = max(0, open_turns - 1)
            u = ev.get("usage")
            counters = (u.get("input_tokens"), u.get("output_tokens")) if isinstance(u, dict) else ()
            # cached_input_tokens is a subset of input_tokens, not an extra count.
            if counters and all(type(value) is int and value >= 0 for value in counters):
                tokens = (tokens or 0) + sum(counters)
            else:
                usage_complete = False
        elif t == "turn.failed":
            kind = "crashed"
if rc == 124:  # coreutils timeout: shim-level call bound hit (AF_CALL_TIMEOUT_SECONDS)
    kind = "timeout"
elif rc != 0 and kind == "completed":
    kind = "crashed"
if not usage_complete or open_turns or kind != "completed":
    tokens = None
if (not text or (reviewer and tokens is None)) and kind == "completed":
    kind = "crashed"  # empty output from a "successful" call is not trustworthy
print(json.dumps({"session_ref": ref, "text": text[-1] if reviewer and text else "\n".join(text), "cost_usd": None,
                  "tokens": tokens, "exit_kind": kind}))
PY
