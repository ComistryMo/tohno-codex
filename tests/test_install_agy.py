"""Check the Antigravity installer against disposable JSON settings only."""
import importlib.util
import io
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("tohno_agy_install", ROOT / "install_agy.py")
agy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(agy)
OLD = '{"type":"command", "enabled":true, "command":"python old.py"}'
SAMPLE = ('{\n  "model": "test",\n  "permissions": {"allow": ["read"], "deny": ["write"]},\n'
          '  "statusLine" : ' + OLD + ',\n  "other": [123, {"statusLine":"nested"}]\n}\n')


class AgyInstall(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.home = self.root / "用户's project & test"
        self.home.mkdir()
        self.config = self.home / "settings.json"
        self.target = self.home / "statuslines" / "tohno"
        self.prefs = self.target / "settings.json"
        # Keep these installer tests independent of the provider implementation.
        for folder, files in (("statusline", ["statusline.py", "kohaku_mood.py", "test_ignore.py"]),
                              ("agy", ["agy_status.py", "agy_more.py", "other.py"])):
            source = self.root / folder
            source.mkdir()
            for file in files:
                (source / file).write_text('print("OK")\n', encoding="utf8")
        override = patch.object(agy, "ROOT", self.root)
        override.start()
        self.addCleanup(override.stop)

    def cli(self, *args, fail=False):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            if fail:
                with self.assertRaises(SystemExit) as err:
                    agy.main(["--agy-home", str(self.home), *args])
                self.assertEqual(err.exception.code, 1)
            else:
                agy.main(["--agy-home", str(self.home), *args])

    def test_json_roundtrip(self):
        samples = [SAMPLE, "\ufeff" + SAMPLE.replace("\n", "\r\n"), "{}", "{\n  }",
                   '{"statusLine":null}', '{"statusLine":false, "theme": "red"}',
                   '{"a":[1,2,3],\t"b": {"statusLine": {}}}',
                   '{"status\\u004cine":{"enabled":false}}',
                   '  {"foo":"\\\\path", "bar": "x,} \\" statusLine"}  \n']
        for text in samples:
            with self.subTest(text=text):
                original = text.encode()
                self.config.write_bytes(original)
                self.cli()
                changed = self.config.read_bytes()
                parsed = json.loads(changed)
                expected = json.loads(original)
                expected["statusLine"] = agy.registration(self.target)
                self.assertEqual(parsed, expected)
                self.assertEqual(changed.startswith(agy.common.BOM), original.startswith(agy.common.BOM))
                self.cli("--check")
                self.cli()
                self.assertEqual(self.config.read_bytes(), changed)
                self.cli("--uninstall")
                self.assertEqual(self.config.read_bytes(), original)
                self.assertFalse(list(self.target.glob("*.py")))

    def test_shell_and_fresh_install(self):
        self.cli("--check", fail=True)
        self.cli()
        entry = json.loads(self.config.read_bytes())["statusLine"]
        self.assertTrue(entry["enabled"])
        self.assertEqual(entry["type"], "command")
        self.assertEqual(set(p.name for p in self.target.glob("*.py")),
                         {"statusline.py", "kohaku_mood.py", "agy_status.py", "agy_more.py"})
        if os.name != "nt":
            self.assertEqual(shlex.split(entry["command"]),
                             [sys.executable, "-I", "-B", "-X", "utf8", str(self.target / "agy_status.py")])
        proc = subprocess.run(entry["command"], shell=True, cwd=self.root, capture_output=True, timeout=15)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), b"OK")
        self.cli("--uninstall")
        self.assertFalse(self.config.exists())
        self.cli("--uninstall")
        self.assertTrue(self.prefs.exists())

    def test_retains_user_changes(self):
        self.config.write_bytes(SAMPLE.encode())
        self.cli()
        replaced = self.config.read_bytes().replace(b'"test"', b'"custom model"')
        self.config.write_bytes(replaced)
        self.cli("--check")
        self.cli("--uninstall")
        self.assertEqual(self.config.read_bytes(), SAMPLE.replace('"test"', '"custom model"').encode())
        backups = [f.read_bytes() for f in (self.target / "backups").glob("*.json")]
        self.assertIn(SAMPLE.encode(), backups)

    def test_reformatted_settings(self):
        self.cli()
        current = json.loads(self.config.read_bytes())
        current["theme"] = "midnight"
        self.config.write_bytes(json.dumps(current, sort_keys=True, indent=4).encode())
        self.cli("--check")
        self.cli("--uninstall")
        self.assertEqual(json.loads(self.config.read_bytes()), {"theme": "midnight"})

    def test_preferences_and_upgrade(self):
        focus = self.root / "focus state.json"
        self.cli("--name", "小月", "--plan", "Example", "--portrait", "font", "--no-focus",
                 "--focus-minutes", "50", "--break-minutes", "9", "--width", "180",
                 "--focus-file", str(focus))
        (self.root / "agy" / "agy_more.py").write_bytes(b"print(2)")
        self.cli("--focus")
        obj = json.loads(self.prefs.read_bytes())
        self.assertEqual(obj, dict(name="小月", plan="Example", portrait="font", focus=True,
                                   focus_minutes=50, break_minutes=9, read_sessions=False,
                                   width=180, focus_file=str(focus), character="house"))
        self.assertEqual((self.target / "agy_more.py").read_bytes(), b"print(2)")
        self.cli("--uninstall")
        self.cli()
        self.assertEqual(json.loads(self.prefs.read_bytes()), obj)

    def test_character_selection(self):
        self.cli("--character", "blush")
        self.cli("--width", "120")
        self.assertEqual(json.loads(self.prefs.read_bytes())["character"], "blush")
        self.cli("--character", "house")
        self.assertEqual(json.loads(self.prefs.read_bytes())["character"], "house")
        self.cli("--check")

    def test_manual_changes_protected(self):
        self.cli()
        managed = self.config.read_bytes()
        self.config.write_bytes(SAMPLE.encode())
        for action in ([], ["--check"], ["--uninstall"]):
            self.cli(*action, fail=True)
            self.assertEqual(self.config.read_bytes(), SAMPLE.encode())
        self.config.write_bytes(managed)
        (self.target / "agy_status.py").write_bytes(b"print(1)")
        self.cli(fail=True)
        self.cli("--uninstall", fail=True)
        self.assertEqual((self.target / "agy_status.py").read_bytes(), b"print(1)")

    def test_invalid_input_and_paths(self):
        for raw in (b"[]", b"broken", b'{"statusLine":null, "statusLine":42}'):
            self.config.write_bytes(raw)
            self.cli(fail=True)
            self.assertEqual(self.config.read_bytes(), raw)
        self.config.write_bytes(SAMPLE.encode())
        for args in (["--width", "-1"], ["--width", "601"], ["--focus-minutes", "0"],
                     ["--name", "x\ny"], ["--break-minutes", "61"]):
            self.cli(*args, fail=True)
        self.target.mkdir(parents=True)
        (self.target / "statusline.py").write_bytes(b"pass")
        self.cli(fail=True)
        self.assertEqual(self.config.read_bytes(), SAMPLE.encode())
        self.assertFalse(self.prefs.exists())

    def test_rollback(self):
        self.config.write_bytes(SAMPLE.encode())
        original = agy.common.replace

        def simulate(path, expected, data):
            if path == self.config:
                raise OSError("test")
            original(path, expected, data)

        with patch.object(agy.common, "replace", simulate):
            self.cli(fail=True)
        self.assertEqual(self.config.read_bytes(), SAMPLE.encode())
        self.assertFalse(self.prefs.exists())
        self.assertFalse(list(self.target.glob("*.py")))


if __name__ == "__main__":
    unittest.main()
