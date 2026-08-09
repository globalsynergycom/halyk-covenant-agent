from __future__ import annotations

from pathlib import Path
from typing import Any

from .io_utils import write_json

COVENANT_NUMBERS = ("6.1", "6.2", "6.3")


def trace_root(submission_path: Path) -> Path:
    return Path(f"{submission_path}.traces")


def write_covenant_traces(
    submission_path: Path,
    scenario_id: str,
    raw_result: dict[str, Any],
    final_cells: dict[str, Any],
) -> None:
    covenants = raw_result.get("covenants", {}) if isinstance(raw_result, dict) else {}
    scenario_dir = trace_root(submission_path) / scenario_id
    for number in COVENANT_NUMBERS:
        raw_cell = covenants.get(number)
        final_cell = final_cells.get(number)
        operator = raw_cell.get("operator") if isinstance(raw_cell, dict) else None
        threshold = raw_cell.get("threshold") if isinstance(raw_cell, dict) else None
        llm_status = raw_cell.get("status") if isinstance(raw_cell, dict) else None
        final_status = final_cell.get("status") if isinstance(final_cell, dict) else None
        payload = {
            "scenario_id": scenario_id,
            "covenant": number,
            "raw_cell": raw_cell,
            "final_cell": final_cell,
            "operator": operator,
            "threshold": threshold,
            "operator_override_used": operator is not None and threshold is not None,
            "llm_status": llm_status,
            "final_status": final_status,
        }
        write_json(scenario_dir / f"{number}.json", payload)
