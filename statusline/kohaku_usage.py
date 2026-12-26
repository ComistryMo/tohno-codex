"""Numeric-only Codex cache and quota metrics. Python 3.9+, no network."""

import json
import math
import os
import tempfile
import time
from datetime import datetime
from pathlib import Path

DAY = 86400
WEEK = 7 * DAY
BUCKET = 15 * 60
MIN_SPAN = 2 * 3600
MIN_DELTA = 2  # percentage points, not a fraction of the remainder
MAX_POINTS = WEEK // BUCKET + 2
RESET_SKEW = 5  # The server occasionally rounds the same deadline differently.
_DEFAULT = object()


def _numeric(x):
    return type(x) in (float, int) and 0 <= x <= 2**63 and math.isfinite(x)


def cache_percent(inp, cached):
    """Share of all input tokens read from the cache. Unknown is not zero."""
    if _numeric(inp) and _numeric(cached) and inp and cached <= inp:
        return 100.0 * cached / inp
    return None


def _point(window, now):
    if not isinstance(window, dict) or window.get("window_minutes") != 10080:
        return None
    reset, used = window.get("resets_at"), window.get("used_percent")
    if not (_numeric(now) and _numeric(reset) and _numeric(used)):
        return None
    if not now < reset <= now + WEEK or reset != int(reset):
        return None
    return int(reset), int(now), min(100, used)


def _same_window(a, b):
    return a is not None and b is not None and abs(a - b) <= RESET_SKEW


def _append(points, stamp, used):
    """Preserve the first observation and at most one change per 15-minute bin."""
    if points:
        last, value = points[-1]
        if stamp < last or used == value:
            return
        if used < value or stamp - last > DAY:
            # Credits and long gaps invalidate the previous pace estimate.
            points.clear()
        elif stamp == last or (len(points) > 1 and stamp // BUCKET == last // BUCKET):
            points.pop()
    points.append((stamp, used))


def _read_file(path):
    """Ignore damaged caches and unreasonable values instead of breaking the UI."""
    try:
        if path.stat().st_size > 65536:
            return None, []
        reset, rows = json.loads(path.read_text(encoding="ascii"))
        if type(reset) is not int or not isinstance(rows, list) or len(rows) > MAX_POINTS:
            return None, []
        points = []
        for stamp, used in rows:
            if not (type(stamp) is int and reset-WEEK <= stamp < reset
                    and _numeric(used) and used <= 100):
                return None, []
            _append(points, stamp, used)
        return reset, points
    except (OSError, ValueError, TypeError, RecursionError):
        return None, []


def _save(path, reset, points):
    """Serialize just [reset_seconds, [[observation_seconds, used_pct], ...]]."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=str(path.parent),
                                         prefix=".quota-", delete=False, encoding="ascii") as out:
            temporary = Path(out.name)
            json.dump([reset, points], out, separators=(",", ":"), allow_nan=False)
        os.replace(temporary, path)
        temporary = None
        return True
    except (OSError, ValueError):
        return False
    finally:
        if temporary:
            try:
                temporary.unlink()
            except OSError:
                pass


class WeeklyUsage:
    """Feed the current thread's token_count events, then sample the live window.

    With no path, only a deployed provider can write its own numeric history.
    Pass None for memory-only use, or an explicit local file for isolated tests.
    """

    def __init__(self, path=_DEFAULT):
        self._production = path is _DEFAULT
        if self._production:
            home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
            folder = home / "statuslines" / "tohno"
            path = folder / "weekly-usage.json" if Path(__file__).resolve().parent == folder.resolve() else None
        self.path = Path(path) if path is not None else None
        self._reset = self._event_reset = None
        self._points = []
        self._events = []
        self._last = None
        self._last_save = None
        self._disk_reset = 0
        self._save_after = 0
        self._next_scan = 0
        self._observed = None
        self._event_deadlines = set()
        self._verified = False
        self._refund = 0
        self._refund_pending = False
        self._reported_at = 0

    def observe(self, msg):
        """Collect only numbers already parsed by the caller's incremental reader."""
        if not isinstance(msg, dict) or msg.get("type") != "event_msg":
            return
        p = msg.get("payload")
        if not isinstance(p, dict) or p.get("type") != "token_count":
            return
        limits = p.get("rate_limits")
        if not isinstance(limits, dict) or limits.get("limit_id", "codex") != "codex":
            return
        try:
            stamp = datetime.fromisoformat(msg["timestamp"].replace("Z", "+00:00")).timestamp()
        except (KeyError, AttributeError, TypeError, ValueError, OSError, OverflowError):
            return
        for k in ("primary", "secondary", "primary_limit", "secondary_limit"):
            obs = _point(limits.get(k), stamp)
            if obs:
                reset, stamp, used = obs
                if not _same_window(self._event_reset, reset):
                    if self._event_reset is not None and reset < self._event_reset:
                        return
                    self._event_reset = reset
                    self._events.clear()
                    self._observed = None
                    self._event_deadlines.clear()
                    self._verified = False
                    self._refund = 0
                    self._refund_pending = False
                if self._observed is not None:
                    previous_t, previous_pct = self._observed
                    if stamp < previous_t or (stamp == previous_t and used < previous_pct):
                        return
                    if used < previous_pct:
                        if previous_pct - used <= 1:
                            return  # A one-point wobble is common during streaming.
                        # A new lower measurement in the same chronological event
                        # stream, unlike a stale snapshot from a different source.
                        self._refund = stamp
                        self._refund_pending = True
                        self._events.clear()
                self._observed = (stamp, used)
                self._event_deadlines.add(reset)
                _append(self._events, stamp, used)
                return

    def estimate(self, window, now):
        sample = _point(window, now)
        if not sample:
            return None
        reset, stamp, used = sample
        if not _same_window(self._reset, reset):
            if self._reset is not None and reset < self._reset:
                return None  # Do not revert to an old session's previous window.
            self._reset = reset
            self._points.clear()
            self._last = self._last_save = None
            self._next_scan = 0
            self._save_after = 0
            self._reported_at = 0
        if stamp < self._reported_at:
            return None
        self._reported_at = stamp
        reset = self._reset
        incoming = []
        # A shifted replay is not enough by itself to establish a new
        # window. Require a common deadline or matching usage once, then
        # tolerate the bounded timestamp skew for this entire window.
        same = _same_window(self._event_reset, reset)
        if same and (sample[0] in self._event_deadlines or reset in self._event_deadlines
                     or (self._observed and self._observed[1] == used)):
            self._verified = True
        matches = same and self._verified
        if matches and self._events:
            incoming, self._events = self._events, []

        # Never persist test clocks, arbitrarily supplied snapshots, or old windows
        # in the real user's cache. A matching live event must exist for this thread.
        disk = self.path is not None and (not self._production or
               (matches and abs(time.time() - now) <= 120))
        if disk and reset + RESET_SKEW < self._disk_reset:
            disk = False
        dirty = self._points != self._last_save and stamp >= self._save_after
        if disk and (stamp >= self._next_scan or self._last != used or incoming or dirty):
            saved_reset, saved = _read_file(self.path)
            self._next_scan = stamp + BUCKET
            if saved_reset and reset + RESET_SKEW < saved_reset <= stamp + WEEK:
                self._disk_reset = saved_reset
                disk = False
            elif _same_window(reset, saved_reset):
                if saved and saved[-1][0] > stamp:
                    disk = False  # Never replace a newer cache with a partial replay.
                else:
                    reset = self._reset = saved_reset
                    incoming.extend(saved)
                    self._last_save = saved

        if incoming:
            merged = []
            cutoff = max(reset - WEEK, self._refund if matches and self._refund <= stamp else 0)
            for t, val in sorted(self._points + incoming):
                # Cached, replayed and live sources have different update lags.
                # A lower reading between higher points is not a credit refund.
                if cutoff <= t <= stamp and (not merged or val >= merged[-1][1]):
                    _append(merged, t, val)
            self._points = merged
        if matches and self._refund_pending and self._refund <= stamp:
            # The UI may briefly keep reporting the pre-refund balance.
            if used <= self._observed[1]:
                self._refund_pending = False
            elif self._points:
                used = self._points[-1][1]
        if self._points and used < self._points[-1][1]:
            peak = self._points[-1][1]
            # While a transcript is available, use it to confirm a refund.
            # In live-only mode, accept a significant drop after this source
            # has caught up. A newly opened stale view must not clear the cache.
            if matches or peak - used <= 1 or self._last is None or self._last < peak:
                used = peak
        _append(self._points, stamp, used)
        self._last = sample[2]
        if disk and self._points != self._last_save and (stamp >= self._save_after or
                (self._last_save and self._last_save[-1][1] > used)):
            self._save_after = stamp + 60
            if _save(self.path, reset, self._points):
                self._disk_reset = reset
                self._last_save = list(self._points)

        if used >= 100:
            return {"per_day": None, "seconds_left": 0, "span": 0}
        if len(self._points) < 3:
            return None
        first_t, first_pct = self._points[0]
        last_t = self._points[-1][0]
        span = last_t - first_t
        delta = used - first_pct
        if (span < MIN_SPAN or delta < MIN_DELTA or stamp - last_t > DAY
                or last_t - self._points[1][0] < BUCKET):
            return None
        # Only real observed changes lengthen the sampling interval. Do not let
        # one-second timer ticks invent a trend from an unchanged snapshot.
        rate = delta / span
        seconds = (100-used) / rate
        return {"per_day": rate * DAY, "span": span,
                "seconds_left": seconds if seconds < reset - now else None}

    def pending_label(self):
        """Explain the first unmet forecast requirement without extrapolating."""
        rows = self._points
        if rows and self._reported_at - rows[-1][0] > DAY:
            return "待新读数"
        if len(rows) < 3:
            return f"已采 {len(rows)}/3 点"
        span = rows[-1][0] - rows[0][0]
        if span < MIN_SPAN:
            return f"样本 {span // 60}/{MIN_SPAN // 60}分"
        delta = rows[-1][1] - rows[0][1]
        if delta < MIN_DELTA:
            return f"待增 {MIN_DELTA - delta:.2g}%"
        return "待新读数"


def forecast_label(forecast):
    if forecast is None:
        return "采集中"
    seconds = forecast["seconds_left"]
    if seconds is None:
        return "预计够用"
    if seconds <= 0:
        return "已用尽"
    hours, minutes = divmod(math.ceil(seconds / 60), 60)
    days, hours = divmod(hours, 24)
    if days:
        duration = f"{days}天" + (f"{hours}时" if hours else "")
    elif hours:
        duration = f"{hours}时" + (f"{minutes}分" if minutes else "")
    else:
        duration = f"{minutes}分"
    return "预计余" + duration
