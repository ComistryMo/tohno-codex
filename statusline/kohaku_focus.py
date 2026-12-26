"""A local Pomodoro clock driven solely by Codex statusline refreshes."""
from datetime import datetime
import math

DEFAULTS = {"focus": True, "focus_minutes": 25, "break_minutes": 5, "name": "Traveler"}
TITLES = ("先生", "老师")
ACTS = ("站起来走一走吧。", "喝杯水吧。", "去趟洗手间吧。", "看看远处，歇歇眼睛吧。",
        "起来伸个懒腰吧。", "听会儿歌吧。", "去泡杯咖啡吧。", "去窗边透透气吧。")
WEEKDAYS = "一二三四五六日"


def daypart(hour):
    if 5 <= hour < 9:
        return "清晨", "☀", "#FFD298"
    if 9 <= hour < 12:
        return "上午", "☀", "#FFDA78"
    if 12 <= hour < 14:
        return "午间", "☀", "#FFA986"
    if 14 <= hour < 18:
        return "午后", "☀", "#FFC77E"
    if 18 <= hour < 22:
        return "夜晚", "☾", "#AFC5FF"
    return "深夜", "☾", "#CEB5FF"


def wording(index, hour, name="Traveler"):
    action = ACTS[(index - 1) % len(ACTS)]
    if "咖啡" in action and not 6 <= hour < 15:
        action = "喝口温水吧。"
    return name + TITLES[(index - 1) % 2] + "，坐了很久啦，" + action


class Cycle:
    """A single clock for this provider process, shared by its active views.

    The first refresh starts the first interval. Do not count time after a long
    pause in polling. This requires no background workers or access to the OS.
    """
    def __init__(self, settings):
        self.settings = settings
        self.count = 0
        self.last = None
        self.day = None

    def begin(self, phase, now):
        self.phase = phase
        minutes = self.settings["break_minutes" if phase == "rest" else "focus_minutes"]
        self.duration = 60 * minutes
        self.until = now + self.duration

    def snapshot(self, now):
        if not self.settings["focus"]:
            return None
        local = datetime.fromtimestamp(now)
        if self.day != local.date():
            self.day, self.count = local.date(), 0
            self.begin("focus", now)
        elif self.last is None or not 0 <= now - self.last <= 90:
            self.begin("focus", now)
        elif now >= self.until:
            if self.phase == "rest":
                self.begin("focus", now)
            else:
                self.count += 1
                self.begin("rest", now)
        self.last = now
        result = dict(phase=self.phase, duration=self.duration, until=self.until,
                      count=self.count, left=math.ceil(self.until - now))
        if self.phase == "rest":
            hour = datetime.fromtimestamp(self.until - self.duration).hour
            result["message"] = wording(self.count, hour, self.settings["name"])
        return result
