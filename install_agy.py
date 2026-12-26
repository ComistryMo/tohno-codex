"""Install Tohno for Google Antigravity CLI (agy). Requires Python 3.9+."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import sys
import time

ROOT = Path(__file__).resolve().parent
# Load the bundled installer by path, including when Python runs in isolated mode.
spec = importlib.util.spec_from_file_location("_tohno_install", ROOT / "install.py")
common = importlib.util.module_from_spec(spec)
spec.loader.exec_module(common)
require = common.require
KEY = "statusLine"
CHARACTERS = ("house", "kohaku", "hisui", "blush", "akiha", "soft", "pixel", "sunshine",
              "oops", "joy", "sleepy", "serious", "shy", "proud", "puzzled")
AGY_FILES = re.compile(r"agy_[a-z0-9_]+\.py\Z")


def registration(target):
    exe = str(Path(sys.executable).absolute())
    script = str(target / "agy_status.py")
    require(not re.search(r"[\x00-\x1f]", exe + script), "Unsupported control character in path.")
    if os.name == "nt":
        require(not re.search(r'["%!]', exe + script),
                "Use Windows paths without quotes, percent signs or exclamation marks.")
        cmd = f'"{exe}" -I -B -X utf8 "{script}"'
    else:
        cmd = shlex.join([exe, "-I", "-B", "-X", "utf8", script])
    return {"type": "command", "command": cmd, "enabled": True}


def inspect_json(text):
    """Find top-level value boundaries without re-encoding other settings."""
    obj = json.loads(text)
    require(isinstance(obj, dict), "Expected a JSON object in settings.json.")
    read = json.JSONDecoder().raw_decode

    def skip(pos):
        while pos < len(text) and text[pos] in " \n\r\t":
            pos += 1
        return pos

    start = skip(0) + 1
    fields = {}
    pos = skip(start)
    while text[pos] != "}":
        key, key_end = read(text, pos)
        require(key not in fields, "Duplicate top-level key in settings.json.")
        value_start = skip(skip(key_end) + 1)
        _, end = read(text, value_start)
        fields[key] = (pos, value_start, end)
        pos = skip(end)
        if text[pos] == ",":
            pos = skip(pos + 1)
    return obj, fields, start


def edit(text, meta, value, first=False):
    """Replace the active setting or restore the exact previous JSON fragment."""
    obj, fields, start = inspect_json(text)
    nl = "\r\n" if "\r\n" in text else "\n"
    indent = ""
    if fields:
        first_key = next(iter(fields.values()))[0]
        gap = text[start:first_key]
        if "\n" in gap:
            indent = gap.rsplit("\n", 1)[-1]
    if first:
        meta["previous"] = None
        if KEY in fields:
            _, a, b = fields[KEY]
            meta["previous"] = text[a:b]
    else:
        require(obj.get(KEY) == meta["active"],
                "statusLine changed outside Tohno. Restore the managed selection before retrying.")
    if value is not None:
        meta["active"] = value
        if obj.get(KEY) == value:
            return text
        body = json.dumps(value, ensure_ascii=False, indent=indent or None)
        if indent:
            body = body.replace("\n", nl + indent)
        if KEY in fields:
            _, a, b = fields[KEY]
            result = text[:a] + body + text[b:]
        else:
            at = list(fields.values())[-1][2] if fields else start
            prefix = ("," + (nl + indent if indent else " ")) if fields else ""
            result = text[:at] + prefix + '"statusLine": ' + body + text[at:]
    else:
        key, a, b = fields[KEY]
        if meta["previous"] is not None:
            result = text[:a] + meta["previous"] + text[b:]
        else:
            keys = list(fields)
            i = keys.index(KEY)
            if i:
                result = text[:fields[keys[i-1]][2]] + text[b:]
            elif len(keys) > 1:
                result = text[:key] + text[fields[keys[1]][0]:]
            else:
                result = text[:start] + text[b:]
    after = json.loads(result)
    obj.pop(KEY, None)
    actual = after.pop(KEY, None)
    require(after == obj and (value is None or actual == value), "Unexpected settings edit.")
    return result


def preferences(opts, previous):
    opts.read_sessions = False
    prefs = json.loads(common.settings(opts, previous))
    prefs.setdefault("character", "house")
    if opts.character is not None:
        prefs["character"] = opts.character
    require(prefs["character"] in CHARACTERS, "Invalid character selection.")
    prefs.setdefault("width", 0)
    prefs.setdefault("focus_file", "")
    if opts.width is not None:
        prefs["width"] = opts.width
    if opts.focus_file is not None:
        prefs["focus_file"] = str(Path(opts.focus_file).expanduser().resolve()) if opts.focus_file else ""
    require(type(prefs["width"]) is int and 0 <= prefs["width"] <= 600,
            "Width must be between 0 and 600.")
    require(isinstance(prefs["focus_file"], str), "Invalid focus file.")
    data = common.serialize(prefs)
    require(len(data) <= 8192, "Settings too large.")
    return data


def run(opts):
    home = Path(opts.agy_home).expanduser().resolve()
    target = home / "statuslines" / "tohno"
    require(target.resolve() == target, "Use a regular statuslines/tohno directory.")
    config, state, prefs = home / "settings.json", target / "install-agy.json", target / "settings.json"
    old, saved, personal = map(common.load, (config, state, prefs))
    first = saved is None
    if first and opts.uninstall:
        print("Tohno is not installed here.")
        return
    require(not (opts.check and first), "Tohno is not installed here.")
    text = old.decode("utf-8-sig") if old is not None else "{}\n"
    meta = (dict(format=1, absent=old is None, files={}) if first else common.data_object(saved))
    require(meta.get("format") == 1 and isinstance(meta.get("files"), dict), "Invalid install metadata.")
    changes = []
    for name, checksum in meta["files"].items():
        require(common.RUNTIME.fullmatch(name) or AGY_FILES.fullmatch(name), "Invalid managed filename.")
        data = common.load(target / name)
        require(data is not None and common.digest(data) == checksum,
                f"Managed file {name} changed or missing. Restore it before retrying.")
        if opts.uninstall:
            changes.append((target / name, data, None))
    command = None if opts.uninstall else registration(target)
    if opts.check:
        require(personal is not None, "Missing settings.json.")
        require(meta["active"] == command, "Python or agy home changed. Rerun install_agy.py.")
        preferences(opts, personal)
    updated = edit(text, meta, command, first)
    if opts.check:
        print("OK: agy statusLine and managed files verified.", target)
        return
    encoded = (common.BOM if (old or b"").startswith(common.BOM) else b"") + updated.encode()
    if opts.uninstall:
        if meta["absent"] and not json.loads(updated):
            encoded = None
        changes.insert(0, (config, old, encoded))
        changes.append((state, saved, None))
    else:
        for folder, pattern, entry in (("statusline", common.RUNTIME, "statusline.py"),
                                       ("agy", AGY_FILES, "agy_status.py")):
            source = ROOT / folder
            require((source / entry).is_file(), f"Missing {folder}/{entry}.")
            for src in sorted(source.iterdir()):
                if not pattern.fullmatch(src.name):
                    continue
                require(src.is_file() and not src.is_symlink(), f"Unexpected runtime file: {src.name}")
                path = target / src.name
                previous = common.load(path)
                require(previous is None or src.name in meta["files"], f"Unmanaged file exists: {path}")
                content = src.read_bytes()
                compile(content, src.name, "exec")
                meta["files"][src.name] = common.digest(content)
                changes.append((path, previous, content))
        changes.extend([(prefs, personal, preferences(opts, personal)), (state, saved, common.serialize(meta)),
                        (config, old, encoded)])
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    if old is not None and old != encoded:
        backups = target / "backups"
        require(not backups.is_symlink(), "Unexpected backup link.")
        backups.mkdir(exist_ok=True, mode=0o700)
        backup = backups / f"settings-{time.time_ns()}.json"
        common.replace(backup, None, old)
        print("Backup:", backup)
    common.apply(changes)
    if opts.uninstall:
        print("Previous agy status line restored. Preferences and backups retained in", target)
    else:
        print("Tohno installed. Restart agy to load it. Preferences:", prefs)


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--check", action="store_true", help="Check installation without writing")
    actions.add_argument("--uninstall", action="store_true", help="Restore the previous status line")
    parser.add_argument("--agy-home", default=Path.home()/".gemini"/"antigravity-cli")
    parser.add_argument("--name")
    parser.add_argument("--plan")
    parser.add_argument("--portrait", choices=("text", "font"))
    parser.add_argument("--character", choices=CHARACTERS, help="Rotation (house), character or fixed expression")
    parser.add_argument("--focus", action=argparse.BooleanOptionalAction)
    parser.add_argument("--focus-minutes", type=int)
    parser.add_argument("--break-minutes", type=int)
    parser.add_argument("--focus-file", help="Optional external focus-state.json file")
    parser.add_argument("--width", type=int, help="Display columns (0 for automatic)")
    try:
        run(parser.parse_args(args))
    except (common.Conflict, OSError, ValueError, SyntaxError, KeyError, TypeError, RecursionError) as error:
        parser.exit(1, "Tohno: " + str(error) + "\n")


if __name__ == "__main__":
    main()
