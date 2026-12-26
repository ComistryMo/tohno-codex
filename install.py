"""Install Tohno into one local Codex home. Python >=3.9, no third-party modules."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import time

try:
    import tomllib
except ImportError:  # Python 3.9 and 3.10
    tomllib = None

SOURCE = Path(__file__).resolve().parent / "statusline"
SERVER = "tohno_statusline"
KEY = "status_line_provider"
SELECTION = 'status_line_provider = { server = "tohno_statusline", tool = "statusline_activity" }'
DEFAULTS = dict(name="Traveler", plan="", portrait="text", focus=True, read_sessions=True,
                focus_minutes=25, break_minutes=5)
RUNTIME = re.compile(r"(?:statusline|kohaku_[a-z0-9_]+)\.py\Z")
HEADER = re.compile(r"\[\s*([^\]]+)\s*\]\s*(?:#.*)?$")
BOM = b"\xef\xbb\xbf"


class Conflict(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Conflict(message)


def quote(value):
    return json.dumps(str(value), ensure_ascii=False).replace("\x7f", r"\u007f")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    require(not path.is_symlink(), f"Refusing to write through a symbolic link: {path}")
    return path.read_bytes() if path.exists() else None


def data_object(data):
    obj = json.loads(data.decode("utf-8-sig")) if data is not None else {}
    require(isinstance(obj, dict), "Expected a JSON object.")
    return obj


def serialize(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def replace(path, expected, data):
    """Refuse concurrent edits. The temporary file is in the same directory."""
    if expected == data:
        return
    require(load(path) == expected, f"{path} changed. Please retry.")
    if data is None:
        path.unlink()
        return
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".tohno-")
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if expected is not None and os.name != "nt":
            tmp.chmod(stat.S_IMODE(path.stat().st_mode) & 0o777)
        require(load(path) == expected, f"{path} changed. Please retry.")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def apply(changes):
    done = []
    try:
        for path, old, new in changes:
            if old != new:
                replace(path, old, new)
                done.append((path, new, old))
    except BaseException:
        for entry in reversed(done):
            replace(*entry)
        raise


def parse(text):
    if not tomllib:
        return None
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise Conflict(f"Cannot safely edit config.toml: {exc}") from exc


def statements(lines):
    """Yield line numbers for actual TOML statements, skipping multiline strings and arrays."""
    multi, depth = "", 0
    for number, line in enumerate(lines):
        at = 0
        if not multi and not depth and line.strip() and not line.lstrip().startswith("#"):
            yield number, line.strip()
        while at < len(line):
            ch = line[at]
            if multi:
                if line.startswith(multi, at):
                    at += len(multi)
                    if len(multi) == 3:
                        while at < len(line) and line[at] == ch:
                            at += 1
                    multi = ""
                    continue
                if multi.startswith('"') and ch == "\\":
                    at += 1
            elif ch == "#":
                break
            elif ch in "\"'":
                multi = ch * (3 if line.startswith(ch*3, at) else 1)
                at += len(multi)
                continue
            elif ch in "[{":
                depth += 1
            elif ch in "]}":
                depth -= 1
            at += 1
        require(len(multi) != 1 and depth >= 0, "Malformed TOML. No changes made.")
    require(not multi and depth == 0, "Incomplete TOML. No changes made.")


def key_path(string):
    return tuple(p.strip().strip("\"'") for p in string.split("."))


def locate(lines):
    """Locate the precise lines to change. Never serialize unrelated TOML."""
    section = ()
    parent, selection, nested, dotted = None, None, False, False
    for index, line in statements(lines):
        if line.startswith("["):
            header = HEADER.fullmatch(line)
            section = key_path(header[1]) if header else ("?",)
            require(section[:2] != ("mcp_servers", SERVER),
                    "An existing [mcp_servers.tohno_statusline] conflicts with this install.")
            if section == ("tui",):
                require(parent is None, "Multiple [tui] tables.")
                parent = index
            if section == ("tui", KEY):
                require(not selection, "Multiple status line providers.")
                selection = (index, index + 1)
                nested = True
            elif section[:2] == ("tui", KEY):
                raise Conflict("Unsupported nested provider table.")
            continue
        key = section + key_path(line.partition("=")[0])
        require(key not in (("mcp_servers",), ("tui",)) and key[:2] != ("mcp_servers", SERVER),
                "Use standard [tui] and [mcp_servers.*] tables instead of inline root objects.")
        if section == ("tui", KEY):
            require(key[-1] in ("server", "tool"), "Unexpected provider fields. Please review config.toml.")
            selection = (selection[0], index + 1)
        elif key == ("tui", KEY):
            require(not selection, "Multiple status line providers.")
            require(re.search(r"\}\s*(?:#.*)?$", line), "Expected a one-line inline status line provider.")
            selection = (index, index + 1)
            dotted = not section
        elif key[:2] == ("tui", KEY):
            raise Conflict("Use [tui.status_line_provider] or an inline status_line_provider table.")
    return parent, selection, nested, dotted


def provider(lines, selection, nested, dotted, nl):
    first, last = selection
    original = "".join(lines[first:last])
    if nested:
        body = "[tui.status_line_provider]" + nl + 'server = "tohno_statusline"' + nl + 'tool = "statusline_activity"'
    else:
        prefix = "tui." if dotted else ""
        body = prefix + SELECTION
    return original, body + (nl if original.endswith("\n") else "")


def add(text, meta, command):
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines(keepends=True)
    parent, selection, nested, dotted = locate(lines)
    meta["new_table"] = parent is None and not selection
    meta["previous"] = ""
    if selection:
        previous, current = provider(lines, selection, nested, dotted, nl)
        meta["previous"] = previous
        lines[selection[0]:selection[1]] = [current]
    elif parent is not None:
        # Insert before the first existing entry in [tui].
        if not lines[parent].endswith("\n"):
            lines[parent] += nl
        lines.insert(parent+1, SELECTION + nl)
    text = "".join(lines)
    if text and not text.endswith("\n"):
        text += nl
    if meta["new_table"]:
        text += "[tui]" + nl + SELECTION + nl
    meta["command"] = command
    return text + command


def detach(text, meta, uninstall):
    """Preserve edits outside our two entries and allow choosing another Tohno role."""
    command = meta["command"]
    require(text.count(command) == 1,
            "Managed server entry changed. Restore its original block before retrying.")
    left, right = text.split(command)
    tail = next((line for _, line in statements(right.splitlines(keepends=True))), "")
    require(not tail or tail.startswith("["), "Managed server has additional settings. Review config.toml.")
    text = left + right
    lines = text.splitlines(keepends=True)
    parent, selection, _, _ = locate(lines)
    require(selection, "Provider selection was removed. Restore the Tohno selection before retrying.")
    first, last = selection
    active = "".join(lines[first:last])
    require(re.search(r"""\bserver\s*=\s*["']tohno_statusline["']""", active)
            and re.search(r"""\btool\s*=\s*["']statusline[a-z_]*["']""", active),
            "Another provider is now selected. Choose Tohno before retrying.")
    if not uninstall:
        return text
    if meta["new_table"] and parent is not None and parent + 1 == first:
        next_line = next((line for _, line in statements(lines[last:])), "")
        if not next_line or next_line.startswith("["):
            first = parent
    lines[first:last] = [meta["previous"]]
    text = "".join(lines)
    if text.endswith("\n") and digest(text.rstrip("\r\n").encode()) == meta["old_hash"]:
        text = text.rstrip("\r\n")
    return text


def registration(home, target, nl):
    exe = Path(sys.executable).absolute()
    args = ["-I", "-B", "-u", "-X", "utf8", target / "statusline.py"]
    return nl.join(("[mcp_servers.tohno_statusline]", "command = " + quote(exe),
                    "args = [" + ", ".join(map(quote,args)) + "]",
                    "env = { CODEX_HOME = " + quote(home) + " }", ""))


def settings(options, previous):
    obj = dict(DEFAULTS)
    obj.update(data_object(previous))
    for key in DEFAULTS:
        value = getattr(options, key)
        if value is not None:
            obj[key] = value
    for key in ("name", "plan"):
        value = obj[key]
        require(isinstance(value, str) and len(value) <= 20 and not re.search(r"[\x00-\x1f\x7f]", value),
                f"Invalid {key}. Use up to 20 printable characters.")
    require(obj["name"].strip(), "Name cannot be empty.")
    require(obj["portrait"] in ("font","text"), "Invalid portrait setting.")
    for key in ("focus", "read_sessions"):
        require(isinstance(obj[key], bool), f"{key} must be true or false.")
    for key, limit in (("focus_minutes",180),("break_minutes",60)):
        require(type(obj[key]) is int and 1 <= obj[key] <= limit, f"{key} must be between 1 and {limit}.")
    result = serialize(obj)
    require(len(result) <= 8192, "settings.json exceeds the runtime limit of 8192 bytes.")
    return result


def run(opts):
    home = Path(opts.codex_home).expanduser().resolve()
    target = home / "statuslines" / "tohno"
    require(target.resolve() == target, "Please use a regular statuslines/tohno directory.")
    config, state, prefs = home / "config.toml", target / "install.json", target / "settings.json"
    old, saved, personal = map(load, (config, state, prefs))
    meta = data_object(saved)
    text = (old or b"").decode("utf-8-sig")
    before = parse(text)
    nl = "\r\n" if "\r\n" in text else "\n"
    command = registration(home, target, nl)
    changes = []
    if saved is not None:
        require(meta.get("format") == 1, "Unknown installer metadata.")
        if before is not None:
            active = before.get("tui", {}).get(KEY)
            require(isinstance(active, dict) and active.get("server") == SERVER,
                    "Another provider is now selected. Choose Tohno before retrying.")
        for name, checksum in meta["files"].items():
            require(RUNTIME.fullmatch(name), "Invalid managed file name.")
            data = load(target / name)
            require(data is not None and digest(data) == checksum,
                    f"Managed file changed or missing: {name}. Restore it before retrying.")
            if opts.uninstall:
                changes.append((target / name, data, None))
        cleaned = detach(text, meta, opts.uninstall)
        if opts.check:
            require(personal is not None, "settings.json is missing.")
            settings(opts, personal)
            require(command == meta["command"], "Python or Codex home changed. Rerun install.py.")
            print("OK: managed files and provider configuration verified.", target)
            return
        if opts.uninstall:
            updated = cleaned
        else:
            updated = text.replace(meta["command"], command)
            meta["command"] = command
    else:
        if opts.uninstall:
            print("Tohno is not installed here.")
            return
        require(not opts.check, "Tohno is not installed here.")
        meta = dict(format=1, files={}, old_hash=digest(text.encode()), absent=old is None)
        updated = add(text, meta, command)
    after = parse(updated)
    if after is not None and not opts.uninstall:
        require(after.get("tui",{}).get(KEY,{}).get("server") == SERVER
                and SERVER in after.get("mcp_servers",{}), "Could not verify TOML changes.")
    encoded = (BOM if (old or b"").startswith(BOM) else b"") + updated.encode("utf-8")
    if opts.uninstall and meta["absent"] and not encoded:
        encoded = None
    config_change = (config, old, encoded)
    if opts.uninstall:
        changes.insert(0, config_change)
        changes.append((state, saved, None))
    else:
        require((SOURCE / "statusline.py").is_file(), "Missing statusline/statusline.py.")
        for src in sorted(SOURCE.iterdir()):
            if not RUNTIME.fullmatch(src.name):
                continue
            require(src.is_file() and not src.is_symlink(), f"Unexpected source file: {src.name}")
            path = target / src.name
            previous = load(path)
            require(previous is None or src.name in meta["files"], f"Unmanaged file exists: {path}")
            content = src.read_bytes()
            compile(content, src.name, "exec")
            meta["files"][src.name] = digest(content)
            changes.append((path, previous, content))
        changes += [(prefs, personal, settings(opts, personal)), (state, saved, serialize(meta)), config_change]
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    if old is not None and old != encoded:
        backups = target / "backups"
        require(not backups.is_symlink(), "Unexpected backup link.")
        backups.mkdir(exist_ok=True, mode=0o700)
        backup = backups / f"config-{time.time_ns()}.toml"
        replace(backup, None, old)
        print("Backup:", backup)
    apply(changes)
    if opts.uninstall:
        print("Tohno removed. Previous provider restored. Settings and local data retained in", target)
    else:
        print("Tohno installed. Start a new Codex CLI session. Settings:", prefs)


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--check", action="store_true", help="Inspect without changing files")
    actions.add_argument("--uninstall", action="store_true", help="Restore previous selection")
    parser.add_argument("--codex-home", default=os.environ.get("CODEX_HOME") or Path.home()/".codex")
    parser.add_argument("--name")
    parser.add_argument("--plan")
    parser.add_argument("--portrait", choices=("text","font"))
    parser.add_argument("--focus", action=argparse.BooleanOptionalAction)
    parser.add_argument("--sessions", dest="read_sessions", action=argparse.BooleanOptionalAction)
    parser.add_argument("--focus-minutes", type=int)
    parser.add_argument("--break-minutes", type=int)
    opts = parser.parse_args(args)
    try:
        run(opts)
    except (Conflict, OSError, ValueError, SyntaxError, KeyError, TypeError) as error:
        parser.exit(1, "Tohno: " + str(error) + "\n")


if __name__ == "__main__":
    main()
