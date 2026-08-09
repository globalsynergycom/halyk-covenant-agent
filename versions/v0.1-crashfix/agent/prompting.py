from __future__ import annotations

import json
from pathlib import Path

from .models import ScenarioBundle

SYSTEM_PROMPT = """You are the reasoning component of an automated bank covenant evaluation agent.
All challenge data is fictional. Work only from the supplied scenario context.
Return one valid JSON object and no prose outside JSON.

For every covenant 6.1, 6.2 and 6.3:
- status must be exactly COMPLIANT or BREACH.
- actual must be a positive JSON number rounded to at most two decimals. USD amounts remain USD; ratios are plain numbers.
- evidence_txn_id must be the single transaction whose correct inclusion, exclusion or reclassification determines the result. Otherwise it must be null.
- Use the current 2025 agreement; ignore obsolete versions and draft/interim auditor documents.
- Apply final auditor reclassifications and period/accrual corrections.
- Related-party status comes from the KYC dossier, not merely the transaction description.
- Expenses in the ledger are negative, but actual is positive.
- Do not invent transaction IDs.

Required JSON shape:
{
  "covenants": {
    "6.1": {"status":"COMPLIANT|BREACH","actual":0,"evidence_txn_id":null,"calculation":"brief trace"},
    "6.2": {"status":"COMPLIANT|BREACH","actual":0,"evidence_txn_id":null,"calculation":"brief trace"},
    "6.3": {"status":"COMPLIANT|BREACH","actual":0,"evidence_txn_id":null,"calculation":"brief trace"}
  }
}
"""


def render_bundle(bundle: ScenarioBundle) -> str:
    docs = []
    for d in bundle.documents:
        if d.role == "loan_agreement":
            # Full agreement is unnecessary because Article 6 is supplied separately.
            continue
        docs.append(
            {
                "file_name": d.file_name,
                "role": d.role,
                "text": d.text,
            }
        )
    payload = {
        "scenario_id": bundle.scenario_id,
        "account_id": bundle.account_id,
        "current_agreement_article_6": bundle.agreement_text,
        "account_linked_documents": docs,
        "transactions": bundle.transactions,
    }
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
