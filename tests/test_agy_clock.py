"""Cross-process measurements from synthetic agy status line payloads."""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
clock = runpy.run_path(str(ROOT / "agy" / "agy_clock.py"))
sample = clock["sample"]


class ClockTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.cache = self.folder / "agy-observations.json"
        self.t = datetime(2025, 6, 24, 13, 0).timestamp()
        self.cfg = {}

    def read(self, t=0, state="idle", inp=None, out=None, sid="secret-session-id"):
        event = dict(conversation_id=sid, agent_state=state, email="nobody@example.org",
                     conversation_title="private title", context_window=dict(
                         total_input_tokens=inp, total_output_tokens=out))
        return sample(event, self.cfg, self.t + t, self.folder)

    def test_focus_and_rest_across_processes(self):
        self.cfg.update(focus_minutes=1, break_minutes=1)
        self.assertEqual(self.read(sid="")["focus"]["left"], 60)
        self.assertEqual(self.read(3.5)["focus"]["left"], 57)
        self.assertEqual(self.read(60)["focus"]["phase"], "rest")
        self.assertEqual(self.read(61, sid="different")["focus"]["count"], 1)
        self.assertEqual(self.read(120)["focus"]["phase"], "focus")
        self.assertEqual(self.read(7200)["focus"]["count"], 1)
        self.assertEqual(self.read(86400)["focus"]["count"], 0)
        self.cfg["focus"] = False
        self.assertIsNone(self.read(86401)["focus"])

    def test_focus_file_is_read_only(self):
        path = self.folder / "shared-clock.json"
        self.cfg["focus_file"] = str(path)
        snap = dict(phase="rest", count=3, duration=300, until=self.t + 134,
                    day="2025-06-24", at=self.t)
        content = json.dumps(snap)
        path.write_text(content, encoding="utf8")
        self.assertEqual(self.read(2)["focus"]["left"], 132)
        self.assertEqual(self.read(4)["focus"]["count"], 3)
        self.assertEqual(self.read(83)["focus"]["phase"], "focus")
        self.assertEqual(path.read_text(encoding="utf8"), content)
        path.write_bytes(b"not JSON")
        self.assertEqual(self.read(85)["focus"]["left"], 1498)

    def test_usage_and_rate(self):
        first = self.read(0, "working", 2800, 1000)
        self.assertIsNone(first["today"])
        self.assertIsNone(first["speed"])
        self.read(1, "working", 2800, 1000)
        item = self.read(4, "thinking", 2820, 1100)
        self.assertEqual(item["today"], 120)
        self.assertEqual(item["trend"], "······█")
        self.assertEqual(item["elapsed"], 4)
        self.assertEqual(item["speed"], 25)
        self.assertEqual(item["age"], 0)
        self.assertEqual(self.read(5, "thinking", 2820, 1100)["age"], 1)
        done = self.read(8, "idle", 2820, 1200)
        self.assertEqual(done["speed"], 25)
        self.assertEqual(done["elapsed"], 8)
        self.assertEqual(self.read(9, "idle", 2820, 1200)["elapsed"], 8)
        self.assertIsNone(self.read(10, "working", 2820, 1200)["speed"])
        self.assertEqual(self.read(11, "working", 2820, 1200)["elapsed"], 1)
        self.assertEqual(self.read(12, "working", 0, 0)["today"], 220)
        self.assertEqual(self.read(13, "working", 1, 1)["today"], 222)
        self.assertIsNone(self.read(86400, "working", 2, 2)["today"])
        today = self.read(86402, "working", 3, 3)
        self.assertEqual(today["today"], 2)
        self.assertEqual(today["trend"], "·····█▂")

    def test_separate_bounded_anonymous_sessions(self):
        for i in range(20):
            self.read(i, "working", 400, 500, "private-session-" + str(i))
        raw = self.cache.read_text(encoding="utf8")
        self.assertNotIn("private", raw)
        self.assertNotIn("nobody", raw)
        self.assertEqual(len(json.loads(raw)["sessions"]), 16)
        self.assertIsNone(self.read(21, "working", 400, 600, "private-session-0")["speed"])
        self.assertEqual(self.read(23, "working", 400, 600, "private-session-19")["speed"], 25)
        self.assertIsNone(self.read(25, "working", 400, 600, "")["elapsed"])

    def test_unusable_cache_and_malformed_input(self):
        for damaged in (b"", b"{}", b"null", b"[" * 2000, b"0" * 65536,
                        b'{"clock":false,"sessions":[0,1]}'):
            self.cache.write_bytes(damaged)
            self.assertEqual(self.read(0, "idle", True, "0")["focus"]["left"], 1500)
            self.assertLess(self.cache.stat().st_size, clock["LIMIT"])
        with patch.dict(sample.__globals__, _write=unwritable):
            self.assertEqual(self.read(10)["focus"]["left"], 1490)
        result = sample({}, {}, self.t, self.cache)
        self.assertEqual(result["focus"]["phase"], "focus")
        self.assertIsNone(result["speed"])

    def test_output_only_and_out_of_order(self):
        self.read(0, "working", None, 40)
        self.read(4, "working", None, 60)
        saved = self.cache.read_bytes()
        self.read(1, "idle", 100, 41)
        self.assertEqual(saved, self.cache.read_bytes())
        result = self.read(6, "working", None, 80)
        self.assertIsNone(result["today"])
        self.assertEqual(result["speed"], 10)
        self.assertIsNone(self.read(7, "working", None, 1)["speed"])

    def test_concurrent_sessions(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda n: self.read(n, sid=str(n)), range(8)))
        self.assertEqual(len(results), 8)
        self.assertGreater(len(json.loads(self.cache.read_bytes())["sessions"]), 0)
        self.assertFalse(list(self.folder.glob(".agy-clock-*")))


def unwritable(*args):
    raise OSError("temporary read-only mount")


if __name__ == "__main__":
    unittest.main()
