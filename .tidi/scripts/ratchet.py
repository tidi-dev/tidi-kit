#!/usr/bin/env python3
"""Suppression ratchet: a count of lint-disable, type-ignore and skipped-test lines that may fall but never rise.

  python3 .tidi/scripts/ratchet.py init [--force]            write ratchet-baseline.json with today's counts
  python3 .tidi/scripts/ratchet.py check                     exit 1 if a count rose, 2 if the baseline is unusable
  python3 .tidi/scripts/ratchet.py update [--allow-increase] lock in lower counts; a raise needs the flag

Run from the project root. Standard library only.
"""
import argparse
import json
import os
import re
import stat
import subprocess
import sys
import tempfile

BASELINE = "ratchet-baseline.json"
SKIP_TOP = {".claude", ".tidi", "plans"}
SKIP_ANY = {".git", "node_modules"}
SKIP_DOCS = {"docs"}      # like the receipt hash, the scan leaves markdown and docs/ alone
DEFAULT_PATTERNS = {
    "eslint-disable": r"eslint-disable",
    "ts-suppress": r"@ts-(ignore|nocheck|expect-error)",
    "as-any": r"\bas any\b",
    "py-suppress": r"#\s*(noqa|type:\s*ignore)",
    "skipped-test": r"\b(it|test|describe)\.skip\b|\bx(it|describe)\(|@pytest\.mark\.skip|@Disabled"
                    r"|@unittest\.skip|\bskipTest\(|\bpytest\.skip\(",
}


class BaselineError(Exception):
    pass


def _files(root):
    try:
        out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=root,
                             capture_output=True, check=True).stdout
        return [os.fsdecode(p) for p in out.split(b"\0") if p]
    except (OSError, subprocess.CalledProcessError):
        found = []
        for folder, dirs, names in os.walk(root):
            dirs[:] = [d for d in dirs if d not in SKIP_ANY]
            found += [os.path.relpath(os.path.join(folder, n), root) for n in names]
        return found


def _skipped(rel):
    parts = rel.replace(os.sep, "/").split("/")
    return (rel == BASELINE or parts[0] in SKIP_TOP or parts[0] in SKIP_DOCS or bool(SKIP_ANY & set(parts))
            or rel.lower().endswith(".md"))


def _regular_inside(root, path):
    """True for a regular file (not a link, pipe or device) whose real path is inside the root."""
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return False
        return os.path.commonpath([root, os.path.realpath(path)]) == root
    except (OSError, ValueError):
        return False


def count(root, patterns):
    """Lines matching each regex over the project's files. Skipped: markdown, docs/, links, pipes, devices,
    files whose real path leaves the root, and anything unreadable."""
    compiled = {name: re.compile(regex) for name, regex in patterns.items()}
    totals = dict.fromkeys(patterns, 0)
    real_root = os.path.realpath(root)
    for rel in _files(root):
        path = os.path.join(root, rel)
        if _skipped(rel) or not _regular_inside(real_root, path):
            continue
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                lines = handle.read().split("\n")
        except OSError:
            continue
        for name, regex in compiled.items():
            totals[name] += sum(1 for line in lines if regex.search(line))
    return totals


def load(root):
    refuse_symlink(root)
    try:
        with open(os.path.join(root, BASELINE), encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        raise BaselineError(f"{BASELINE} not found; run: python3 .tidi/scripts/ratchet.py init")
    except (OSError, ValueError, RecursionError) as error:       # ValueError covers bad JSON and bad UTF-8
        raise BaselineError(f"{BASELINE} cannot be read ({type(error).__name__})")
    patterns = data.get("patterns") if isinstance(data, dict) else None
    if not isinstance(patterns, dict) or not patterns:
        raise BaselineError(f"{BASELINE} has no \"patterns\" object with at least one pattern")
    for name, entry in patterns.items():
        if (not isinstance(entry, dict) or not isinstance(entry.get("regex"), str)
                or not isinstance(entry.get("count"), int) or isinstance(entry.get("count"), bool)):
            raise BaselineError(f"{BASELINE}: pattern {name!r} needs a string \"regex\" and an integer \"count\"")
        try:
            re.compile(entry["regex"])
        except (re.error, OverflowError, RecursionError, ValueError) as error:
            raise BaselineError(f"{BASELINE}: pattern {name!r} has an invalid regex ({type(error).__name__})")
    return patterns


def refuse_symlink(root):
    """The baseline is a plain file: a link, even a dangling one, could send the write somewhere else."""
    try:
        linked = stat.S_ISLNK(os.lstat(os.path.join(root, BASELINE)).st_mode)
    except FileNotFoundError:
        return
    if linked:
        raise BaselineError(f"{BASELINE} is a symlink; replace it with a regular file first")


def save(root, patterns, counts):
    data = {"schema": 1, "patterns": {n: {"regex": r, "count": counts[n]} for n, r in patterns.items()}}
    refuse_symlink(root)
    target = os.path.join(root, BASELINE)
    try:
        mode = stat.S_IMODE(os.lstat(target).st_mode)
    except FileNotFoundError:
        mode = 0o644
    fd, temp = tempfile.mkstemp(prefix=".ratchet-", suffix=".tmp", dir=root)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")
        os.chmod(temp, mode)
        os.replace(temp, target)
    except BaseException:
        try:
            os.remove(temp)
        except OSError:
            pass
        raise


def run(args, root):
    if args.cmd == "init":
        refuse_symlink(root)
        if os.path.lexists(os.path.join(root, BASELINE)) and not args.force:
            print(f"{BASELINE} exists; use --force to overwrite it", file=sys.stderr)
            return 1
        save(root, DEFAULT_PATTERNS, count(root, DEFAULT_PATTERNS))
        print(f"wrote {BASELINE}")
        return 0
    old = load(root)
    regexes = {name: entry["regex"] for name, entry in old.items()}
    now = count(root, regexes)
    rose = [f"{n} {old[n]['count']} -> {now[n]} (+{now[n] - old[n]['count']})" for n in old if now[n] > old[n]["count"]]
    for n in old:
        if now[n] < old[n]["count"]:
            print(f"lower: {n} {old[n]['count']} -> {now[n]}, run update to lock it in")
    if args.cmd == "update" and (args.allow_increase or not rose):
        save(root, regexes, now)
        print(f"updated {BASELINE}")
        return 0
    if rose:
        print("rose: " + "; ".join(rose), file=sys.stderr)
    if args.cmd == "update":      # only reached when a count rose
        print("update refused: a raise needs --allow-increase, which the user approves", file=sys.stderr)
    return 1 if rose else 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ratchet.py", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init").add_argument("--force", action="store_true")
    sub.add_parser("check")
    sub.add_parser("update").add_argument("--allow-increase", action="store_true")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):      # a pattern name from the baseline may hold a lone surrogate
        stream.reconfigure(errors="backslashreplace")
    try:
        return run(args, os.getcwd())
    except BaselineError as error:
        print(str(error), file=sys.stderr)
        return 2
    except OSError as error:
        print(f"ratchet: {type(error).__name__}: {error.strerror or error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
