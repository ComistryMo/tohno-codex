"""Local state machine. The caller supplies the status snapshot and render time."""

LINES = {
    0: ("给你比个耶！", "嘘，让我想想♪", "这个主意有点意思呢。"),
    1: ("卷起袖子，开工！", "这边交给我吧。", "扫一扫，再查一遍。"),
    2: ("啊呀，还在等呢。", "先喝口茶吧？", "看来还要等一会儿呢。"),
    3: ("辛苦啦，茶泡好了。", "嘿嘿，来得正好。", "今天也请多指教。"),
    4: ("哈欠……我还醒着。", "要不要一起歇一会儿？"),
    5: ("这次要仔细看。", "别急，我再核一遍。"),
    6: ("欸？一直看着我吗？", "嗯哼，有点不好意思呢。"),
    7: ("哼哼，有我在呢。", "今天的我也很可靠吧？"),
    8: ("咦？换个角度看看。", "嗯……让我再想一下。"),
}
BASE = {"starting": 0, "thinking": 0, "working": 1, "waiting": 2, "ready": 3}

GREETINGS = {
    "清晨": ("早安，今天也请多指教。", "窗外已经亮起来啦。"),
    "上午": ("早上好，精神满满！", "今天先从哪里开始呢？"),
    "午间": ("午饭吃过了吗？", "午间也别忘了歇一歇。"),
    "午后": ("下午茶时间到啦。", "今天想喝什么茶？"),
    "夜晚": ("晚上好，灯替你留着。", "忙完这轮就放松一下吧。"),
    "深夜": ("夜深啦，早点休息吧。", "哈欠……明天再继续也好。"),
}


class Mood:
    def __init__(self):
        self.key = None
        self.since = 0

    @staticmethod
    def expression(state, age):
        if state == "ready":
            if age >= 120:
                return 4
            if 10 <= age < 21:
                return 7
            if 38 <= age < 52:
                return 6
        if state == "working" and age >= 24:
            return 5
        if state in ("thinking", "waiting") and age >= 15:
            return 8
        return BASE.get(state, 0)

    def choose(self, now, state, fixed=None, context=None, remaining=None, period=None, resting=False):
        key = (state, fixed)
        if self.key != key or now < self.since:
            self.key = key
            self.since = now

        age = now - self.since
        pose = fixed if fixed is not None else self.expression(state, age)
        if fixed is None:
            if resting:
                pose = 4 if period == "深夜" else 3
            elif state == "ready":
                if period == "深夜" and age >= 2:
                    pose = 4
                elif period in ("清晨", "上午") and 10 <= age < 21:
                    pose = 1
                elif period == "夜晚" and 25 <= age < 40:
                    pose = 6
        lines = LINES[pose]
        line = lines[int(age // 22) % len(lines)]
        if fixed is None and period in GREETINGS:
            if state == "starting" or (state == "ready" and int(age // 22) % 2 == 0):
                line = GREETINGS[period][int(age//44) % 2]
            elif state in ("working", "thinking") and int(age // 22) % 3 == 2:
                line = GREETINGS[period][1]
        if (fixed is None and remaining is not None and remaining <= 5):
            line = "周额度见底啦。" if remaining > 0 else "等周额度重置吧。"
        elif fixed is None and context is not None and context >= 90:
            line = "上下文快满啦。"
        elif fixed is None and state == "starting" and period is None:
            line = "准备好啦！"
        return pose, line
