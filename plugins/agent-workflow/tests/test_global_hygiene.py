"""Mechanical hygiene checks for global agent rules, settings, agents, and skills."""

from __future__ import annotations

import json
import os
from pathlib import Path

HOME = Path.home()
PLUGIN_RULES = Path(__file__).resolve().parent.parent / "rules" / "AGENTS.md"


def test_root_rules_synced_and_concise() -> None:
    claude_md = HOME / ".claude" / "CLAUDE.md"
    assert PLUGIN_RULES.is_file()
    if not claude_md.is_file():
        return
    assert PLUGIN_RULES.read_bytes() == claude_md.read_bytes(), "AGENTS.md and ~/.claude/CLAUDE.md drifted out of sync."
    assert PLUGIN_RULES.stat().st_size < 1000, f"Root rules bloated: {PLUGIN_RULES.stat().st_size} bytes."


def test_no_dead_codegraph_rule_or_bak_files() -> None:
    gemini_md = HOME / ".gemini" / "GEMINI.md"
    if gemini_md.exists():
        text = gemini_md.read_text(encoding="utf-8")
        assert "codegraph" not in text.lower(), "~/.gemini/GEMINI.md still references absent codegraph tool."
    for root in (HOME / ".claude", HOME / ".gemini"):
        if not root.exists():
            continue
        bak_files = [p.name for p in root.iterdir() if ".bak" in p.name]
        assert not bak_files, f"Dead backup files found in {root}: {bak_files}"


def test_explore_agent_no_restated_tool_rules() -> None:
    explore = HOME / ".claude" / "agents" / "Explore.md"
    if explore.is_file():
        text = explore.read_text(encoding="utf-8")
        assert "Never modify files" not in text, "Explore.md restates disallowedTools frontmatter."


def test_claude_settings_clean_and_valid_json() -> None:
    settings_path = HOME / ".claude" / "settings.json"
    if not settings_path.is_file():
        return
    data = json.loads(settings_path.read_text(encoding="utf-8"))
    auto_mode = data.get("autoMode", {})
    env_entries = auto_mode.get("environment", [])
    stale = [e for e in env_entries if "no tracked files" in e]
    assert not stale, f"Stale single-repo entries in global settings.json: {stale}"

    soft_deny = auto_mode.get("soft_deny", [])
    dup = [e for e in soft_deny if "Block glab ci retry / glab ci run for deploy-prod" in e]
    assert not dup, "soft_deny duplicates manual/deploy-prod rule."


def test_confluence_skill_executable_and_clean() -> None:
    cdir = HOME / ".claude" / "skills" / "confluence-docs"
    if not cdir.exists():
        return
    assert (cdir / "confluence_kit.py").is_file()
    assert (cdir / "render.sh").is_file()
    assert os.access(cdir / "render.sh", os.X_OK), "render.sh must be executable."
    skill_md = (cdir / "SKILL.md").read_text(encoding="utf-8")
    assert "google-devdocs-style" not in skill_md, "Broken reference to deleted google-devdocs-style skill."
    assert "microsoft-writing-style-guide" not in skill_md, "Broken reference to deleted microsoft-writing-style-guide skill."


def test_skill_symlinks_valid() -> None:
    for skills_dir in (HOME / ".claude" / "skills", HOME / ".agents" / "skills"):
        if not skills_dir.exists():
            continue
        for entry in skills_dir.iterdir():
            if entry.is_symlink():
                assert entry.exists(), f"Broken skill symlink: {entry}"
