#!/bin/sh
set -eu
cd "$(dirname "$0")"
: "${HOME:?Set HOME first}"
case "${1:-both}" in
  codex) set -- "$HOME/.agents/skills" ;;
  claude) set -- "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills" ;;
  both) set -- "$HOME/.agents/skills" "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills" ;;
  *) echo "Usage: sh install.sh [codex|claude|both]" >&2; exit 2 ;;
esac

stage=$(mktemp -d "${TMPDIR:-/tmp}/florian.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
trap 'exit 1' INT TERM HUP
for name in florian-init spec grill-me land-the-plane take-off; do
  mkdir "$stage/$name"
  cp "skills/$name/SKILL.md" "$stage/$name/"
done
cp -R templates "$stage/florian-init/"
mkdir "$stage/spec/templates"
cp templates/SPEC.md "$stage/spec/templates/"

# Check every destination before creating any skills.
for root do
  for src in "$stage"/*; do
    dst=$root/${src##*/}
    if [ -L "$dst" ] || { [ -e "$dst" ] && ! diff -qr "$src" "$dst" >/dev/null; }; then
      echo "Conflict at $dst. Existing files left untouched." >&2
      exit 1
    fi
  done
done
for root do
  mkdir -p "$root"
  for src in "$stage"/*; do
    dst=$root/${src##*/}
    if [ ! -d "$dst" ]; then
      mkdir "$dst"
      cp -R "$src/." "$dst/"
    fi
  done
  echo "Florian ready in $root"
done
