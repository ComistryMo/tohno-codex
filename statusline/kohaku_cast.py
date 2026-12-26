"""Select the on-duty character or keep a fixed portrait."""
from pathlib import Path
import runpy

DIALOGUE = runpy.run_path(str(Path(__file__).with_name("kohaku_dialogue.py")))
ROTATION = ("hisui", "akiha", "kohaku")
LABELS = {"hisui": "翡翠", "akiha": "秋叶", "kohaku": "琥珀"}
TINT = {"hisui": "#82E0CD", "akiha": "#A5C8FF", "kohaku": "#FFB1BC"}


def selection(mode, focus):
    """One owner per focus period, including the rest that follows it."""
    focus = focus or {}
    resting = focus.get("phase") == "rest" and focus.get("left", 1) > 0
    count = focus.get("count", 0)
    count = count if type(count) is int and count >= 0 else 0
    slot = max(0, count - int(resting))
    if mode == "house":
        mode = ROTATION[slot % len(ROTATION)]
    if mode in ("hisui", "blush"):
        return "hisui", (19 if resting or mode == "blush" else 18)
    if mode in ("akiha", "soft"):
        return "akiha", (21 if resting or mode == "soft" else 20)
    return "kohaku", None
