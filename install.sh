#!/usr/bin/env bash
# Copy tidi-kit's .claude/ into a project without overwriting anything.
# Usage: install.sh [--dry-run] <target-repo>
set -euo pipefail

usage() { echo "Usage: $0 [--dry-run] <target-repo>" >&2; exit 2; }

dry_run=0
if [ "${1:-}" = "--dry-run" ]; then dry_run=1; shift; fi
[ $# -eq 1 ] || usage

kit_dir=$(cd "$(dirname "$0")" && pwd)
[ -d "$1" ] || { echo "Not a directory: $1" >&2; exit 1; }
target=$(cd "$1" && pwd)
[ "$target" != "$kit_dir" ] || { echo "Target is the kit itself." >&2; exit 1; }

copied=()
skipped=()

copy_file() { # <source> <path relative to target>
  local dest="$target/$2"
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    skipped+=("$2")
  else
    if [ $dry_run -eq 0 ]; then
      mkdir -p "$(dirname "$dest")"
      cp -p "$1" "$dest"
    fi
    copied+=("$2")
  fi
}

# Only regular files under .claude/; local and personal files never leave the kit.
while IFS= read -r -d '' src; do
  rel=${src#"$kit_dir/"}
  case "$rel" in
    .claude/templates/prompt.template.txt) continue ;; # goes to the repo root as prompt.txt, below
    .claude/settings.local.json | .claude/.prompt/* | .claude/worktrees/* | */.DS_Store) continue ;;
  esac
  copy_file "$src" "$rel"
done < <(find "$kit_dir/.claude" -type f -print0 | sort -z)

# The brief skeleton goes to the repo root, only if there is no brief yet.
copy_file "$kit_dir/.claude/templates/prompt.template.txt" "prompt.txt"

# Projects don't commit .claude/ (only the kit repo does). prompt.txt, CLAUDE.md, DESIGN.md and plans/ stay
# tracked. An existing ".claude", "/.claude" or "/.claude/" line counts as already ignored.
added=()
if ! { [ -f "$target/.gitignore" ] && grep -qxE '/?\.claude/?' "$target/.gitignore"; }; then
  added+=(".claude/")
fi
if [ ${#added[@]} -gt 0 ] && [ $dry_run -eq 0 ]; then
  {
    if [ -s "$target/.gitignore" ] && [ -n "$(tail -c1 "$target/.gitignore")" ]; then echo; fi
    echo "# tidi-kit: Claude Code config stays local"
    printf '%s\n' "${added[@]}"
  } >> "$target/.gitignore"
fi

prefix=""; [ $dry_run -eq 1 ] && prefix="(dry run) "
echo "${prefix}tidi-kit -> $target"
echo "${prefix}copied: ${#copied[@]} files"
echo "${prefix}skipped (already there, left unchanged): ${#skipped[@]}"
for f in ${skipped[@]+"${skipped[@]}"}; do echo "  - $f"; done
if [ ${#added[@]} -gt 0 ]; then
  echo "${prefix}.gitignore: added ${added[*]}"
fi
echo
echo "Next: fill in prompt.txt, then run /kickoff in Claude Code."
