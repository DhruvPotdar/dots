#!/usr/bin/env bash
set -euo pipefail

DOTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILLS_DIR="$DOTS_DIR/.agents/skills"

for target in "$DOTS_DIR/.claude/skills" "$DOTS_DIR/.codex/skills"; do
  mkdir -p "$target"
  find "$target" -maxdepth 1 -type l -delete
  for skill in "$SKILLS_DIR"/*/; do
    [ -d "$skill" ] || continue
    name="$(basename "$skill")"
    ln -sfn "../../.agents/skills/$name" "$target/$name"
  done
done

mkdir -p "$DOTS_DIR/.gemini/config/skills"
find "$DOTS_DIR/.gemini/config/skills" -maxdepth 1 -type l -delete
for skill in "$SKILLS_DIR"/*/; do
  [ -d "$skill" ] || continue
  name="$(basename "$skill")"
  ln -sfn "../../../.agents/skills/$name" "$DOTS_DIR/.gemini/config/skills/$name"
done

stow -d "$DOTS_DIR" -t "$HOME" -R .
