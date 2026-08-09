from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

SUPPORTED_OPERATORS = {"<", "<=", ">", ">=", "=="}


def to_decimal(value: Any) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise ValueError("numeric value required")
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"invalid numeric value: {value!r}") from exc
    if not number.is_finite():
        raise ValueError(f"non-finite numeric value: {value!r}")
    return number


def status_from_operator(actual: Any, operator: str, threshold: Any) -> str:
    if operator not in SUPPORTED_OPERATORS:
        raise ValueError(f"unsupported operator: {operator!r}")
    left = to_decimal(actual)
    right = to_decimal(threshold)
    checks = {
        "<": left < right,
        "<=": left <= right,
        ">": left > right,
        ">=": left >= right,
        "==": left == right,
    }
    return "COMPLIANT" if checks[operator] else "BREACH"


def maybe_override_status(cell: dict[str, Any]) -> tuple[str, bool]:
    """Return final status and whether deterministic operator logic was used.

    Backward compatibility is intentional: the frozen prompt does not require
    operator/threshold, so existing LLM status remains authoritative when either
    structured field is absent.
    """
    operator = cell.get("operator")
    threshold = cell.get("threshold")
    if operator is None or threshold is None:
        return cell.get("status"), False
    return status_from_operator(cell.get("actual"), str(operator), threshold), True
