#!/bin/sh
set -eu

case "$1" in
  supervised-pilot.md) expected='Supervisor pilot: implementation' ;;
  supervised-pilot-summary.md) expected='Supervisor pilot: summary' ;;
  *) printf 'Unexpected pilot file: %s\n' "$1" >&2; exit 2 ;;
esac

file="${AF_CHECK_WORKTREE:?Missing candidate root}/$1"
if [ -L "$file" ] || [ ! -f "$file" ]; then
  printf 'Missing or invalid regular file: %s\n' "$1" >&2
  exit 1
fi
grep -Fxq "$expected" "$file"
printf 'Found the expected line in %s\n' "$1"
