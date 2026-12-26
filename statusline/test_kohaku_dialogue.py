"""Offline coverage for the local dialogue bank. Run with Python 3.9+ and -I."""
import runpy
import unittest
from pathlib import Path


MODULE = runpy.run_path(str(Path(__file__).with_name("kohaku_dialogue.py")))
line, reminder = MODULE["line"], MODULE["reminder"]
PERIODS = ("清晨", "上午", "午间", "午后", "夜晚", "深夜")
STATES = ("starting", "thinking", "working", "waiting", "ready")


class DialogueTest(unittest.TestCase):
    def check_line(self, role, text):
        self.assertLessEqual(len(text), 25)
        self.assertFalse(any(c in text for c in "\n\r\t\x1b"))
        if role == "hisui":
            self.assertTrue(text.startswith("Traveler少爷"), text)
            self.assertNotIn("哥哥", text)
        else:
            self.assertTrue(text.startswith(("Traveler哥哥，", "哥哥，")), text)
            self.assertNotIn("少爷", text)

    def test_states_including_role_variants(self):
        for role in ("hisui", "akiha"):
            for period in PERIODS:
                for state in STATES:
                    for i in range(12):
                        for kw in ({}, {"blush": True}, {"soft": True}, {"low_quota": True},
                                   {"high_context": True}):
                            self.check_line(role, line(role, state, period, i, **kw))

    def test_companions_have_distinct_voices(self):
        for state in STATES:
            regular = line("hisui", state, "午后", 0)
            blush = line("hisui", state, "午后", 0, blush=True)
            self.assertNotEqual(regular, blush)
            self.assertTrue(blush.startswith("Traveler少爷……"))
            self.assertNotEqual(line("akiha", state, "午后", 1),
                                line("akiha", state, "午后", 1, soft=True))
            self.assertTrue(line("akiha", state, "午后", 0).startswith("Traveler哥哥"))
            self.assertTrue(line("akiha", state, "午后", 1).startswith("哥哥"))

    def test_rotation_and_periods(self):
        for role in ("hisui", "akiha"):
            self.assertEqual(len({line(role, "ready", p, 0) for p in PERIODS}), 6)
            self.assertNotEqual(line(role, "ready", "深夜", 0), line(role, "ready", "深夜", 4))
            for state in STATES:
                self.assertGreaterEqual(len({line(role, state, "上午", n) for n in range(8)}), 3)

    def test_resource_warnings_take_priority(self):
        for role in ("hisui", "akiha"):
            for i in range(3):
                flags = dict(blush=True, soft=True, high_context=True)
                self.assertIn("上下文", line(role, "working", "夜晚", i, **flags))
                self.assertIn("周", line(role, "working", "夜晚", i, low_quota=True, **flags))

    def test_one_short_action_per_break(self):
        for role in ("hisui", "akiha"):
            for hour in range(24):
                for i in range(24):
                    text = reminder(role, i, hour)
                    self.check_line(role, text)
                    if hour < 6 or hour >= 15:
                        self.assertNotIn("咖啡", text)
            for i, action in enumerate(("走", "水", "洗手间", "远处", "舒展|伸", "听", "咖啡", "透透气"), 1):
                self.assertRegex(reminder(role, i, 9), action)

    def test_invalid_role_does_not_silently_reassign(self):
        with self.assertRaises(ValueError):
            line("kohaku", "ready", "深夜", 0)
        with self.assertRaises(ValueError):
            reminder("kohaku", 1, 15)


if __name__ == "__main__":
    unittest.main(verbosity=2)
