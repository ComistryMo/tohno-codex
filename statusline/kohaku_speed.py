"""Per-thread output throughput from Codex reports or live footer snapshots.

Each bar covers an observed increment, not a fixed wall-clock period. The
numeric estimate weights the last three increments by active duration. No
timers, disk access, prompts or account information are required.
"""
from collections import deque
import math


_BLOCKS = "▁▂▃▄▅▆▇█"
_WIDTH = 8
_MIN_SPAN = 0.5
_STALE = 30.0
_EMPTY = (None, "")


def _valid(value):
    return type(value) in (int, float) and 0 <= value < math.inf


class _Reports:
    """Small ordered buffer of cumulative output counts, with no idle fillers."""

    def __init__(self):
        self.points = deque(maxlen=2 * _WIDTH + 1)

    def add(self, ts, total):
        if not (_valid(ts) and _valid(total)):
            return
        if self.points:
            last, old = self.points[-1]
            if ts < last or total == old:
                return
            if total < old:
                # A counter reset starts a new baseline, never a negative rate.
                self.points.clear()
            elif len(self.points) > 1 and (last == ts or last - self.points[-2][0] < _MIN_SPAN):
                # A burst of rapid reports is one interval, anchored at the
                # preceding sample. Never interpolate between sparse reports.
                self.points.pop()
        self.points.append((ts, total))

    def estimate(self, tools, now=None):
        if len(self.points) < 2:
            return _EMPTY
        samples = deque(maxlen=_WIDTH)
        start, previous = self.points[0]
        for end, total in list(self.points)[1:]:
            seconds = end - start
            for lo, hi in tools:
                if lo >= end:
                    break
                seconds -= max(0.0, min(end, hi) - max(start, lo))
            if seconds >= _MIN_SPAN:
                samples.append((total - previous, seconds, end))
            elif seconds > 0:
                continue   # fold this short active span into the next one
            start, previous = end, total
        if not samples or (now is not None and not 0 <= now - samples[-1][2] <= _STALE):
            return _EMPTY
        recent = list(samples)[-3:]
        rate = sum(n for n, _, _ in recent) / sum(dt for _, dt, _ in recent)
        values = [n / dt for n, dt, _ in samples]
        peak = max(values)
        if not peak:
            return _EMPTY
        curve = "".join(_BLOCKS[max(0, math.ceil(v / peak * len(_BLOCKS)) - 1)]
                        for v in values)
        return rate, curve


class SpeedMeter:
    """One instance per Counter. Times are Unix seconds, counts cumulative.

    Keep the two sources independent: a delayed token_count event and a
    snapshot can describe the same output. The log wins when equally fresh.
    """

    def __init__(self):
        self._history = _Reports()
        self._live = _Reports()
        self._tools = []
        self._start = self._end = None
        self._busy = False
        self._last = _EMPTY

    def start(self, ts, total):
        if not _valid(ts):
            return
        self.__init__()
        self._start = ts
        self._history.add(ts, total)

    def tool(self, start, end):
        if (self._start is None or self._end is not None
                or not _valid(start) or not _valid(end)):
            return
        start = max(self._start, start)
        if end <= start:
            return
        # Timings arrive at completion, so a longer job can enclose a
        # previously reported job or overlap several earlier token samples.
        spans = self._tools
        left = len(spans)
        while left and spans[left - 1][1] >= start:
            left -= 1
        right = left
        while right < len(spans) and spans[right][0] <= end:
            start = min(start, spans[right][0])
            end = max(end, spans[right][1])
            right += 1
        spans[left:right] = [(start, end)]
        if len(spans) > 128:
            # Bound memory even in tool-only loops. Discard samples whose
            # tool coverage we can no longer account for.
            cutoff = spans.pop(0)[1]
            for source in (self._history, self._live):
                while source.points and source.points[0][0] < cutoff:
                    source.points.popleft()

    def count(self, ts, total):
        if self._start is None or self._end is not None:
            return
        self._history.add(ts, total)

    def end(self, ts):
        if self._start is None or not _valid(ts) or ts < self._start:
            return
        self._end = ts
        self._last = self._select(True)

    def _select(self, current, now=None):
        history = self._history.points
        live = self._live.points
        if not current or self._start is None:
            return self._live.estimate((), now)
        # Do not resurrect old snapshots if a newer log reset its count.
        if (len(live) > 1 and (not history or
                (live[-1][1] > history[-1][1] and live[-1][0] > history[-1][0]))):
            rate = self._live.estimate(self._tools, now)
            if rate[0] is not None:
                return rate
        return self._history.estimate(self._tools, now)

    def sample(self, now, busy, output, current):
        """Return (recent tok/s, sparkline) or (None, '') while idle/stale.

        Call after reading the log. Pass the *live* TUI snapshot output or
        None and whether the log reader has caught up, then last() if idle.
        """
        if not _valid(now):
            return _EMPTY
        if busy and not self._busy:
            self._live = _Reports()
            self._last = _EMPTY
        if busy or self._busy:
            self._live.add(now, output)
        if not busy:
            if self._busy or (current and self._start is not None):
                self._last = self._select(current)
            self._busy = False
            return _EMPTY
        self._busy = True
        if current and self._end is not None:
            # The TUI can enter a new turn before its start record arrives.
            return self._live.estimate((), now)
        return self._select(current, now)

    def last(self):
        """Most recently completed turn, for display as an explicitly past rate."""
        return self._last
