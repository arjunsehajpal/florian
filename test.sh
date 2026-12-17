#!/bin/sh
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d "${TMPDIR:-/tmp}/florian-test.XXXXXXXX")
trap 'rm -rf "$tmp"' EXIT
export HOME="$tmp/home with spaces"
unset CLAUDE_CONFIG_DIR
sh install.sh codex
test ! -e "$HOME/.claude"
sh install.sh both
sh install.sh both
for root in "$HOME/.agents/skills" "$HOME/.claude/skills"; do
  for name in florian-init spec grill-me take-off land-the-plane; do
    cmp "skills/$name/SKILL.md" "$root/$name/SKILL.md"
    grep -qx "name: $name" "$root/$name/SKILL.md"
    grep -q '^description: .' "$root/$name/SKILL.md"
  done
  diff -r templates "$root/florian-init/templates"
  cmp templates/SPEC.md "$root/spec/templates/SPEC.md"
done
export HOME="$tmp/conflict"
mkdir -p "$HOME/.claude/skills/spec"
echo keep > "$HOME/.claude/skills/spec/SKILL.md"
if sh install.sh both 2>/dev/null; then exit 1; fi
grep -qx keep "$HOME/.claude/skills/spec/SKILL.md"
test ! -e "$HOME/.agents"
export CLAUDE_CONFIG_DIR="$tmp/other"
sh install.sh claude
test -f "$CLAUDE_CONFIG_DIR/skills/spec/SKILL.md"
test ! -e "$HOME/.agents"
echo 'Installer checks passed'
