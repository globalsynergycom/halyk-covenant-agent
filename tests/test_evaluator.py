from copy import deepcopy

from agent.evaluator import evaluate_submission


def _truth():
    return {
        "scenarios": {
            "P1": {
                "covenants": {
                    "6.1": {"status": "COMPLIANT", "actual": 100.0, "evidence_txn_id": None},
                    "6.2": {"status": "BREACH", "actual": 200.0, "evidence_txn_id": "TXN-P1-1"},
                    "6.3": {"status": "BREACH", "actual": 50.0, "evidence_txn_id": None},
                }
            }
        }
    }


def _perfect_submission():
    return {
        "team": "T",
        "contact_email": "x@example.com",
        "model": "m",
        "answers": {
            "P1": {
                "6.1": {"status": "COMPLIANT", "actual": 100.0, "evidence_txn_id": None},
                "6.2": {"status": "BREACH", "actual": 200.0, "evidence_txn_id": "TXN-P1-1"},
                "6.3": {"status": "BREACH", "actual": 50.0, "evidence_txn_id": "IGNORED-WHEN-TRUTH-NULL"},
            }
        },
    }


def test_perfect_metrics():
    report = evaluate_submission(_perfect_submission(), _truth())
    m = report["metrics"]
    assert m["coverage"]["percentage"] == 100.0
    assert m["status_accuracy"]["percentage"] == 100.0
    assert m["actual_accuracy"]["within_1pct_percentage"] == 100.0
    assert m["evidence_accuracy"]["percentage"] == 100.0
    assert m["raw_score"] == 3.0
    assert report["error_summary"]["error_rows"] == 0


def test_wrong_status_gates_whole_cell():
    submission = _perfect_submission()
    submission["answers"]["P1"]["6.1"]["status"] = "BREACH"
    report = evaluate_submission(submission, _truth())
    row = next(r for r in report["details"] if r["covenant"] == "6.1")
    assert row["cell_score"] == 0.0
    assert row["error_signature"] == "WRONG_STATUS"


def test_actual_factor_and_null_evidence_points_fall_together():
    submission = _perfect_submission()
    submission["answers"]["P1"]["6.1"]["actual"] = 102.5  # 2.5% error => factor 0.5
    report = evaluate_submission(submission, _truth())
    row = next(r for r in report["details"] if r["covenant"] == "6.1")
    assert row["score_status"] == 0.5
    assert row["score_actual"] == 0.15
    assert row["score_evidence"] == 0.1
    assert row["cell_score"] == 0.75


def test_required_evidence_is_exact_match():
    submission = _perfect_submission()
    submission["answers"]["P1"]["6.2"]["evidence_txn_id"] = "TXN-WRONG"
    report = evaluate_submission(submission, _truth())
    assert report["metrics"]["evidence_accuracy"]["correct_required"] == 0
    row = next(r for r in report["details"] if r["covenant"] == "6.2")
    assert row["cell_score"] == 0.8
    assert row["root_cause"] == "EVIDENCE_SELECTION"


def test_missing_cell_scores_zero_and_reduces_coverage():
    submission = _perfect_submission()
    del submission["answers"]["P1"]["6.3"]
    report = evaluate_submission(submission, _truth())
    assert report["metrics"]["coverage"]["covered_cells"] == 2
    row = next(r for r in report["details"] if r["covenant"] == "6.3")
    assert row["cell_score"] == 0.0
    assert row["root_cause"] == "SCHEMA"


def test_null_template_cell_is_not_covered():
    from agent.evaluator import evaluate_submission

    submission = {
        "team": "t",
        "contact_email": "e",
        "model": "m",
        "answers": {
            "P1": {
                "6.1": {"status": None, "actual": None, "evidence_txn_id": None},
            }
        },
    }
    ground_truth = {
        "scenarios": {
            "P1": {
                "covenants": {
                    "6.1": {"status": "COMPLIANT", "actual": 1.0, "evidence_txn_id": None},
                }
            }
        }
    }
    report = evaluate_submission(submission, ground_truth)
    assert report["metrics"]["coverage"]["covered_cells"] == 0
    assert report["details"][0]["error_signature"] == "SCHEMA_OR_MISSING_CELL"
