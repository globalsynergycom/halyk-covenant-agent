#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: ./RUN_PUBLIC_BASELINE.sh /path/to/public_dataset.zip [benchmark_dir]"
  exit 2
fi

INPUT="$1"
OUTDIR="${2:-benchmarks/v0.1-baseline}"
mkdir -p "$OUTDIR"

python - <<'PY'
from dotenv import load_dotenv
from pathlib import Path
import os, sys
load_dotenv(dotenv_path=Path(".env"))
required = ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
missing = [k for k in required if not os.getenv(k) or os.getenv(k) == "replace_me"]
if missing:
    print("Missing API configuration: " + ", ".join(missing))
    print("Set them locally in .env. Never paste the API key into chat.")
    sys.exit(3)
print("API configuration: OK")
print("Model: " + os.getenv("LLM_MODEL", ""))
print("Base URL: " + os.getenv("LLM_BASE_URL", ""))
PY

START_TS=$(python - <<'PY'
import time
print(time.time())
PY
)

python -m agent.run \
  --input "$INPUT" \
  --work-dir "$OUTDIR/work" \
  --output "$OUTDIR/submission.json"

END_TS=$(python - <<'PY'
import time
print(time.time())
PY
)

GROUND_TRUTH=$(find "$OUTDIR/work" -name ground_truth.json -print -quit)
if [[ -z "$GROUND_TRUTH" ]]; then
  echo "ground_truth.json not found in extracted public dataset"
  exit 4
fi

python -m agent.evaluator \
  --submission "$OUTDIR/submission.json" \
  --ground-truth "$GROUND_TRUTH" \
  --output "$OUTDIR/benchmark.json" \
  --error-csv "$OUTDIR/error_table.csv"

python - "$OUTDIR" "$START_TS" "$END_TS" <<'PY'
from dotenv import load_dotenv
from pathlib import Path
import json, os, sys
outdir = Path(sys.argv[1])
start = float(sys.argv[2])
end = float(sys.argv[3])
load_dotenv(dotenv_path=Path(".env"))
report_path = outdir / "benchmark.json"
report = json.load(report_path.open(encoding="utf-8"))
report["runtime"] = {
    "seconds": round(end - start, 3),
    "measurement": "wall_clock_full_agent_run_before_evaluator",
}
report["api_configuration"] = {
    "base_url": os.getenv("LLM_BASE_URL", ""),
    "model": os.getenv("LLM_MODEL", ""),
    "timeout_seconds": os.getenv("LLM_TIMEOUT_SECONDS", "180"),
    "max_retries": os.getenv("LLM_MAX_RETRIES", "3"),
    "api_key_present": bool(os.getenv("LLM_API_KEY")),
    "api_key_value_recorded": False,
}
report["api_cost"] = {
    "usd": None,
    "status": "NOT_MEASURED_IN_V0.1",
    "note": "v0.1 provider does not persist token usage; production logic was intentionally not modified before baseline.",
}
with report_path.open("w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=2)
    f.write("\n")
print(f"Runtime: {report['runtime']['seconds']} s")
print("API cost: NOT_MEASURED_IN_V0.1")
PY

echo "Baseline package: $OUTDIR"
