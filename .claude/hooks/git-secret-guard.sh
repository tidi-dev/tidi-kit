#!/usr/bin/env bash
# git-secret-guard.sh: PreToolUse hook for the git-manager agent.
#
# Reads the hook JSON on stdin. For a `git commit` it scans what would be committed
# (file names, added lines, commit message) and blocks on any secret or sensitive file.
#   exit 0 = allow (no output)
#   exit 2 = block (reason on stderr, always prefixed "secret-guard:")
# Any other outcome is turned into exit 2 (fail closed). It never prints a matched value.
#
# Safety net against accidental commits, not a defence against deliberate obfuscation:
# text matching cannot stop a determined caller (see decisions-log.md).
set -u
set -o pipefail

# Claude Code only blocks on exit 2; exit 1 is a non-blocking error. Map every failure to 2.
WORK=""
trap 'rc=$?; [ -z "$WORK" ] || rm -rf "$WORK"; [ "$rc" -eq 0 ] || exit 2' EXIT

say() { printf 'secret-guard: %s\n' "$*" >&2; }

CMD=""
CWD=""
ALIASES=""
MSGFILES=""
AUTOCORRECT=""

# ---- input -------------------------------------------------------------------

# Sets CMD and CWD from the hook JSON on stdin. Non-zero on bad JSON or no command.
# perl's own error text can quote the input, so its stderr is dropped.
read_input() {
  local parsed
  parsed="$(perl -MJSON::PP -e '
    binmode(STDOUT, ":utf8");
    local $/;
    my $j = decode_json(<STDIN>);
    my $c = $j->{tool_input}{command};
    die "no command\n" unless defined $c && !ref $c;
    my $d = $j->{cwd};
    $d = "" unless defined $d && !ref $d;
    print $d, "\n", $c;
  ' 2>/dev/null)" || return 1
  CWD="${parsed%%$'\n'*}"
  CMD="${parsed#*$'\n'}"
  [ -n "$CWD" ] || CWD="$PWD"
  [ -d "$CWD" ]
}

# ---- command classification --------------------------------------------------
# Prints one of:
#   none                  the command is not a git commit: allow without scanning
#   block<TAB><reason>    a commit we cannot scan reliably, or a form we do not understand
#   ok                    exactly one plain `git commit`, then one `msgfile<TAB><path>` line per -F/--file
# The command is split into shell words (quotes and escapes parsed, not stripped). A commit must be
# the only command in the call, with no global git options, aliases, expansions or redirects, only
# the flags we understand, and its message given with -m or -F.
classify() {
  GUARD_CMD="$CMD" GUARD_ALIASES="$ALIASES" GUARD_AUTOCORRECT="$AUTOCORRECT" perl - <<'PERL'
use strict;
use warnings;

my $c = $ENV{GUARD_CMD} // '';
my $why = 'run git commit as its own plain command ("git commit -m ..."): no chaining, cd, -C, '
        . 'git global options, GIT_* variables, aliases, redirects or command substitution. '
        . 'Stage with git add in a separate call, then run git commit alone';
sub block { print "block\t$_[0]\n"; exit 0 }
sub none  { print "none\n"; exit 0 }

# Aliases that end up running commit (config keys ignore case; aliases can chain).
my (%value, %alias);
for my $l (split /\n/, $ENV{GUARD_ALIASES} // '') {
  $value{lc $1} = lc $2 if $l =~ /^alias\.(\S+)\s+(.*)$/;
}
for (1 .. 5) {
  for my $n (keys %value) {
    next if $alias{$n};
    my ($first) = $value{$n} =~ /^[!\s]*(?:git\s+)?(\S+)/;
    $alias{$n} = 1 if $value{$n} =~ /\bcommit\b/ || (defined $first && $alias{$first});
  }
}

# The standard message form is text: bash does not expand a quoted heredoc. Only this exact unit
# is removed; code after the delimiter on the opening line, or any other heredoc, stays and is
# rejected below.
$c =~ s{((?:-[^\sFCctSm-]*m|--message)\s*)"\$\(cat\s+<<-?'(\w+)'[ \t]*\n.*?\n[ \t]*\2[ \t]*\n?\)"}{${1}X}msg;

# ---- tokenizer: segments of words, separated by shell operators ----
my @segs = ([]);
my ($ops, $bad_quote) = (0, 0);
my ($w, $x, $in) = ('', 0, 0);
sub flush_word { if ($in) { push @{$segs[-1]}, { t => $w, x => $x } } ($w, $x, $in) = ('', 0, 0) }
sub new_seg    { flush_word(); push @segs, [] if @{$segs[-1]}; $ops++ }
my @ch = split //, $c;
my $i = 0;
while ($i < @ch) {
  my $ch = $ch[$i];
  if ($ch eq "'") {
    $in = 1; $i++;
    while ($i < @ch && $ch[$i] ne "'") { $w .= $ch[$i++] }
    $bad_quote = 1 if $i >= @ch;
    $i++; next;
  }
  if ($ch eq '"') {
    $in = 1; $i++;
    while ($i < @ch && $ch[$i] ne '"') {
      if ($ch[$i] eq '\\' && $i + 1 < @ch && $ch[$i + 1] =~ /["\\\$`]/) { $w .= $ch[$i + 1]; $i += 2; next }
      $x = 1 if $ch[$i] eq '`' || ($ch[$i] eq '$' && $i + 1 < @ch && $ch[$i + 1] =~ /[A-Za-z_{(0-9@*#?!\$-]/);
      $w .= $ch[$i++];
    }
    $bad_quote = 1 if $i >= @ch;
    $i++; next;
  }
  if ($ch eq '\\') { $in = 1; $w .= $ch[$i + 1] if $i + 1 < @ch; $i += 2; next }
  if ($ch eq "\n" || $ch =~ /[;&|(){}<>]/) { new_seg(); $i++; next }
  if ($ch =~ /\s/) { flush_word(); $i++; next }
  if ($ch eq '#' && !$in) { $i++ while $i < @ch && $ch[$i] ne "\n"; next }
  if ($ch eq '`') { $in = 1; $x = 1; $w .= $ch; $i++; next }
  if ($ch eq '$') {
    $in = 1;
    $x = 1 if $i + 1 < @ch && $ch[$i + 1] =~ /[A-Za-z_{('0-9@*#?!\$-]/;
    $w .= $ch; $i++; next;
  }
  $in = 1; $w .= $ch; $i++;
}
flush_word();
@segs = grep { @$_ } @segs;

sub is_git { my $t = lc $_[0]; $t =~ s{.*/}{}; return $t eq 'git' }
sub is_commit_word { my $t = lc $_[0]; return $t eq 'commit' || $alias{$t} }
sub lev {
  my ($s, $t) = @_;
  my @d = (0 .. length $t);
  for my $a (1 .. length $s) {
    my @n = ($a);
    for my $b (1 .. length $t) {
      my $cost = substr($s, $a - 1, 1) eq substr($t, $b - 1, 1) ? 0 : 1;
      my ($u, $v, $z) = ($d[$b] + 1, $n[$b - 1] + 1, $d[$b - 1] + $cost);
      push @n, ($u < $v ? ($u < $z ? $u : $z) : ($v < $z ? $v : $z));
    }
    @d = @n;
  }
  return $d[-1];
}
my %wrapper = map { $_ => 1 } qw(sh bash zsh dash ksh eval env command exec xargs sudo time nohup nice watch builtin);
my $ac = lc($ENV{GUARD_AUTOCORRECT} // '');
my $autocorrect = $ac ne '' && $ac !~ /^(0|never|false|no|off|show|prompt)$/;

if ($bad_quote && lc($c) =~ /\bgit\b/ && lc($c) =~ /commit/) { block("unbalanced quotes; $why") }

my ($commit_seg, $commit_idx, $commit_assign, $commit_globals, $commit_sub, $commit_count) = (undef, 0, 0, 0, '', 0);
for my $seg (@segs) {
  my @w = @$seg;
  my $assign = 0;
  $assign++ while $assign < @w && $w[$assign]{t} =~ /^[A-Za-z_]\w*=/;
  next if $assign >= @w;
  my $w0 = $w[$assign];

  if (!$w0->{x} && is_git($w0->{t})) {
    my ($j, $globals, $sub) = ($assign + 1, 0, undef);
    while ($j < @w) {
      my $t = $w[$j]{t};
      if ($t !~ /^-/) { $sub = $w[$j]; last }
      $globals++;
      if ($t eq '-c') { block("inline git config is not allowed; $why") if ($w[$j + 1]{t} // '') =~ /^alias\./i; $j += 2 }
      elsif ($t eq '-C' || $t =~ /^--(?:git-dir|work-tree|namespace|super-prefix|config-env)$/) { $j += 2 }
      else { $j++ }
    }
    next unless defined $sub;
    if ($sub->{x}) { block("git subcommand built from an expansion; $why") }
    my $name = lc $sub->{t};
    if ($autocorrect && $name ne 'commit' && lev($name, 'commit') <= 2) {
      block("help.autocorrect is on and \"$name\" could run commit; type the command exactly or turn autocorrect off");
    }
    if (is_commit_word($name)) {
      $commit_count++;
      ($commit_seg, $commit_idx, $commit_assign, $commit_globals, $commit_sub) = ([@w], $j, $assign, $globals, $name);
    }
    next;
  }

  # Not a git-first segment: a commit hidden in a wrapper, a loop, a variable or after a keyword.
  my @t = map { lc $_->{t} } @w;
  my $text = join ' ', @t;
  my $has_commit = grep { is_commit_word($_) } @t;
  my $wrap = $wrapper{(split m{/}, $t[$assign])[-1] // ''};
  if ($wrap && $text =~ /\bgit\b/ && ($text =~ /\bcommit\b/ || grep { $text =~ /\b\Q$_\E\b/ } keys %alias)) {
    block("git commit inside a wrapper command; $why");
  }
  if ($w0->{x} && $has_commit) { block("commit run through an expansion; $why") }
  for my $k (0 .. $#w) {
    next unless $k > $assign && is_git($w[$k]{t});
    block("git commit after another command word; $why") if grep { is_commit_word($_) } @t[$k + 1 .. $#t];
  }
}

none() unless $commit_count;
block($why) if $ops > 0 || @segs > 1 || $commit_count > 1;
block("a variable assignment before git; $why") if $commit_assign;
block("git global options before commit; $why") if $commit_globals;
block("alias \"$commit_sub\" runs commit; type git commit; $why") if $commit_sub ne 'commit';

# Only these flags are understood. Anything else (-t, -C, -c, --amend, --fixup, an abbreviated
# long option) could take its message or content from somewhere the guard does not read.
my %long = map { $_ => 1 } qw(--all --no-verify --quiet --signoff --verbose --allow-empty
                              --allow-empty-message --no-gpg-sign --no-post-rewrite);
my @a = @{$commit_seg}[$commit_idx + 1 .. $#{$commit_seg}];
my ($has_msg, @files, $dashdash) = (0);
while (@a) {
  my $wd = shift @a;
  my $t = $wd->{t};
  if ($dashdash || $t !~ /^-/) {
    block("a path built from an expansion; $why") if $wd->{x};
    next;
  }
  if ($t eq '--') { $dashdash = 1; next }
  if ($t =~ /^--message(?:=(.*))?$/s) {
    my $m = defined $1 ? $wd : shift @a;
    block("missing commit message text") unless $m;
    block("unscannable commit message (taken from a command or variable); pass the text in single quotes or a quoted heredoc") if $m->{x};
    $has_msg = 1; next;
  }
  if ($t =~ /^-[anqsv]*m(.*)$/s) {
    my $m = $1 ne '' ? $wd : shift @a;
    block("missing commit message text") unless $m;
    block("unscannable commit message (taken from a command or variable); pass the text in single quotes or a quoted heredoc") if $m->{x};
    $has_msg = 1; next;
  }
  if ($t =~ /^--file(?:=(.*))?$/s || $t =~ /^-[anqsv]*F(.*)$/s) {
    my $f = defined $1 && $1 ne '' ? $wd : shift @a;
    my $path = defined $1 && $1 ne '' ? $1 : ($f ? $f->{t} : '-');
    block("unscannable commit message file (taken from a command or variable)") if $f && $f->{x};
    push @files, $path; $has_msg = 1; next;
  }
  next if $t =~ /^-[anqsv]+$/ || $long{$t};
  my ($name) = $t =~ /^(-{1,2}[A-Za-z0-9-]{1,30})/;
  block('git commit flag not supported by the secret guard: ' . ($name // 'unknown') . ' (use -m, -F, -a, -n, -q, -s, -v, --allow-empty or a path); ' . $why);
}
block("give the message with -m or -F (a plain git commit uses commit.template or an editor); $why") unless $has_msg;

print "ok\n";
print "msgfile\t$_\n" for @files;
PERL
}

# ---- scans -------------------------------------------------------------------

# The diff base: HEAD, or the empty tree before the first commit.
diff_base() {
  if git -C "$CWD" rev-parse --verify -q HEAD >/dev/null 2>&1; then
    printf 'HEAD'
  else
    git -C "$CWD" hash-object -t tree /dev/null 2>/dev/null
  fi
}

# Diff flags that make the output independent of the user's git config.
DIFF_FLAGS=(-c core.quotepath=off --no-pager)
DIFF_OPTS=(--no-color --no-ext-diff --no-textconv --no-renames --no-relative
           --src-prefix=a/ --dst-prefix=b/ --diff-filter=d)

# One git diff, independent of the user's git config. $1 = "staged" (the index, which is what a
# plain git commit saves) or "worktree" (unstaged edits, which -a, -i and path commits also save);
# $2 = base; the rest are extra git diff arguments.
run_diff() {
  local view=$1 base=$2; shift 2
  if [ "$view" = staged ]; then
    git -C "$CWD" "${DIFF_FLAGS[@]}" diff --cached "$base" "$@" "${DIFF_OPTS[@]}"
  else
    git -C "$CWD" "${DIFF_FLAGS[@]}" diff "$@" "${DIFF_OPTS[@]}"
  fi
}

# A file name that must never be committed (case-insensitive). $1 = basename.
sensitive_name() {
  local rc=1
  shopt -s nocasematch
  case "$1" in
    *.example) rc=1 ;;
    .env|.env.*|*.env|.dev.vars|*.pem|*.key|id_rsa*|id_ed25519|id_ecdsa|id_dsa|*.p12|*.pfx|*.keystore|*.jks|*.p8|*.kdbx|*.tfvars|*.tfstate|*.tfstate.*|credentials|.netrc|.git-credentials|.pgpass)
      rc=0 ;;
  esac
  shopt -u nocasematch
  return "$rc"
}

# A path made safe to print: control characters and key-like runs are masked.
redact() { printf '%s' "${1//[^[:print:]]/?}" | sed -E 's/[A-Za-z0-9_+=]{20,}/[redacted]/g'; }

# File names of one diff (see run_diff for $1 and $2).
scan_names() {
  local view=$1 base=$2 f hit=0 suffix=""
  [ "$view" = staged ] || suffix=" (working copy)"
  run_diff "$view" "$base" --name-only -z >"$WORK/names" 2>/dev/null || { say "BLOCKED git diff failed"; return 1; }
  while IFS= read -r -d '' f; do
    if sensitive_name "${f##*/}"; then
      say "BLOCKED $(redact "$f") sensitive file name$suffix"; hit=1
    fi
  done <"$WORK/names"
  return "$hit"
}

# The only pattern table. Modes:
#   diff <file> <suffix> scan the added lines of a unified diff, all patterns
#   text <label> <file>  scan plain text (commit message), token patterns only
# Prints findings to stdout as "secret-guard: BLOCKED <where>:<line> <pattern>". Never prints a
# value. Exit 0 clean, 1 findings, anything else is an error (run_scan handles it).
scan_perl() {
  perl - "$@" <<'PERL'
use strict;
use warnings;

my $mode = shift @ARGV;
my ($label, $file, $suffix) = ('', '', '');
if ($mode eq 'text') { ($label, $file) = @ARGV } else { ($file, $suffix) = @ARGV }
die "bad args\n" unless defined $file;

my @token = (
  ['private key',    qr/-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP |ENCRYPTED )?PRIVATE KEY(?: BLOCK)?-----/],
  ['AWS access key', qr/AKIA[0-9A-Z]{16}/],
  ['GitHub token',   qr/gh[pousr]_[A-Za-z0-9]{36,}/],
  ['Slack token',    qr/xox[baprs]-[0-9A-Za-z-]{10,}/],
  ['Stripe live key',qr/[sr]k_live_[0-9A-Za-z]{20,}/],
  ['Google API key', qr/AIza[0-9A-Za-z_-]{35}/],
  ['JWT',            qr/eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}/],
  ['npm auth',       qr/\/:_authToken\s*=\s*(?!\$\{)\S{8,}|^\s*_authToken\s*=\s*(?!\$\{)\S{8,}/m],
  ['AWS secret key', qr/aws_secret_access_key["']?\s*[:=]\s*["']?[A-Za-z0-9\/+=]{30,}/i],
);
my $npmrc   = qr/_(?:auth|password)\s*=\s*(?!\$\{)\S{8,}/;
my $generic = qr/(?:password|passwd|secret|token|api[_-]?key)["']?\s*[:=]\s*["']([^"'\s]{12,})["']/i;
my $pypirc  = qr/password\s*[:=]\s*(?!\$\{)\S{8,}/i;
my $placeholder = qr/changeme|your[-_]|xxx|<|\$\{|example|placeholder|replace|dummy/i;

my $found = 0;
my $printed = 0;
sub report {
  my ($where, $line, $name) = @_;
  $found = 1;
  return if ++$printed > 50;
  $where =~ s/[^\x20-\x7e]/?/g;
  $where =~ s/[A-Za-z0-9_+=]{20,}/[redacted]/g;
  print "secret-guard: BLOCKED $where:$line $name$suffix\n";
}

sub check_line {
  my ($where, $line, $text, $use_generic) = @_;
  for my $p (@token) {
    if ($text =~ $p->[1]) { report($where, $line, $p->[0]); return }
  }
  return unless $use_generic;
  if ($where =~ /(?:^|\/)\.pypirc$/i && $text =~ $pypirc) {
    report($where, $line, 'PyPI password'); return;
  }
  if ($where =~ /(?:^|\/)\.npmrc$/i && $text =~ $npmrc) {
    report($where, $line, 'npm auth'); return;
  }
  while ($text =~ /$generic/g) {
    if ($1 !~ $placeholder) { report($where, $line, 'generic secret'); return }
  }
}

sub unquote_path {
  my ($p) = @_;
  $p =~ s/\\([0-7]{3})/chr(oct($1))/ge;
  $p =~ s/\\t/\t/g;
  $p =~ s/\\n/\n/g;
  $p =~ s/\\(["\\])/$1/g;
  return $p;
}

open(my $fh, '<', $file) or die "cannot read $file\n";
binmode($fh);
if ($mode eq 'text') {
  my $n = 0;
  while (my $l = <$fh>) { $n++; check_line($label, $n, $l, 0) }
} else {
  my ($path, $lineno, $inhunk) = ('(unknown path)', 0, 0);
  while (my $l = <$fh>) {
    chomp $l;
    if ($l =~ /^diff --git /) { $inhunk = 0; $path = '(unknown path)'; next }
    if ($l =~ /^@@ -\S+ \+(\d+)/) { $lineno = $1; $inhunk = 1; next }
    if (!$inhunk) {
      if ($l =~ m{^\+\+\+ "b/(.*)"\s*$}) { $path = unquote_path($1) }
      elsif ($l =~ m{^\+\+\+ b/(.*)$})   { ($path = $1) =~ s/\t.*$// }
      next;
    }
    if ($l =~ /^\+(.*)$/s) { check_line($path, $lineno, $1, 1); $lineno++ }
  }
}
close $fh;
print "secret-guard: more findings not shown\n" if $printed > 50;
exit($found ? 1 : 0);
PERL
}

# Runs scan_perl, forwards its findings to stderr and turns a scanner failure into one fixed
# reason (perl's own stderr, which can echo source or paths, is dropped).
# Returns 0 clean, 1 findings or failure.
run_scan() {
  local out rc
  out="$(scan_perl "$@" 2>/dev/null)"; rc=$?
  [ -z "$out" ] || printf '%s\n' "$out" >&2
  case "$rc" in
    0) return 0 ;;
    1) return 1 ;;
    *) say "BLOCKED the scanner failed (exit $rc), cannot scan"; return 1 ;;
  esac
}

# Added lines of one diff (see run_diff). --text so a -diff attribute or a NUL byte cannot hide
# a file from the scan.
scan_content() {
  local view=$1 base=$2 suffix=""
  [ "$view" = staged ] || suffix=" (working copy)"
  run_diff "$view" "$base" --text -U0 >"$WORK/diff" 2>/dev/null || { say "BLOCKED git diff failed"; return 1; }
  run_scan diff "$WORK/diff" "$suffix"
}

# The command text (covers -m and heredoc messages) and every -F/--file message file.
scan_message() {
  local hit=0 f shown
  printf '%s' "$CMD" >"$WORK/cmd" || { say "BLOCKED cannot write a temp file"; return 1; }
  run_scan text 'commit message' "$WORK/cmd" || hit=1
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    if [ "$f" = "-" ]; then
      say "BLOCKED unscannable commit message (read from stdin)"; hit=1; continue
    fi
    shown="$(redact "$f")"
    if sensitive_name "${f##*/}"; then
      say "BLOCKED $shown is a sensitive file and cannot be a commit message"; hit=1; continue
    fi
    [[ $f = /* ]] || f="$CWD/$f"
    if [ -f "$f" ] && [ -r "$f" ]; then
      run_scan text 'commit message file' "$f" || hit=1
    else
      say "BLOCKED unscannable commit message (cannot read the -F file $shown)"; hit=1
    fi
  done <<<"$MSGFILES"
  return "$hit"
}

# git commit saves the index; -a, -i and path commits also save unstaged edits. Scan both.
scan_all() {
  local base hit=0 view
  base="$(diff_base)" && [ -n "$base" ] || { say "BLOCKED cannot read git state"; return 1; }
  for view in staged worktree; do
    scan_names "$view" "$base" || hit=1
    scan_content "$view" "$base" || hit=1
  done
  scan_message || hit=1
  return "$hit"
}

# ---- main --------------------------------------------------------------------

main() {
  command -v git >/dev/null 2>&1 || { say "BLOCKED git not found, cannot scan"; return 2; }
  command -v perl >/dev/null 2>&1 || { say "BLOCKED perl not found, cannot scan"; return 2; }
  read_input || { say "BLOCKED could not read the hook input"; return 2; }

  # exit 1 means "no aliases"; any other failure means we cannot tell, so block.
  ALIASES="$(git -C "$CWD" config --get-regexp '^alias\.' 2>/dev/null)" || {
    [ "$?" -le 1 ] || { say "BLOCKED could not read the git aliases"; return 2; }
  }
  AUTOCORRECT="$(git -C "$CWD" config --get help.autocorrect 2>/dev/null || true)"
  local out kind
  out="$(classify)" || { say "BLOCKED could not classify the command"; return 2; }
  kind="${out%%$'\n'*}"
  case "$kind" in
    none) return 0 ;;
    block*) say "BLOCKED ${kind#block$'\t'}"; return 2 ;;
    ok) MSGFILES="$(printf '%s\n' "$out" | sed -n $'s/^msgfile\t//p')" || { say "BLOCKED cannot read the classifier output"; return 2; } ;;
    *) say "BLOCKED unexpected classifier output"; return 2 ;;
  esac

  WORK="$(mktemp -d)" || { say "BLOCKED cannot create a temp dir"; return 2; }
  scan_all
}

main "$@"
