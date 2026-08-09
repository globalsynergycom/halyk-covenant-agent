from __future__ import annotations

import math
from typing import Any

from .operator_engine import maybe_override_status

VALID_STATUSES = {"COMPLIANT", "BREACH"}


def validate_scenario_result(result: dict[str, Any], valid_txn_ids: set[str]) -> dict[str, Any]:
    covenants = result.get("covenants")
    if not isinstance(covenants, dict):
        raise ValueError("LLM result must contain object 'covenants'")

    cleaned: dict[str, Any] = {}
    for number in ("6.1", "6.2", "6.3"):
        cell = covenants.get(number)
        if not isinstance(cell, dict):
            raise ValueError(f"Missing covenant {number}")
        status = cell.get("status")
        if status not in VALID_STATUSES:
            raise ValueError(f"Invalid status for {number}: {status!r}")
        raw_actual = cell.get("actual")
        if isinstance(raw_actual, bool) or not isinstance(raw_actual, (int, float)):
            raise ValueError(f"actual for {number} must be numeric")
        actual = round(abs(float(raw_actual)), 2)
        if not math.isfinite(actual):
            raise ValueError(f"actual for {number} is not finite")
        evidence = cell.get("evidence_txn_id")
        if evidence is not None and evidence not in valid_txn_ids:
            raise ValueError(f"Unknown evidence_txn_id for {number}: {evidence}")

        operator_cell = dict(cell)
        operator_cell["actual"] = abs(float(raw_actual))
        final_status, _ = maybe_override_status(operator_cell)
        if final_status not in VALID_STATUSES:
            raise ValueError(f"Invalid final status for {number}: {final_status!r}")

        cleaned[number] = {
            "status": final_status,
            "actual": actual,
            "evidence_txn_id": evidence,
        }
    return cleaned


def validate_submission_shape(template: dict[str, Any], submission: dict[str, Any]) -> None:
    if set(submission) != {"team", "contact_email", "model", "answers"}:
        raise ValueError("Top-level submission keys differ from required template")
    if list(submission["answers"]) != list(template["answers"]):
        raise ValueError("Scenario keys or order differ from template")
    for scenario, expected in template["answers"].items():
        actual = submission["answers"].get(scenario)
        if list(actual) != list(expected):
            raise ValueError(f"Covenant keys differ for {scenario}")
