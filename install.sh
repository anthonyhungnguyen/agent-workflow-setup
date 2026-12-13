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

    echo "  - obra/superpowers (systematic-debugging, verification-before-completion, test-driven-development)"
    SUPERPOWERS_RAW="https://raw.githubusercontent.com/obra/superpowers/main"
    mkdir -p \
      "${AGENTS_SKILLS_DIR}/systematic-debugging" \
      "${AGENTS_SKILLS_DIR}/verification-before-completion" \
      "${AGENTS_SKILLS_DIR}/test-driven-development"

    curl -fsSL "${SUPERPOWERS_RAW}/LICENSE" -o "${AGENTS_SKILLS_DIR}/systematic-debugging/LICENSE"
    cp "${AGENTS_SKILLS_DIR}/systematic-debugging/LICENSE" "${AGENTS_SKILLS_DIR}/verification-before-completion/LICENSE"
    cp "${AGENTS_SKILLS_DIR}/systematic-debugging/LICENSE" "${AGENTS_SKILLS_DIR}/test-driven-development/LICENSE"

    for fname in SKILL.md condition-based-waiting-example.ts condition-based-waiting.md defense-in-depth.md find-polluter.sh root-cause-tracing.md; do
      curl -fsSL "${SUPERPOWERS_RAW}/skills/systematic-debugging/${fname}" \
        -o "${AGENTS_SKILLS_DIR}/systematic-debugging/${fname}"
    done
    chmod +x "${AGENTS_SKILLS_DIR}/systematic-debugging/find-polluter.sh"

    curl -fsSL "${SUPERPOWERS_RAW}/skills/verification-before-completion/SKILL.md" \
      -o "${AGENTS_SKILLS_DIR}/verification-before-completion/SKILL.md"

    for fname in SKILL.md writing-good-tests.md; do
      curl -fsSL "${SUPERPOWERS_RAW}/skills/test-driven-development/${fname}" \
        -o "${AGENTS_SKILLS_DIR}/test-driven-development/${fname}"
    done

    link_claude_skill "systematic-debugging"
    link_claude_skill "verification-before-completion"
    link_claude_skill "test-driven-development"

    echo "  - emilkowalski/skills (emil-design-eng)"
    mkdir -p "${AGENTS_SKILLS_DIR}/emil-design-eng"
    curl -fsSL "https://raw.githubusercontent.com/emilkowalski/skills/main/skills/emil-design-eng/SKILL.md" \
      -o "${AGENTS_SKILLS_DIR}/emil-design-eng/SKILL.md"
    curl -fsSL "https://raw.githubusercontent.com/emilkowalski/skills/main/LICENSE" \
      -o "${AGENTS_SKILLS_DIR}/emil-design-eng/LICENSE"
    link_claude_skill "emil-design-eng"

    echo "  - juliusbrussee/caveman (caveman SKILL.md only)"
    mkdir -p "${AGENTS_SKILLS_DIR}/caveman"
    curl -fsSL "https://raw.githubusercontent.com/juliusbrussee/caveman/main/skills/caveman/SKILL.md" \
      -o "${AGENTS_SKILLS_DIR}/caveman/SKILL.md"
    curl -fsSL "https://raw.githubusercontent.com/juliusbrussee/caveman/main/LICENSE-MIT" \
      -o "${AGENTS_SKILLS_DIR}/caveman/LICENSE"
    link_claude_skill "caveman"
  else
    echo "Warning: curl not found; skipped humanizer, superpowers, emil-design-eng, and caveman skills." >&2
  fi

  if command -v npm >/dev/null 2>&1; then
    echo "  - microsoft/playwright-cli"
    npm install -g @playwright/cli@latest
    playwright-cli install --skills=agents --global
    playwright-cli install-browser chrome-for-testing
    link_claude_skill "playwright-cli"

    echo "  - defuddle CLI"
    npm install -g defuddle@latest
  else
    echo "Warning: npm not found; skipped @playwright/cli and defuddle CLI." >&2
  fi

  if command -v git >/dev/null 2>&1; then
    echo "  - kepano/obsidian-skills (obsidian-markdown, obsidian-bases, obsidian-cli, json-canvas, defuddle)"
    git clone --depth 1 --quiet "https://github.com/kepano/obsidian-skills.git" "${TMP_DIR}/obsidian-skills"
    for skill in obsidian-markdown obsidian-bases obsidian-cli json-canvas defuddle; do
      rm -rf "${AGENTS_SKILLS_DIR}/${skill}"
      cp -R "${TMP_DIR}/obsidian-skills/plugins/obsidian/skills/${skill}" "${AGENTS_SKILLS_DIR}/${skill}"
      link_claude_skill "$skill"
    done

    echo "  - Agents365-ai/drawio-skill"
    git clone --depth 1 --quiet "https://github.com/Agents365-ai/drawio-skill.git" "${TMP_DIR}/drawio-skill"
    rm -rf "${AGENTS_SKILLS_DIR}/drawio-skill"
    cp -R "${TMP_DIR}/drawio-skill/skills/drawio-skill" "${AGENTS_SKILLS_DIR}/drawio-skill"
    link_claude_skill "drawio-skill"

    echo "  - trailofbits/skills (differential-review, sharp-edges, modern-cpp, property-based-testing)"
    git clone --depth 1 --quiet "https://github.com/trailofbits/skills.git" "${TMP_DIR}/trailofbits-skills"
    for skill in differential-review sharp-edges modern-cpp property-based-testing; do
      rm -rf "${AGENTS_SKILLS_DIR}/${skill}"
      cp -R "${TMP_DIR}/trailofbits-skills/plugins/${skill}/skills/${skill}" "${AGENTS_SKILLS_DIR}/${skill}"
      if [ -f "${TMP_DIR}/trailofbits-skills/LICENSE" ] && [ ! -f "${AGENTS_SKILLS_DIR}/${skill}/LICENSE" ]; then
        cp "${TMP_DIR}/trailofbits-skills/LICENSE" "${AGENTS_SKILLS_DIR}/${skill}/LICENSE"
      fi
      link_claude_skill "$skill"
    done

    echo "  - poteto/how"
    git clone --depth 1 --quiet "https://github.com/poteto/how.git" "${TMP_DIR}/how"
    rm -rf "${AGENTS_SKILLS_DIR}/how"
    cp -R "${TMP_DIR}/how/skills/how" "${AGENTS_SKILLS_DIR}/how"
    if [ -f "${TMP_DIR}/how/LICENSE" ] && [ ! -f "${AGENTS_SKILLS_DIR}/how/LICENSE" ]; then
      cp "${TMP_DIR}/how/LICENSE" "${AGENTS_SKILLS_DIR}/how/LICENSE"
    fi
    link_claude_skill "how"

    echo "  - ibelick/skills (extract-taste)"
    git clone --depth 1 --quiet "https://github.com/ibelick/skills.git" "${TMP_DIR}/ibelick-skills"
    rm -rf "${AGENTS_SKILLS_DIR}/extract-taste"
    cp -R "${TMP_DIR}/ibelick-skills/skills/extract-taste" "${AGENTS_SKILLS_DIR}/extract-taste"
    if [ -f "${TMP_DIR}/ibelick-skills/LICENSE" ] && [ ! -f "${AGENTS_SKILLS_DIR}/extract-taste/LICENSE" ]; then
      cp "${TMP_DIR}/ibelick-skills/LICENSE" "${AGENTS_SKILLS_DIR}/extract-taste/LICENSE"
    fi
    link_claude_skill "extract-taste"
  else
    echo "Warning: git not found; skipped obsidian-skills, drawio-skill, trailofbits/skills, poteto/how, and extract-taste." >&2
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
