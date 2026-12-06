#!/usr/bin/env bash
set -euo pipefail

SKIP_EXTERNAL=0
NO_CLAUDE_LINKS=0

for arg in "$@"; do
  case "$arg" in
    --skip-external)
      SKIP_EXTERNAL=1
      ;;
    --no-claude-links)
      NO_CLAUDE_LINKS=1
      ;;
    -h|--help)
      cat <<'EOF'
Usage: ./install.sh [options]

Options:
  --skip-external    Install only the local plugins and custom skills in this repo
  --no-claude-links  Do not create symlinks under ~/.claude/skills/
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
LOCAL_BIN_DIR="${HOME}/.local/bin"

mkdir -p "$AGY_PLUGINS_DIR" "$AGENTS_SKILLS_DIR" "$LOCAL_BIN_DIR"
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

echo "Installing custom skills into ${AGENTS_SKILLS_DIR}..."
for skill in session-audit tech-docs; do
  rm -rf "${AGENTS_SKILLS_DIR}/${skill}"
  cp -R "${SCRIPT_DIR}/skills/${skill}" "${AGENTS_SKILLS_DIR}/${skill}"
  link_claude_skill "$skill"
  echo "  - ${skill}"
done

echo "Installing CLI helpers into ${LOCAL_BIN_DIR}..."
cp "${SCRIPT_DIR}/bin/diff-review" "${LOCAL_BIN_DIR}/diff-review"
chmod +x "${LOCAL_BIN_DIR}/diff-review"
echo "  - diff-review"
case ":${PATH}:" in
  *":${LOCAL_BIN_DIR}:"*) ;;
  *) echo "Note: add ${LOCAL_BIN_DIR} to your PATH to invoke diff-review directly." ;;
esac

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

    echo "  - obra/superpowers (systematic-debugging, verification-before-completion)"
    SUPERPOWERS_RAW="https://raw.githubusercontent.com/obra/superpowers/main"
    mkdir -p "${AGENTS_SKILLS_DIR}/systematic-debugging" "${AGENTS_SKILLS_DIR}/verification-before-completion"

    curl -fsSL "${SUPERPOWERS_RAW}/LICENSE" -o "${AGENTS_SKILLS_DIR}/systematic-debugging/LICENSE"
    cp "${AGENTS_SKILLS_DIR}/systematic-debugging/LICENSE" "${AGENTS_SKILLS_DIR}/verification-before-completion/LICENSE"

    for fname in SKILL.md condition-based-waiting-example.ts condition-based-waiting.md defense-in-depth.md find-polluter.sh root-cause-tracing.md; do
      curl -fsSL "${SUPERPOWERS_RAW}/skills/systematic-debugging/${fname}" \
        -o "${AGENTS_SKILLS_DIR}/systematic-debugging/${fname}"
    done
    chmod +x "${AGENTS_SKILLS_DIR}/systematic-debugging/find-polluter.sh"

    curl -fsSL "${SUPERPOWERS_RAW}/skills/verification-before-completion/SKILL.md" \
      -o "${AGENTS_SKILLS_DIR}/verification-before-completion/SKILL.md"

    link_claude_skill "systematic-debugging"
    link_claude_skill "verification-before-completion"
  else
    echo "Warning: curl not found; skipped humanizer and superpowers skills." >&2
  fi

  if command -v npm >/dev/null 2>&1; then
    echo "  - microsoft/playwright-cli"
    npm install -g @playwright/cli@latest
    playwright-cli install --skills=agents --global
    link_claude_skill "playwright-cli"
  else
    echo "Warning: npm not found; skipped @playwright/cli." >&2
  fi

  if command -v git >/dev/null 2>&1; then
    echo "  - kepano/obsidian-skills (obsidian-markdown, obsidian-bases, obsidian-cli, json-canvas)"
    git clone --depth 1 --quiet "https://github.com/kepano/obsidian-skills.git" "${TMP_DIR}/obsidian-skills"
    for skill in obsidian-markdown obsidian-bases obsidian-cli json-canvas; do
      rm -rf "${AGENTS_SKILLS_DIR}/${skill}"
      cp -R "${TMP_DIR}/obsidian-skills/plugins/obsidian/skills/${skill}" "${AGENTS_SKILLS_DIR}/${skill}"
      link_claude_skill "$skill"
    done

    echo "  - Agents365-ai/drawio-skill"
    git clone --depth 1 --quiet "https://github.com/Agents365-ai/drawio-skill.git" "${TMP_DIR}/drawio-skill"
    rm -rf "${AGENTS_SKILLS_DIR}/drawio-skill"
    cp -R "${TMP_DIR}/drawio-skill/skills/drawio-skill" "${AGENTS_SKILLS_DIR}/drawio-skill"
    link_claude_skill "drawio-skill"
  else
    echo "Warning: git not found; skipped obsidian-skills and drawio-skill." >&2
  fi
fi

if command -v agy >/dev/null 2>&1; then
  echo "Validating installed Antigravity plugins..."
  agy plugin validate "${AGY_PLUGINS_DIR}/skill-routing" --strict
  agy plugin validate "${AGY_PLUGINS_DIR}/agent-workflow" --strict
fi

echo ""
echo "Install complete. Start a new conversation or reload Antigravity/Claude Code to load the plugins and skills."
