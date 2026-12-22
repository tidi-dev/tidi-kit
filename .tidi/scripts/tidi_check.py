#!/usr/bin/env python3
"""Check receipts: run the project's checks once and remember that this exact code passed (standard library only).

`tidi_local.py check` reads the check commands from CLAUDE.md, runs them, and writes
.tidi/runtime/receipts/<tree hash>.json. `check --verify` is true only when a passing receipt exists for the
code as it is now and CLAUDE.md still lists the same checks (compared by section, purpose and command hash). The tree hash
skips *.md and docs/, so a docs-only edit keeps a receipt valid. A receipt is a local safety net, not proof: whoever can write the file can forge it.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import time

CHECK_PURPOSES = ("Lint", "Type check", "Unit tests", "Integration tests", "Build")
# Commands rows that are deliberately not checks (matched by prefix, any case); any other row with a command is
# reported by `skipped_rows`, so a misnamed `Typecheck` row is seen instead of silently never running.
EXCLUDED_PURPOSES = ("Install", "Dev server", "Lint auto-fix", "End-to-end", "E2E")
SLOW_GUARDS = ("Mutation testing",)

_SPLIT = re.compile(r"(?<!\\)\|")
_PLACEHOLDER = re.compile(r"_\(\s*\)_")
_TICKS = re.compile(r"(`+)(.*?)\1", re.S)
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_SEPARATOR_CELL = re.compile(r":?-+:?")


class CheckError(Exception):
    """CLAUDE.md cannot be read as a list of checks. Its own class, not tidi_local.TidiError: when tidi_local.py
    runs as a script it is `__main__`, and `import tidi_local` here would make a second, different TidiError."""


def _error(message):
    import tidi_local as L
    return CheckError(L.redact(message))


def _cells(line):
    line = line.strip()
    if not line.startswith("|"):
        return None
    parts = _SPLIT.split(line[1:])
    if parts and not parts[-1].strip():
        parts.pop()
    return [p.replace("\\|", "|").strip() for p in parts]


def _command(cell):
    m = _TICKS.fullmatch(cell)
    cell = m.group(2).strip() if m else cell
    return "" if _PLACEHOLDER.fullmatch(cell) else cell


def _label(text):
    """A purpose as it is printed and stored: secrets redacted, at most 60 characters."""
    import tidi_local as L
    return L.redact(text)[:60]


def _is_separator(cells, width):
    return len(cells) == width and all(_SEPARATOR_CELL.fullmatch(c) for c in cells)


def _rows(text):
    """Walk CLAUDE.md in file order and return a list of (kind, source, purpose, command, line number) for the real
    tables of `## Commands` and `## Guards`. A real table is a header row starting with `|`, a separator row of dashes,
    then rows, and it ends at a blank line or any line that is not a row. Fenced blocks, and lines indented four
    spaces or a tab, are code and never rows. `kind` is "row" for a table row, or "orphan" for a pipe line outside any
    table (shown as not run, never executed). A row whose cell count differs from the header's, or a line inside a
    table that has a `|` but does not start with one, raises a CheckError that names the section, line and purpose
    (never the command text)."""
    out, section, fence, state, width, pending = [], None, None, "none", 0, None

    def orphan():
        nonlocal pending
        if pending is not None and section in ("Commands", "Guards"):
            n, cells = pending
            command = _command(cells[-1])
            if len(cells) >= 2 and cells[0] and command and not _is_separator(cells, len(cells)):
                out.append(("orphan", section.lower(), cells[0], command, n))
        pending = None

    for n, line in enumerate((text or "").splitlines(), 1):
        fm = _FENCE.match(line)
        if fence:
            if fm and fm.group(1)[0] == fence[0] and len(fm.group(1)) >= len(fence) and not line.strip().strip(fence[0]):
                fence = None
            continue
        if fm:
            orphan()
            fence, state = fm.group(1), "none"
            continue
        heading = re.match(r"##[ \t]+(.*?)[ \t]*$", line)
        if heading:
            orphan()
            section, state = heading.group(1), "none"
            continue
        stripped = line.strip()
        if not stripped or line.startswith(("    ", "\t")):
            orphan()
            state = "none"
            continue
        if section not in ("Commands", "Guards"):
            continue
        cells = _cells(line) if stripped.startswith("|") else None
        if cells is None:
            orphan()
            if state == "table" and "|" in stripped:
                raise _error(f"{section} line {n} ({_label(stripped.split('|')[0].strip())!r}) is inside a table but "
                             "does not start with `|`: fix the row in CLAUDE.md")
            state = "none"
        elif state == "none":
            pending, state = (n, cells), "header"
        elif state == "header":
            if _is_separator(cells, len(pending[1])):
                width, pending, state = len(cells), None, "table"
            else:
                orphan()
                pending = (n, cells)
        elif _is_separator(cells, width):
            continue
        elif len(cells) != width:
            raise _error(f"{section} row {_label(cells[0])!r} (line {n}) has {len(cells)} cells, its table header "
                         f"has {width}: fix the row in CLAUDE.md (an unescaped | splits a cell)")
        else:
            command = _command(cells[-1])
            if cells[0] and command:
                out.append(("row", section.lower(), cells[0], command, n))
    orphan()
    return out


def _classify(source, purpose):
    """("check", name) for a row that runs, ("excluded", None) for one that is deliberately not a check, or
    ("other", None) for a Commands row that is neither. Exclusions are tested first, so `Lint auto-fix` is never
    `Lint`; a Commands purpose is X, `X `... or `X (`... for X in CHECK_PURPOSES, in any case."""
    low = purpose.lower()
    if source == "guards":
        return ("excluded", None) if low.startswith(tuple(g.lower() for g in SLOW_GUARDS)) else ("check", purpose)
    if low.startswith(tuple(x.lower() for x in EXCLUDED_PURPOSES)):
        return "excluded", None
    for name in CHECK_PURPOSES:
        if re.match(rf"{re.escape(name.lower())}(?: |\(|$)", low):
            return "check", name
    return "other", None


def parse_checks(claude_md):
    """The check rows of `## Commands` (the purposes in CHECK_PURPOSES, also as `Unit tests (Vitest)`) and `## Guards`
    (all but the SLOW_GUARDS prefixes), in file order, as {purpose, command, source}; purposes are redacted and cut to
    60 characters. Install, Dev server, Lint auto-fix, End-to-end and empty or `_( )_` rows are never returned.
    Raises CheckError for a malformed row (see `_rows`)."""
    found = []
    for kind, source, purpose, command, _ in _rows(claude_md):
        if kind != "row":
            continue
        verdict, name = _classify(source, purpose)
        if verdict == "check":
            found.append({"purpose": _label(name), "command": command, "source": source})
    return found


def skipped_rows(claude_md):
    """What `check` will not run although a command is there: a Commands row that is neither a check nor a known
    exclusion (a misnamed `Typecheck`), and a pipe line outside any table."""
    out = []
    for kind, source, purpose, _, _ in _rows(claude_md):
        verdict, _name = _classify(source, purpose)
        if kind == "orphan" and verdict != "excluded":
            out.append(f"{_label(purpose)} (outside a table: a table ends at a blank line)")
        elif kind == "row" and source == "commands" and verdict == "other":
            out.append(_label(purpose))
    return out


def read_claude(root):
    """The text of CLAUDE.md in `root`, or None when it cannot be read."""
    try:
        with open(os.path.join(root, "CLAUDE.md"), errors="replace") as f:
            return f.read()
    except OSError:
        return None


def cmd_hash(command):
    return hashlib.sha256(command.encode("utf-8", "replace")).hexdigest()[:16]


_PIPE = re.compile(r"(?<![|\\])\|(?!\|)")


def _argv(command):
    """(argv, problem). bash always runs with `-o pipefail`, so a failing first command of a pipe fails the check.
    Without bash the sh fallback has no pipefail, so a command with a single unescaped `|` is not run at all."""
    bash = shutil.which("bash")
    if bash:
        return [bash, "-o", "pipefail", "-c", command], ""
    if _PIPE.search(command):
        return None, ("no bash was found and the command pipes output: sh has no pipefail, so the exit code would be "
                      "the last command's, not the check's. Install bash, or run the check without the pipe.")
    return ["sh", "-c", command], ""


def run_checks(root, checks, timeout=1800, tree_of=None, before=None):
    """Run each check in `root`; stop after the first failure. Returns (results, changed): each result adds `exit`
    (None when it was not run), `sec` and `tail` (the last lines of its output, for the terminal, not the receipt).
    With `tree_of`, the tree is compared with `before` (taken once by the caller) after every command; at the first
    change the run stops and `changed` is that check's purpose (else None)."""
    results, failed, changed = [], False, None
    if tree_of and before is None:
        before = tree_of()
    for check in checks:
        res = dict(check, exit=None, sec=0.0, tail="")
        results.append(res)
        if failed or changed:
            continue
        started = time.time()
        command = check["command"]
        argv, problem = (None, "") if "\0" in command else _argv(command)
        if "\0" in command:
            code, output = 1, "the command contains a NUL byte, so it was not run"
        elif problem:
            code, output = 1, f"not run: {problem}"
        else:
            try:
                r = subprocess.run(argv, cwd=root, capture_output=True, text=True, errors="replace", timeout=timeout)
                code, output = r.returncode, r.stdout + r.stderr
            except subprocess.TimeoutExpired:
                code, output = 124, f"timed out after {timeout}s"
            except (OSError, ValueError) as e:
                code, output = 127, str(e)
        res["exit"], res["sec"] = code, round(time.time() - started, 1)
        res["tail"] = "\n".join(output.strip().splitlines()[-15:])
        failed = code != 0
        if tree_of and tree_of() != before:
            changed = check["purpose"]
    return results, changed


def receipt_path(rt, tree):
    return os.path.join(rt.dir, "receipts", f"{tree}.json")


def write_receipt(rt, tree, results):
    """Each entry keeps the purpose (redacted, 60 characters), its section, a hash of the command, the exit code and
    the seconds. No command text and no output text is stored: redaction cannot find every secret."""
    passed = bool(results) and all(r.get("exit") == 0 for r in results)
    checks = [{"purpose": r["purpose"], "source": r["source"], "cmd_hash": cmd_hash(r["command"]),
               "exit": r.get("exit"), "sec": r.get("sec", 0.0)} for r in results]
    rt._write({"schema": 3, "tree": tree, "created": round(time.time(), 3), "passed": passed, "checks": checks},
              "receipts", f"{tree}.json")
    return receipt_path(rt, tree)


def _entries(data):
    """The receipt's (source, purpose, cmd_hash) triples in order, or None when its shape is wrong."""
    checks = data.get("checks")
    if not isinstance(checks, list) or not checks:
        return None
    triples = []
    for c in checks:
        if not isinstance(c, dict) or type(c.get("exit")) is not int or c["exit"] != 0:
            return None
        if c.get("source") not in ("commands", "guards"):
            return None
        if not isinstance(c.get("purpose"), str) or not isinstance(c.get("cmd_hash"), str):
            return None
        triples.append((c["source"], c["purpose"], c["cmd_hash"]))
    return triples


def _names(triples, source):
    seen = []
    for src, purpose, _ in triples:
        if src == source and purpose not in seen:
            seen.append(purpose)
    return seen


def verify(rt, tree=None):
    """(ok, message). ok only when receipts/<current tree>.json exists, says `passed: true`, holds a non-empty list
    of passing entries, and its (source, purpose, command hash) list equals what CLAUDE.md lists now. The message
    then ends with `covers:` (the Commands purposes) and, when there are any, `guards:` (the Guards rows). Any
    damaged input is (False, reason), never an exception."""
    try:
        tree = tree or rt.hashes({})["code"]
        try:
            with open(receipt_path(rt, tree)) as f:
                data = json.load(f)
        except FileNotFoundError:
            return False, f"no passing receipt for tree:{tree} (the checks have not run on this code)"
        except (OSError, ValueError, RecursionError):
            return False, f"no passing receipt for tree:{tree} (the receipt file cannot be read)"
        if not isinstance(data, dict) or data.get("tree") != tree:
            return False, f"no passing receipt for tree:{tree} (the receipt is for another tree)"
        if data.get("passed") is not True:
            return False, f"no passing receipt for tree:{tree} (the last run failed)"
        triples = _entries(data)
        if triples is None:
            return False, f"no passing receipt for tree:{tree} (the receipt lists no passing checks, or is damaged)"
        text = read_claude(rt.root)
        if text is None:
            return False, f"no passing receipt for tree:{tree} (CLAUDE.md cannot be read, so the checks cannot be compared)"
        try:
            current = [(c["source"], c["purpose"], cmd_hash(c["command"])) for c in parse_checks(text)]
        except Exception as e:  # a CheckError for a malformed row; any other failure is also "cannot compare"
            return False, f"no passing receipt for tree:{tree} (CLAUDE.md cannot be parsed: {e})"
        if triples != current:
            return False, (f"no passing receipt for tree:{tree} (the checks in CLAUDE.md changed since the receipt "
                           "was written: run check again)")
        lines = [f"passing receipt for tree:{tree} ({len(triples)} checks)",
                 f"covers: {', '.join(_names(triples, 'commands')) or 'none'}"]
        if _names(triples, "guards"):
            lines.append(f"guards: {', '.join(_names(triples, 'guards'))}")
        return True, "\n".join(lines)
    except Exception as e:  # last resort: a verify must answer, not crash
        return False, f"no passing receipt ({type(e).__name__}: the receipt cannot be checked)"
