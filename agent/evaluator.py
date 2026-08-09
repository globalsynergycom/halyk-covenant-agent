from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

VALID_STATUSES = {"COMPLIANT", "BREACH"}
EXPECTED_COVENANTS = ("6.1", "6.2", "6.3")


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, sort_keys=False)
        f.write("\n")


def _is_number(value: Any) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(float(value))
    )


def _relative_error(pred: Any, truth: Any) -> float | None:
    if not _is_number(pred) or not _is_number(truth):
        return None
    pred_f = float(pred)
    truth_f = float(truth)
    if truth_f == 0:
        return 0.0 if pred_f == 0 else math.inf
    return abs(pred_f - truth_f) / abs(truth_f)


def _actual_factor(pred: Any, truth: Any) -> float:
    err = _relative_error(pred, truth)
    if err is None or math.isinf(err):
        return 0.0
    return max(0.0, 1.0 - err / 0.05)


def _actual_bucket(pred: Any, truth: Any) -> str:
    err = _relative_error(pred, truth)
    if err is None:
        return "missing"
    if math.isinf(err):
        return ">=5%"
    if err == 0:
        return "exact"
    if err < 0.001:
        return "<0.1%"
    if err < 0.01:
        return "<1%"
    if err < 0.025:
        return "1-2.5%"
    if err < 0.05:
        return "2.5-5%"
    return ">=5%"


def _safe_pred_cell(submission: dict[str, Any], scenario: str, covenant: str) -> tuple[Any, bool]:
    answers = submission.get("answers")
    if not isinstance(answers, dict):
        return None, False
    scenario_obj = answers.get(scenario)
    if not isinstance(scenario_obj, dict):
        return None, False
    cell = scenario_obj.get(covenant)
    return cell, isinstance(cell, dict)


def _structurally_covered(cell: Any) -> bool:
    if not isinstance(cell, dict):
        return False
    if not all(key in cell for key in ("status", "actual", "evidence_txn_id")):
        return False
    return cell.get("status") in VALID_STATUSES and _is_number(cell.get("actual"))


def _cell_score(pred: Any, truth: dict[str, Any]) -> tuple[float, dict[str, float]]:
    parts = {"status": 0.0, "actual": 0.0, "evidence": 0.0}
    if not isinstance(pred, dict) or pred.get("status") != truth.get("status"):
        return 0.0, parts

    parts["status"] = 0.50
    factor = _actual_factor(pred.get("actual"), truth.get("actual"))
    parts["actual"] = 0.30 * factor

    truth_evidence = truth.get("evidence_txn_id")
    if truth_evidence is None:
        parts["evidence"] = 0.20 * factor
    elif pred.get("evidence_txn_id") == truth_evidence:
        parts["evidence"] = 0.20

    return sum(parts.values()), parts


def _error_signature(
    *,
    covered: bool,
    status_correct: bool,
    actual_bucket: str,
    evidence_required: bool,
    evidence_correct: bool | None,
) -> str:
    if not covered:
        return "SCHEMA_OR_MISSING_CELL"
    if not status_correct:
        return "WRONG_STATUS"
    if actual_bucket in {">=5%", "missing"}:
        return "ACTUAL_MAJOR_ERROR"
    if actual_bucket in {"1-2.5%", "2.5-5%"}:
        return "ACTUAL_ERROR"
    if evidence_required and evidence_correct is False:
        return "EVIDENCE_MISMATCH"
    if actual_bucket in {"<0.1%", "<1%"}:
        return "ACTUAL_MINOR_ERROR"
    return "OK"


def _root_cause_candidate(signature: str) -> str:
    if signature == "SCHEMA_OR_MISSING_CELL":
        return "SCHEMA"
    if signature == "EVIDENCE_MISMATCH":
        return "EVIDENCE_SELECTION"
    # A wrong status or wrong actual can arise from document selection, version
    # resolution, extraction, classification, or calculation. The evaluator
    # must not guess which one without trace/provenance from the production run.
    if signature in {"WRONG_STATUS", "ACTUAL_MAJOR_ERROR", "ACTUAL_ERROR", "ACTUAL_MINOR_ERROR"}:
        return "UNKNOWN"
    return "NONE"


def _summary_from_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    cells = len(rows)
    status_correct = sum(1 for r in rows if r["status_correct"])
    covered = sum(1 for r in rows if r["covered"])
    valid_actuals = sum(1 for r in rows if r["actual_bucket"] != "missing")
    within_1pct = sum(
        1 for r in rows if r["actual_bucket"] in {"exact", "<0.1%", "<1%"}
    )
    exact_actual = sum(1 for r in rows if r["actual_bucket"] == "exact")
    evidence_required = sum(1 for r in rows if r["evidence_required"])
    evidence_correct = sum(
        1 for r in rows if r["evidence_required"] and r["evidence_correct"] is True
    )
    raw_score = sum(float(r["cell_score"]) for r in rows)
    buckets = Counter(r["actual_bucket"] for r in rows)

    return {
        "cells": cells,
        "coverage": {
            "covered_cells": covered,
            "required_cells": cells,
            "percentage": round(100 * covered / cells, 3) if cells else 0.0,
        },
        "status_accuracy": {
            "correct": status_correct,
            "total": cells,
            "percentage": round(100 * status_correct / cells, 3) if cells else 0.0,
        },
        "actual_accuracy": {
            "valid_numeric": valid_actuals,
            "exact": exact_actual,
            "within_1pct": within_1pct,
            "within_1pct_percentage": round(100 * within_1pct / cells, 3) if cells else 0.0,
            "buckets": {
                key: buckets.get(key, 0)
                for key in ("exact", "<0.1%", "<1%", "1-2.5%", "2.5-5%", ">=5%", "missing")
            },
        },
        "evidence_accuracy": {
            "correct_required": evidence_correct,
            "required": evidence_required,
            "percentage": round(100 * evidence_correct / evidence_required, 3)
            if evidence_required
            else 100.0,
            "definition": "Exact match only for cells whose ground-truth evidence_txn_id is non-null.",
        },
        "raw_score": round(raw_score, 6),
        "max_raw_score": cells,
        "raw_score_percentage": round(100 * raw_score / cells, 3) if cells else 0.0,
    }


def evaluate_submission(submission: dict[str, Any], ground_truth: dict[str, Any]) -> dict[str, Any]:
    scenarios = ground_truth.get("scenarios")
    if not isinstance(scenarios, dict):
        raise ValueError("ground_truth must contain object 'scenarios'")

    rows: list[dict[str, Any]] = []
    for scenario, truth_scenario in scenarios.items():
        covenants = truth_scenario.get("covenants")
        if not isinstance(covenants, dict):
            raise ValueError(f"ground_truth scenario {scenario} lacks 'covenants'")
        for covenant, truth in covenants.items():
            pred, is_object = _safe_pred_cell(submission, scenario, covenant)
            covered = is_object and _structurally_covered(pred)
            pred_status = pred.get("status") if isinstance(pred, dict) else None
            pred_actual = pred.get("actual") if isinstance(pred, dict) else None
            pred_evidence = pred.get("evidence_txn_id") if isinstance(pred, dict) else None

            status_correct = pred_status == truth.get("status")
            rel_err = _relative_error(pred_actual, truth.get("actual"))
            bucket = _actual_bucket(pred_actual, truth.get("actual"))
            evidence_required = truth.get("evidence_txn_id") is not None
            evidence_correct: bool | None
            if evidence_required:
                evidence_correct = pred_evidence == truth.get("evidence_txn_id")
            else:
                evidence_correct = None

            cell_score, score_parts = _cell_score(pred, truth)
            signature = _error_signature(
                covered=covered,
                status_correct=status_correct,
                actual_bucket=bucket,
                evidence_required=evidence_required,
                evidence_correct=evidence_correct,
            )
            rows.append(
                {
                    "scenario": scenario,
                    "covenant": covenant,
                    "covered": covered,
                    "predicted_status": pred_status,
                    "truth_status": truth.get("status"),
                    "status_correct": status_correct,
                    "predicted_actual": pred_actual,
                    "truth_actual": truth.get("actual"),
                    "actual_relative_error": None
                    if rel_err is None
                    else ("inf" if math.isinf(rel_err) else round(rel_err, 10)),
                    "actual_bucket": bucket,
                    "predicted_evidence_txn_id": pred_evidence,
                    "truth_evidence_txn_id": truth.get("evidence_txn_id"),
                    "evidence_required": evidence_required,
                    "evidence_correct": evidence_correct,
                    "score_status": round(score_parts["status"], 6),
                    "score_actual": round(score_parts["actual"], 6),
                    "score_evidence": round(score_parts["evidence"], 6),
                    "cell_score": round(cell_score, 6),
                    "error_signature": signature,
                    "root_cause": _root_cause_candidate(signature),
                }
            )

    overall = _summary_from_rows(rows)

    per_scenario: dict[str, Any] = {}
    scenario_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    covenant_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        scenario_rows[row["scenario"]].append(row)
        covenant_rows[row["covenant"]].append(row)
    for scenario, subset in scenario_rows.items():
        per_scenario[scenario] = _summary_from_rows(subset)
    per_covenant = {covenant: _summary_from_rows(subset) for covenant, subset in covenant_rows.items()}

    errors = [row for row in rows if row["error_signature"] != "OK"]
    signatures = Counter(row["error_signature"] for row in errors)
    root_causes = Counter(row["root_cause"] for row in errors)

    submission_answers = submission.get("answers")
    expected_scenarios = set(scenarios)
    submitted_scenarios = set(submission_answers) if isinstance(submission_answers, dict) else set()

    return {
        "benchmark_type": "PUBLIC_EVALUATION",
        "official_score_status": "ESTIMATED_UNWEIGHTED",
        "official_score_note": (
            "CASE.ru.md states that final cells are difficulty-weighted, but public ground_truth.json "
            "does not expose those weights. raw_score is therefore the transparent unweighted public-rubric score."
        ),
        "submission_metadata": {
            "team": submission.get("team"),
            "contact_email": submission.get("contact_email"),
            "model": submission.get("model"),
        },
        "schema_diagnostics": {
            "missing_scenarios": sorted(expected_scenarios - submitted_scenarios),
            "extra_scenarios": sorted(submitted_scenarios - expected_scenarios),
        },
        "metrics": overall,
        "per_scenario": per_scenario,
        "per_covenant": per_covenant,
        "error_summary": {
            "error_rows": len(errors),
            "error_signatures": dict(signatures.most_common()),
            "root_causes": dict(root_causes.most_common()),
            "root_cause_note": (
                "SCHEMA and evidence-only errors can be classified directly. Wrong status/actual remain UNKNOWN "
                "until production traces/provenance are inspected; evaluator intentionally does not guess."
            ),
        },
        "error_table": errors,
        "details": rows,
    }


def write_error_csv(path: Path, error_rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "scenario",
        "covenant",
        "error_signature",
        "root_cause",
        "status_correct",
        "predicted_status",
        "truth_status",
        "predicted_actual",
        "truth_actual",
        "actual_relative_error",
        "actual_bucket",
        "evidence_required",
        "evidence_correct",
        "predicted_evidence_txn_id",
        "truth_evidence_txn_id",
        "cell_score",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in error_rows:
            writer.writerow({key: row.get(key) for key in fieldnames})


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate Halyk public submission against ground truth")
    parser.add_argument("--submission", required=True, type=Path)
    parser.add_argument("--ground-truth", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path("benchmark.json"))
    parser.add_argument("--error-csv", type=Path, default=None)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    submission = load_json(args.submission)
    ground_truth = load_json(args.ground_truth)
    report = evaluate_submission(submission, ground_truth)
    write_json(args.output, report)
    error_csv = args.error_csv or args.output.with_name(args.output.stem + ".errors.csv")
    write_error_csv(error_csv, report["error_table"])

    m = report["metrics"]
    print("HALYK PUBLIC EVALUATOR")
    print(f"Coverage:          {m['coverage']['covered_cells']}/{m['coverage']['required_cells']} ({m['coverage']['percentage']}%)")
    print(f"Status Accuracy:   {m['status_accuracy']['correct']}/{m['status_accuracy']['total']} ({m['status_accuracy']['percentage']}%)")
    print(f"Actual <1%:        {m['actual_accuracy']['within_1pct']}/{m['cells']} ({m['actual_accuracy']['within_1pct_percentage']}%)")
    print(f"Evidence Accuracy: {m['evidence_accuracy']['correct_required']}/{m['evidence_accuracy']['required']} ({m['evidence_accuracy']['percentage']}%)")
    print(f"Raw Score:         {m['raw_score']}/{m['max_raw_score']} ({m['raw_score_percentage']}%) [ESTIMATED_UNWEIGHTED]")
    print(f"Error rows:        {report['error_summary']['error_rows']}")
    print(f"Benchmark JSON:    {args.output}")
    print(f"Error CSV:         {error_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
