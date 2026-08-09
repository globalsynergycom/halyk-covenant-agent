from __future__ import annotations

from typing import Any


def _actual_factor(pred: float, truth: float) -> float:
    if truth == 0:
        return 1.0 if pred == 0 else 0.0
    err = abs(pred - truth) / abs(truth)
    return max(0.0, 1.0 - err / 0.05)


def score_public(submission: dict[str, Any], ground_truth: dict[str, Any]) -> dict[str, Any]:
    """Compute transparent unweighted cell score from the published rubric.

    The public ground truth contains no difficulty weights, so this reports the
    mean raw cell score and exact-status count rather than claiming the hidden leaderboard score.
    """
    details = []
    total = 0.0
    exact_status = 0
    scenarios = ground_truth["scenarios"]
    for scenario, truth_scenario in scenarios.items():
        for number, truth in truth_scenario["covenants"].items():
            pred = submission["answers"][scenario][number]
            cell_score = 0.0
            if pred["status"] == truth["status"]:
                exact_status += 1
                cell_score += 0.50
                factor = _actual_factor(float(pred["actual"]), float(truth["actual"]))
                cell_score += 0.30 * factor
                if truth["evidence_txn_id"] is None:
                    cell_score += 0.20 * factor
                elif pred["evidence_txn_id"] == truth["evidence_txn_id"]:
                    cell_score += 0.20
            total += cell_score
            details.append({
                "scenario": scenario,
                "covenant": number,
                "score": round(cell_score, 6),
                "predicted": pred,
                "truth": truth,
            })
    cells = len(details)
    return {
        "raw_score": round(total, 6),
        "max_raw_score": cells,
        "percentage": round(100 * total / cells, 3),
        "exact_status": exact_status,
        "cells": cells,
        "details": details,
        "note": "Unweighted public-rubric score; hidden leaderboard difficulty weights are unavailable.",
    }
