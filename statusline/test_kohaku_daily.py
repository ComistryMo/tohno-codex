"""Synthetic, thread-local calendar tests. No user state or network needed."""

import runpy
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path


DailyUsage = runpy.run_path(str(Path(__file__).with_name("kohaku_daily.py")))["DailyUsage"]
HK = timezone(timedelta(hours=8))
DAY = 86400
START = datetime(2026, 12, 25, 23, 59, 50, tzinfo=HK).timestamp()


def observation(stamp, inputs, cached, outputs, initial=False):
    total = dict(input_tokens=inputs, cached_input_tokens=cached, output_tokens=outputs,
                 reasoning_output_tokens=3, cache_write_input_tokens=7)
    info = {"total_token_usage": total}
    if initial:
        info["last_token_usage"] = dict(total)
    return dict(type="event_msg",
                timestamp=datetime.fromtimestamp(stamp, timezone.utc).isoformat().replace("+00:00", "Z"),
                payload=dict(type="token_count", info=info))


class CalendarTests(unittest.TestCase):
    def setUp(self):
        self.u = DailyUsage(HK)

    def test_single_day_cumulative_net(self):
        self.u.observe(observation(START, 100, 70, 10, True))
        self.u.observe(observation(START + 1, 200, 160, 15))
        self.assertEqual(self.u.sample(START + 1, True), (55, "······█"))

    def test_local_midnight_and_forward_clock(self):
        self.u.observe(observation(START, 100, 70, 10, True))
        self.assertEqual(self.u.sample(START + 10, True), (0, "·····█▁"))
        self.u.observe(observation(START + 10, 120, 75, 15))
        self.assertEqual(self.u.sample(START + 11, True), (20, "·····█▅"))
        self.assertEqual(self.u.sample(START + 3*DAY, True), (0, "···█▅▁▁"))

    def test_explicit_offset_and_default_local_timezone(self):
        local = DailyUsage()
        msg = observation(START, 18, 4, 9, True)
        msg["timestamp"] = "2026-12-25T23:59:50+08:00"
        local.observe(msg)
        self.assertEqual(local.sample(START, True), (23, "······█"))

    def test_duplicate_and_out_of_order(self):
        self.u.observe(observation(START, 400, 100, 10, True))
        self.u.observe(observation(START + 11, 500, 190, 17))
        self.u.observe(observation(START + 12, 500, 190, 17))
        self.u.observe(observation(START + 5, 490, 180, 15))
        self.assertEqual(self.u.sample(START + 13, True)[0], 17)

    def test_fragment_with_no_proven_origin(self):
        self.u.observe(observation(START, 2000000, 1800000, 5000))
        self.assertEqual(self.u.sample(START + 2, True), (None, ""))
        self.u.observe(observation(START + 10, 2000060, 1800030, 5004))
        self.assertEqual(self.u.sample(START + 11, True), (34, "······█"))

    def test_reset_and_invalid_delta(self):
        self.u.observe(observation(START, 500, 300, 12, True))
        self.u.observe(observation(START + 1, 25, 10, 4, True))
        self.assertEqual(self.u.sample(START + 2, True)[0], 231)
        self.u.observe(observation(START + 3, 28, 16, 5))
        self.assertEqual(self.u.sample(START + 4, True), (None, ""))

    def test_invalid_reports_and_rollback(self):
        for bad in (None, {}, {"type": "event_msg", "payload": {"type": "token_count"}},
                    observation(START, 5, 6, 3, True), observation(START, 50, None, 8),
                    observation(START, False, 0, 0, True)):
            self.u.observe(bad)
        msg = observation(START, 10, 5, 1, True)
        msg["timestamp"] = "2026-12-25T23:59:50"
        self.u.observe(msg)
        self.assertEqual(self.u.sample(START, True), (None, ""))
        self.u.observe(observation(START, 100, 20, 5, True))
        self.u.observe(observation(START + 1, 90, 18, 4))
        self.assertEqual(self.u.sample(START + 1, True), (None, ""))

    def test_empty_initial_report_and_cached_only(self):
        self.u.observe(observation(START, 0, 0, 0))
        self.u.observe(observation(START + 1, 120, 120, 0))
        self.assertEqual(self.u.sample(START + 2, True), (0, "······▁"))

    def test_weekly_retention_and_replay_isolation(self):
        for n in range(20):
            self.u.observe(observation(START + DAY*n, n*100, n*70, n*10, n == 0))
        now = START + DAY*19
        self.assertEqual(self.u.sample(now, False), (None, ""))
        self.assertEqual(self.u.sample(now, True), (40, "███████"))
        self.assertLessEqual(len(self.u._days), 7)
        self.assertEqual(self.u.sample(now+DAY*7, True), (None, ""))
        self.assertEqual(DailyUsage(HK).sample(now, True), (None, ""))
        self.assertEqual(self.u.sample(now-5, True), (None, ""))


if __name__ == "__main__":
    unittest.main(verbosity=2)
