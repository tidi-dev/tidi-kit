#!/usr/bin/env python3
"""Tidi Kit hook for Claude Code (PreToolUse on Write): ask before an agent creates a new markdown file.

Agents tend to leave stray notes (NOTES.md, SUMMARY.md) in the tree. This hook looks at a Write call; when the
target is a new .md or .mdx file outside the places a project keeps its documents, it asks the user (mode "ask"),
refuses (mode "block") or does nothing (mode "off"). Settings live in .tidi/config.json under
guards.new_markdown: {"mode": "ask", "allow": ["extra/globs/**"]}.

A missing guards or new_markdown section means "ask"; set "mode": "off" to switch the guard off.
Advisory: bad stdin, an unreadable config or an unknown mode exits 0 with no output.
Exit code 2 (block) puts the reason on stderr; "ask" prints the hook JSON on stdout and exits 0.
"""
import fnmatch
import json
import os
import sys

DEFAULT_ALLOW = ("plans/**", "docs/**", ".claude/**", ".github/**", "README.md", "**/README.md",
                 "CHANGELOG.md", "CLAUDE.md", "AGENTS.md", "BLUEPRINT.md", "DESIGN.md")
EXTENSIONS = (".md", ".mdx")


def settings_of(config):
    """The guards.new_markdown settings as (mode, allow globs). A missing guards or new_markdown section, or a
    missing mode, is the default "ask"; a malformed section gives (None, []), which the caller lets through."""
    if config is None:
        return "ask", []
    if not isinstance(config, dict):
        return None, []
    if "new_markdown" not in config:
        return "ask", []
    section = config["new_markdown"]
    if not isinstance(section, dict):
        return None, []
    allow = section.get("allow")
    globs = [g for g in allow if isinstance(g, str)] if isinstance(allow, list) else []
    return section.get("mode", "ask"), globs


def relative_inside(project_root, file_path):
    """The real path of file_path relative to the project, with "/" separators; None when it is outside."""
    root = os.path.realpath(project_root)
    real = os.path.realpath(os.path.join(root, file_path))   # an absolute file_path wins over root
    rel = os.path.relpath(real, root)
    if rel == os.pardir or rel.startswith(os.pardir + os.sep) or os.path.isabs(rel):
        return None
    return rel.replace(os.sep, "/")


def decide(project_root, file_path, config):
    """("allow" | "ask" | "block", reason) for a Write to file_path. Never raises on odd input."""
    try:
        if not file_path.lower().endswith(EXTENSIONS):
            return "allow", ""
        mode, extra = settings_of(config)
        if mode not in ("ask", "block"):
            return "allow", ""
        rel = relative_inside(project_root, file_path)
        if rel is None or os.path.exists(os.path.join(project_root, file_path)):
            return "allow", ""
        if any(fnmatch.fnmatchcase(rel, g) for g in DEFAULT_ALLOW + tuple(extra)):
            return "allow", ""
        return mode, (f"tidi: a new markdown file is about to be created: {rel}. Put the text in an existing "
                      f"document or a comment, or allow the path under guards.new_markdown.allow in .tidi/config.json.")
    except (ValueError, OSError, TypeError, AttributeError):
        return "allow", ""


def read_json(raw):
    try:
        return json.loads(raw)
    except ValueError:
        return None


def main():
    data = read_json(sys.stdin.buffer.read().decode("utf-8", "replace"))
    tool_input = data.get("tool_input") if isinstance(data, dict) else None
    file_path = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    if not isinstance(file_path, str) or not file_path or data.get("tool_name", "Write") != "Write":
        return 0
    project = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd")
    project = project if isinstance(project, str) and project else os.getcwd()
    try:
        with open(os.path.join(project, ".tidi", "config.json"), encoding="utf-8") as f:
            whole = json.load(f)
    except (OSError, ValueError):
        return 0
    if not isinstance(whole, dict):
        return 0
    config = whole.get("guards")
    decision, reason = decide(project, file_path, config)
    if decision == "ask":
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                                 "permissionDecisionReason": reason}}))
    elif decision == "block":
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:   # advisory hook: whatever goes wrong, let the call through and show no traceback
        sys.exit(0)
