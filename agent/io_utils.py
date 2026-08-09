from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")


def resolve_dataset_root(input_path: Path, work_dir: Path) -> Path:
    """Return directory containing CASE.ru.md/submission_template.json.

    Accepts either the unpacked dataset directory or a ZIP archive.
    """
    input_path = input_path.expanduser().resolve()
    if input_path.is_dir():
        candidates = [input_path, *[p for p in input_path.iterdir() if p.is_dir()]]
        for candidate in candidates:
            if (candidate / "submission_template.json").exists():
                return candidate
        raise FileNotFoundError("submission_template.json not found in dataset directory")

    if input_path.suffix.lower() != ".zip":
        raise ValueError("--input must be a dataset directory or ZIP archive")

    extract_dir = work_dir / "dataset"
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(input_path) as zf:
        # Defend against path traversal.
        for member in zf.infolist():
            target = (extract_dir / member.filename).resolve()
            if extract_dir.resolve() not in target.parents and target != extract_dir.resolve():
                raise ValueError(f"Unsafe ZIP member: {member.filename}")
        zf.extractall(extract_dir)

    candidates = [extract_dir, *[p for p in extract_dir.iterdir() if p.is_dir()]]
    for candidate in candidates:
        if (candidate / "submission_template.json").exists():
            return candidate
    raise FileNotFoundError("submission_template.json not found after ZIP extraction")
