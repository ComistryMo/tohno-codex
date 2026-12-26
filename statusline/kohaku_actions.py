"""Turn-local completed tool calls and new agents from Codex rollout metadata."""

_CALLS = frozenset({
    "CommandExecution", "McpToolCall", "DynamicToolCall", "CollabAgentToolCall",
    "Extension", "ImageView", "ImageGeneration", "FileChange", "WebSearch",
})


def _key(value):
    # Only opaque, process-local keys are retained for deduplication.
    return hash(value) if isinstance(value, str) and value else None


class Actions:
    """Feed existing events, without opening any files or reading call payloads.

    'tools' includes failed attempts, excludes declined requests, and counts
    each final item once. 'patches' counts applied patches, not modified files.
    'agents' counts distinct observed launches, not agents currently running.
    """

    def __init__(self):
        self._started = self._ended = False
        self._turn = None
        self._calls = set()
        self._agents = set()
        self._commands = self._patches = 0

    def _spawn(self, target, sender):
        agent = _key(target)
        if agent is not None and agent != sender:
            self._agents.add(agent)

    def observe(self, msg):
        if not isinstance(msg, dict) or msg.get("type") != "event_msg":
            return
        p = msg.get("payload")
        if not isinstance(p, dict):
            return
        event = p.get("type")
        turn = _key(p.get("turn_id"))
        if event in ("task_started", "turn_started"):
            if turn is not None and turn == self._turn:
                return
            self.__init__()
            self._started = True
            self._turn = turn
            return
        if not self._started or self._ended:
            return
        if self._turn is not None and turn is not None and turn != self._turn:
            return
        if event in ("task_complete", "turn_complete", "turn_aborted"):
            self._ended = True
            return
        if event == "sub_agent_activity":
            if p.get("kind") == "started":
                self._spawn(p.get("agent_thread_id"), _key(p.get("thread_id")))
            return
        item = p.get("item")
        if event != "item_completed" or not isinstance(item, dict):
            return
        kind = item.get("type")
        if kind == "SubAgentActivity" and item.get("kind") == "started":
            self._spawn(item.get("agent_thread_id"), _key(p.get("thread_id")))
            return
        if not isinstance(kind, str) or kind not in _CALLS:
            return
        call = _key(item.get("id"))
        status = item.get("status")
        if call is None or call in self._calls or status in ("declined", "in_progress"):
            return
        self._calls.add(call)
        if kind == "CommandExecution":
            self._commands += 1
        elif kind == "FileChange" and status == "completed":
            self._patches += 1
        elif (kind == "CollabAgentToolCall" and status == "completed"
              and item.get("tool") == "spawn_agent"):
            sender = _key(item.get("sender_thread_id") or p.get("thread_id"))
            ids = item.get("receiver_thread_ids")
            if isinstance(ids, list):
                for agent in ids:
                    self._spawn(agent, sender)
            refs = item.get("receiver_agents")
            if isinstance(refs, list):
                for ref in refs:
                    if isinstance(ref, dict):
                        self._spawn(ref.get("thread_id"), sender)

    def snapshot(self, busy, current):
        """Show a live count during work, or the final count when idle."""
        if not current or not self._started or bool(busy) == self._ended:
            return None
        if not self._calls and not self._agents:
            return None
        return {"tools": len(self._calls), "commands": self._commands,
                "patches": self._patches, "agents": len(self._agents)}
