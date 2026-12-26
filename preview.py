"""Preview the three portrait styles in the current terminal. No Codex session needed."""
import argparse
import os
from pathlib import Path
import runpy
import sys
import time


def ansi(node, fg="#eeeaff", bg=None, colored=True):
    if node is None:
        return ""
    if isinstance(node, str):
        if not colored:
            return node
        def rgb(prefix, value):
            return prefix + ";2;" + ";".join(map(str, bytes.fromhex(value[1:])))
        style = rgb("38", fg) + (";" + rgb("48", bg) if bg else "")
        return "\033[" + style + "m" + node + "\033[0m"
    props = node.get("props", {})
    fg = props.get("color", fg)
    bg = props.get("background", bg)
    return (" " * props.get("gap", 0)).join(
        ansi(child, fg, bg, colored) for child in node["children"])


def lines(runtime, font, tick=0, color=True):
    ids = (0, 19, 20, 18, 21)
    names = ("琥珀", "翡翠", "秋叶", "翡翠", "秋叶")
    tags = ("眨眼比耶", "悄悄脸红", "侧目抿嘴", "静候吩咐", "温柔微笑")
    palette = ("#ff94ad", "#9edaca", "#a8c8fc", "#9edaca", "#a8c8fc")
    for i, pose in enumerate(ids):
        animator = runtime["Animator"]()
        animator.sample(pose, 0)
        frame, phase = animator.sample(pose, tick)
        if font:
            face = runtime["portrait"](frame)
        elif pose == 0:
            face = runtime["face"](pose, phase)
        else:
            face = runtime["guest_face"]("hisui" if pose < 20 else "akiha", pose, phase)
        labels = ("", names[i] + "  " + tags[i], "")
        for row, label in zip(face["children"], labels):
            yield ansi(row, colored=color) + "  " + ansi(label, palette[i], colored=color)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", action="store_true", help="Test Tohno Zed 6 private glyphs")
    parser.add_argument("--animate", action="store_true", help="Watch a single 16-second cycle")
    args = parser.parse_args()
    runtime = runpy.run_path(str(Path(__file__).resolve().parent / "statusline" / "statusline.py"))
    tty = sys.stdout.isatty()
    if not tty:
        sys.stdout.reconfigure(encoding="utf-8")
    color = tty and "NO_COLOR" not in os.environ and os.getenv("TERM") != "dumb"
    if color and os.name == "nt":
        import ctypes
        win = ctypes.windll.kernel32
        out = win.GetStdHandle(-11)
        mode = ctypes.c_ulong()
        color = bool(win.GetConsoleMode(out, ctypes.byref(mode)) and
                     win.SetConsoleMode(out, mode.value | 4))
    animate = args.animate and color and os.get_terminal_size().columns >= 42 and os.get_terminal_size().lines >= 17
    try:
        for tick in range(16 if animate else 1):
            if tick:
                time.sleep(1)
                sys.stdout.write("\033[15A")
            print("\n".join(lines(runtime, args.font, tick, color)), flush=True)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
