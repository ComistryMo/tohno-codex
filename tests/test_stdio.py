"""Exercise the deployed provider with its real working directory and MCP transport."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def plain(node):
    if node is None or isinstance(node, str):
        return node or ""
    return "".join(map(plain, node["children"]))


class ProviderTest(unittest.TestCase):
    def test_installed_server(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp).resolve() / "Codex 测试"
            script = home / "statuslines" / "tohno" / "statusline.py"
            env = dict(os.environ, CODEX_HOME=str(home))
            prefix = [sys.executable, "-I", "-B", "-u", "-X", "utf8"]
            install = prefix + [str(ROOT / "install.py")]
            for mode in ("text", "font"):
                subprocess.run(install + ["--name", "Mika", "--portrait", mode, "--no-sessions"],
                               env=env, cwd=temp, check=True, capture_output=True, timeout=20)
                messages = [
                    {"id": 1, "method": "initialize"},
                    {"method": "notifications/initialized"},
                    {"id": 2, "method": "tools/list"},
                    {"id": 3, "method": "resources/read", "params": {
                        "uri": "ui://kohaku-statusline/activity",
                        "_meta": {"com.openai/codex-statusline-state": {
                            "thread": {"agent": {"state": "working"}, "id": "demo"}}}}}
                ]
                wire = "".join(json.dumps(dict(m, jsonrpc="2.0")) + "\n" for m in messages)
                proc = subprocess.run(prefix + [str(script)], input=wire.encode(), cwd=temp,
                                      env=env, capture_output=True, check=True, timeout=20)
                replies = [json.loads(line)["result"] for line in proc.stdout.splitlines()]
                self.assertEqual(replies[0]["serverInfo"]["name"], "tohno_statusline")
                choice = next(t for t in replies[1]["tools"] if t["name"] == "statusline_activity")
                self.assertEqual(choice["_meta"]["openai/ui"]["entrypoints"][0]["resourceUri"],
                                 messages[-1]["params"]["uri"])
                tree = json.loads(replies[2]["contents"][0]["text"])
                icon, content, spacer, sidebar = tree["children"]
                self.assertEqual([len(plain(row)) for row in icon["children"]], [13, 13, 13])
                self.assertEqual(any(0xe000 <= ord(c) <= 0xf8ff for c in plain(icon)), mode == "font")
                self.assertTrue(plain(content).startswith("Mika"))
                self.assertEqual(len(content["children"]), 3)
                self.assertEqual(len(sidebar["children"]), 3)
                self.assertFalse((script.parent / "weekly-usage.json").exists())
            subprocess.run(install + ["--uninstall"], env=env, cwd=temp,
                           capture_output=True, check=True, timeout=20)
            self.assertFalse(script.exists())
            self.assertFalse((home / "config.toml").exists())


if __name__ == "__main__":
    unittest.main()
