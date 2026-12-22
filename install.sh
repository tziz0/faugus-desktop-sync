#!/usr/bin/env bash
# Install faugus-sync and the systemd user units that run it. Needs no root.
# --enable also starts watching the game list.
set -euo pipefail

src=$(dirname "$(readlink -f "$0")")
target="$HOME/.local/bin/faugus-sync"
if [[ -e $target ]] && ! cmp -s "$src/bin/faugus-sync" "$target"; then
  cp -a "$target" "$target.bak"
  echo "kept your old $target as faugus-sync.bak"
fi
install -Dm755 "$src/bin/faugus-sync" "$target"
install -Dm644 -t "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user" "$src"/systemd/*

if [[ ${1:-} == --enable ]]; then
  systemctl --user daemon-reload
  systemctl --user enable --now faugus-sync.path
else
  echo "Installed. Try: faugus-sync --dry-run"
  echo "To run it after every change: ./install.sh --enable"
fi
