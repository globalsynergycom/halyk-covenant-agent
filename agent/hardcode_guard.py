from __future__ import annotations

import re
from pathlib import Path

SCENARIO_LITERAL = re.compile(r"\bP(?:[1-9]|1[0-2])\b")
TXN_LITERAL = re.compile(r"\bTXN-P(?:[1-9]|1[0-2])-\d+\b")


def find_public_hardcodes(agent_dir: Path | None = None) -> list[str]:
    root = agent_dir or Path(__file__).resolve().parent
    findings: list[str] = []
    for path in sorted(root.rglob("*.py")):
        if path.name == "hardcode_guard.py":
            continue
        text = path.read_text(encoding="utf-8")
        for line_no, line in enumerate(text.splitlines(), start=1):
            if SCENARIO_LITERAL.search(line) or TXN_LITERAL.search(line):
                findings.append(f"{path}:{line_no}:{line.strip()}")
    return findings


def main() -> int:
    findings = find_public_hardcodes()
    if findings:
        print("HARDCODE GUARD: FAIL")
        for item in findings:
            print(item)
        return 1
    print("HARDCODE GUARD: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
