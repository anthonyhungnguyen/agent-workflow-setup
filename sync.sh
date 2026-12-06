#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AGY_PLUGINS_DIR="${HOME}/.gemini/config/plugins"
AGENTS_SKILLS_DIR="${HOME}/.agents/skills"
LOCAL_BIN_DIR="${HOME}/.local/bin"
SANITIZE_CFG="${XDG_CONFIG_HOME:-$HOME/.config}/agent-workflow-setup/sanitize.json"

echo "Syncing live plugins and skills into ${SCRIPT_DIR}..."

for plugin in skill-routing agent-workflow; do
  src="${AGY_PLUGINS_DIR}/${plugin}"
  dest="${SCRIPT_DIR}/plugins/${plugin}"
  if [ ! -d "$src" ]; then
    echo "Error: missing live plugin directory: $src" >&2
    exit 1
  fi
  rm -rf "$dest"
  mkdir -p "${SCRIPT_DIR}/plugins"
  rsync -a --exclude='__pycache__' --exclude='.ruff_cache' --exclude='.pytest_cache' --exclude='.DS_Store' "$src" "${SCRIPT_DIR}/plugins/"
  echo "  - plugins/${plugin}"
done

for skill in session-audit tech-docs; do
  src="${AGENTS_SKILLS_DIR}/${skill}"
  dest="${SCRIPT_DIR}/skills/${skill}"
  if [ ! -d "$src" ]; then
    echo "Error: missing live skill directory: $src" >&2
    exit 1
  fi
  rm -rf "$dest"
  mkdir -p "${SCRIPT_DIR}/skills"
  rsync -a --exclude='__pycache__' --exclude='.ruff_cache' --exclude='.pytest_cache' --exclude='.DS_Store' "$src" "${SCRIPT_DIR}/skills/"
  echo "  - skills/${skill}"
done

if [ ! -f "${LOCAL_BIN_DIR}/diff-review" ]; then
  echo "Error: missing live CLI helper: ${LOCAL_BIN_DIR}/diff-review" >&2
  exit 1
fi
mkdir -p "${SCRIPT_DIR}/bin"
cp "${LOCAL_BIN_DIR}/diff-review" "${SCRIPT_DIR}/bin/diff-review"
chmod +x "${SCRIPT_DIR}/bin/diff-review"
echo "  - bin/diff-review"

echo "Sanitizing paths and local overrides..."
PYTHONDONTWRITEBYTECODE=1 python3 - "$SCRIPT_DIR" "$SANITIZE_CFG" <<'EOF'
import json
import os
import re
import sys
from pathlib import Path

repo = Path(sys.argv[1]).resolve()
cfg_path = Path(sys.argv[2])
home_str = str(Path.home())

cfg = {}
if cfg_path.is_file():
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

for rel_path, pairs in cfg.get("replacements", {}).items():
    target = repo / rel_path
    if not target.is_file():
        continue
    text = target.read_text(encoding="utf-8")
    for old, new in pairs:
        text = text.replace(old, new)
    target.write_text(text, encoding="utf-8")

text_exts = {".md", ".py", ".sh", ".json", ".js", ".yml", ".yaml"}
synced_roots = [repo / "plugins", repo / "skills", repo / "bin"]
for root in synced_roots:
    if not root.exists():
        continue
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix in text_exts or path.parent.name == "bin":
            text = path.read_text(encoding="utf-8")
            if home_str in text:
                path.write_text(text.replace(home_str, "~"), encoding="utf-8")

hardcoded_home_re = re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+/")
forbidden_patterns = [re.compile(p, re.IGNORECASE) for p in cfg.get("forbidden_patterns", [])]

leaks = []
for path in sorted(repo.rglob("*")):
    if ".git" in path.parts or not path.is_file():
        continue
    try:
        content = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        continue
    rel = path.relative_to(repo)
    for lineno, line in enumerate(content.splitlines(), 1):
        if hardcoded_home_re.search(line):
            leaks.append(f"{rel}:{lineno}: hardcoded home path: {line.strip()}")
        for pat in forbidden_patterns:
            if pat.search(line):
                leaks.append(f"{rel}:{lineno}: matched forbidden pattern {pat.pattern!r}: {line.strip()}")

if leaks:
    print("Sanitization check failed:", file=sys.stderr)
    for item in leaks:
        print(f"  {item}", file=sys.stderr)
    sys.exit(1)
EOF

echo "Running syntax and plugin checks..."
bash -n "${SCRIPT_DIR}/install.sh" "${SCRIPT_DIR}/sync.sh" "${SCRIPT_DIR}/bin/diff-review"
if command -v agy >/dev/null 2>&1; then
  agy plugin validate "${SCRIPT_DIR}/plugins/skill-routing" --strict
  agy plugin validate "${SCRIPT_DIR}/plugins/agent-workflow" --strict
fi

echo ""
echo "Sync complete. Review changes before committing:"
git -C "$SCRIPT_DIR" status --short
git -C "$SCRIPT_DIR" diff --stat
