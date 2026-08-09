from pathlib import Path

from agent.hardcode_guard import find_public_hardcodes


def test_hardcode_guard_scans_production_only(tmp_path: Path):
    agent_dir = tmp_path / "agent"
    agent_dir.mkdir()
    (agent_dir / "safe.py").write_text("SCENARIO = 'dynamic'\n", encoding="utf-8")
    assert find_public_hardcodes(agent_dir) == []

    (agent_dir / "unsafe.py").write_text("SCENARIO = 'P7'\n", encoding="utf-8")
    findings = find_public_hardcodes(agent_dir)
    assert len(findings) == 1
    assert "unsafe.py" in findings[0]
