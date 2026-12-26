"""Seven local calendar days of *one thread's* net token consumption.

Use one DailyUsage per incremental rollout reader. observe accepts only its
token_count events; sample never reads the filesystem or other conversations.
Counts are attributed to their reporting date. This is not billing or quota.
"""

from datetime import datetime


_BARS = "▁▂▃▄▅▆▇█"
_HIDDEN = (None, "")


def _counts(report):
    if not isinstance(report, dict):
        return None
    values = tuple(report.get(k) for k in
                   ("input_tokens", "cached_input_tokens", "output_tokens"))
    if not all(type(x) is int and 0 <= x < 2**63 for x in values):
        return None
    inputs, cached, outputs = values
    if cached > inputs or (inputs == outputs == 0 and report.get("total_tokens")):
        return None  # Synthetic context fills have no usable breakdown.
    return values


class DailyUsage:
    def __init__(self, tz=None):
        # None uses the OS local zone on each date, including DST boundaries.
        self._tz = tz
        self._first = self._last = self._previous = None
        self._days = {}

    def observe(self, msg):
        """Process one numeric report. Ignore replayed or stale snapshots."""
        if not isinstance(msg, dict) or msg.get("type") != "event_msg":
            return
        p = msg.get("payload")
        if not isinstance(p, dict) or p.get("type") != "token_count":
            return
        info = p.get("info")
        if not isinstance(info, dict):
            return  # Some token_count events carry only a rate limit.
        current = _counts(info.get("total_token_usage"))
        if current is None or current == self._previous:
            return
        try:
            when = datetime.fromisoformat(msg["timestamp"].replace("Z", "+00:00"))
            if when.tzinfo is None:
                return
            stamp = when.timestamp()
            day = when.astimezone(self._tz).date().toordinal()
        except (ValueError, TypeError, OverflowError, OSError, KeyError, AttributeError):
            return
        if self._last is not None and stamp < self._last:
            return

        if self._first is None:
            self._first = day
        if day not in self._days:
            self._days = {d: n for d, n in self._days.items() if d >= day - 6}
            self._days[day] = 0
        last = self._previous
        self._last, self._previous = stamp, current
        if last is None or any(a < b for a, b in zip(current, last)):
            # An inherited total (fork, resume, truncated log) cannot safely
            # be charged to its first visible date. Require a verified origin.
            if any(current) and _counts(info.get("last_token_usage")) != current:
                self._days[day] = None
                return
            last = (0, 0, 0)
        inputs, cached, outputs = (a - b for a, b in zip(current, last))
        if cached > inputs:
            self._days[day] = None
        elif self._days[day] is not None:
            # Reasoning tokens are already included in output_tokens.
            self._days[day] += inputs - cached + outputs

    def sample(self, now, current):
        """Return (today_net, oldest_to_newest_bars) or (None, '').

        Suppress incomplete tails. A dot denotes unknown coverage; the lowest
        bar is reserved for a covered day with no new tokens.
        """
        if not current or self._last is None or type(now) not in (int, float):
            return _HIDDEN
        try:
            day = datetime.fromtimestamp(now, self._tz).date().toordinal()
        except (ValueError, OverflowError, OSError):
            return _HIDDEN
        if now < self._last or day < self._first or not any(d >= day-6 for d in self._days):
            return _HIDDEN
        days = [self._days.get(d, 0) if d >= self._first else None
                for d in range(day - 6, day + 1)]
        if days[-1] is None:
            return _HIDDEN
        peak = max(1, max(n or 0 for n in days))
        return days[-1], "".join("·" if n is None else _BARS[(n*7 + peak-1)//peak]
                                 for n in days)
