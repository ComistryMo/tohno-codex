"""Installer tests. Every operation uses a disposable Codex home."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("tohno_installer", ROOT / "install.py")
install = importlib.util.module_from_spec(spec)
spec.loader.exec_module(install)

INLINE = 'status_line_provider = { server = "old", tool = "sample" }'
SEED = '# Config\nmodel = "example"\n[tui]\n' + INLINE + ' # keep me\nstatus_line = ["model"]\n'
NESTED = '[tui.status_line_provider]\nserver = "other"\n# custom\ntool = "item"\n'
OTHER = '[mcp_servers.other]\ncommand = "example"\nargs = ["foo", "bar"]\n'


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.home = Path(self.directory.name).resolve() / "用户's home"
        self.home.mkdir()
        self.config = self.home / "config.toml"
        self.target = self.home / "statuslines" / "tohno"

    def cli(self, *args, fail=False):
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            if fail:
                with self.assertRaises(SystemExit) as err:
                    install.main(["--codex-home", str(self.home), *args])
                self.assertEqual(err.exception.code, 1)
            else:
                install.main(["--codex-home", str(self.home), *args])

    def text(self):
        return self.config.read_bytes().decode("utf-8-sig")

    def test_roundtrip(self):
        samples = [
            SEED + OTHER, SEED.rstrip(), SEED.replace("\n", "\r\n"), NESTED, NESTED + OTHER,
            "[tui]\n", "[tui]", "", "\n", "# hi", OTHER, "# comment\n\n", "tui." + INLINE,
            "model = 'test'\n" + NESTED.rstrip(), "model = 'test'\n[tui]\nstatus_line = ['model']",
            "note = '''\n[tui]\n" + INLINE + "\n'''\n[projects.'work']\nname = 'folder'\n",
            'array = [\n  ["one"],\n  ["two"]\n]\n' + SEED,
            "\ufeff" + SEED, '"tui"   .  ' + INLINE,
        ]
        for sample in samples:
            with self.subTest(sample=sample):
                self.config.write_bytes(sample.encode())
                self.cli()
                current = self.text()
                self.assertIn(install.SERVER, current)
                self.assertIn("statusline_activity", current)
                self.cli("--check")
                self.cli()
                self.assertEqual(current, self.text())
                self.cli("--uninstall")
                self.assertEqual(self.config.read_bytes(), sample.encode())

    def test_without_tomllib(self):
        with patch.object(install, "tomllib", None):
            self.config.write_bytes((NESTED + OTHER).encode())
            self.cli()
            self.cli("--check")
            self.cli("--uninstall")
            self.assertEqual(self.text(), NESTED + OTHER)

    def test_fresh_install_and_cli(self):
        args = [sys.executable, "-I", "-B", "-X", "utf8", str(ROOT/"install.py")]
        env = dict(os.environ, CODEX_HOME=str(self.home))
        result = subprocess.run(args, env=env, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.target/"statusline.py").is_file())
        self.assertFalse(list(self.target.glob("test*.py")))
        self.assertIn(install.quote(self.target/"statusline.py"), self.text())
        if install.tomllib:
            cfg = install.tomllib.loads(self.text())
            server = cfg["mcp_servers"][install.SERVER]
            self.assertEqual(server["command"], str(Path(sys.executable).absolute()))
            self.assertEqual(server["args"][:-1], ["-I", "-B", "-u", "-X", "utf8"])
            self.assertEqual(server["env"]["CODEX_HOME"], str(self.home.resolve()))
        self.cli("--check")
        self.cli("--uninstall")
        self.assertFalse(self.config.exists())
        self.assertFalse(list(self.target.glob("*.py")))
        self.assertTrue((self.target/"settings.json").exists())
        self.cli("--uninstall")

    def test_preserve_customizations(self):
        self.cli("--name", "小雨", "--plan", "Test", "--portrait", "font",
                 "--no-sessions", "--no-focus", "--focus-minutes", "17", "--break-minutes", "9")
        settings = self.target/"settings.json"
        self.cli("--focus")
        obj = json.loads(settings.read_bytes())
        self.assertEqual(obj["name"], "小雨")
        self.assertEqual(obj["plan"], "Test")
        self.assertEqual(obj["portrait"], "font")
        self.assertTrue(obj["focus"])
        self.assertFalse(obj["read_sessions"])
        self.assertEqual((obj["focus_minutes"], obj["break_minutes"]), (17,9))
        self.cli("--uninstall")
        self.cli()
        self.assertEqual(obj, json.loads(settings.read_bytes()))

    def test_choosing_roles_and_adding_unrelated_tables(self):
        self.config.write_bytes(SEED.encode())
        self.cli()
        self.config.write_bytes((self.text().replace("statusline_activity","statusline_hisui") + OTHER).encode())
        self.cli()
        self.assertIn("statusline_hisui", self.text())
        self.cli("--uninstall")
        self.assertEqual(self.text(), SEED + OTHER)

    def test_backup_and_conflicts(self):
        self.config.write_bytes(SEED.encode())
        self.cli()
        backups = list((self.target/"backups").glob("*.toml"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), SEED.encode())
        changed = self.text().replace('server = "tohno_statusline"', 'server = "other"')
        self.config.write_bytes(changed.encode())
        for args in ([], ["--check"], ["--uninstall"]):
            self.cli(*args, fail=True)
            self.assertEqual(self.text(), changed)

    def test_modified_runtime(self):
        self.cli()
        managed = self.target/"statusline.py"
        managed.write_bytes(b"# Local customization")
        self.cli(fail=True)
        self.cli("--uninstall", fail=True)
        self.assertEqual(managed.read_bytes(), b"# Local customization")

    def test_new_comment_and_table_retained(self):
        self.cli()
        addition = "# Unrelated config\n" + OTHER
        self.config.write_bytes((self.text() + addition).encode())
        self.cli("--uninstall")
        self.assertEqual(self.text(), addition)

    def test_managed_server_edit_refused(self):
        self.cli()
        changed = self.text() + "enabled = false\n"
        self.config.write_bytes(changed.encode())
        self.cli("--uninstall", fail=True)
        self.assertEqual(self.text(), changed)

    def test_refuse_preexisting_server(self):
        original = '[mcp_servers.tohno_statusline]\ncommand = "custom"\n'
        self.config.write_bytes(original.encode())
        self.cli(fail=True)
        self.assertEqual(self.text(), original)
        self.assertFalse(self.target.exists())

    def test_refuse_bad_input(self):
        self.cli("--name", "test\nx", fail=True)
        self.cli("--focus-minutes", "0", fail=True)
        self.assertFalse(self.config.exists())
        self.config.write_bytes(b"broken = [\n")
        self.cli(fail=True)
        self.assertEqual(self.config.read_bytes(), b"broken = [\n")

    def test_rollback(self):
        self.config.write_bytes(SEED.encode())
        replace = install.replace

        def reject_config(path, old, data):
            if path == self.config:
                raise OSError("Simulated failure")
            replace(path, old, data)

        with patch.object(install, "replace", reject_config):
            self.cli(fail=True)
        self.assertEqual(self.text(), SEED)
        self.assertFalse(list(self.target.glob("*.py")))
        self.assertFalse((self.target/"install.json").exists())


if __name__ == "__main__":
    unittest.main()
