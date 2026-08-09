from __future__ import annotations

import csv
import re
from collections import defaultdict
from pathlib import Path

import fitz

from .io_utils import load_json
from .models import DocumentRecord, ScenarioBundle

ACCOUNT_RE = re.compile(r"\b[A-Z][A-Z0-9]*-\d{4}\b")


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def extract_pdf_text(path: Path) -> tuple[str, int]:
    with fitz.open(path) as doc:
        text = "\n".join(page.get_text("text") for page in doc)
        return text, len(doc)


def classify_document(text: str) -> tuple[str, bool, bool]:
    low = _normalise(text).lower()
    head = low[:3000]
    obsolete = any(x in head for x in (
        "недействующая редакция",
        "не применяется",
        "superseded version",
        "obsolete version",
        "superseded",
        "not operative",
    ))
    draft = any(x in head for x in (
        "проект — промежуточная ведомость",
        "проект - промежуточная ведомость",
        "не является окончательным",
        "draft — interim",
        "draft - interim",
    ))

    if "договор банковского займа" in head or "loan agreement" in head or "credit agreement" in head:
        role = "loan_agreement"
    elif "досье «знай своего" in low or "проверка связанных сторон" in low or "know your customer" in low:
        role = "kyc"
    elif "независимый аудитор заёмщика" in low or "аудиторское дело" in low or "agreed-upon procedures" in low:
        role = "audit"
    elif "служебная записка казначейства" in low or "treasury memorandum" in low:
        role = "treasury"
    else:
        role = "other"
    return role, obsolete, draft


def extract_article_6(text: str) -> str:
    """Extract current covenant section while tolerating PDF whitespace."""
    normal = text.replace("\u00a0", " ")
    starts = [
        normal.find("Статья 6 — Финансовые ковенанты"),
        normal.find("Статья 6 - Финансовые ковенанты"),
        normal.find("Article 6"),
    ]
    starts = [x for x in starts if x >= 0]
    if not starts:
        m = re.search(r"(?:Пункт\s*)?6\.1\b", normal)
        if not m:
            return normal[:12000]
        start = m.start()
    else:
        start = min(starts)

    end_candidates = []
    for marker in ("Статья 7", "Article 7"):
        idx = normal.find(marker, start + 20)
        if idx > start:
            end_candidates.append(idx)
    end = min(end_candidates) if end_candidates else min(len(normal), start + 16000)
    return normal[start:end].strip()


def load_transactions(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def scenario_account_map(template: dict, transactions: list[dict[str, str]]) -> dict[str, str]:
    result: dict[str, str] = {}
    for scenario_id in template["answers"]:
        accounts = {
            row["account_id"]
            for row in transactions
            if row.get("txn_id", "").startswith(f"TXN-{scenario_id}-")
        }
        if len(accounts) != 1:
            raise ValueError(
                f"Expected exactly one account for {scenario_id}; found {sorted(accounts)}"
            )
        result[scenario_id] = next(iter(accounts))
    return result


def discover_documents(documents_dir: Path) -> list[DocumentRecord]:
    records: list[DocumentRecord] = []
    for path in sorted(documents_dir.glob("*.pdf")):
        text, pages = extract_pdf_text(path)
        role, obsolete, draft = classify_document(text)
        records.append(
            DocumentRecord(
                file_name=path.name,
                text=text,
                pages=pages,
                account_ids=sorted(set(ACCOUNT_RE.findall(text))),
                role=role,
                is_obsolete=obsolete,
                is_draft=draft,
            )
        )
    return records


def build_bundles(dataset_root: Path) -> tuple[dict, dict[str, ScenarioBundle], dict]:
    template = load_json(dataset_root / "submission_template.json")
    transactions = load_transactions(dataset_root / "master_ledger_2025.csv")
    mapping = scenario_account_map(template, transactions)
    records = discover_documents(dataset_root / "documents")

    by_account: dict[str, list[DocumentRecord]] = defaultdict(list)
    for record in records:
        for account in record.account_ids:
            by_account[account].append(record)

    bundles: dict[str, ScenarioBundle] = {}
    manifest: dict = {"scenarios": {}, "documents_total": len(records)}
    for scenario_id, account_id in mapping.items():
        docs = by_account.get(account_id, [])
        agreements = [
            d for d in docs
            if d.role == "loan_agreement" and not d.is_obsolete and not d.is_draft
        ]
        if len(agreements) != 1:
            raise ValueError(
                f"Expected one current loan agreement for {scenario_id}/{account_id}; "
                f"found {[d.file_name for d in agreements]}"
            )
        agreement_text = extract_article_6(agreements[0].text)
        scenario_txns = [r for r in transactions if r["account_id"] == account_id]

        # Keep non-obsolete, non-draft account-linked documents. The model receives
        # explicit role labels and must distinguish relevant evidence from distractors.
        active_docs = [d for d in docs if not d.is_obsolete and not d.is_draft]
        bundles[scenario_id] = ScenarioBundle(
            scenario_id=scenario_id,
            account_id=account_id,
            agreement_text=agreement_text,
            documents=active_docs,
            transactions=scenario_txns,
        )
        manifest["scenarios"][scenario_id] = {
            "account_id": account_id,
            "agreement": agreements[0].file_name,
            "documents": [
                {
                    "file": d.file_name,
                    "role": d.role,
                    "pages": d.pages,
                    "obsolete": d.is_obsolete,
                    "draft": d.is_draft,
                }
                for d in docs
            ],
            "transaction_count": len(scenario_txns),
        }
    return template, bundles, manifest
