from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path

from dotenv import load_dotenv

from .discovery import build_bundles
from .io_utils import load_json, resolve_dataset_root, write_json
from .llm import OpenAICompatibleClient
from .prompting import SYSTEM_PROMPT, render_bundle
from .scoring import score_public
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
    answers = template["answers"]
    failed_scenarios: list[dict[str, str]] = []
    for scenario_id in template["answers"]:
        if scenario_id not in selected:
            continue
        bundle = bundles[scenario_id]
        print(f"Evaluating {scenario_id} ({bundle.account_id})...")
        try:
            result = client.complete_json(SYSTEM_PROMPT, render_bundle(bundle))
            valid_txn_ids = {r["txn_id"] for r in bundle.transactions}
            answers[scenario_id] = validate_scenario_result(result, valid_txn_ids)
        except Exception as exc:  # noqa: BLE001 - one scenario must not stop the dataset
            message = f"{type(exc).__name__}: {exc}"
            print(f"WARNING: {scenario_id} FAILED: {message}")
            failed_scenarios.append({"scenario_id": scenario_id, "error": message})
            continue

    submission = {
        "team": os.environ.get("TEAM_NAME", ""),
        "contact_email": os.environ.get("CONTACT_EMAIL", ""),
        "model": os.environ.get("LLM_MODEL", ""),
        "answers": answers,
    }
    validate_submission_shape(template, submission)
    write_json(args.output, submission)
    print(f"Submission: {args.output}")

    failures_path = args.output.with_suffix(".failures.json")
    if failed_scenarios:
        write_json(failures_path, {"failed_scenarios": failed_scenarios})
        print(f"WARNING: Failed scenarios: {len(failed_scenarios)}")
        for failure in failed_scenarios:
            print(f"  - {failure['scenario_id']}: {failure['error']}")
        print(f"Failure report: {failures_path}")
    else:
        print("All scenarios processed successfully")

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
