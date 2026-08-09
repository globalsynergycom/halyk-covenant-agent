from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class DocumentRecord:
    file_name: str
    text: str
    pages: int
    account_ids: list[str] = field(default_factory=list)
    role: str = "other"
    is_obsolete: bool = False
    is_draft: bool = False


@dataclass
class ScenarioBundle:
    scenario_id: str
    account_id: str
    agreement_text: str
    documents: list[DocumentRecord]
    transactions: list[dict[str, Any]]
