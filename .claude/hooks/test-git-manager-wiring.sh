#!/usr/bin/env bash
# Checks that .claude/agents/git-manager.md really wires in git-secret-guard.sh.
# Run: bash .claude/hooks/test-git-manager-wiring.sh
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
AGENT="$ROOT/.claude/agents/git-manager.md"
PASS=0
FAIL=0
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

ok() { PASS=$((PASS + 1)); echo "PASS $1"; }
bad() { FAIL=$((FAIL + 1)); echo "FAIL $1"; }
check() { # <name> <command...>: pass when the command succeeds
  local name=$1; shift
  if "$@" >/dev/null 2>&1; then ok "$name"; else bad "$name"; fi
}

# Print the frontmatter hook command (empty when missing or the YAML is invalid).
frontmatter_command() {
  ruby -ryaml -e '
    text = File.read(ARGV[0])
    fm = text[/\A---\n(.*?)\n---\n/m, 1] or exit 1
    h = YAML.safe_load(fm)
    pre = h.dig("hooks", "PreToolUse") or exit 2
    e = pre.find { |x| x["matcher"] == "Bash" } or exit 3
    print e["hooks"].find { |x| x["type"] == "command" }["command"]
  ' "$AGENT"
}

check frontmatter_parses ruby -ryaml -e '
  fm = File.read(ARGV[0])[/\A---\n(.*?)\n---\n/m, 1]
  YAML.safe_load(fm)' "$AGENT"

CMDSTR="$(frontmatter_command 2>/dev/null || true)"
case "$CMDSTR" in
  *'.claude/hooks/git-secret-guard.sh'*) ok hook_declared ;;
  *) bad hook_declared ;;
esac

# A hook that crashes, cannot start or times out must block, not let the commit through.
if ruby -ryaml -e '
  fm = File.read(ARGV[0])[/\A---\n(.*?)\n---\n/m, 1]
  e = YAML.safe_load(fm).dig("hooks", "PreToolUse").find { |x| x["matcher"] == "Bash" }
  exit(e["hooks"].find { |x| x["type"] == "command" }["onFailure"] == "block" ? 0 : 1)' "$AGENT" 2>/dev/null; then
  ok hook_on_failure_blocks
else
  bad hook_on_failure_blocks
fi

# Run the declared command string the way Claude Code would: through a shell, with
# CLAUDE_PROJECT_DIR set, in a temp repo, with the hook JSON on stdin.
run_declared() { # <repo> <command in the hook JSON>
  local json
  json="$(perl -MJSON::PP -e 'print encode_json({tool_name=>"Bash", cwd=>$ARGV[0], tool_input=>{command=>$ARGV[1]}})' "$1" "$2")"
  OUT="$(printf '%s' "$json" | CLAUDE_PROJECT_DIR="$ROOT" bash -c "$CMDSTR" 2>&1)"
  RC=$?
}

mk_repo() {
  local d
  d="$(mktemp -d "$TMP/repo.XXXXXX")"
  git -C "$d" init -q
  git -C "$d" config user.email t@example.invalid
  git -C "$d" config user.name t
  git -C "$d" config commit.gpgsign false
  echo base >"$d/base.txt"; git -C "$d" add base.txt; git -C "$d" commit -q -m init
  printf '%s' "$d"
}

KEY="$(printf 'AKIA%s' 'IOSFODNN7EXAMPLE')"

if [ -n "$CMDSTR" ]; then
  r="$(mk_repo)"; printf '%s\n' "$KEY" >"$r/f.txt"; git -C "$r" add f.txt
  run_declared "$r" 'git commit -m x'
  if [ "$RC" -eq 2 ] && [[ $OUT == *'AWS access key'* ]] && [[ $OUT != *"$KEY"* ]]; then
    ok declared_command_blocks_secret
  else
    bad declared_command_blocks_secret
  fi

  r="$(mk_repo)"; echo clean >"$r/f.txt"; git -C "$r" add f.txt
  run_declared "$r" 'git commit -m x'
  if [ "$RC" -eq 0 ] && [ -z "$OUT" ]; then ok declared_command_allows_clean; else bad declared_command_allows_clean; fi
else
  bad declared_command_blocks_secret
  bad declared_command_allows_clean
fi

# Fail closed: if the script cannot be found, the declared command must exit 2 (any other
# non-zero code would let the commit through).
if [ -n "$CMDSTR" ]; then
  r="$(mk_repo)"
  OUT="$(printf '{}' | CLAUDE_PROJECT_DIR="$TMP/does-not-exist" bash -c "$CMDSTR" 2>&1)"
  RC=$?
  if [ "$RC" -eq 2 ] && [[ $OUT == *'secret-guard:'* ]]; then ok declared_command_fails_closed_when_script_missing; else bad declared_command_fails_closed_when_script_missing; fi
else
  bad declared_command_fails_closed_when_script_missing
fi

[ -x "$ROOT/.claude/hooks/git-secret-guard.sh" ] && ok guard_script_executable || bad guard_script_executable

# The Never section must point at the hook; the workflow must say add and commit are separate calls.
never="$(sed -n '/^## Never/,/^## What gets committed/p' "$AGENT")"
case "$never" in *git-secret-guard*) ok never_references_hook ;; *) bad never_references_hook ;; esac

flow="$(sed -n '/^## Branch, commit, push/,/^## Language/p' "$AGENT")"
if [[ $flow == *'separate'* && $flow == *'git add'* ]]; then ok stage_then_commit_rule; else bad stage_then_commit_rule; fi

echo "$PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
