#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

DATASET="${1:-}"
SUBMISSION="${2:-$ROOT/output/submission.json}"

if [[ -z "$DATASET" ]]; then
  echo "Usage: ./VALIDATE.sh /absolute/path/to/dataset.zip [submission.json]"
  exit 2
fi

if [[ ! -f "$ROOT/.runtime-python" ]]; then
  echo "ERROR: .runtime-python not found"
  exit 2
fi

PYTHON_BIN="$(cat "$ROOT/.runtime-python")"

"$PYTHON_BIN" - "$DATASET" "$SUBMISSION" <<'PY'
import csv
import io
import json
import math
import sys
import zipfile
from decimal import Decimal
from pathlib import Path

dataset = Path(sys.argv[1]).expanduser().resolve()
submission_path = Path(sys.argv[2]).expanduser().resolve()

errors = []
warnings = []

if submission_path.name != "submission.json":
    errors.append(
        f"Filename must be submission.json, got {submission_path.name}"
    )

if not submission_path.exists():
    print(f"VALIDATION FAIL: submission not found: {submission_path}")
    raise SystemExit(1)


def reject_constant(value):
    raise ValueError(f"invalid JSON numeric constant: {value}")


def strict_json(text, label):
    try:
        return json.loads(text, parse_constant=reject_constant)
    except Exception as exc:
        raise ValueError(f"{label}: invalid JSON: {exc}") from exc


def dataset_text(filename):
    if dataset.is_dir():
        matches = [
            p for p in dataset.rglob(filename)
            if "__MACOSX" not in p.parts
        ]
        if len(matches) != 1:
            raise ValueError(
                f"Expected exactly one {filename}; found {len(matches)}"
            )
        return matches[0].read_text(encoding="utf-8-sig")

    if dataset.suffix.lower() != ".zip":
        raise ValueError("Dataset must be ZIP or directory")

    with zipfile.ZipFile(dataset) as zf:
        matches = [
            n for n in zf.namelist()
            if Path(n).name == filename and "__MACOSX" not in n
        ]
        if len(matches) != 1:
            raise ValueError(
                f"Expected exactly one {filename}; found {len(matches)}"
            )
        return zf.read(matches[0]).decode("utf-8-sig")


try:
    raw_submission = submission_path.read_text(encoding="utf-8")
    submission = strict_json(raw_submission, "submission.json")

    template = strict_json(
        dataset_text("submission_template.json"),
        "submission_template.json",
    )

    ledger_text = dataset_text("master_ledger_2025.csv")
    ledger = list(csv.DictReader(io.StringIO(ledger_text)))

except Exception as exc:
    print(f"VALIDATION FAIL: {exc}")
    raise SystemExit(1)


required_top = {"team", "contact_email", "model", "answers"}

if set(submission) != required_top:
    errors.append(
        f"Top-level fields must be exactly {sorted(required_top)}; "
        f"got {sorted(submission)}"
    )

for field in ("team", "contact_email", "model"):
    if not isinstance(submission.get(field), str) or not submission.get(field):
        errors.append(f"{field} must be a non-empty string")

answers = submission.get("answers")
template_answers = template.get("answers")

if not isinstance(answers, dict):
    errors.append("answers must be an object")
    answers = {}

if not isinstance(template_answers, dict):
    errors.append("template answers must be an object")
    template_answers = {}

if set(answers) != set(template_answers):
    errors.append(
        "Scenario coverage differs from submission_template.json"
    )

txn_rows = {}
for row in ledger:
    txn = row.get("txn_id", "")
    if txn:
        txn_rows[txn] = row

scenario_accounts = {}

for scenario in template_answers:
    accounts = {
        row.get("account_id", "")
        for row in ledger
        if row.get("txn_id", "").startswith(f"TXN-{scenario}-")
    }
    accounts.discard("")

    if len(accounts) != 1:
        errors.append(
            f"{scenario}: expected exactly one account in ledger, "
            f"found {sorted(accounts)}"
        )
    else:
        scenario_accounts[scenario] = next(iter(accounts))


fallback_cells = 0
valid_cells = 0

for scenario, expected_covs in template_answers.items():
    actual_covs = answers.get(scenario)

    if not isinstance(actual_covs, dict):
        errors.append(f"{scenario}: answer must be an object")
        continue

    if set(actual_covs) != set(expected_covs):
        errors.append(f"{scenario}: covenant coverage differs from template")
        continue

    for covenant, expected_cell in expected_covs.items():
        cell = actual_covs.get(covenant)

        if not isinstance(cell, dict):
            errors.append(f"{scenario}/{covenant}: cell must be an object")
            continue

        if set(cell) != set(expected_cell):
            errors.append(
                f"{scenario}/{covenant}: fields differ from template"
            )
            continue

        status = cell.get("status")
        actual = cell.get("actual")
        evidence = cell.get("evidence_txn_id")

        # Graceful-degradation/template fallback remains structurally valid.
        if status is None and actual is None and evidence is None:
            fallback_cells += 1
            warnings.append(
                f"{scenario}/{covenant}: template fallback / unanswered cell"
            )
            continue

        if status not in {"COMPLIANT", "BREACH"}:
            errors.append(
                f"{scenario}/{covenant}: invalid status {status!r}"
            )

        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            errors.append(
                f"{scenario}/{covenant}: actual must be numeric"
            )
        else:
            if not math.isfinite(float(actual)):
                errors.append(
                    f"{scenario}/{covenant}: actual is not finite"
                )
            elif float(actual) < 0:
                errors.append(
                    f"{scenario}/{covenant}: actual must be non-negative"
                )
            else:
                d = Decimal(str(actual))
                if d.as_tuple().exponent < -2:
                    errors.append(
                        f"{scenario}/{covenant}: actual has more than 2 decimals"
                    )

        if evidence is not None:
            if not isinstance(evidence, str):
                errors.append(
                    f"{scenario}/{covenant}: evidence_txn_id must be string or null"
                )
            elif evidence not in txn_rows:
                errors.append(
                    f"{scenario}/{covenant}: evidence {evidence} not found in ledger"
                )
            else:
                if not evidence.startswith(f"TXN-{scenario}-"):
                    errors.append(
                        f"{scenario}/{covenant}: evidence belongs to another scenario"
                    )

                expected_account = scenario_accounts.get(scenario)
                evidence_account = txn_rows[evidence].get("account_id")

                if (
                    expected_account
                    and evidence_account
                    and evidence_account != expected_account
                ):
                    errors.append(
                        f"{scenario}/{covenant}: evidence belongs to "
                        f"{evidence_account}, expected {expected_account}"
                    )

        valid_cells += 1


print("=== SUBMISSION VALIDATION ===")
print(f"Scenarios:      {len(answers)}/{len(template_answers)}")
print(f"Valid cells:    {valid_cells}")
print(f"Fallback cells: {fallback_cells}")
print(f"Warnings:       {len(warnings)}")
print(f"Errors:         {len(errors)}")

if warnings:
    print()
    print("WARNINGS:")
    for item in warnings:
        print(" -", item)

if errors:
    print()
    print("ERRORS:")
    for item in errors:
        print(" -", item)
    print()
    print("VALIDATION FAIL")
    raise SystemExit(1)

print()
if fallback_cells:
    print("VALIDATION PASS WITH FALLBACK CELLS")
else:
    print("VALIDATION PASS")
PY
