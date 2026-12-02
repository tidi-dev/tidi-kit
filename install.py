#!/usr/bin/env python3
"""Tidi Kit installer (standard library only). Run it through install.sh.

It copies the kit's own files into ONE target project and never touches another project.

  install    add what is missing; never overwrites an existing file
  --update   replace kit files the project has not changed, after backing them up; keep changed ones
  --rollback undo the last --update from its backup
  --uninstall remove kit files the project has not changed, and the settings entries the kit added

Rules that hold in every mode:
  - never copied: .git, runtime state, backups, settings.local.json, .prompt/, worktrees/, tests, caches
  - never touched: .env*, .dev.vars, the project's source, CLAUDE.md, AGENTS.md, plans/
  - settings.json is merged, not replaced: the kit only adds what is missing and reports conflicts
  - the project gets its own fresh identity; nothing in it points back at this kit folder
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

KIT = os.path.dirname(os.path.realpath(__file__))
SETTINGS = ".claude/settings.json"
MANIFEST = ".tidi/install-manifest.json"
SKIP_NAMES = {".DS_Store", "settings.local.json"}
SKIP_DIRS = {".prompt", "worktrees", "__pycache__", "runtime", "runtime-archive", "backups", "tests"}
GENERATED = {".tidi/KIT_VERSION", MANIFEST}
IGNORE_LINES = [".claude/", ".tidi/"]


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def kit_files():
    """Relative paths of every file the kit deploys (settings.json is handled by the merge)."""
    out = []
    for top in (".claude", ".tidi"):
        for base, dirs, names in os.walk(os.path.join(KIT, top)):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for n in sorted(names):
                rel = os.path.relpath(os.path.join(base, n), KIT)
                if n in SKIP_NAMES or rel in GENERATED or rel == SETTINGS or os.path.islink(os.path.join(base, n)):
                    continue
                out.append(rel)
    return out


def kit_version():
    with open(os.path.join(KIT, "VERSION")) as f:
        return f.read().strip()


def read_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def copy(src, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copy2(src, dest)


# ---- settings merge -----------------------------------------------------------------------------
def hook_commands(entries):
    return {h.get("command") for e in entries or [] for h in e.get("hooks", [])}


def merge_settings(target, kit):
    """Add the kit's settings to the project's without changing anything already there.

    Returns (merged, added, conflicts). `added` is exactly what uninstall later removes.
    """
    merged = json.loads(json.dumps(target))
    added, conflicts = {}, []
    for key, value in kit.items():
        if key == "permissions":
            for kind, rules in value.items():
                perms = merged.setdefault("permissions", {})
                if not isinstance(rules, list):                 # a single value such as a true/false switch
                    if kind not in perms:
                        perms[kind] = rules
                        added.setdefault("permissions", {})[kind] = rules
                    elif perms[kind] != rules:
                        conflicts.append(f"permissions.{kind} is {json.dumps(perms[kind])} here; "
                                         f"the kit expects {json.dumps(rules)}")
                    continue
                have = perms.setdefault(kind, [])
                if not isinstance(have, list):
                    conflicts.append(f"permissions.{kind} is not a list here; the kit's rules were not added")
                    continue
                new = [r for r in rules if r not in have]
                have.extend(new)
                if new:
                    added.setdefault("permissions", {})[kind] = new
        elif key == "env":
            for k, v in value.items():
                cur = merged.setdefault("env", {}).get(k)
                if cur is None:
                    merged["env"][k] = v
                    added.setdefault("env", {})[k] = v
                elif cur != v:
                    conflicts.append(f"env.{k} is {cur!r} here; the kit expects {v!r}")
        elif key == "hooks":
            for event, entries in value.items():
                have = merged.setdefault("hooks", {}).setdefault(event, [])
                for entry in entries:
                    if not hook_commands([entry]) <= hook_commands(have):
                        have.append(entry)
                        added.setdefault("hooks", {}).setdefault(event, []).append(entry)
        elif key not in merged:
            merged[key] = value
            added[key] = value
        elif merged[key] != value:
            conflicts.append(f"{key} is {json.dumps(merged[key])} here; the kit expects {json.dumps(value)}")
    return merged, added, conflicts


def unmerge_settings(settings, added):
    for key, value in added.items():
        if key == "permissions":
            for kind, rules in value.items():
                perms = settings.get("permissions", {})
                if not isinstance(rules, list):
                    if perms.get(kind) == rules:
                        del perms[kind]
                elif isinstance(perms.get(kind), list):
                    perms[kind] = [r for r in perms[kind] if r not in rules]
                    if not perms[kind]:
                        del perms[kind]
        elif key == "env":
            for k, v in value.items():
                if settings.get("env", {}).get(k) == v:
                    del settings["env"][k]
        elif key == "hooks":
            for event, entries in value.items():
                cmds = hook_commands(entries)
                kept = [e for e in settings.get("hooks", {}).get(event, []) if not hook_commands([e]) <= cmds]
                if kept:
                    settings["hooks"][event] = kept
                else:
                    settings.get("hooks", {}).pop(event, None)
        elif settings.get(key) == value:
            del settings[key]
    for key in ("env", "hooks", "permissions"):
        if key in settings and not settings[key]:
            del settings[key]
    return settings


# ---- modes --------------------------------------------------------------------------------------
class Run:
    def __init__(self, target, dry):
        self.t, self.dry, self.lines = target, dry, []
        self.prefix = "(dry run) " if dry else ""

    def say(self, text=""):
        print(self.prefix + text if text else "")

    def path(self, rel):
        return os.path.join(self.t, rel)

    def manifest(self):
        return read_json(self.path(MANIFEST), {"version": None, "files": {}, "settings_added": {}})

    def apply_settings(self, manifest, backup_dir=None):
        kit = read_json(os.path.join(KIT, SETTINGS), {})
        dest = self.path(SETTINGS)
        if not os.path.exists(dest):
            self.say(f"settings: created {SETTINGS}")
            if not self.dry:
                write_json(dest, kit)
            manifest["settings_added"] = kit
            return []
        current = read_json(dest)
        if current is None:
            self.say(f"settings: {SETTINGS} is not valid JSON; left unchanged. Fix it and run again.")
            return [f"{SETTINGS} is not valid JSON"]
        merged, added, conflicts = merge_settings(current, kit)
        if added:
            self.say(f"settings: merged into the existing {SETTINGS}; added: " + ", ".join(
                f"{k} ({', '.join(v) if isinstance(v, dict) else 'set'})" for k, v in added.items()))
            if not self.dry:
                if backup_dir is None:
                    backup_dir = self.path(os.path.join(".tidi", "backups", time.strftime("%Y%m%d-%H%M%S") + "-settings"))
                copy(dest, os.path.join(backup_dir, "files", SETTINGS))
                write_json(dest, merged)
                self.say(f"settings: the previous file is saved in {os.path.relpath(backup_dir, self.t)}/files/{SETTINGS}")
            prev = manifest.get("settings_added") or {}
            merged_added, _, _ = merge_settings(prev, added)
            manifest["settings_added"] = merged_added
        else:
            self.say("settings: nothing to add")
        for c in conflicts:
            self.say(f"settings CONFLICT (left as it is): {c}")
        return conflicts

    def ignore(self):
        gi = self.path(".gitignore")
        have = open(gi).read().splitlines() if os.path.isfile(gi) else []
        norm = {line.strip().strip("/") for line in have}
        missing = [line for line in IGNORE_LINES if line.strip("/") not in norm]
        if missing:
            self.say(".gitignore: added " + " ".join(missing))
            if not self.dry:
                with open(gi, "a") as f:
                    if have and have[-1].strip():
                        f.write("\n")
                    f.write("# tidi-kit: Claude Code config and Tidi state stay local\n" + "\n".join(missing) + "\n")

    def finish(self, manifest):
        if self.dry:
            return
        manifest["version"] = kit_version()
        manifest["installed"] = time.strftime("%Y-%m-%d %H:%M:%S")
        write_json(self.path(MANIFEST), manifest)
        with open(self.path(".tidi/KIT_VERSION"), "w") as f:
            f.write(f"{kit_version()} installed {time.strftime('%Y-%m-%d')}\n")
        env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_")}
        r = subprocess.run([sys.executable, self.path(".tidi/scripts/tidi_local.py"), "init"],
                           cwd=self.t, capture_output=True, text=True, env=env)
        if r.returncode == 0:
            self.say(f"identity: project_id {json.loads(r.stdout)['project_id']} (belongs to this folder only)")
        else:
            self.say("identity: " + r.stderr.strip())

    def verify(self):
        checks = [("/orc skill", os.path.isfile(self.path(".claude/skills/orc/SKILL.md"))),
                  ("team hook", os.path.isfile(self.path(".tidi/scripts/hook.py"))),
                  ("hooks wired in settings", ".tidi/scripts/hook.py" in json.dumps(read_json(self.path(SETTINGS), {}))),
                  ("agent teams flag", (read_json(self.path(SETTINGS), {}).get("env") or {})
                   .get("CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS") == "1"),
                  ("python3 >= 3.9", sys.version_info >= (3, 9)),
                  ("claude CLI on PATH", bool(shutil.which("claude"))),
                  ("codex CLI on PATH (only needed for the audit)", bool(shutil.which("codex")))]
        self.say("checks: " + "; ".join(f"{name}: {'ok' if ok else 'MISSING'}" for name, ok in checks))


def install(run):
    manifest = run.manifest()
    copied, skipped = [], []
    for rel in kit_files():
        dest = run.path(rel)
        if os.path.lexists(dest):
            skipped.append(rel)
            if rel not in manifest["files"] and not os.path.islink(dest) and sha(dest) == sha(os.path.join(KIT, rel)):
                manifest["files"][rel] = sha(dest)          # identical already: treat as the kit's
            continue
        copied.append(rel)
        if not run.dry:
            copy(os.path.join(KIT, rel), dest)
            manifest["files"][rel] = sha(dest)
    run.say(f"tidi-kit {kit_version()} -> {run.t}")
    run.say(f"copied: {len(copied)} files")
    run.say(f"skipped (already there, left unchanged): {len(skipped)}")
    differing = [r for r in skipped if not os.path.islink(run.path(r)) and sha(run.path(r)) != sha(os.path.join(KIT, r))]
    for rel in differing:
        run.say(f"  - {rel} (differs from the kit; yours is kept)")
    run.apply_settings(manifest)
    run.ignore()
    run.finish(manifest)
    run.verify()
    print()
    print("Next: open Claude Code in the project and type /orc status. Before real work, answer the business "
          "questions the kit asks; the answers go into BLUEPRINT.md.")
    return 0


def update(run):
    manifest = run.manifest()
    if not manifest["version"]:
        print("This project has no install record (.tidi/install-manifest.json). Run the plain install first.",
              file=sys.stderr)
        return 1
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = run.path(os.path.join(".tidi", "backups", stamp))
    replaced, added, kept, same, gone = [], [], [], 0, []
    for rel in kit_files():
        src, dest, old = os.path.join(KIT, rel), run.path(rel), manifest["files"].get(rel)
        new = sha(src)
        if not os.path.lexists(dest):
            (gone if old else added).append(rel)
            if not old and not run.dry:
                copy(src, dest)
                manifest["files"][rel] = new
            continue
        cur = None if os.path.islink(dest) else sha(dest)
        if cur == new:
            same += 1
            manifest["files"][rel] = new
        elif old and cur == old:
            replaced.append(rel)
            if not run.dry:
                copy(dest, os.path.join(backup, "files", rel))
                copy(src, dest)
                manifest["files"][rel] = new
        else:
            kept.append(rel)
    run.say(f"tidi-kit {manifest['version']} -> {kit_version()} in {run.t}")
    run.say(f"updated: {len(replaced)}   added: {len(added)}   already current: {same}")
    for rel in replaced:
        run.say(f"  ~ {rel}")
    for rel in added:
        run.say(f"  + {rel}")
    if kept:
        run.say(f"kept, because this project changed them ({len(kept)}). Compare by hand:")
        for rel in kept:
            run.say(f"  ! {rel}    diff {os.path.join(KIT, rel)} {rel}")
    for rel in gone:
        run.say(f"  - {rel} was removed in this project; not restored")
    old_manifest = run.manifest()
    if not run.dry and (replaced or added):
        write_json(os.path.join(backup, "meta.json"), {"from": old_manifest["version"], "to": kit_version(),
                                                       "replaced": replaced, "added": added, "manifest": old_manifest})
        run.say(f"backup: {os.path.relpath(backup, run.t)} (undo with: install.sh --rollback {run.t})")
    run.apply_settings(manifest, backup if (replaced or added) else None)
    run.finish(manifest)
    run.verify()
    return 0


def rollback(run):
    root = run.path(".tidi/backups")
    stamps = sorted(d for d in (os.listdir(root) if os.path.isdir(root) else [])
                    if os.path.isfile(os.path.join(root, d, "meta.json")))
    if not stamps:
        print("No update backup found in .tidi/backups; nothing to roll back.", file=sys.stderr)
        return 1
    backup = os.path.join(root, stamps[-1])
    meta = read_json(os.path.join(backup, "meta.json"))
    current = run.manifest()
    run.say(f"rolling back {meta['to']} -> {meta['from']} in {run.t} (backup {stamps[-1]})")
    for rel in meta["replaced"] + ([SETTINGS] if os.path.isfile(os.path.join(backup, "files", SETTINGS)) else []):
        run.say(f"  restore {rel}")
        if not run.dry:
            copy(os.path.join(backup, "files", rel), run.path(rel))
    for rel in meta["added"]:
        dest = run.path(rel)
        if os.path.isfile(dest) and sha(dest) == current["files"].get(rel):
            run.say(f"  remove  {rel}")
            if not run.dry:
                os.remove(dest)
        elif os.path.isfile(dest):
            run.say(f"  keep    {rel} (changed since the update)")
    if not run.dry:
        write_json(run.path(MANIFEST), meta["manifest"])
        with open(run.path(".tidi/KIT_VERSION"), "w") as f:
            f.write(f"{meta['from']} restored {time.strftime('%Y-%m-%d')}\n")
        os.rename(backup, backup + ".rolled-back")
    return 0


def uninstall(run):
    manifest = run.manifest()
    if not manifest["version"]:
        print("This project has no install record; nothing to remove.", file=sys.stderr)
        return 1
    removed, kept = [], []
    for rel, digest in sorted(manifest["files"].items()):
        dest = run.path(rel)
        if not os.path.isfile(dest):
            continue
        if sha(dest) == digest:
            removed.append(rel)
            if not run.dry:
                os.remove(dest)
        else:
            kept.append(rel)
    settings = read_json(run.path(SETTINGS))
    if settings is not None and manifest.get("settings_added"):
        cleaned = unmerge_settings(settings, manifest["settings_added"])
        run.say(f"settings: removed the entries the kit added from {SETTINGS}")
        if not run.dry:
            if cleaned:
                write_json(run.path(SETTINGS), cleaned)
            else:
                os.remove(run.path(SETTINGS))
    if not run.dry:
        for rel in GENERATED:
            if os.path.isfile(run.path(rel)):
                os.remove(run.path(rel))
        for top in (".claude", ".tidi"):
            for base, _, _ in os.walk(run.path(top), topdown=False):
                if not os.listdir(base):
                    os.rmdir(base)
    run.say(f"removed {len(removed)} kit files from {run.t}")
    for rel in kept:
        run.say(f"  kept {rel} (you changed it)")
    if os.path.isdir(run.path(".tidi/runtime")):
        run.say("kept .tidi/runtime (this project's own history). Delete it yourself if you no longer want it.")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="install.sh", description="Copy tidi-kit into one project without overwriting anything.")
    ap.add_argument("--dry-run", action="store_true", help="show what would happen; change nothing")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--update", action="store_true", help="bring an installed copy up to this kit's version")
    mode.add_argument("--rollback", action="store_true", help="undo the last --update")
    mode.add_argument("--uninstall", action="store_true", help="remove unchanged kit files and the kit's settings entries")
    ap.add_argument("target", help="the project folder")
    a = ap.parse_args(argv)
    if not os.path.isdir(a.target):
        print(f"Not a directory: {a.target}", file=sys.stderr)
        return 1
    target = os.path.realpath(a.target)
    if target == KIT or target.startswith(KIT + os.sep):
        print("Target is the kit itself.", file=sys.stderr)
        return 1
    run = Run(target, a.dry_run)
    if a.update:
        return update(run)
    if a.rollback:
        return rollback(run)
    if a.uninstall:
        return uninstall(run)
    return install(run)


if __name__ == "__main__":
    sys.exit(main())
