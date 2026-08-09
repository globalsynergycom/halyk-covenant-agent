from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path
from typing import Any, Callable

from dotenv import load_dotenv

from .discovery import build_bundles
from .io_utils import load_json, resolve_dataset_root, write_json
from .llm import OpenAICompatibleClient
from .prompting import SYSTEM_PROMPT, render_bundle
from .scoring import score_public
from .tracing import write_covenant_traces
from .validation import validate_scenario_result, validate_submission_shape


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Halyk covenant evaluation agent")
    parser.add_argument("--input", required=True, type=Path, help="Dataset ZIP or directory")
    parser.add_argument("--output", type=Path, default=Path("submission.json"))
    parser.add_argument("--work-dir", type=Path, default=None)
    parser.add_argument("--scenario", action="append", help="Run only selected scenario(s)")
    parser.add_argument("--benchmark", action="store_true", help="Score against public ground_truth.json")
    parser.add_argument("--discover-only", action="store_true", help="Build manifest without calling LLM")
    return parser.parse_args()


def run_with_deferred_retry(
    scenario_ids: list[str],
    evaluate_one: Callable[[str], Any],
) -> dict[str, Any]:
    """Evaluate all scenarios, then retry each failed scenario exactly once.

    The retry is deliberately deferred until the primary pass finishes so one
    slow/failed scenario cannot block progress on the rest of the dataset.
    """
    results: dict[str, Any] = {}
    failed: list[tuple[str, Exception]] = []

    for scenario_id in scenario_ids:
        try:
            results[scenario_id] = evaluate_one(scenario_id)
        except Exception as exc:  # noqa: BLE001 - preserve provider/runtime detail
            failed.append((scenario_id, exc))
            print(f"Deferred retry queued for {scenario_id}: {exc}")

    still_failed: list[tuple[str, Exception]] = []
    for scenario_id, _ in failed:
        print(f"Deferred retry for {scenario_id}...")
        try:
            results[scenario_id] = evaluate_one(scenario_id)
        except Exception as exc:  # noqa: BLE001 - preserve provider/runtime detail
            still_failed.append((scenario_id, exc))

    if still_failed:
        detail = "; ".join(f"{scenario_id}: {exc}" for scenario_id, exc in still_failed)
        print(f"WARNING: Scenario(s) failed after deferred retry: {detail}")
        print("WARNING: Continuing with template fallback cells for failed scenarios.")
    return results


def main() -> int:
    load_dotenv()
    args = parse_args()
    if args.work_dir:
        work_dir = args.work_dir.resolve()
        work_dir.mkdir(parents=True, exist_ok=True)
        temp_context = None
    else:
        temp_context = tempfile.TemporaryDirectory(prefix="halyk-agent-")
        work_dir = Path(temp_context.name)

    dataset_root = resolve_dataset_root(args.input, work_dir)
    template, bundles, manifest = build_bundles(dataset_root)
    manifest_path = args.output.with_suffix(".manifest.json")
    write_json(manifest_path, manifest)
    print(f"Discovery manifest: {manifest_path}")

    if args.discover_only:
        return 0

    selected = set(args.scenario or bundles.keys())
    unknown = selected - set(bundles)
    if unknown:
        raise ValueError(f"Unknown scenario(s): {sorted(unknown)}")

    client = OpenAICompatibleClient()
    scenario_ids = [scenario_id for scenario_id in template["answers"] if scenario_id in selected]

    def evaluate_one(scenario_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
        bundle = bundles[scenario_id]
        print(f"Evaluating {scenario_id} ({bundle.account_id})...")
        raw_result = client.complete_json(SYSTEM_PROMPT, render_bundle(bundle))
        valid_txn_ids = {r["txn_id"] for r in bundle.transactions}
        final_cells = validate_scenario_result(raw_result, valid_txn_ids)
        return raw_result, final_cells

    evaluated = run_with_deferred_retry(scenario_ids, evaluate_one)
    answers = template["answers"]
    for scenario_id, (raw_result, final_cells) in evaluated.items():
        answers[scenario_id] = final_cells
        write_covenant_traces(args.output, scenario_id, raw_result, final_cells)

    submission = {
        "team": os.environ.get("TEAM_NAME", ""),
        "contact_email": os.environ.get("CONTACT_EMAIL", ""),
        "model": os.environ.get("LLM_MODEL", ""),
        "answers": answers,
    }
    validate_submission_shape(template, submission)
    write_json(args.output, submission)
    print(f"Submission: {args.output}")

    if args.benchmark:
        truth_path = dataset_root / "ground_truth.json"
        if not truth_path.exists():
            raise FileNotFoundError("--benchmark requires ground_truth.json")
        report = score_public(submission, load_json(truth_path))
        report_path = args.output.with_suffix(".score.json")
        write_json(report_path, report)
        print(
            f"Public raw score: {report['raw_score']}/{report['max_raw_score']} "
            f"({report['percentage']}%), statuses {report['exact_status']}/{report['cells']}"
        )
        print(f"Score report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
