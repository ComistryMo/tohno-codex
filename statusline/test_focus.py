from datetime import datetime
from pathlib import Path
import runpy
import unittest

M = runpy.run_path(str(Path(__file__).with_name("kohaku_focus.py")))


class TestClock(unittest.TestCase):
    def setUp(self):
        self.t = datetime(2026,12,26,10).timestamp()
        self.c = M["Cycle"](M["DEFAULTS"])

    def test_repeats_automatically(self):
        events=[]
        for t in range(5401):
            current=self.c.snapshot(self.t+t)
            if current["phase"]=="rest" and current["left"]==300:
                events.append((t,current["message"]))
        self.assertEqual([1500,3300,5100],[t for t,_ in events])
        self.assertIn("Traveler先生",events[0][1])
        self.assertIn("老师",events[1][1])
        self.assertEqual(self.c.count,3)
        self.assertEqual(self.c.phase,"focus")

    def test_off(self):
        off=M["Cycle"](dict(M["DEFAULTS"],focus=False))
        self.assertIsNone(off.snapshot(self.t))

    def test_wake_does_not_catch_up(self):
        self.c.snapshot(self.t)
        self.assertEqual(self.c.snapshot(self.t+60)["left"],1440)
        after=self.c.snapshot(self.t+3600)
        self.assertEqual((after["phase"],after["count"],after["left"]),("focus",0,1500))
        self.assertEqual(self.c.snapshot(self.t+100)["left"],1500)

    def test_midnight(self):
        t=datetime(2026,1,1,23,59,0).timestamp()
        clock=M["Cycle"](dict(M["DEFAULTS"],focus_minutes=1))
        clock.snapshot(t)
        self.assertEqual(clock.snapshot(t+60)["phase"],"focus")
        self.assertEqual(clock.count,0)

    def test_custom(self):
        clock=M["Cycle"](dict(M["DEFAULTS"],focus_minutes=1,break_minutes=1,name="Aki"))
        clock.snapshot(self.t)
        state=clock.snapshot(self.t+60)
        self.assertEqual(state["left"],60)
        self.assertIn("Aki先生",state["message"])
        self.assertEqual(clock.snapshot(self.t+60),state)
        self.assertEqual(clock.snapshot(self.t+120)["phase"],"focus")

    def test_pacing_and_coffee(self):
        self.assertNotIn("咖啡",M["wording"](7,18))
        self.assertIn("咖啡",M["wording"](7,9))
        for i in range(1,9):
            self.assertLess(len(M["wording"](i,10)),39)
        self.assertEqual(M["daypart"](2)[0],"深夜")
        self.assertEqual(M["daypart"](15)[0],"午后")
        self.assertEqual(M["daypart"](20)[0],"夜晚")


if __name__=="__main__": unittest.main(verbosity=2)
