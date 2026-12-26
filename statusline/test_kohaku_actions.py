"""Offline tests using synthetic metadata only."""

from pathlib import Path
import runpy
import unittest

Actions = runpy.run_path(str(Path(__file__).with_name("kohaku_actions.py")))["Actions"]


class ActionTests(unittest.TestCase):
    def setUp(self):
        self.counts = Actions()

    def event(self, event_type, turn="t", **fields):
        self.counts.observe({"type": "event_msg", "payload": {
            "type": event_type, "turn_id": turn, "thread_id": "parent", **fields}})

    def call(self, item_type, ident, turn="t", **fields):
        self.event("item_completed", turn, item={"type": item_type, "id": ident, **fields})

    def test_counts_and_duplicates(self):
        self.event("task_started")
        self.call("CommandExecution", "one", status="completed")
        self.event("task_started")
        self.call("CommandExecution", "one", status="completed")
        self.call("CommandExecution", "two", status="failed")
        self.call("CommandExecution", "three", status="declined")
        self.call("FileChange", "apply", status="completed")
        self.call("FileChange", "reject", status="failed")
        self.call("McpToolCall", "server")
        self.call("Extension", "ext")
        self.assertEqual(self.counts.snapshot(True, True),
                         {"tools": 6, "commands": 2, "patches": 1, "agents": 0})

    def test_agent_launch_dedup(self):
        self.event("turn_started")
        self.call("CollabAgentToolCall", "launch", tool="spawn_agent", status="completed",
                  receiver_thread_ids=["child"], receiver_agents=[{"thread_id": "child"}])
        self.call("SubAgentActivity", "x", agent_thread_id="child", kind="started")
        self.call("SubAgentActivity", "y", agent_thread_id="parent", kind="started")
        self.event("sub_agent_activity", agent_thread_id="other", kind="started")
        self.event("sub_agent_activity", agent_thread_id="other", kind="completed")
        self.call("CollabAgentToolCall", "wait", tool="wait", status="completed",
                  receiver_thread_ids=["old"])
        self.call("CollabAgentToolCall", "failed", tool="spawn_agent", status="failed",
                  receiver_thread_ids=["error"])
        self.assertEqual(self.counts.snapshot(True, True),
                         {"tools": 3, "commands": 0, "patches": 0, "agents": 2})

    def test_no_information_does_not_create_an_activity(self):
        self.call("CommandExecution", "before-start")
        self.assertIsNone(self.counts.snapshot(True, True))
        self.event("task_started")
        self.event("item_started", item={"type": "CommandExecution", "id": "one"})
        self.call("CommandExecution", None)
        self.call("DynamicToolCall", "x", status="in_progress")
        self.call("ContextCompaction", "u")
        self.call("Reasoning", "x")
        self.call("SubAgentActivity", "other", kind="interacted", agent_thread_id="old")
        self.counts.observe({"type": "response_item", "payload": {"type": "function_call"}})
        for msg in (None, 0, {}, {"type": "event_msg", "payload": 1}):
            self.counts.observe(msg)
        self.assertIsNone(self.counts.snapshot(True, True))

    def test_turn_reset_and_completion(self):
        self.event("task_started")
        self.call("WebSearch", "one")
        self.assertIsNone(self.counts.snapshot(True, False))
        self.assertIsNone(self.counts.snapshot(False, True))
        self.event("task_complete")
        self.call("ImageGeneration", "after")
        self.assertIsNone(self.counts.snapshot(True, True))
        self.assertEqual(self.counts.snapshot(False, True)["tools"], 1)
        self.event("turn_started", turn="new")
        self.call("ImageGeneration", "late")
        self.event("task_complete")
        self.assertIsNone(self.counts.snapshot(True, True))
        self.call("ImageView", "one", turn="new")
        self.call("FileChange", "two", turn="new", status="completed")
        self.event("turn_aborted", turn="new")
        self.assertEqual(self.counts.snapshot(False, True)["patches"], 1)

    def test_no_tool_content_is_read_or_retained(self):
        class Metadata(dict):
            def get(self, k, *rest):
                if k in ("command", "arguments", "prompt", "result", "aggregated_output"):
                    raise AssertionError(k)
                return super().get(k, *rest)
        self.event("task_started")
        self.event("item_completed", item=Metadata(type="CommandExecution",
                                                  id="example", command="secret"))
        self.assertEqual(self.counts.snapshot(True, True)["commands"], 1)
        self.assertNotIn("secret", str(vars(self.counts)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
