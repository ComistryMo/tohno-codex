"""Offline tests. All file-writing fixtures use disposable local directories."""
import json
import os
import runpy
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

M = runpy.run_path(str(Path(__file__).with_name("kohaku_usage.py")))
Usage, fraction, label = M["WeeklyUsage"], M["cache_percent"], M["forecast_label"]
START = 1_700_000_000
RESET = START + 4 * M["DAY"]


def window(percent, reset=RESET, duration=10080):
    return {"window_minutes": duration, "used_percent": percent, "resets_at": reset}


def event(percent, stamp, reset=RESET, alias="primary", limit_id="codex"):
    t = datetime.fromtimestamp(stamp, timezone.utc).isoformat().replace("+00:00", "Z")
    return {"timestamp": t, "type": "event_msg", "payload": {
        "type": "token_count", "info": None, "private": "NEVER_COPY",
        "rate_limits": {"limit_id": limit_id, alias: window(percent, reset)}}}


class QuotaTests(unittest.TestCase):
    def test_cache_counts(self):
        self.assertEqual(fraction(40, 25), 62.5)
        self.assertEqual(fraction(40, 0), 0)
        self.assertEqual(fraction(40, 40), 100)
        for pair in [(0, 0), (1, 3), (-1, 0), (4, None), (4, False),
                     (None, 2), ("10", 4), (float("inf"), 2), (4, float("nan"))]:
            self.assertIsNone(fraction(*pair))

    def test_live_projection(self):
        u = Usage(None)
        self.assertIsNone(u.estimate(window(10), START))
        self.assertIsNone(u.estimate(window(12), START + 3600))
        forecast = u.estimate(window(14), START + 7200)
        self.assertEqual(forecast["span"], 7200)
        self.assertAlmostEqual(forecast["per_day"], 48)
        self.assertAlmostEqual(forecast["seconds_left"], 43 * 3600)
        self.assertEqual(label(forecast), "预计余1天19时")
        self.assertEqual(label(u.estimate(window(100), START + 7500)), "已用尽")

    def test_enough_until_reset(self):
        u = Usage(None)
        for i in range(3):
            result = u.estimate(window(4 + i), START + i * 7200)
        self.assertIsNone(result["seconds_left"])
        self.assertEqual(label(result), "预计够用")
        self.assertEqual(label(None), "采集中")
        self.assertEqual(label({"seconds_left": 43}), "预计余1分")
        self.assertEqual(label({"seconds_left": 5400}), "预计余1时30分")

    def test_short_or_stale_trace(self):
        u = Usage(None)
        for i in range(500):
            self.assertIsNone(u.estimate(window(14 + i / 10), START + i))
        self.assertIsNone(u.estimate(window(63.9), START + 7000))
        self.assertIsNone(u.estimate(window(63.9), START + 12000))
        self.assertIsNone(u.estimate(window(63.9), START + 90000))
        for i in range(4):
            self.assertIsNone(u.estimate(window(64 + i / 10), START + 90100 + i * 1200))
        u = Usage(None)
        for i in range(4):
            self.assertIsNone(u.estimate(window(64 + i / 10), START + i * 3600))

    def test_event_replay_and_reset(self):
        for k in ("primary", "secondary", "primary_limit", "secondary_limit"):
            u = Usage(None)
            u.observe(event(15, START, alias=k))
            u.observe(event(20, START + 3600, alias=k))
            u.observe(event(25, START + 7200, alias=k))
            self.assertEqual(label(u.estimate(window(25), START + 7200)), "预计余15时")
            self.assertIsNone(u.estimate(window(0, RESET + 1200), START + 7500))
            self.assertIsNone(u.estimate(window(5, RESET + 1200), START + 9000))

    def test_wrong_window_and_bad_inputs(self):
        u = Usage(None)
        for msg in [None, {}, "invalid", {"type": "event_msg", "payload": []},
                    {"type": "event_msg", "payload": {"type": "token_count","rate_limits":{}}}]:
            u.observe(msg)
        for i in range(3):
            u.observe(event(11+i, START + 3600*i, RESET + 1))
            u.observe(event(11+i, START + 3600*i, limit_id="unrelated"))
        for w in [None, {}, [1], window(None), window(-1), window(18, None),
                  window(99, START), window(99, RESET + M["WEEK"]),
                  window(12, duration=300), window(float("inf"))]:
            self.assertIsNone(u.estimate(w, START))
        self.assertIsNone(u.estimate(window(14), START + 7400))

    def test_rollbacks_and_future_history(self):
        u = Usage(None)
        for i in range(3):
            u.estimate(window(44+i), START + i*5000)
        self.assertIsNone(u.estimate(window(5), START + 10100))
        self.assertIsNone(u.estimate(window(9), START + 14100))
        v = Usage(None)
        v.observe(event(15,START))
        v.observe(event(22,START+3600))
        v.observe(event(43,START+24000))
        self.assertIsNotNone(v.estimate(window(25),START+7200))

    def test_numeric_sparse_store_and_cross_process_reload(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "quota.json"
            u = Usage(path)
            for i in range(350):
                u.observe(event(5+i*.01, START + i*30))
            self.assertIsNotNone(u.estimate(window(8.5), START + 10500))
            reset, rows = json.loads(path.read_text("ascii"))
            self.assertEqual(reset, RESET)
            self.assertLessEqual(len(rows), 14)
            self.assertTrue(all(type(t) is int and type(p) in (float,int) for t,p in rows))
            self.assertNotIn("NEVER_COPY", path.read_text("ascii"))
            for i in range(4):
                self.assertIsNotNone(Usage(path).estimate(window(8.5),START+10600+i))
            self.assertEqual(json.loads(path.read_text("ascii"))[1], rows)
            self.assertIsNone(Usage(path).estimate(window(0, RESET+1800), START+11000))
            old = Usage(path)
            old.estimate(window(12), START+11001)
            old.estimate(window(12), START+11002)
            self.assertEqual(json.loads(path.read_text("ascii")), [RESET+1800, [[START+11000, 0]]])

    def test_recovery_and_damaged_cache(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"quota.json"
            for bad in ["{", "null", "x"*70000, f"[{RESET},[[true,7]]]", '["x",null]']:
                path.write_text(bad,"ascii")
                self.assertIsNone(Usage(path).estimate(window(4),START))
                self.assertEqual(json.loads(path.read_text("ascii")), [RESET,[[START,4]]])
            self.assertIsNone(Usage(Path(d)/"missing"/"test").estimate(window(4),START))
            self.assertEqual(list(Path(d).iterdir()),[path])

    def test_no_real_file_on_fixture_clock_or_unverified_snapshot(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,CODEX_HOME=d):
            folder=Path(d)/"statuslines"/"tohno"
            folder.mkdir(parents=True)
            env=Usage.__init__.__globals__
            with patch.dict(env, __file__=str(folder/"kohaku_usage.py")):
                u=Usage()
                with patch("time.time",return_value=START):
                    u.estimate(window(12),START)
                    self.assertFalse(list(folder.iterdir()))
                u.observe(event(12,START))
                with patch("time.time",return_value=RESET+1000):
                    u.estimate(window(12),START)
                    self.assertFalse(list(folder.iterdir()))
                with patch("time.time",return_value=START+60):
                    u.estimate(window(12),START+60)
                    self.assertTrue((folder/"weekly-usage.json").is_file())


if __name__ == "__main__":
    unittest.main(verbosity=2)
