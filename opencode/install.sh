#!/bin/sh
set -eu
cd "$(dirname "$0")"
dst="${XDG_CONFIG_HOME:-$HOME/.config}/opencode"
for dir in agents skills skills/mr-create skills/mr-review; do
  if [ -L "$dst/$dir" ]; then
    echo "Refusing to install through symlink: $dst/$dir" >&2
    exit 1
  fi
done
if [ -d "$dst" ]; then
  backup=$(mktemp -d "$HOME/.opencode-workflow-backup.XXXXXXXX")
  cp -a "$dst/." "$backup/opencode"
  echo "Previous configuration: $backup/opencode"
fi
mkdir -p "$dst/agents" "$dst/skills"
# Replace the OpenCode link itself, never its Antigravity target.
rules=$(mktemp "$dst/.AGENTS.XXXXXXXX")
install -m 644 AGENTS.md "$rules"
mv -f "$rules" "$dst/AGENTS.md"
install -m 644 agents/*.md "$dst/agents/"
for skill in mr-create mr-review; do
  mkdir -p "$dst/skills/$skill"
  install -m 644 "skills/$skill/SKILL.md" "$dst/skills/$skill/"
done
