# faugus-desktop-sync

[![CI](https://github.com/tziz0/faugus-desktop-sync/actions/workflows/ci.yml/badge.svg)](https://github.com/tziz0/faugus-desktop-sync/actions/workflows/ci.yml)

Keeps the application menu in step with [Faugus Launcher](https://github.com/Faugus/faugus-launcher),
a launcher for Windows games on Linux. Faugus can make a shortcut when you ask for one.
This does it for every game, and cleans up after games you delete, hide or rename.

One Python file, standard library only.

## What it does

A systemd path unit watches Faugus's `games.json`. When it changes, `faugus-sync`:

1. Waits until Faugus and any game it started have exited. Both rewrite the file from
   memory, so an edit made earlier would be lost.
2. Adds, updates and removes `faugus-*.desktop` files to match the list.
3. Sends one notification that says what changed.

It is careful with files that are not its own:

- It only touches launchers that run `faugus-launcher --game ID`. A file with the right
  name but other contents is reported and left alone.
- Keys you added to a launcher stay when it is updated.
- If `games.json` is missing or broken it changes nothing. An empty answer is not the
  same as "no games".
- Names with quotes, `%`, `$` or backslashes are escaped as the Desktop Entry
  specification asks.

## Install

```bash
./install.sh
faugus-sync --dry-run      # shows what it would do
./install.sh --enable      # runs it after every change
```

## Optional settings

Copy `config.ini.example` to `~/.config/faugus-sync/config.ini`. There you can give
games a nicer menu name, add a command such as `gamemoderun` to every Windows game, or
put new games in one shared Wine prefix. The last two edit `games.json`, and keep a copy
of the previous version beside it.

## Limits

- Tested with the Arch package of Faugus Launcher 2.6.3, not with the Flatpak version.
- `games.json` is not a documented format, so a Faugus update can break this.

## Tests

```bash
python -m unittest discover -s tests -v
```

They use a made-up game list in a temporary directory. The files it writes are checked
with `desktop-file-validate`.

---

Taken from my own machine, with settings specific to it removed. Built with the help of
AI coding assistants. MIT license.
