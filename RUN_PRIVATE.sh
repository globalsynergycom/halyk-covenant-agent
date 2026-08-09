#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

INPUT="${1:-}"

if [[ -z "$INPUT" ]]; then
  echo "Usage: ./RUN_PRIVATE.sh /absolute/path/to/private-dataset.zip"
  exit 2
fi

if [[ ! -e "$INPUT" ]]; then
  echo "ERROR: input not found: $INPUT"
  exit 2
fi

if [[ ! -f "$ROOT/.runtime-python" ]]; then
  echo "ERROR: .runtime-python not found"
  exit 2
fi

PYTHON_BIN="$(cat "$ROOT/.runtime-python")"

if [[ ! -x "$PYTHON_BIN" ]]; then
  echo "ERROR: pinned Python not executable: $PYTHON_BIN"
  exit 2
fi

mkdir -p "$ROOT/output" "$ROOT/private" "$ROOT/output/archive"

STAMP="$(date +%Y%m%d-%H%M%S)"

if [[ -f "$ROOT/output/submission.json" ]]; then
  cp "$ROOT/output/submission.json" \
     "$ROOT/output/archive/submission-$STAMP.json"
fi

if [[ -f "$ROOT/output/submission.manifest.json" ]]; then
  cp "$ROOT/output/submission.manifest.json" \
     "$ROOT/output/archive/submission.manifest-$STAMP.json"
fi

rm -rf "$ROOT/private/work"
mkdir -p "$ROOT/private/work"

export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONUNBUFFERED=1

echo "=== HALYK PRIVATE RUN ==="
echo "Input:  $INPUT"
echo "Output: $ROOT/output/submission.json"
echo "Python: $PYTHON_BIN"
echo

exec "$PYTHON_BIN" -u -m agent.run \
  --input "$INPUT" \
  --work-dir "$ROOT/private/work" \
  --output "$ROOT/output/submission.json"
