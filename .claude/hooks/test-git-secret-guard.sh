#!/usr/bin/env bash
# Tests for git-secret-guard.sh. Run: bash .claude/hooks/test-git-secret-guard.sh
# Every case builds its own repo under a temp dir. Fake secrets are assembled from
# fragments so this file never matches a scanner pattern.
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GUARD="$HERE/git-secret-guard.sh"
ROOT="$(cd "$HERE/../.." && pwd)"
PASS=0
FAIL=0
OUT=""
RC=0
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# ---- helpers ---------------------------------------------------------------

mk_repo() {
  local d
  d="$(mktemp -d "$TMP/repo.XXXXXX")"
  git -C "$d" init -q
  git -C "$d" config user.email t@example.invalid
  git -C "$d" config user.name t
  git -C "$d" config commit.gpgsign false
  echo base >"$d/base.txt"
  git -C "$d" add base.txt
  git -C "$d" commit -q -m init
  printf '%s' "$d"
}

hook_json() { # <cwd> <command>
  perl -MJSON::PP -e 'print encode_json({tool_name=>"Bash", cwd=>$ARGV[0], tool_input=>{command=>$ARGV[1]}})' "$1" "$2"
}

run_hook() { # <cwd> <command>
  local json
  json="$(hook_json "$1" "$2")"
  OUT="$(printf '%s' "$json" | "$GUARD" 2>&1)"
  RC=$?
}

run_raw() { # <stdin text>
  OUT="$(printf '%s' "$1" | "$GUARD" 2>&1)"
  RC=$?
}

check() { # <name> <want_rc> [must contain] [must not contain]
  local name=$1 want=$2 has=${3:-} lacks=${4:-} ok=1
  [ "$RC" -eq "$want" ] || ok=0
  [ -z "$has" ] || [[ $OUT == *"$has"* ]] || ok=0
  [ -z "$lacks" ] || [[ $OUT != *"$lacks"* ]] || ok=0
  if [ "$ok" -eq 1 ]; then
    PASS=$((PASS + 1))
    echo "PASS $name"
  else
    FAIL=$((FAIL + 1))
    echo "FAIL $name (rc=$RC want=$want)"
    printf '%s\n' "$OUT" | sed 's/^/    | /'
  fi
}

stage() { # <repo> <file> <content>
  mkdir -p "$(dirname "$1/$2")"
  printf '%s\n' "$3" >"$1/$2"
  git -C "$1" add -f -- "$2"
}

# ---- fake secrets, built from fragments --------------------------------------

aws_key() { printf 'AKIA%s' 'IOSFODNN7EXAMPLE'; }
pem_header() { printf -- '-----BEGIN %s%s-----' 'RSA PRIVATE ' 'KEY'; }
github_token() { printf 'ghp_%s' "$(printf 'a%.0s' {1..36})"; }
slack_token() { printf 'xox%s-%s' 'b' '1234567890-abcdef'; }
stripe_key() { printf 'sk_%s_%s' 'live' '4eC39HqLyjWDarjtT1zdp7dc'; }
google_key() { printf 'AIza%s' "$(printf 'B%.0s' {1..35})"; }
jwt_token() { printf 'eyJ%s.eyJ%s.%s' 'hbGciOiJIUzI1NiJ9' 'zdWIiOiIxMjM0NTY3' 'abcdefghij1234567890'; }
npm_token() { printf '//registry.npmjs.org/:_auth%s=%s' 'Token' 'abcd1234efgh5678'; }
generic_secret() { printf 'api_key = "%s%s"' 'k3' 'j9x8v7b6n5m4q2'; }

mk_empty_repo() {
  local d
  d="$(mktemp -d "$TMP/empty.XXXXXX")"
  git -C "$d" init -q
  git -C "$d" config user.email t@example.invalid
  git -C "$d" config user.name t
  printf '%s' "$d"
}

# ---- Task 1.1: skeleton, fail closed, risky commands --------------------------

R="$(mk_repo)"

for c in 'git status' 'ls -la' 'npm test'; do
  run_hook "$R" "$c"
  check "non_commit_allowed: $c" 0
  [ -z "$OUT" ] || { FAIL=$((FAIL + 1)); echo "FAIL non_commit_allowed prints nothing: $c"; }
done

run_raw 'not json'
check malformed_json_blocked 2 'secret-guard:'

run_raw '{}'
check missing_command_blocked 2 'secret-guard:'

NOGIT="$TMP/nogit"
mkdir "$NOGIT"
ln -s "$(command -v bash)" "$NOGIT/bash"
ln -s "$(command -v perl)" "$NOGIT/perl"
json="$(hook_json "$R" 'git commit -m x')"
OUT="$(printf '%s' "$json" | PATH="$NOGIT" "$GUARD" 2>&1)"
RC=$?
check missing_git_blocked 2 'git'

run_hook "$R" 'git add a.txt && git commit -m x'
check chained_add_commit_blocked 2 'separate call'

for c in \
  'cd sub && git commit -m x' \
  'git -C sub commit -m x' \
  'GIT_DIR=x git commit -m x' \
  'git --git-dir=x commit -m x' \
  'git --work-tree=x commit -m x' \
  'if cd sub; then git commit -m x; fi' \
  '{ cd sub; git commit -m x; }' \
  'git "--git-dir=x" commit -m x' \
  "git '-C' sub commit -m x" \
  'git -c alias.ci=commit ci -m x' \
  '"$(command -v git)" commit -m x' \
  'G=git; $G commit -m x' \
  '"git" add f && git commit -m x' \
  'git update-index --add f && git commit -m x' \
  'git commit -m x && grep -F foo a.txt'; do
  run_hook "$R" "$c"
  check "relocated_commit_blocked: $c" 2 'secret-guard:'
done

# A message that merely mentions a staging word must not trip the chained-command rule.
run_hook "$R" 'git commit -m "feat: add search page"'
check commit_message_word_not_staging 0 '' 'separate call'


# Quote tricks do not hide a commit: it is classified as a plain commit and scanned.
r="$(mk_repo)"; stage "$r" f.txt "$(aws_key)"
run_hook "$r" 'git c""ommit -m x'
check quoted_commit_word_scanned 2 'AWS access key' "$(aws_key)"

# Commit messages that mention staging or relocation words are normal commits.
for m in 'fix: handle git reset' 'docs: explain git add -p' 'cd into the repo first' 'note git -C and GIT_DIR'; do
  run_hook "$R" "git commit -m \"$m\""
  check "message_words_allowed: $m" 0
done
run_hook "$R" "$(printf 'git commit -m "$(cat <<'"'"'EOF'"'"'\nfeat: x\n\ncd into dir\nEOF\n)"')"
check heredoc_message_allowed 0
run_hook "$R" 'git commit -m "$(cat msg.txt)"'
check message_command_substitution_blocked 2 'unscannable'
run_hook "$R" 'git commit --no-verify -m x'
check no_verify_allowed_when_clean 0

# A configured alias for commit is still a commit.
r="$(mk_repo)"; git -C "$r" config alias.ci commit
run_hook "$r" 'git ci -m x'
check alias_commit_blocked 2 'secret-guard:'

# ---- Task 1.2: scans -----------------------------------------------------------

COMMIT='git commit -m x'

r="$(mk_repo)"; stage "$r" src/ok.txt 'hello world'
run_hook "$r" "$COMMIT"
check clean_commit_allowed 0
[ -z "$OUT" ] || { FAIL=$((FAIL + 1)); echo "FAIL clean_commit_allowed prints nothing"; }

for f in .env config/.env.production; do
  r="$(mk_repo)"; stage "$r" "$f" 'A=1'
  run_hook "$r" "$COMMIT"
  check "env_file_blocked: $f" 2 "$f"
done

r="$(mk_repo)"; stage "$r" .env.example 'A='
run_hook "$r" "$COMMIT"
check env_example_allowed 0

for f in a.pem b.key id_rsa c.p12 .dev.vars d.pfx e.keystore; do
  r="$(mk_repo)"; stage "$r" "$f" 'x'
  run_hook "$r" "$COMMIT"
  check "key_file_blocked: $f" 2 "$f"
done

r="$(mk_repo)"; stage "$r" .env 'A=1'; git -C "$r" commit -q -m seed; git -C "$r" rm -q .env
run_hook "$r" "$COMMIT"
check deleted_env_allowed 0

pattern_case() { # <name> <pattern name> <secret>
  local r; r="$(mk_repo)"; stage "$r" f.txt "$3"
  run_hook "$r" "$COMMIT"
  check "pattern_blocked: $1" 2 "$2" "$3"
}
pattern_case aws 'AWS access key' "$(aws_key)"
pattern_case pem 'private key' "$(pem_header)"
pattern_case github 'GitHub token' "$(github_token)"
pattern_case slack 'Slack token' "$(slack_token)"
pattern_case stripe 'Stripe live key' "$(stripe_key)"
pattern_case google 'Google API key' "$(google_key)"
pattern_case jwt 'JWT' "$(jwt_token)"
pattern_case npm 'npm auth' "$(npm_token)"
pattern_case generic 'generic secret' "$(generic_secret)"

r="$(mk_repo)"; stage "$r" f.txt "$(printf 'one\ntwo\n%s' "$(aws_key)")"
run_hook "$r" "$COMMIT"
check line_number_reported 2 'f.txt:3 ' "$(aws_key)"

for v in 'password = "changeme"' 'token: "your-token-here"' 'api_key = "<API_KEY>"' \
         'secret = "xxxxxxxxxxxxxxxx"' 'token = process.env.TOKEN' '//r.example/:_authToken=${NPM_TOKEN}'; do
  r="$(mk_repo)"; stage "$r" f.txt "$v"
  run_hook "$r" "$COMMIT"
  check "placeholder_allowed: $v" 0
done

r="$(mk_repo)"; stage "$r" f.txt 'clean'
run_hook "$r" "git commit -m \"$(aws_key)\""
check message_secret_blocked 2 'AWS access key' "$(aws_key)"

printf '%s\n' "$(aws_key)" >"$r/msg.txt"
run_hook "$r" 'git commit -F msg.txt'
check message_file_blocked 2 'AWS access key' "$(aws_key)"
run_hook "$r" 'git commit -F -'
check message_stdin_blocked 2 'unscannable'
run_hook "$r" 'git commit -F nope.txt'
check message_file_missing_blocked 2 'unscannable'

r="$(mk_repo)"; printf '%s\n' "$(aws_key)" >"$r/base.txt"
run_hook "$r" 'git commit -am x'
check unstaged_tracked_am_scanned 2 'AWS access key' "$(aws_key)"
run_hook "$r" 'git commit base.txt -m x'
check unstaged_tracked_path_scanned 2 'AWS access key' "$(aws_key)"

r="$(mk_empty_repo)"; stage "$r" f.txt "$(aws_key)"
run_hook "$r" "$COMMIT"
check first_commit_secret_blocked 2 'AWS access key' "$(aws_key)"
r="$(mk_empty_repo)"; stage "$r" f.txt 'clean'
run_hook "$r" "$COMMIT"
check first_commit_clean_allowed 0

r="$(mk_repo)"; printf '%s\n' "$(aws_key)" >"$r/old.txt"
git -C "$r" add old.txt; git -C "$r" commit -q -m seed; git -C "$r" mv old.txt new.txt
run_hook "$r" "$COMMIT"
check rename_scanned 2 'AWS access key' "$(aws_key)"

r="$(mk_repo)"; printf '\0\1\2' >"$r/bin.dat"; git -C "$r" add bin.dat
run_hook "$r" "$COMMIT"
check binary_skipped 0

r="$(mk_empty_repo)"
for p in .claude/hooks/git-secret-guard.sh .claude/hooks/test-git-secret-guard.sh \
         .claude/hooks/test-git-manager-wiring.sh .claude/agents/git-manager.md \
         .claude/.prompt/git-manager-secret-leak-guard.txt; do
  mkdir -p "$r/$(dirname "$p")"; cp "$ROOT/$p" "$r/$p"
done
mkdir -p "$r/plans"; cp -R "$ROOT/plans/261201-0035-git-manager-secret-guard" "$r/plans/"
# Reviewer reports quote example secrets on purpose; they are not part of the code under test.
rm -rf "$r/plans/261201-0035-git-manager-secret-guard/reports"
git -C "$r" add -A
run_hook "$r" "$COMMIT"
check self_scan_clean 0

# ---- review fixes ------------------------------------------------------------

K="$(aws_key)"
secret_repo() { r="$(mk_repo)"; stage "$r" f.txt "$K"; }

secret_repo; run_hook "$r" 'git commit --no-verify -m x'
check no_verify_still_scanned 2 'AWS access key' "$K"

for cfg in diff.noprefix diff.mnemonicPrefix; do
  secret_repo; git -C "$r" config "$cfg" true
  run_hook "$r" "$COMMIT"
  check "diff_config_ignored: $cfg" 2 'AWS access key' "$K"
done

secret_repo; git -C "$r" config diff.relative true; mkdir "$r/sub"
run_hook "$r/sub" "$COMMIT"
check diff_relative_ignored 2 'AWS access key' "$K"

for f in 'a"b.txt' $'tab\tname.txt' 'q"x/.env'; do
  r="$(mk_repo)"; stage "$r" "$f" "$K"
  run_hook "$r" "$COMMIT"
  check "quoted_path_blocked: $f" 2 '' "$K"
done

r="$(mk_repo)"; printf '*.txt -diff\n' >"$r/.gitattributes"; stage "$r" f.txt "$K"
run_hook "$r" "$COMMIT"
check gitattributes_nodiff_scanned 2 'AWS access key' "$K"

r="$(mk_repo)"; printf 'a\0%s\n' "$K" >"$r/f.txt"; git -C "$r" add f.txt
run_hook "$r" "$COMMIT"
check nul_byte_file_scanned 2 'AWS access key' "$K"

r="$(mk_repo)"; stage "$r" .pypirc $'[pypi]\npassword = pypi-AgEIcHlwaS5vcmcCJGFiY2Q'
run_hook "$r" "$COMMIT"
check pypirc_password_blocked 2 'PyPI password'
r="$(mk_repo)"; stage "$r" .npmrc "$(printf '//registry.npmjs.org/:_%s=%s' auth 'dXNlcjpwYXNzd29yZA==')"
run_hook "$r" "$COMMIT"
check npmrc_auth_blocked 2 'npm auth'
for f in .netrc .git-credentials .ENV Prod.PEM; do
  r="$(mk_repo)"; stage "$r" "$f" x
  run_hook "$r" "$COMMIT"
  check "more_sensitive_names: $f" 2 "$f"
done

r="$(mk_repo)"; stage "$r" f.txt "password = \"changeme\"; $(generic_secret)"
run_hook "$r" "$COMMIT"
check generic_after_placeholder_blocked 2 'generic secret'

r="$(mk_repo)"; stage "$r" f.txt clean; printf '%s\n' "$K" >"$r/msg.txt"
run_hook "$r" 'git commit -Fmsg.txt'
check message_file_attached_flag_blocked 2 'AWS access key' "$K"
run_hook "$r" 'git commit -aF msg.txt'
check message_file_combined_flag_blocked 2 'AWS access key' "$K"

r="$(mk_repo)"; stage "$r" f.txt clean
run_hook "$r" "$(printf 'git commit -m "$(cat <<'"'"'EOF'"'"'\n%s\nEOF\n)"' "$K")"
check heredoc_message_secret_blocked 2 'AWS access key' "$K"

run_raw '{"tool_input": SECRETMARKER'
check json_error_not_echoed 2 'secret-guard:' 'SECRETMARKER'

NOTREPO="$(mktemp -d "$TMP/plain.XXXXXX")"
run_hook "$NOTREPO" "$COMMIT"
check outside_repo_blocked_quietly 2 'secret-guard:' 'usage'

# ---- guard-phase fixes ---------------------------------------------------------

# 1. git commit saves the index, not the working copy.
r="$(mk_repo)"; stage "$r" f.txt "$K"; printf 'clean\n' >"$r/f.txt"
run_hook "$r" "$COMMIT"
check staged_then_cleaned_on_disk_blocked 2 'AWS access key' "$K"
[[ $OUT != *'(working copy)'* ]] || { FAIL=$((FAIL + 1)); echo "FAIL staged finding is not labelled working copy"; }

r="$(mk_repo)"; stage "$r" .env 'A=1'; rm "$r/.env"
run_hook "$r" "$COMMIT"
check staged_env_deleted_on_disk_blocked 2 '.env'

r="$(mk_repo)"; printf '%s\n' "$K" >"$r/base.txt"
run_hook "$r" 'git commit -am x'
check unstaged_finding_labelled 2 '(working copy)' "$K"

# 2. An unquoted heredoc is expanded by bash; only the quoted $(cat <<'EOF') form is message text.
r="$(mk_repo)"
run_hook "$r" "$(printf 'git commit -m "$(cat <<EOF\nfeat: x\n$(git add -f .env)\nEOF\n)"')"
check unquoted_heredoc_blocked 2 'secret-guard:'
run_hook "$r" "$(printf 'bash <<'"'"'EOF'"'"'\ngit add -f .env\ngit commit -m x\nEOF')"
check shell_heredoc_with_commit_blocked 2 'secret-guard:'

# 3. Aliases: a configured commit alias is classified as a commit, with no perl warning.
r="$(mk_repo)"; git -C "$r" config alias.ci commit; stage "$r" f.txt clean
printf '%s\n' "$K" >"$r/msg.txt"
run_hook "$r" 'git ci -F msg.txt'
check alias_with_file_blocked 2 'secret-guard:' "$K"
run_hook "$r" 'git status '
check alias_does_not_block_other_commands 0
[[ $OUT != *' line '* && $OUT != *uninitialized* ]] || { FAIL=$((FAIL + 1)); echo "FAIL no perl warning with an alias configured"; }

# 4. Classifier gaps.
r="$(mk_repo)"
for c in 'git commit -m x;{git,add,-f,.env};{git,commit,-m,y}' \
         'git commit --fil msg.txt' \
         'git commit>/dev/null -qm x' \
         'git commit<<<x -F-' \
         'git commit -t tpl.txt -m x' \
         'git commit -C HEAD' \
         'git commit -c HEAD' \
         'git commit --amend -m x' \
         'git commit --fixup=HEAD'; do
  run_hook "$r" "$c"
  check "classifier_gap_blocked: $c" 2 'secret-guard:'
done
for c in 'git commit -qsm x' 'git commit --allow-empty -m x' 'git commit -a -m x' 'git commit --no-verify -m x'; do
  run_hook "$r" "$c"
  check "known_flags_allowed: $c" 0
done

# 5. Ordinary code is not an npm credential; .npmrc still is.
r="$(mk_repo)"; stage "$r" f.js $'this._password = password;\nself._auth = authenticate(request)'
run_hook "$r" "$COMMIT"
check ordinary_code_not_npm_auth 0

# 6. Commands that only mention commit.
r="$(mk_repo)"
for c in 'gh pr create --title "fix: skip empty commit" --body x' 'git log --oneline -3'; do
  run_hook "$r" "$c"
  check "mention_of_commit_allowed: $c" 0
done

# 7. A killed scanner prints a fixed reason, never its source.
SHIM="$TMP/shim"; mkdir "$SHIM"
ln -s "$(command -v bash)" "$SHIM/bash"; ln -s "$(command -v git)" "$SHIM/git"
REALPERL="$(command -v perl)"
printf '#!/bin/sh\n[ -n "${GUARD_CMD:-}" ] && exec %s "$@"\ncase "$*" in *JSON::PP*) exec %s "$@";; esac\nkill -9 $$\n' "$REALPERL" "$REALPERL" >"$SHIM/perl"
chmod 755 "$SHIM/perl"
r="$(mk_repo)"; stage "$r" f.txt clean
json="$(hook_json "$r" "$COMMIT")"
OUT="$(printf '%s' "$json" | PATH="$SHIM:/usr/bin:/bin" "$GUARD" 2>&1)"
RC=$?
check killed_scanner_blocked_quietly 2 'secret-guard:' 'use strict'

# 8. More sensitive names, fewer placeholder false positives, unquoted AWS secret.
for f in prod.env a.tfvars a.tfstate k.jks k.p8 db.kdbx credentials; do
  r="$(mk_repo)"; stage "$r" "$f" x
  run_hook "$r" "$COMMIT"
  check "sensitive_name_blocked: $f" 2 "$f"
done
for v in 'api_key = "your_api_key_here"' 'TOKEN="REPLACE_WITH_TOKEN"'; do
  r="$(mk_repo)"; stage "$r" f.txt "$v"
  run_hook "$r" "$COMMIT"
  check "placeholder_variant_allowed: $v" 0
done
r="$(mk_repo)"; stage "$r" f.txt "$(printf 'aws_secret_access_%s = %s' key 'wJalrXUtnFEMIK7MDENGbPxRfiCYEXAMPLEKEY12')"
run_hook "$r" "$COMMIT"
check unquoted_aws_secret_blocked 2 'AWS secret key' 'wJalrXUtn'

# ---- round 2 fixes -------------------------------------------------------------

# Heredoc: only the exact quoted $(cat <<'EOF' ... EOF) unit is message text. The rest of the
# opening line is code that runs.
r="$(mk_repo)"
for c in "$(printf 'git commit -m "$(cat <<'"'"'EOF'"'"'; git add -f .env\nmsg\nEOF\n)"')" \
         "$(printf 'git commit -m "$(cat <<'"'"'EOF'"'"' | sh\nmsg\nEOF\n)"')" \
         "$(printf 'git commit -m "$(cat <<'"'"'EOF'"'"' notes.txt\nmsg\nEOF\n)"')" \
         "$(printf 'git commit -m "$(cat <<'"'"'EOF'"'"' && git add -f .env\nmsg\nEOF\n)"')"; do
  run_hook "$r" "$c"
  check "heredoc_first_line_blocked" 2 'secret-guard:'
done

# Quotes are parsed, not stripped.
r="$(mk_repo)"
run_hook "$r" 'git commit "x -m "; git add -f .env; git commit -m "y"'
check quoted_separator_blocked 2 'secret-guard:'
mkdir -p "$r"; printf '%s\n' "$K" >"$r/a b"; printf 'clean\n' >"$r/a"
run_hook "$r" 'git commit -F "a b"'
check quoted_file_name_scans_exact_file 2 'AWS access key' "$K"
run_hook "$r" 'git commit -F a\ b'
check escaped_space_file_name_scans_exact_file 2 'AWS access key' "$K"

# Case: git on a case-insensitive file system, and alias names (config keys ignore case).
r="$(mk_repo)"; stage "$r" f.txt "$K"
for c in 'GIT commit -m x' 'Git commit -m x' '/usr/bin/GIT commit -m x'; do
  run_hook "$r" "$c"
  check "git_case_scanned: $c" 2 'AWS access key' "$K"
done
git -C "$r" config alias.ci commit; git -C "$r" config alias.c2 ci
for c in 'git CI -m x' 'git c2 -m x'; do
  run_hook "$r" "$c"
  check "alias_case_and_chain_blocked: $c" 2 'secret-guard:'
done
r="$(mk_repo)"; git -C "$r" config help.autocorrect immediate
run_hook "$r" 'git comit -m x'
check autocorrect_typo_blocked 2 'secret-guard:'
run_hook "$r" 'git status'
check autocorrect_does_not_block_other_commands 0

# Never print a matched value: not in a rejected flag, not in a file name.
r="$(mk_repo)"
run_hook "$r" "git commit --author=$K -m x"
check unsupported_flag_value_not_printed 2 'secret-guard:' "$K"
r="$(mk_repo)"; stage "$r" "$K.txt" "$K"
run_hook "$r" "$COMMIT"
check secret_file_name_not_printed 2 'AWS access key' "$K"
r="$(mk_repo)"; stage "$r" "$K.pem" x
run_hook "$r" "$COMMIT"
check sensitive_secret_file_name_not_printed 2 'sensitive file name' "$K"

# Normal flow: words in data are not commands.
r="$(mk_repo)"
for c in 'gh pr create --title "feat: add git commit secret guard" --body x' \
         'git log --grep "commit" --oneline' \
         "git commit -m 'fix: handle \$NAME and \`x\` literally'"; do
  run_hook "$r" "$c"
  check "data_words_allowed: $c" 0
done

# A plain git commit would use commit.template or an editor: give the message with -m or -F.
r="$(mk_repo)"
run_hook "$r" 'git commit'
check commit_without_message_source_blocked 2 'secret-guard:'
printf '%s\n' 'A=1' >"$r/.env"
run_hook "$r" 'git commit -F .env'
check message_file_sensitive_name_blocked 2 '.env'

# Wrappers and indirection.
for c in 'bash -c "git commit -m x"' 'sudo git commit -m x' 'command git commit -m x' 'echo go; git commit -m x'; do
  r="$(mk_repo)"
  run_hook "$r" "$c"
  check "wrapped_commit_blocked: $c" 2 'secret-guard:'
done

# A staged finding is reported once, as staged (no working-copy label, no duplicate).
r="$(mk_repo)"; stage "$r" f.txt "$K"
run_hook "$r" "$COMMIT"
n="$(printf '%s\n' "$OUT" | grep -c 'AWS access key')"
if [ "$n" -eq 1 ] && [[ $OUT != *'(working copy)'* ]]; then PASS=$((PASS + 1)); echo "PASS staged_finding_reported_once"; else FAIL=$((FAIL + 1)); echo "FAIL staged_finding_reported_once ($n)"; fi

# npm: _authToken is a token anywhere, but ordinary code is not.
r="$(mk_repo)"; stage "$r" f.js 'const _authToken = getToken();'
run_hook "$r" "$COMMIT"
check authtoken_variable_not_a_credential 0

# ---- summary -----------------------------------------------------------------

echo "$PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
