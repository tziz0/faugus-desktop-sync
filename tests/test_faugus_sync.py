"""Runs faugus-sync against a made-up game list in a temporary directory."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SYNC = ROOT / "bin/faugus-sync"


def game(title, gameid, **extra):
    return {"title": title, "gameid": gameid, "path": "/games/x.exe", "prefix": "", "runner": "Default",
            "launch_arguments": "", "hidden": False, "icon": "", **extra}


class Sync(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.apps = self.home / ".local/share/applications"
        self.apps.mkdir(parents=True)
        self.list = self.home / ".local/share/faugus-launcher/games.json"
        self.list.parent.mkdir(parents=True)
        # FAUGUS_SYNC_ROOT also turns real notifications into printed lines.
        self.env = {**os.environ, "HOME": str(self.home), "XDG_RUNTIME_DIR": str(self.home),
                    "XDG_CONFIG_HOME": str(self.home / ".config"), "FAUGUS_SYNC_ROOT": str(self.home)}

    def save(self, *games):
        self.list.write_text(json.dumps(list(games)))

    def config(self, text):
        path = self.home / ".config/faugus-sync/config.ini"
        path.parent.mkdir(parents=True)
        path.write_text(text)

    def sync(self, *args, code=0):
        result = subprocess.run([sys.executable, str(SYNC), *args], env=self.env,
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def launchers(self):
        return sorted(p.name for p in self.apps.glob("*.desktop"))

    def test_launchers_follow_the_list(self):
        one, two = game("Example One", "example-one"), game("Example Two", "example-two")
        self.save(one, two)
        self.assertIn("would added", self.sync("--dry-run"))
        self.assertEqual(self.launchers(), [])
        self.sync()
        self.assertEqual(self.launchers(), ["faugus-example-one.desktop", "faugus-example-two.desktop"])
        self.assertIn("no changes", self.sync())

        self.save({**one, "title": "Renamed"}, {**two, "hidden": True})
        self.sync()
        self.assertEqual(self.launchers(), ["faugus-example-one.desktop"])
        self.assertIn("Name=Renamed\n", (self.apps / "faugus-example-one.desktop").read_text())

    def test_awkward_names_give_a_valid_launcher(self):
        self.save(game('A "quoted" 100% \\ game; two', 'id with $pace & "q" 100%'))
        self.sync()
        path = next(self.apps.glob("*.desktop"))
        self.assertIn("no changes", self.sync())  # it reads its own file back correctly
        if shutil.which("desktop-file-validate"):
            check = subprocess.run(["desktop-file-validate", str(path)], capture_output=True, text=True)
            self.assertEqual(check.returncode, 0, check.stdout)

    def test_other_files_are_left_alone(self):
        theirs = "[Desktop Entry]\nType=Application\nName=Mine\nExec=something-else\n"
        for name in ("faugus-example-one.desktop", "faugus-extra.desktop", "other.desktop"):
            (self.apps / name).write_text(theirs)
        self.save(game("Example One", "example-one"))
        self.assertIn("not ours", self.sync(code=1))
        self.assertEqual({p.read_text() for p in self.apps.iterdir()}, {theirs})

    def test_your_own_keys_survive_an_update(self):
        self.save(game("Example One", "example-one"))
        self.sync()
        path = self.apps / "faugus-example-one.desktop"
        path.write_text(path.read_text() + "X-Mine=kept\n")
        self.save(game("New name", "example-one"))
        self.sync()
        self.assertIn("Name=New name\n", path.read_text())
        self.assertIn("X-Mine=kept\n", path.read_text())

    def test_missing_or_broken_list_changes_nothing(self):
        self.save(game("Example One", "example-one"))
        self.sync()
        before = self.launchers()
        self.list.write_text("[{")
        self.sync(code=1)
        self.list.unlink()
        self.assertIn("not found", self.sync(code=1))
        self.assertEqual(self.launchers(), before)

    def test_config(self):
        self.config("[sync]\nwrapper = gamemoderun\nshared_prefix = ~/Faugus/shared\n"
                    "[names]\nExample One: Extended = One\n")
        kept = self.home / "Faugus/has-prefix"
        kept.mkdir(parents=True)
        self.save(game("Example One: Extended", "one", launch_arguments="A='x y'", prefix=f"{self.home}/Faugus/one"),
                  game("Has prefix", "has-prefix", prefix=str(kept)),
                  game("Native", "native", runner="Linux-Native"))
        self.sync()
        one, has_prefix, native = json.loads(self.list.read_text())
        self.assertEqual(one["launch_arguments"], "A='x y' gamemoderun")
        self.assertEqual(one["prefix"], f"{self.home}/Faugus/shared")
        self.assertEqual(has_prefix["prefix"], str(kept))
        self.assertEqual(native["launch_arguments"], "")
        self.assertIn("Name=One\n", (self.apps / "faugus-one.desktop").read_text())
        self.assertTrue(self.list.with_name("games.json.faugus-sync.bak").is_file())
        self.assertIn("no changes", self.sync())

    def fake_faugus(self, seconds):
        # Only the command line matters: "-m faugus.launcher" marks a running Faugus.
        process = subprocess.Popen([sys.executable, "-c", f"import time; time.sleep({seconds})", "-m", "faugus.launcher"])
        self.addCleanup(process.wait)
        time.sleep(0.2)
        return process

    def test_list_is_not_edited_while_faugus_runs(self):
        self.config("[sync]\nwrapper = gamemoderun\n")
        self.save(game("Example One", "example-one"))
        before = self.list.read_text()
        self.fake_faugus(2)
        self.assertIn("close Faugus", self.sync(code=1))
        self.assertEqual(self.list.read_text(), before)
        self.assertEqual(self.launchers(), [])

    def test_wait(self):
        self.save(game("Example One", "example-one"))
        process = self.fake_faugus(2)
        output = self.sync("--wait")
        self.assertIsNotNone(process.poll())
        self.assertIn("notify: Game launchers updated", output)
        self.assertEqual(self.launchers(), ["faugus-example-one.desktop"])


if __name__ == "__main__":
    unittest.main()
