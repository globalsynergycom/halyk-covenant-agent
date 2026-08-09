from agent.operator_engine import status_from_operator
from agent.validation import validate_scenario_result


def test_operator_boundaries():
    assert status_from_operator("3.49", "<=", "3.50") == "COMPLIANT"
    assert status_from_operator("3.50", "<=", "3.50") == "COMPLIANT"
    assert status_from_operator("3.51", "<=", "3.50") == "BREACH"
    assert status_from_operator("3.50", "<", "3.50") == "BREACH"
    assert status_from_operator("3.50", ">=", "3.50") == "COMPLIANT"
    assert status_from_operator("3.50", ">", "3.50") == "BREACH"
    assert status_from_operator("3.50", "==", "3.50") == "COMPLIANT"


def test_validation_uses_operator_only_when_structured_fields_are_present():
    result = {
        "covenants": {
            "6.1": {"status": "COMPLIANT", "actual": 4.0, "operator": "<=", "threshold": 3.5, "evidence_txn_id": None},
            "6.2": {"status": "BREACH", "actual": 2.0, "evidence_txn_id": None},
            "6.3": {"status": "COMPLIANT", "actual": 1.0, "operator": ">=", "threshold": 1.0, "evidence_txn_id": None},
        }
    }
    cleaned = validate_scenario_result(result, set())
    assert cleaned["6.1"]["status"] == "BREACH"
    assert cleaned["6.2"]["status"] == "BREACH"
    assert cleaned["6.3"]["status"] == "COMPLIANT"
