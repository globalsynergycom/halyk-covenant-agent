#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
STABLE="$ROOT/versions/v0.1-crashfix"
if [[ ! -d "$STABLE" ]]; then
  echo "Stable snapshot not found: $STABLE" >&2
  exit 1
fi
for item in agent tests requirements.txt README.md .env.example .gitignore; do
  rm -rf "$ROOT/$item"
  cp -R "$STABLE/$item" "$ROOT/$item"
done
echo "Rollback complete: v0.1-crashfix restored."
