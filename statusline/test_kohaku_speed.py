"""Run offline with Python 3.9 or newer, including isolated mode."""
import math
from pathlib import Path
import runpy
import unittest


SpeedMeter = runpy.run_path(str(Path(__file__).with_name("kohaku_speed.py")))["SpeedMeter"]
EMPTY = (None, "")


class SpeedTests(unittest.TestCase):
    def setUp(self):
        self.s = SpeedMeter()

    def test_sampled_rates_and_duration_weighting(self):
        self.s.start(0, 100)
        for t, n in [(1, 110), (3, 150), (4, 180), (8, 340)]:
            self.s.count(t, n)
        rate, curve = self.s.sample(8, True, 340, True)
        self.assertAlmostEqual(rate, 230/7)
        self.assertEqual(curve, "▂▄▆█")

    def test_no_zeros_or_interpolation_for_sparse_output(self):
        self.s.start(0, 200)
        self.s.count(4, 200)
        self.s.count(10, 300)
        for t in (10, 11, 29, 40):
            self.assertEqual(self.s.sample(t, True, 300, True), (10, "█"))
        self.assertEqual(self.s.sample(41, True, 300, True), EMPTY)
        self.s.count(100, 2100)
        self.assertEqual(self.s.sample(100, True, 2100, True), (19, "▄█"))

    def test_interleaved_overlapping_tools(self):
        self.s.start(103, 1000)
        self.s.count(110, 1150)
        self.s.tool(105, 107)
        self.s.tool(99, 104)
        self.s.tool(105, 107)
        self.s.tool(106, 108)
        # [103,104] + [105,108] excluded, 3 active seconds.
        self.assertEqual(self.s.sample(110, True, 1150, True), (50, "█"))
        self.s.tool(109, 114)
        self.s.tool(115, 117)
        self.s.count(120, 1350)
        # Late [109,114] affects both intervals. Active seconds: 2 and 4.
        self.assertEqual(self.s.sample(120, True, 1350, True), (350/6, "█▆"))

    def test_no_sample_with_only_tools(self):
        self.s.start(0, 10)
        self.s.tool(0, 10)
        self.s.count(10, 110)
        self.assertEqual(self.s.sample(10, True, 110, True), EMPTY)
        self.s.count(11, 130)
        self.assertEqual(self.s.sample(11, True, 130, True), (20, "█"))

    def test_coalesce_short_reports(self):
        self.s.start(0, 10)
        self.s.count(.05, 11)
        self.assertEqual(self.s.sample(.05, True, 11, True), EMPTY)
        for i in range(2, 11):
            self.s.count(i/20, 10+i)
        self.s.count(.5, 22)
        self.assertEqual(self.s.sample(.5, True, 22, True), (24, "█"))

    def test_tool_interval_does_not_create_short_spikes(self):
        self.s.start(0, 1)
        self.s.tool(0, 4.9)
        self.s.count(5, 11)
        self.assertEqual(self.s.sample(5, True, None, True), EMPTY)
        self.s.count(5.9, 51)
        self.assertEqual(self.s.sample(5.9, True, None, True), (50, "█"))

    def test_history_end_freezes_and_new_turn_resets(self):
        self.s.start(0, 0)
        self.s.count(10, 200)
        self.s.end(12)
        self.assertEqual(self.s.last(), (20, "█"))
        self.assertEqual(self.s.sample(2000, False, None, True), EMPTY)
        self.assertEqual(self.s.last(), (20, "█"))
        self.s.start(2030, 200)
        self.assertEqual(self.s.last(), EMPTY)
        self.s.count(2040, 320)
        self.assertEqual(self.s.sample(2041, True, 320, True), (12, "█"))

    def test_live_without_rollout_or_previous_usage(self):
        self.assertEqual(self.s.sample(0, False, 5000, False), EMPTY)
        self.assertEqual(self.s.sample(10, True, None, False), EMPTY)
        self.assertEqual(self.s.sample(20, True, 10000, False), EMPTY)
        self.assertEqual(self.s.sample(21, True, 10050, False), (50, "█"))
        self.assertEqual(self.s.sample(22, False, 10150, False), EMPTY)
        self.assertEqual(self.s.last(), (75, "▄█"))
        self.assertEqual(self.s.sample(30, True, 10150, False), EMPTY)
        self.assertEqual(self.s.last(), EMPTY)

    def test_partial_and_caught_up_history(self):
        self.s.start(0, 0)
        self.s.count(10, 9999)
        self.assertEqual(self.s.sample(10, True, 10000, False), EMPTY)
        self.assertEqual(self.s.sample(11, True, 10060, False), (60, "█"))
        self.s.start(10, 10000)
        self.s.count(11, 10060)
        self.assertEqual(self.s.sample(11, True, 10060, True), (60, "█"))

    def test_live_lead_then_log_catchup_not_double_counted(self):
        self.s.start(0, 0)
        self.s.sample(0, True, 0, True)
        self.assertEqual(self.s.sample(1, True, 10, True), (10, "█"))
        self.s.count(1, 10)
        self.s.count(2, 30)
        self.assertEqual(self.s.sample(3, True, 30, True), (15, "▄█"))

    def test_rollbacks_and_invalid_inputs(self):
        self.s.start(0, 100)
        self.s.count(2, 160)
        for invalid in (None, False, "200", -1, math.inf, math.nan):
            self.s.count(2, invalid)
            self.s.tool(1, invalid)
        self.s.count(1, 100000)
        self.assertEqual(self.s.sample(2, True, 160, True), (30, "█"))
        self.s.count(3, 50)
        self.assertEqual(self.s.sample(3, True, 50, True), EMPTY)
        self.s.count(6, 80)
        self.assertEqual(self.s.sample(6, True, 80, True), (10, "█"))

    def test_isolation_and_bounded_memory(self):
        other = SpeedMeter()
        self.s.start(0, 0)
        for i in range(1, 10001):
            self.s.tool(i-1, i-.5)
            self.s.count(i, 5*i)
        self.assertEqual(self.s.sample(10000, True, None, True), (10, "█"*8))
        self.assertLessEqual(len(self.s._tools), 128)
        self.assertLessEqual(len(self.s._history.points), 17)
        self.assertEqual(other.sample(10000, True, 200, True), EMPTY)
        self.assertEqual(other.last(), EMPTY)


if __name__ == "__main__":
    unittest.main(verbosity=2)
