"""Small, local observations for agy's short-lived statusLine processes."""
from contextlib import contextmanager
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import time

STATES = ("idle", "initializing", "authenticating", "error", "working",
          "thinking", "tool_use", "reviewing")
BUSY = {4, 5, 6, 7}
MAX_GAP = 300
LIMIT = 32768


def _numeric(n):
    return type(n) in (int, float) and 0 <= n < 2**63 and math.isfinite(n)


def _read(path, size=LIMIT):
    try:
        if path.is_symlink() or not path.is_file():
            return {}
        with path.open("rb") as file:
            raw = file.read(size + 1)
        if len(raw) <= size:
            value = json.loads(raw.decode("utf-8-sig"))
            if isinstance(value, dict):
                return value
    except (ValueError, OSError, RecursionError):
        pass
    return {}


@contextmanager
def _lock(path):
    """Serialize read/modify/replace. A crashed process releases its OS lock."""
    if path.is_symlink():
        raise OSError("Refusing lock symlink")
    with path.open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            def acquire():
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            def acquire():
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        for _ in range(10):
            try:
                acquire()
                break
            except OSError:
                time.sleep(.005)
        else:
            raise OSError("Another status line update is busy")
        yield


def _write(path, doc):
    data = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode()
    if len(data) > LIMIT or path.is_symlink():
        return
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".agy-clock-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def _focus(data, cfg, now, day):
    if cfg.get("focus") is False:
        data.pop("clock", None)
        return None
    source = cfg.get("focus_file")
    if isinstance(source, str) and source and Path(source).is_absolute():
        d = _read(Path(source), 4096)
        if (d.get("day") == day.isoformat() and d.get("phase") in ("focus", "rest", "idle")
                and all(_numeric(d.get(k)) for k in ("at", "count", "duration", "until"))
                and -3 <= now - d["at"] <= 80 and type(d["count"]) is int
                and 1 <= d["duration"] <= 10800
                and (d["phase"] == "idle" or 0 < d["until"] - now <= d["duration"] + 3)):
            data.pop("clock", None)
            return dict(phase=d["phase"], count=d["count"], duration=d["duration"],
                        until=d["until"], left=min(d["duration"], max(0, math.ceil(d["until"] - now))))
    work = cfg.get("focus_minutes", 25)
    pause = cfg.get("break_minutes", 5)
    work = (work if type(work) is int and 1 <= work <= 180 else 25) * 60
    pause = (pause if type(pause) is int and 1 <= pause <= 60 else 5) * 60
    old = data.get("clock")
    count, rest, until = 0, 0, now + work
    if (isinstance(old, list) and len(old) == 6 and all(map(_numeric, old))
            and old[0] == day.toordinal() and old[2] in (0, 1)
            and type(old[1]) is int and old[1] <= 1440):
        count = old[1]
        if (-1 <= now - old[3] <= MAX_GAP and old[5] == (pause if old[2] else work)
                and old[4] <= old[3] + old[5]):
            rest, until = old[2], old[4]
            if now >= until:
                rest = 1 - rest
                count += rest
                until = now + (pause if rest else work)
    duration = pause if rest else work
    data["clock"] = [day.toordinal(), count, rest, now, until, duration]
    return dict(phase="rest" if rest else "focus", count=count,
                duration=duration, left=min(duration, math.ceil(until-now)), until=until)


def _history(records, day):
    """Drop unexpected fields before writing back any cached data."""
    if not isinstance(records, dict):
        return {}
    kept = {}
    keys = ("at", "state", "start", "since", "elapsed", "speed", "rated",
            "tokens_at", "output", "inputs", "outputs", "baseline")
    for key, doc in records.items():
        if (len(key) != 32 or any(c not in "0123456789abcdef" for c in key)
                or not isinstance(doc, dict) or not _numeric(doc.get("at"))):
            continue
        row = {k: doc[k] for k in keys if _numeric(doc.get(k))}
        days = doc.get("days", {})
        row["days"] = {str(i): days[str(i)] for i in range(day-6, day+1)
                       if isinstance(days, dict) and type(days.get(str(i))) is int
                       and _numeric(days[str(i)])}
        kept[key] = row
    return kept


def _usage(row, ctx, now, day, result):
    ins, out = ctx.get("total_input_tokens"), ctx.get("total_output_tokens")
    if type(out) is not int or not _numeric(out):
        return
    # Keep a separate output-only baseline. Some states omit input totals.
    known = "output" in row and "tokens_at" in row
    if known and "start" in row and row["tokens_at"] >= row["start"]:
        gap = now - row["tokens_at"]
        if 0.25 <= gap <= 60 and out > row["output"]:
            row["speed"] = (out - row["output"]) / gap
            row["rated"] = now
        elif out < row["output"]:
            row.pop("speed", None)
    # Repeated identical snapshots between chunks must not inflate a rate.
    if not known or out != row["output"] or row.get("start", 0) > row["tokens_at"]:
        row["tokens_at"] = now
        row["output"] = out
    if type(ins) is not int or not _numeric(ins):
        return
    key = str(day)
    days = row["days"]
    # Never attribute a pre-existing conversation's first total to today.
    if ("inputs" in row and "outputs" in row and ins >= row["inputs"]
            and out >= row["outputs"] and row.get("baseline") == day):
        delta = ins - row["inputs"] + out - row["outputs"]
        days[key] = days.get(key, 0) + delta
    elif ins == out == 0:
        days.setdefault(key, 0)
    row.update(baseline=day, inputs=ins, outputs=out)
    if key in days:
        result["today"] = days[key]
        peak = max(1, *days.values())
        result["trend"] = "".join("·" if str(i) not in days
                                  else "▁▂▃▄▅▆▇█"[(days[str(i)] * 7 + peak - 1) // peak]
                                  for i in range(day - 6, day + 1))


def _sample(cache, data, settings, now):
    date = datetime.fromtimestamp(now).date()
    day = date.toordinal()
    rows = _history(cache.get("sessions"), day)
    clean = {"clock": cache.get("clock")}
    result = dict(focus=_focus(clean, settings, now, date),
                  elapsed=None, speed=None, age=0, today=None, trend="")
    sid = data.get("conversation_id") or data.get("session_id")
    if isinstance(sid, str) and sid.strip() and len(sid) <= 512:
        key = hashlib.sha256(sid.encode("utf8", "replace")).hexdigest()[:32]
        row = rows.setdefault(key, {"days": {}})
        if now < row.get("at", 0):
            if row["at"] - now <= MAX_GAP:
                return result, None  # A slower callback arrived out of order.
            row = rows[key] = {"days": {}}
        name = data.get("agent_state", "idle")
        state = STATES.index(name) if name in STATES else 0
        prev = row.get("state")
        stale = now - row.get("at", now) > MAX_GAP
        if stale or (state in BUSY and prev not in BUSY):
            for k in ("start", "elapsed", "speed", "rated"):
                row.pop(k, None)
        if prev != state or stale or row.get("since", now) > now:
            row["since"] = now
        result["age"] = now - row.get("since", now)
        if state in BUSY:
            row.setdefault("start", now)
        if "start" in row:
            row["elapsed"] = max(0, now - row["start"])
        ctx = data.get("context_window")
        if isinstance(ctx, dict):
            _usage(row, ctx, now, day, result)
        if state not in BUSY:
            row.pop("start", None)
        if state in BUSY and now - row.get("rated", now) > 30:
            row.pop("speed", None)
        result.update(elapsed=row.get("elapsed"), speed=row.get("speed"))
        row.update(state=state, at=now)
    clean["sessions"] = dict(sorted(rows.items(), key=lambda kv: kv[1]["at"])[-16:])
    return result, clean


def sample(data, settings, now, folder):
    """Return live readings even if this installation has no writable cache."""
    folder = Path(folder)
    file = folder / "agy-observations.json"
    try:
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        with _lock(folder / "agy-observations.lock"):
            result, doc = _sample(_read(file), data, settings, now)
            if doc is not None:
                try:
                    _write(file, doc)
                except OSError:
                    pass
            return result
    except OSError:
        return _sample(_read(file), data, settings, now)[0]
