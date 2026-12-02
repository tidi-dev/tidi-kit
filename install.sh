#!/usr/bin/env bash
# Copy tidi-kit's .claude/ and .tidi/ into a project without overwriting anything.
# Usage: install.sh [--dry-run] [--update | --rollback | --uninstall] <target-repo>
#   (no mode)    add what is missing; existing files are skipped and listed; settings.json is merged
#   --update     replace kit files the project has not changed (backed up first); changed files are kept
#   --rollback   undo the last --update from .tidi/backups/
#   --uninstall  remove unchanged kit files and the settings entries the kit added
# The work is done by install.py (Python 3, standard library only).
set -euo pipefail

kit_dir=$(cd "$(dirname "$0")" && pwd)
command -v python3 >/dev/null 2>&1 || { echo "python3 is required." >&2; exit 1; }
[ $# -ge 1 ] || { echo "Usage: $0 [--dry-run] [--update | --rollback | --uninstall] <target-repo>" >&2; exit 2; }
exec python3 "$kit_dir/install.py" "$@"
