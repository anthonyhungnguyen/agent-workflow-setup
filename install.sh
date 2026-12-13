#!/usr/bin/env bash
set -euo pipefail

SKIP_EXTERNAL=0
NO_CLAUDE_LINKS=0
NO_CLAUDE_RULES=0

for arg in "$@"; do
  case "$arg" in
    --skip-external)
      SKIP_EXTERNAL=1
      ;;
    --no-claude-links)
      NO_CLAUDE_LINKS=1
      ;;
    --no-claude-rules)
      NO_CLAUDE_RULES=1
      ;;
    -h|--help)
      cat <<'EOF'
Usage: ./install.sh [options]

Options:
  --skip-external    Install only the local plugins and custom skills in this repo
  --no-claude-links  Do not create symlinks under ~/.claude/skills/
  --no-claude-rules  Do not install the root rules as ~/.claude/CLAUDE.md
  -h, --help         Show this help message
EOF
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 1
      ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT
AGY_PLUGINS_DIR="${HOME}/.gemini/config/plugins"
AGENTS_SKILLS_DIR="${HOME}/.agents/skills"
CLAUDE_SKILLS_DIR="${HOME}/.claude/skills"

mkdir -p "$AGY_PLUGINS_DIR" "$AGENTS_SKILLS_DIR"
if [ "$NO_CLAUDE_LINKS" -eq 0 ]; then
  mkdir -p "$CLAUDE_SKILLS_DIR"
fi

link_claude_skill() {
  local name="$1"
  if [ "$NO_CLAUDE_LINKS" -eq 0 ]; then
    ln -sfn "../../.agents/skills/${name}" "${CLAUDE_SKILLS_DIR}/${name}"
  fi
}

echo "Installing plugins into ${AGY_PLUGINS_DIR}..."
for plugin in skill-routing agent-workflow; do
  rm -rf "${AGY_PLUGINS_DIR}/${plugin}"
  cp -R "${SCRIPT_DIR}/plugins/${plugin}" "${AGY_PLUGINS_DIR}/${plugin}"
  echo "  - ${plugin}"
done

if [ "$NO_CLAUDE_RULES" -eq 0 ]; then
  claude_md="${HOME}/.claude/CLAUDE.md"
  rules="${SCRIPT_DIR}/plugins/agent-workflow/rules/AGENTS.md"
  mkdir -p "${HOME}/.claude"
  if [ -f "$claude_md" ] && ! cmp -s "$rules" "$claude_md"; then
    backup="$(mktemp "${HOME}/.claude-md-backup.XXXXXXXX")"
    cp "$claude_md" "$backup"
    echo "Previous ~/.claude/CLAUDE.md saved to ${backup}"
  fi
  cp "$rules" "$claude_md"
  echo "Installed root rules to ${claude_md}"
fi

echo "Installing custom skills into ${AGENTS_SKILLS_DIR}..."
for skill in session-audit tech-docs; do
  rm -rf "${AGENTS_SKILLS_DIR}/${skill}"
  cp -R "${SCRIPT_DIR}/skills/${skill}" "${AGENTS_SKILLS_DIR}/${skill}"
  link_claude_skill "$skill"
  echo "  - ${skill}"
done

if [ "$SKIP_EXTERNAL" -eq 0 ]; then
  echo "Installing upstream skills..."

  if command -v npx >/dev/null 2>&1; then
    echo "  - pbakaus/impeccable (telemetry off)"
    npx -y impeccable install --providers=antigravity --scope=global -y
    npx -y impeccable telemetry off
  else
    echo "Warning: npx not found; skipped pbakaus/impeccable." >&2
  fi

  if command -v curl >/dev/null 2>&1; then
    echo "  - blader/humanizer"
    mkdir -p "${AGENTS_SKILLS_DIR}/humanizer"
    curl -fsSL "https://raw.githubusercontent.com/blader/humanizer/main/SKILL.md" \
      -o "${AGENTS_SKILLS_DIR}/humanizer/SKILL.md"
    curl -fsSL "https://raw.githubusercontent.com/blader/humanizer/main/LICENSE" \
      -o "${AGENTS_SKILLS_DIR}/humanizer/LICENSE"
    link_claude_skill "humanizer"
  else
    echo "Warning: curl not found; skipped blader/humanizer." >&2
  fi

  if command -v npm >/dev/null 2>&1; then
    echo "  - microsoft/playwright-cli"
    npm install -g @playwright/cli@latest
    playwright-cli install --skills=agents --global
    playwright-cli install-browser chrome-for-testing
    link_claude_skill "playwright-cli"
  else
    echo "Warning: npm not found; skipped @playwright/cli." >&2
  fi

  if command -v git >/dev/null 2>&1; then
    echo "  - poteto/how"
    git clone --depth 1 --quiet "https://github.com/poteto/how.git" "${TMP_DIR}/how"
    rm -rf "${AGENTS_SKILLS_DIR}/how"
    cp -R "${TMP_DIR}/how/skills/how" "${AGENTS_SKILLS_DIR}/how"
    if [ -f "${TMP_DIR}/how/LICENSE" ] && [ ! -f "${AGENTS_SKILLS_DIR}/how/LICENSE" ]; then
      cp "${TMP_DIR}/how/LICENSE" "${AGENTS_SKILLS_DIR}/how/LICENSE"
    fi
    link_claude_skill "how"
  else
    echo "Warning: git not found; skipped poteto/how." >&2
  fi
fi

if command -v agy >/dev/null 2>&1; then
  echo "Validating installed Antigravity plugins..."
  agy plugin validate "${AGY_PLUGINS_DIR}/skill-routing" --strict
  agy plugin validate "${AGY_PLUGINS_DIR}/agent-workflow" --strict
fi

echo ""
echo "Personal rules that stay out of this repo: put them in ~/.claude/rules/*.md (Claude Code) and in"
echo "a private plugin such as ${AGY_PLUGINS_DIR}/agent-workflow-private/rules/AGENTS.md (Antigravity)."
echo "Install complete. Start a new conversation or reload Antigravity/Claude Code to load the plugins and skills."
