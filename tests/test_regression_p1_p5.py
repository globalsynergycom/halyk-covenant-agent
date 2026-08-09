from agent.validation import validate_scenario_result


def _full_result(target_number, target_cell):
    cells = {
        "6.1": {"status": "COMPLIANT", "actual": 1.0, "evidence_txn_id": None},
        "6.2": {"status": "COMPLIANT", "actual": 1.0, "evidence_txn_id": None},
        "6.3": {"status": "COMPLIANT", "actual": 1.0, "evidence_txn_id": None},
    }
    cells[target_number] = target_cell
    return {"covenants": cells}


def test_p1_regression_operator_overrides_llm_status():
    result = _full_result(
        "6.1",
        {"status": "COMPLIANT", "actual": 0.46, "operator": "<=", "threshold": 0.40, "evidence_txn_id": None},
    )
    cleaned = validate_scenario_result(result, set())
    assert cleaned["6.1"]["status"] == "BREACH"
    assert cleaned["6.1"]["actual"] == 0.46


def test_p5_regression_exact_actual_can_still_require_status_override():
    result = _full_result(
        "6.3",
        {"status": "COMPLIANT", "actual": 273418.66, "operator": "<=", "threshold": 250000.0, "evidence_txn_id": "TXN-P5-0004"},
    )
    cleaned = validate_scenario_result(result, {"TXN-P5-0004"})
    assert cleaned["6.3"] == {
        "status": "BREACH",
        "actual": 273418.66,
        "evidence_txn_id": "TXN-P5-0004",
    }
