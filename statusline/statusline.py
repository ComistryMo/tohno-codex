"""A Codex statusline provider using newline-delimited MCP over stdio."""

import json
import math
import runpy
import os
from pathlib import Path
import sys
import time
import unicodedata
import uuid
from collections import OrderedDict
from datetime import datetime, timezone


# Codex starts the provider with Python -I. Resolve only trusted sibling modules.
MODULES = Path(__file__).resolve().parent
CAST = runpy.run_path(str(MODULES / "kohaku_cast.py"))
SpeedMeter = runpy.run_path(str(MODULES / "kohaku_speed.py"))["SpeedMeter"]
Animator = runpy.run_path(str(MODULES / "kohaku_motion.py"))["Animator"]
Mood = runpy.run_path(str(MODULES / "kohaku_mood.py"))["Mood"]
FOCUS = runpy.run_path(str(MODULES / "kohaku_focus.py"))
DailyUsage = runpy.run_path(str(MODULES / "kohaku_daily.py"))["DailyUsage"]
Actions = runpy.run_path(str(MODULES / "kohaku_actions.py"))["Actions"]
USAGE = runpy.run_path(str(MODULES / "kohaku_usage.py"))
WeeklyUsage = USAGE["WeeklyUsage"]
cache_percent = USAGE["cache_percent"]
forecast_label = USAGE["forecast_label"]

URI = "ui://kohaku-statusline/footer"
TEXT_URI = "ui://kohaku-statusline/text"
FONT_URI = "ui://kohaku-statusline/pixel"


def clean(s, limit=32, tail=False):
    s = "".join(c for c in str(s or "") if not unicodedata.category(c).startswith("C"))
    s = " ".join(s.split())
    if len(s) <= limit:
        return s
    return ("…" + s[1-limit:]) if tail else (s[:limit-1] + "…")


def load_settings(path):
    """Ignore malformed or oversized files and validate every option independently."""
    settings = dict(FOCUS["DEFAULTS"], plan="", portrait="text", read_sessions=True)
    try:
        with path.open("rb") as stream:
            data = json.loads(stream.read(8193).decode("utf-8-sig"))
            if stream.tell() > 8192 or not isinstance(data, dict):
                return settings
    except (OSError, ValueError, RecursionError):
        return settings
    for field in ("name", "plan"):
        if isinstance(data.get(field), str):
            settings[field] = clean(data[field], 20) or settings[field]
    if data.get("portrait") == "font":
        settings["portrait"] = "font"
    for field in ("focus", "read_sessions"):
        if isinstance(data.get(field), bool):
            settings[field] = data[field]
    for field, maximum in (("focus_minutes", 180), ("break_minutes", 60)):
        value = data.get(field)
        if type(value) is int and 1 <= value <= maximum:
            settings[field] = value
    return settings


SETTINGS = load_settings(MODULES / "settings.json")
NAME = SETTINGS["name"]
PLAN_LABEL = SETTINGS["plan"]  # Optional user-provided display label.
USE_FONT = SETTINGS["portrait"] == "font"
FOCUS["snapshot"] = FOCUS["Cycle"](SETTINGS).snapshot


def tool(name, title, uri):
    return {
        "name": name, "title": title,
        "description": "Local Kohaku footer. The tool returns only the URI. Weekly quota samples stay on this computer.",
        "inputSchema": {"type": "object", "properties": {}},
        "_meta": {"openai/ui": {"entrypoints": [{"type": "statusline", "resourceUri": uri}]}},
    }


TOOL = tool("statusline", "琥珀 · 默认头像", URI)
TEXT_TOOL = tool("statusline_text", "琥珀 · 通用字符", TEXT_URI)
FONT_TOOL = tool("statusline_pixel", "琥珀 · 眨眼比耶", FONT_URI)
# The active URI is kept for existing clients. A separate entry keeps the
# original Kohaku-only behavior available without changing other preferences.
HOUSE_URI = "ui://kohaku-statusline/activity"
ACTIVITY_URI = "ui://kohaku-statusline/kohaku"
GUEST_URIS = {
    HOUSE_URI: "house",
    "ui://kohaku-statusline/hisui": "hisui",
    "ui://kohaku-statusline/blush": "blush",
    "ui://kohaku-statusline/akiha": "akiha",
    "ui://kohaku-statusline/soft": "soft",
}
POSES = {
    FONT_URI: 0,
    "ui://kohaku-statusline/sunshine": 1,
    "ui://kohaku-statusline/oops": 2,
    "ui://kohaku-statusline/joy": 3,
    "ui://kohaku-statusline/sleepy": 4,
    "ui://kohaku-statusline/serious": 5,
    "ui://kohaku-statusline/shy": 6,
    "ui://kohaku-statusline/proud": 7,
    "ui://kohaku-statusline/puzzled": 8,
}
OPTIONS = [
    TOOL,
    tool("statusline_activity", "远野家 · 三人轮值", HOUSE_URI),
    tool("statusline_hisui", "翡翠 · 日常", "ui://kohaku-statusline/hisui"),
    tool("statusline_hisui_blush", "翡翠 · 羞红脸", "ui://kohaku-statusline/blush"),
    tool("statusline_akiha", "秋叶 · 日常", "ui://kohaku-statusline/akiha"),
    tool("statusline_akiha_soft", "秋叶 · 温柔一笑", "ui://kohaku-statusline/soft"),
    tool("statusline_kohaku", "琥珀 · 随任务切换", ACTIVITY_URI),
    tool("statusline_sunshine", "琥珀 · 扫帚比耶", "ui://kohaku-statusline/sunshine"),
    tool("statusline_oops", "琥珀 · 冒汗浅笑", "ui://kohaku-statusline/oops"),
    tool("statusline_joy", "琥珀 · 闭眼合手笑", "ui://kohaku-statusline/joy"),
    tool("statusline_sleepy", "琥珀 · 困倦", "ui://kohaku-statusline/sleepy"),
    tool("statusline_serious", "琥珀 · 气鼓鼓", "ui://kohaku-statusline/serious"),
    tool("statusline_shy", "琥珀 · 害羞", "ui://kohaku-statusline/shy"),
    tool("statusline_proud", "琥珀 · 得意", "ui://kohaku-statusline/proud"),
    tool("statusline_puzzled", "琥珀 · 疑惑", "ui://kohaku-statusline/puzzled"),
    TEXT_TOOL, FONT_TOOL,
]
RESOURCES = {item["name"]: item["_meta"]["openai/ui"]["entrypoints"][0]["resourceUri"]
             for item in OPTIONS}


def use_portrait(uri):
    """Private glyphs require an explicit opt-in on the display machine."""
    return uri != TEXT_URI and USE_FONT


# Current-thread metadata only. Only numeric weekly observations persist locally.

HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
MEMORY = OrderedDict()
BUSY = {"thinking", "working", "waiting"}
TOOL_TYPES = {"CommandExecution", "McpToolCall", "DynamicToolCall", "Extension",
              "CollabAgentToolCall", "FileChange", "WebSearch", "ImageGeneration"}


def number(v):
    return v if type(v) in (float, int) and 0 <= v <= 2**63 and math.isfinite(v) else None


def find_rollout(tid):
    """A UUIDv7 encodes a millisecond timestamp. Look up only this exact chat."""
    try:
        key = uuid.UUID(tid)
        if str(key) != tid or key.version != 7:
            return
        stamp = (key.int >> 80) / 1000
        # Codex partitions by day. Account for local, UTC and adjacent days.
        base = (HOME / "sessions").resolve()
        days = [datetime.fromtimestamp(stamp).strftime("%Y/%m/%d")]
        days.extend(datetime.fromtimestamp(stamp + offset, timezone.utc).strftime("%Y/%m/%d")
                    for offset in (0, -86400, 86400))
        for day in dict.fromkeys(days):
            for file in (base / day).glob("rollout-*-" + tid + ".jsonl"):
                path = file.resolve()
                if path.is_relative_to(base) and path.name.endswith("-"+tid+".jsonl") and path.is_file():
                    return path
    except (OSError, ValueError, OverflowError, TypeError, AttributeError):
        return


def plan_counts(plan):
    if isinstance(plan, dict):
        a, b = number(plan.get("completed")), number(plan.get("total"))
        if a is not None and b and a <= b:
            return int(a), int(b)
        plan = plan.get("plan", plan.get("steps"))
    if isinstance(plan, list) and plan and all(isinstance(x, dict) and "status" in x for x in plan):
        return sum(x["status"] in ("completed", "done") for x in plan), len(plan)


def timestamp(msg):
    return datetime.fromisoformat(msg["timestamp"].replace("Z", "+00:00")).timestamp()


def used_percentage(used, size):
    """Mirror the CLI's percent_of_context_window_remaining rounding on resume."""
    baseline = 12000
    if size <= baseline:
        return 100
    effective = size - baseline
    free = max(0, effective - max(0, used - baseline))
    return 100 - int(free / effective * 100 + 0.5)


class Counter:
    """Incremental reader. Retain only times, numeric metrics and the file cursor."""
    def __init__(self):
        self.rates = SpeedMeter()
        self.quota = WeeklyUsage()
        self.mood = Mood()
        self.animator = Animator()
        self.daily = DailyUsage()
        self.actions = Actions()
        self.path = None
        self.check_after = 0
        self.pos = 0
        self.skip_large_line = False
        self.current = False
        self.compacts = [0, 0, 0]
        self.total_out = 0
        self.recorded_total = self.recorded_context = None
        self.baseline = self.start = self.end = self.speed = self.plan = None
        self.tool_time = self.last_tool_end = 0
        self.live_start = self.live_out = self.live_rate = None
        self.observed = None
        self.busy = None

    def event(self, msg):
        self.actions.observe(msg)
        kind, p = msg.get("type"), msg.get("payload") or {}
        if kind == "compacted":
            self.compacts[0] += 1
            return
        t = p.get("type")
        if kind == "response_item":
            if t == "function_call" and p.get("name") == "update_plan":
                args = p.get("arguments")
                self.plan = plan_counts(json.loads(args) if isinstance(args, str) else args)
            return
        if kind != "event_msg":
            return
        if t in ("task_started", "turn_started"):
            self.start = timestamp(msg)
            self.baseline = self.total_out
            self.rates.start(self.start, self.total_out)
            self.plan = self.speed = self.end = None
            self.tool_time = self.last_tool_end = 0
        elif t in ("task_complete", "turn_complete", "turn_aborted") and self.start:
            duration = number(p.get("duration_ms"))
            self.end = self.start + duration / 1000 if duration else timestamp(msg)
            self.rates.end(self.end)
        elif t in ("plan_update", "turn_plan_updated"):
            self.plan = plan_counts(p)
        elif t == "context_compacted":
            self.compacts[1] += 1
        elif t == "item_completed":
            item = p.get("item") or {}
            typ = item.get("type")
            if typ in ("ContextCompaction", "context_compaction"):
                self.compacts[2] += 1
            elif typ in ("Plan", "PlanUpdate", "plan_update"):
                self.plan = plan_counts(item) or self.plan
            elif typ in TOOL_TYPES and self.start and not self.end:
                a, b = number(p.get("started_at_ms")), number(p.get("completed_at_ms"))
                if a and b and a <= b:
                    self.rates.tool(a / 1000, b / 1000)
                    lo = max(a/1000, self.last_tool_end, self.start)
                    self.tool_time += max(0, b/1000 - lo)
                    self.last_tool_end = max(self.last_tool_end, b/1000)
        elif t == "token_count":
            self.daily.observe(msg)
            self.quota.observe(msg)
            # A resumed TUI may have an empty usage snapshot until another turn.
            # Keep numeric fields only. Quota-only events have no token report.
            info = p.get("info") or {}
            usage = info.get("total_token_usage") or {}
            last = info.get("last_token_usage") or {}
            size = number(info.get("model_context_window"))
            used = number(last.get("total_tokens"))
            if size and used is not None:
                self.recorded_context = (used, size)
            inp = number(usage.get("input_tokens"))
            n = number(usage.get("output_tokens"))
            if n is None:
                return
            if inp is not None and (inp or n or not usage.get("total_tokens")):
                self.recorded_total = (inp, n, number(usage.get("cached_input_tokens")))
            if msg.get("timestamp"):
                self.rates.count(timestamp(msg), n)
            if n < self.total_out:
                self.baseline = n
                self.speed = None
            if self.start and not self.end and n > self.total_out and self.baseline is not None and msg.get("timestamp"):
                seconds = timestamp(msg) - self.start - self.tool_time
                if seconds >= 0.5:
                    self.speed = (n - self.baseline) / seconds
            self.total_out = n

    def read(self, tid, now):
        if not self.path:
            if now < self.check_after:
                return
            self.check_after = now + 4
            self.path = find_rollout(tid)
            if not self.path:
                return
        try:
            size = self.path.stat().st_size
            if size < self.pos:
                self.__init__()
                return
            self.current = self.pos == size
            if self.current:
                return
            # Bound initial work for long chats. Never parse or retain conversation text for display.
            deadline = time.monotonic() + 0.12
            with self.path.open("rb") as stream:
                stream.seek(self.pos)
                while stream.tell() < size and time.monotonic() < deadline:
                    chunk = stream.readline(1024 * 512)
                    if not chunk.endswith(b"\n"):
                        if len(chunk) < 1024 * 512:
                            break  # retry the in-progress record on the next tick
                        if not self.skip_large_line and b'"type":"compacted"' in chunk[:112].replace(b" ", b""):
                            self.compacts[0] += 1
                        self.skip_large_line = True
                        self.pos = stream.tell()
                        continue
                    self.pos = stream.tell()
                    if self.skip_large_line:
                        self.skip_large_line = False
                        continue
                    prefix = chunk[:360]
                    if not any(k in prefix for k in (b'"compacted"', b'"event_msg"', b'"update_plan"')):
                        continue
                    if b'"item_completed"' in prefix and not any(k in prefix for k in
                        (b'Compaction', b'Plan', b'plan_update', b'Execution', b'ToolCall',
                         b'Extension', b'FileChange', b'WebSearch', b'ImageGeneration',
                         b'ImageView', b'SubAgentActivity')):
                        continue
                    try:
                        self.event(json.loads(chunk))
                    except (ValueError, KeyError, AttributeError, TypeError, OverflowError, RecursionError):
                        continue
                self.current = self.pos >= size
        except OSError:
            self.current = False
            self.path = None

    def measure(self, tid, now, state, output):
        if SETTINGS["read_sessions"]:
            self.read(tid, now)
        busy = state in BUSY
        if busy and not self.busy:
            self.live_start = now
            self.live_out = self.observed if self.observed is not None else output
            self.live_rate = None
        if busy and output is not None and output != self.observed and self.live_out is not None:
            span = now - self.live_start
            if span >= 1 and output > self.live_out:
                self.live_rate = (output - self.live_out) / span
        if output is not None:
            self.observed = output
        self.busy = busy
        if self.current and self.start and (not busy or self.end is None or now - self.end < 1):
            end = self.end or (now if busy else None)
            elapsed = max(0, end-self.start) if end else None
            return elapsed, self.speed or self.live_rate, self.plan, max(self.compacts)
        return (now-self.live_start if busy else None, self.live_rate if busy else None,
                None, max(self.compacts) if self.current else None)


def meter(tid):
    if tid not in MEMORY:
        if len(MEMORY) >= 24:
            MEMORY.popitem(last=False)
        MEMORY[tid] = Counter()
    MEMORY.move_to_end(tid)
    return MEMORY[tid]


# Pastel colors on the terminal's own background. Color carries no information by itself.
IRIS, LILAC, BLUSH = "#B39AFB", "#D6C5FF", "#FFAAC6"
SKY, MINT, AMBER, RED = "#86D9FF", "#84E6C1", "#FFD082", "#FF808F"
PAPER, FAINT, SUB = "#EBECFA", "#51566E", "#A3AEC7"
STATES = {
    "starting": ("启动中", LILAC),
    "working": ("执行中", MINT),
    "waiting": ("等待中", AMBER),
    "thinking": ("思考中", SKY),
    "ready": ("就绪", MINT),
}


def span(s, color, bold=False):
    props = {"color": color}
    if bold:
        props["weight"] = "bold"
    return {"type": "text", "props": props, "children": [str(s)]}


def group(*items):
    return {"type": "text", "props": {"maxLines": 1}, "children": [item for item in items if item is not None]}


def row(items, gap=2):
    return {"type": "row", "props": {"gap": gap, "wrap": "nowrap", "rowGap": 0},
            "children": items}


def col(*items):
    return {"type": "col", "props": {"gap": 0}, "children": list(items)}


def face(pose=None, phase=0):
    """A narrow fringe and one blue bow in 13 columns without private glyphs."""
    blue, ribbon, knot = "#295FA0", "#447FC0", "#1F3970"
    ruby, red, shine, shade = "#B24056", "#E35D6D", "#FF8990", "#793347"
    skin, amber = "#FFE9D0", "#96541C"
    lace, cuff, collar = "#FEFAFF", "#D8CEDD", "#4E404C"
    left, mouth, right, accent, tint = {
        0: ("^", "w", "◕", "♥", BLUSH),
        1: ("◕", "o", "◕", "V", AMBER),
        2: ("◕", "~", "◕", "°", SKY),
        3: ("^", "v", "^", "♥", BLUSH),
        4: ("-", "o", "-", "z", LILAC),
        5: (">", "^", "<", "!", RED),
        6: ("^", "w", "^", "♥", BLUSH),
        7: ("^", "w", "◕", "✦", AMBER),
        8: ("◕", "o", "◕", "?", SKY),
    }.get(pose, ("◕", "ᴗ", "◕", "♥", BLUSH))

    if phase == 1:
        left = right = "˘"
    elif phase == 2:
        left = right = "◕" if pose in (3, 4, 6) else "-"
    elif phase == 3:
        left, right = ("^", "◔") if pose in (0, 7) else ("◔", "◔")
    elif phase == 4:
        mouth = "·"
    elif phase == 5:
        mouth = {1:"▽", 3:"▽", 4:"O", 5:"~", 6:"ᴗ", 8:"?"}.get(pose, "o")
        accent = "✦" if pose in (0, 1) else accent

    def band(*parts):
        return {"type": "row", "props": {"gap": 0}, "children": list(parts)}

    def tile(ink, glyph, back=None):
        segment = span(glyph, ink)
        if not back:
            return segment
        return {"type":"row", "props":{"gap":0, "background":back}, "children":[segment]}

    return col(
        band(tile(AMBER, "⠀"), tile(AMBER, "⠀"), tile(ruby, "▄"), tile(red, "▆"),
             tile(red, "▇"), tile(shine, "▂", red), tile(ruby, "◣", red),
             tile(red, "▇"), tile(red, "▇"), tile(ruby, "▆"),
             tile(blue, "▃"), tile(blue, "⠀"), tile(blue, "⠀")),
        band(tile(AMBER, "✦"), tile(ruby, "▐"), tile(red, "▍", ruby),
             tile(amber, left, skin), tile(red, "▔", skin), tile("#97474C", mouth, skin),
             tile(ruby, "▔", skin), tile(amber, right, skin), tile(ruby, "▍", red),
             tile(shade, "▐", ruby), tile(ribbon, "◥", blue), tile(blue, "◤"), tile(blue, "⠀")),
        band(tile(FAINT, "⠀"), tile(shade, "▝"), tile(ruby, "▀"),
             tile(shade, "◤", lace), tile(skin, "◥", collar), tile(skin, "▀", collar),
             tile(skin, "◤", collar), tile(cuff, "◤", collar), tile(ruby, "◤", lace),
             tile(shade, "▀", cuff), tile(blue, "◥"), tile(blue, "⠀"), tile(tint, accent))
    )


def guest_face(role, portrait_id, phase=0):
    """Three text rows used by the compatibility renderer."""
    hisui = role == "hisui"
    hair = "#DE5F78" if hisui else "#686684"
    eyes = "#206E71" if hisui else "#1766B1"
    cheeks = "#FF9AA3" if portrait_id == 19 else "#FFE7D6"
    blush = "#D84D62" if portrait_id == 19 else "#EEA081"
    mouth = {18: "−", 19: "o", 20: "–", 21: "ᴗ"}[portrait_id]
    def band(*parts):
        return {"type":"row", "props":{"gap":0}, "children":list(parts)}
    def tile(ink, glyph, back):
        return {"type":"row", "props":{"gap":0,"background":back},
                "children":[span(glyph,ink)]}
    if hisui:
        crown = band(span("⠀⠀▃",hair),tile("#FFF6F6","◢▆▇█▇▆◣",hair),span("▃⠀⠀",hair))
        collar = band(span("⠀▝▀",hair),span("◥▙",PAPER),span("◥◆◤","#DE3E5A"),
                       span("▟◤",PAPER),span("▀▘⠀",hair))
    else:
        crown = band(span("⠀⠀▅",hair),tile("#21202F","▆▇▇▇▇▇▆",hair),span("▅⠀⠀",hair))
        collar = band(span("⠀▐█",hair),span("◥▙",PAPER),span("◥◆◤","#9298B5"),
                       span("▟◤",PAPER),span("█▌⠀",hair))
    eye = {1:"-", 2:"—", 3:"◔"}.get(phase, "◕")
    if hisui and phase in (4,5):
        mouth = "·" if phase == 4 else ("o" if portrait_id == 18 else "~")
        if portrait_id == 19:
            cheeks = "#FF808A"
    elif not hisui and phase in (4,5):
        mouth = ("·" if phase == 4 else "~") if portrait_id == 20 else ("v" if phase == 4 else "o")
    middle = band(span("⠀▐█",hair),tile(blush,"˶",cheeks),tile(eyes,eye,cheeks),
                  tile(hair,"▔",cheeks),tile("#703A40",mouth,cheeks),tile(hair,"▔",cheeks),
                  tile(eyes,eye,cheeks),tile(blush,"˶",cheeks),span("█▌⠀",hair))
    return col(crown,middle,collar)


def portrait(pose=0):
    """Draw one of the discrete keyframes, each 3 rows by 13 columns."""
    return col(*(span("".join(chr(0xE5B0 + pose * 39 + line * 13 + i) for i in range(13)), "#EB8094")
                 for line in range(3)))


def compact(n):
    if n is None:
        return "—"
    for scale, unit in ((1e9,"G"),(1e6,"M"),(1000,"K")):
        if n >= scale:
            return ("%.2f" % (n/scale)).rstrip("0").rstrip(".") + unit
    return str(int(n))


def clock_text(seconds):
    minutes, sec = divmod(int(max(seconds, 0)), 60)
    hours, minutes = divmod(minutes, 60)
    return (f"{hours}:" if hours else "") + f"{minutes:02}:{sec:02}"


def reset_text(seconds):
    if seconds <= 0:
        return "等待额度刷新"
    minutes = math.ceil(seconds/60)
    hours, minutes = divmod(minutes, 60)
    days, hours = divmod(hours, 24)
    if days:
        return f"{days}天{hours}小时后重置"
    return (f"{hours}小时" if hours else "") + f"{minutes}分钟后重置"


def quota_windows(account):
    """Codex may return either window in either slot. Keep other rate pools out."""
    limits = account.get("rate_limits") if isinstance(account, dict) else None
    found = {}
    if isinstance(limits, list):
        for pool in limits:
            if (not isinstance(pool, dict) or pool.get("limit_id", "codex") != "codex"
                    or pool.get("disabled")):
                continue
            for key in ("primary_limit", "secondary_limit"):
                w = pool.get(key)
                if not isinstance(w, dict) or w.get("disabled"):
                    continue
                mins = w.get("window_minutes")
                used = w.get("used_percent")
                if mins in (300, 10080) and number(used) is not None:
                    found.setdefault(mins, w)
    return found.get(300), found.get(10080)


def short_reset(seconds):
    if seconds <= 0:
        return "待刷新"
    hours, minutes = divmod(math.ceil(seconds/60), 60)
    days, hours = divmod(hours, 24)
    if days:
        return f"{days}天{hours}时"
    return (f"{hours}时" if hours else "") + f"{minutes:02}分"


def quota_items(short, week, now):
    """In the absence of a terminal width, put both readings before the countdowns."""
    dual = short is not None and week is not None
    groups, resets = [], []
    for label, key, w in (("5h剩余", "5h", short), ("周剩余", "周", week)):
        if w is None:
            continue
        remaining = max(0, 100 - w["used_percent"])
        color = RED if remaining < 10 else AMBER if remaining < 25 else MINT
        items = gauge(label, remaining, color, True, dual)
        reset = number(w.get("resets_at"))
        if reset:
            if dual:
                resets.append(key + " " + short_reset(reset-now))
            else:
                items.append(span(" " + reset_text(reset-now), SUB))
        groups.append(group(*items))
    if resets:
        groups.append(group(span("重置 " + " · ".join(resets), SUB)))
    return groups or [group(span("额度 ", SUB), span("—", FAINT))]


def gauge(label, percentage, color, quota=False, small=False):
    pct = min(100, max(0, percentage))
    filled = int(pct/10 + 0.5)
    # Never draw an apparently full bar for a non-full reading.
    if 0 < pct < 100:
        filled = min(9, max(1, filled))
    solid, empty = ("█", "░") if quota else ("▰", "▱")
    result = [span(label+" ", SUB)]
    # Five cells still encode ten increments with a half block.
    if small:
        count, half = divmod(filled, 2)
        bar = solid*count + ("▌" if half else "")
        blanks = 5 - len(bar)
    else:
        bar, blanks = solid*filled, 10-filled
    if bar:
        result.append(span(bar, color))
    if blanks:
        result.append(span(empty*blanks, FAINT))
    label_pct = "<1%" if 0 < pct < 1 else (">99%" if 99 < pct < 100 else f"{pct:.0f}%")
    result.append(span(" "+label_pct, color, True))
    return result


def side_panel(now, period, focus, counter, busy, window_left, title):
    """A shared right edge. Shrink the side information first on small terminals."""
    label, icon, hue = period
    local = datetime.fromtimestamp(now)
    day = local.strftime("%m/%d") + " 周" + FOCUS["WEEKDAYS"][local.weekday()]
    def line(parts):
        return group(span("│ ", FAINT), *parts)

    clock = []
    if focus:
        phase = focus["phase"]
        if phase in ("focus", "rest"):
            rest = phase == "rest"
            value = focus["left"]
            bar = min(10, max(0, int(10*(1-value/focus["duration"]))))
            clock += [span("休息 " if rest else "专注 ", BLUSH if rest else hue, True),
                      span(clock_text(value)+" ", PAPER, True)]
            if bar:
                clock.append(span("━"*bar, MINT if rest else hue))
            if bar < 10:
                clock.append(span("━"*(10-bar), FAINT))
        else:
            clock.append(span("专注待机", SUB))
        clock.append(span(f"  今日 {focus['count']} 轮  ·  ", SUB))
    clock.extend([span(icon+" "+label+"  ",hue), span(day+" ",SUB),
                  span(local.strftime("%H:%M"), PAPER, True)])

    today, trend = counter.daily.sample(now, counter.current)
    tokens = []
    if window_left is not None:
        tokens.extend([span("上下文余 ", SUB), span(compact(window_left), SKY, True)])
    if today is not None:
        tokens.extend([span("  本会话今日净用 ",SUB),span(compact(today),LILAC,True),
                       span("  7日 ",SUB),span(trend,MINT)])
    elif window_left is not None and SETTINGS["read_sessions"]:
        tokens.append(span("  ·  本会话今日用量待更新", SUB))
    elif not tokens:
        tokens.append(span("等待本会话用量" if SETTINGS["read_sessions"] else "仅读取状态栏数据", SUB))

    work = counter.actions.snapshot(busy, counter.current)
    calls = []
    if work:
        calls.extend([span("本轮工具 " if busy else "上轮工具 ", SUB),
                      span(work["tools"], hue, True)])
        for key, name, color in [("commands","命令",SKY), ("patches","补丁",MINT),
                                 ("agents","新助手",BLUSH)]:
            if work[key]:
                calls.extend([span("  "+name+" ", SUB), span(work[key], color, True)])
    if title:
        calls.append(span(("  ·  " if calls else "")+title, SUB))
    if not calls:
        fallback = "等待本轮工具记录" if busy else "就绪"
        calls.append(span(fallback if SETTINGS["read_sessions"] else "会话日志已关闭", SUB))
    return col(line(clock),line(tokens),line(calls))


def build(state, now, use_font=USE_FONT, uri=URI):
    thread = state.get("thread") or {}
    agent = (thread.get("agent") or {}).get("state", "starting")
    title, accent = STATES.get(agent, STATES["starting"])
    model = thread.get("model") or {}
    ident = clean(model.get("display_name") or model.get("id") or "Codex", 36)
    tags = [span(ident, "#FFB4A5", True)]
    effort = clean(model.get("reasoning_level"), 12)
    if effort:
        tags.append(span(" "+effort, LILAC))
    tier = clean(model.get("service_tier_display_name") or model.get("service_tier"), 14)
    if tier.lower() in ("fast", "priority"):
        tags.append(span(" fast", AMBER, True))
    elif tier and tier.lower() not in ("standard", "default", "normal"):
        tags.append(span(" "+tier, AMBER))

    usage = thread.get("usage") or {}
    total, ctx = usage.get("total") or {}, usage.get("context") or {}
    inp = number(total.get("total_input_tokens"))
    out = number(total.get("output_tokens"))
    tid = clean(thread.get("id"), 48)
    counter = meter(tid)
    elapsed, _, plan, times = counter.measure(tid, now, agent, out)
    speed, curve = counter.rates.sample(now, agent in BUSY, out, counter.current)
    if agent == "ready":
        speed, curve = counter.rates.last()
    cached = number(total.get("cache_read_input_tokens"))
    if counter.current and counter.recorded_total and inp is None and out is None:
        inp, out, cached = counter.recorded_total
    plan = plan_counts(thread.get("task_progress") or thread.get("plan")) or plan
    identity = [span(NAME, PAPER, True)]
    if PLAN_LABEL:
        identity += [span(" · ", SUB), span(PLAN_LABEL, AMBER, True)]
    top = [
        group(*identity),
        span("│", FAINT),
        group(*tags),
    ]
    path = clean((thread.get("workspace") or {}).get("cwd"), 34, tail=True)
    if path:
        top.append(group(span(path, SKY)))
    activity = [group(span("● "+title, accent, True))]
    if plan:
        activity.append(group(span("已完成 ", SUB), span(f"{plan[0]}/{plan[1]}", MINT, True)))
    if elapsed is not None:
        activity.append(group(span("本轮 " if agent in BUSY else "上轮 ", SUB),
                              span(clock_text(elapsed), PAPER)))
    if speed is not None and speed > 0:
        activity.append(group(span("上轮 ", SUB) if agent == "ready" and elapsed is None else None,
                              span(curve+" ", MINT), span(f"≈{speed:.1f}", SKY, True), span(" tok/s", SUB)))
    ratio = cache_percent(inp, cached)
    if ratio is not None:
        activity.append(group(span("缓存命中 ", SUB), span(f"{ratio:.1f}%", LILAC, True)))
    if times is not None:
        activity.append(group(span("压缩 ", SUB), span(f"×{times}", BLUSH if times else PAPER)))
    name = clean(thread.get("name"), 17)

    short, w = quota_windows(state.get("account"))
    bottom = []
    pct = number(ctx.get("used_percentage"))
    size = number(ctx.get("context_window_size"))
    used = number(ctx.get("used_tokens"))
    if pct is None and used is None and counter.current and counter.recorded_context:
        used, size = counter.recorded_context
    if pct is None and size and used is not None:
        pct = used_percentage(used, size)
    if pct is not None:
        items = gauge("上下文", pct, MINT if pct < 60 else (AMBER if pct < 85 else RED),
                      small=bool(short and w))
        if size:
            items.extend((span(" / ", SUB), span(compact(size), PAPER)))
        bottom.append(group(*items))
    else:
        bottom.append(group(span("上下文 ", SUB), span("— / "+compact(size) if size else "—", PAPER)))
    bottom.extend(quota_items(short, w, now))
    # The weekly predictor and its dialogue only consume the weekly window.
    left = max(0, 100 - w["used_percent"]) if w else None
    if w:
        reset = number(w.get("resets_at"))
        if reset and now < reset <= now + 604800:
            forecast = counter.quota.estimate(w, now)
            risk = forecast and forecast["seconds_left"] is not None
            top.append(group(span("周额度 ", SUB), span(forecast_label(forecast) if forecast else counter.quota.pending_label(),
                                  AMBER if risk else (MINT if forecast else SUB))))
    if inp is not None and out is not None:
        net = max(0, inp-(cached or 0))+out
        bottom.append(group(span("输入 ", SUB), span(compact(inp), SKY),
                            span("  输出 ", SUB), span(compact(out), BLUSH),
                            span("  总计 ", SUB), span(compact(inp+out), PAPER)))
        if cached:
            bottom.append(group(span("净用 ", SUB), span(compact(net), LILAC)))
    else:
        bottom.append(span("Token —", SUB))
    period = FOCUS["daypart"](datetime.fromtimestamp(now).hour)
    focus = FOCUS["snapshot"](now)
    resting = bool(focus and focus["phase"] == "rest" and focus["left"] > 0)
    mode = GUEST_URIS.get(uri, "kohaku")
    duty = focus
    if mode == "house" and not focus:
        # Disabling Pomodoro reminders must not pin the roster to the first face.
        local = datetime.fromtimestamp(now)
        duty = {"count": (local.hour * 60 + local.minute) // 30}
    role, picture = CAST["selection"](mode, duty)
    if role == "kohaku":
        fixed = None if uri in (ACTIVITY_URI, HOUSE_URI) else POSES.get(uri, 0)
        pose, words = counter.mood.choose(
            now, agent, fixed, pct, left, period[0], resting)
        if resting:
            words = focus.get("message", "起来走走吧。")
        frame, phase = counter.animator.sample(pose, now)
        icon = portrait(frame) if use_font else face(
            pose if uri in (ACTIVITY_URI, HOUSE_URI) or uri in POSES else None, phase)
        tint = period[2]
    else:
        # The rest illustration is chosen independently of the motion clock.
        if resting:
            began = focus.get("until", now + focus["left"]) - focus["duration"]
            words = CAST["DIALOGUE"]["reminder"](
                role, max(1, focus["count"]), datetime.fromtimestamp(began).hour, name=NAME)
        else:
            words = CAST["DIALOGUE"]["line"](
                role, agent, period[0], int(now // 28),
                low_quota=left is not None and left <= 5,
                high_context=pct is not None and pct >= 90,
                blush=picture == 19, soft=picture == 21, name=NAME)
        frame, phase = counter.animator.sample(picture, now)
        icon = portrait(frame) if use_font else guest_face(role, picture, phase)
        tint = CAST["TINT"][role]
    top.append(group(span(CAST["LABELS"][role]+" ", tint, True), span("「"+words+"」", PAPER)))
    if size and used is not None:
        window_left = max(0, size-used)
    else:
        window_left = None  # A rounded percentage is not an exact token count.
    side = side_panel(now,period,focus,counter,agent in BUSY,window_left,name)
    if not use_font:
        # The 39 individual fallback cells already use about 100 UI nodes.
        # Flatten secondary colors to keep even a fully populated view below 256.
        side = col(*(group(span("".join(p["children"][0] for p in line["children"]), tint))
                     for line,tint in zip(side["children"], (period[2], SKY, SUB))))
    return {"type": "row", "props": {"gap": 2, "wrap": "nowrap"},
            "children": [icon, col(row(top), row(bottom), row(activity)), {"type": "spacer"}, side]}


def render(state, use_font=USE_FONT, uri=URI):
    try:
        return build(state or {}, time.time(), use_font, uri)
    except (ValueError, TypeError, AttributeError, KeyError, OverflowError, OSError, IndexError):
        return span("琥珀 · 等待会话数据", SUB)


def respond(method, params):
    if method == "initialize":
        return {
            "protocolVersion": "2025-06-18",
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": "tohno_statusline", "version": "6.0"},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": OPTIONS}
    if method == "tools/call":
        name = params.get("name")
        if name not in RESOURCES:
            raise ValueError("Unknown tool name")
        return {
            "content": [{"type": "text", "text": f"The statusline resource is {RESOURCES[name]}."}]
        }
    if method == "resources/list":
        return {
            "resources": [
                {"name": name, "uri": uri, "mimeType": "application/json"}
                for name, uri in RESOURCES.items()
            ]
        }
    if method == "resources/templates/list":
        return {"resourceTemplates": []}
    if method == "resources/read":
        uri = params.get("uri")
        if uri not in RESOURCES.values():
            raise ValueError("Unknown resource URI")
        state = params.get("_meta", {}).get("com.openai/codex-statusline-state", {})
        return {
            "contents": [
                {
                    "uri": uri,
                    "mimeType": "application/json",
                    "text": json.dumps(render(state, use_portrait(uri), uri), ensure_ascii=False),
                }
            ]
        }
    raise KeyError(method)


def main():
    for line in sys.stdin.buffer:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or not isinstance(
                request.get("method"), str
            ):
                reply["error"] = {"code": -32600, "message": "Invalid request"}
            elif "id" not in request:
                continue
            else:
                reply["id"] = request["id"]
                reply["result"] = respond(request["method"], request.get("params", {}))
        except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):
            reply["error"] = {"code": -32700, "message": "Parse error"}
        except KeyError:
            reply["error"] = {"code": -32601, "message": "Method not found"}
        except (TypeError, ValueError, AttributeError, OverflowError):
            reply["error"] = {"code": -32602, "message": "Invalid parameters"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()
