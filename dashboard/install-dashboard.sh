#!/usr/bin/env bash
# Put the read-only `tidi` dashboard command on this laptop. Optional: every project works without it.
# Usage: install-dashboard.sh [--dry-run] [--uninstall] [--prefix <dir>]
#   default prefix: ~/.local   (the command becomes ~/.local/bin/tidi)
# It copies ONE file. It never overwrites a different `tidi` that is already there, never edits your
# shell profile, never touches a project, and needs no sudo.
set -euo pipefail

src="$(cd "$(dirname "$0")" && pwd)/tidi"
prefix="$HOME/.local"; dry=0; uninstall=0
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) dry=1 ;;
    --uninstall) uninstall=1 ;;
    --prefix) shift; prefix="${1:?--prefix needs a folder}" ;;
    *) echo "Usage: $0 [--dry-run] [--uninstall] [--prefix <dir>]" >&2; exit 2 ;;
  esac
  shift
done
dest="$prefix/bin/tidi"
say() { if [ "$dry" = 1 ]; then echo "(dry run) $*"; else echo "$*"; fi; }
ours() { [ -f "$1" ] && grep -q "a read-only terminal view of Tidi Kit projects" "$1"; }

if [ "$uninstall" = 1 ]; then
  if [ ! -e "$dest" ]; then echo "Nothing to remove: $dest does not exist."; exit 0; fi
  if ! ours "$dest"; then echo "$dest is not the Tidi dashboard; left alone." >&2; exit 1; fi
  say "remove $dest"
  [ "$dry" = 1 ] || rm "$dest"
  echo "The project list in ${XDG_CONFIG_HOME:-$HOME/.config}/tidi/ is kept. Delete that folder yourself if you want it gone."
  exit 0
fi

command -v python3 >/dev/null 2>&1 || { echo "python3 is required." >&2; exit 1; }
other=$(command -v tidi 2>/dev/null || true)
if [ -n "$other" ] && [ "$other" != "$dest" ] && ! ours "$other"; then
  echo "Another command named 'tidi' is already on your PATH: $other" >&2
  echo "Nothing was installed. Remove or rename that one first, or run this dashboard by its full path: $src" >&2
  exit 1
fi
if [ -e "$dest" ]; then
  if ! ours "$dest"; then
    echo "$dest exists and is not the Tidi dashboard. Nothing was changed." >&2; exit 1
  fi
  if cmp -s "$src" "$dest"; then echo "Already installed and current: $dest"; exit 0; fi
  say "back up the old copy to $dest.bak"
  [ "$dry" = 1 ] || cp -p "$dest" "$dest.bak"
fi
say "copy $src -> $dest"
if [ "$dry" != 1 ]; then mkdir -p "$prefix/bin"; cp "$src" "$dest"; chmod 755 "$dest"; fi
case ":$PATH:" in
  *":$prefix/bin:"*) echo "Ready. Try: tidi demo" ;;
  *) echo "Installed, but $prefix/bin is not on your PATH. Run it as $dest, or add that folder to PATH yourself." ;;
esac
echo "Remove it any time with: $0 --uninstall"
