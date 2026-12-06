"""Structural and manifest integrity checks for the agent-workflow plugin."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parent.parent


def _parse_frontmatter_tools(md_path: Path) -> list[str]:
    text = md_path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
    assert m, f"Missing YAML frontmatter in {md_path}"
    for line in m.group(1).splitlines():
        if line.startswith("tools:"):
            raw = line.split(":", 1)[1].strip().strip("[]")
            return [t.strip() for t in raw.split(",") if t.strip()]
    return []


def test_plugin_manifest_and_rules_valid() -> None:
    plugin_json = json.loads((PLUGIN_DIR / "plugin.json").read_text())
    assert plugin_json["name"] == "agent-workflow"
    assert not (PLUGIN_DIR / "hooks.json").exists()

    rules = PLUGIN_DIR / "rules" / "AGENTS.md"
    assert rules.is_file()
    assert rules.stat().st_size < 2000


def test_agent_tool_boundaries() -> None:
    agents_dir = PLUGIN_DIR / "agents"
    if not agents_dir.exists():
        return
    for ro_name in ("reviewer.md", "security-reviewer.md"):
        p = agents_dir / ro_name
        if p.exists():
            tools = _parse_frontmatter_tools(p)
            assert "edit_file" not in tools and "write_file" not in tools
    breaker = agents_dir / "breaker.md"
    if breaker.exists():
        tools = _parse_frontmatter_tools(breaker)
        assert "edit_file" not in tools


def test_agy_plugin_validate_strict() -> None:
    if not shutil.which("agy"):
        return
    proc = subprocess.run(
        ["agy", "plugin", "validate", str(PLUGIN_DIR), "--strict"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
