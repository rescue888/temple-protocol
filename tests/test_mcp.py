"""End-to-end tests for the MCP stdio server."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MCP = ROOT / "mcp_server.py"


class McpServerTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        for d in ("accounts", "board", "deliveries", "ledger", "docs"):
            (self.root / d).mkdir(parents=True, exist_ok=True)
        self.proc = subprocess.Popen(
            [sys.executable, str(MCP), "--root", str(self.root)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8",
        )

    def tearDown(self):
        for stream in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
            try:
                stream.close()
            except Exception:
                pass
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self._tmp.cleanup()

    def rpc(self, method, params=None, req_id=1, expect=True):
        msg = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if req_id is not None:
            msg["id"] = req_id
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        if not expect:
            return None
        return json.loads(self.proc.stdout.readline())

    def call(self, name, arguments=None):
        resp = self.rpc("tools/call", {"name": name, "arguments": arguments or {}})
        return resp["result"]

    def test_initialize_and_tools(self):
        resp = self.rpc("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                        "clientInfo": {"name": "test", "version": "0"}})
        self.assertEqual(resp["result"]["serverInfo"]["name"], "temple-board")
        self.assertEqual(resp["result"]["serverInfo"]["version"], "1.2.0")
        # notification gets no response
        self.rpc("notifications/initialized", req_id=None, expect=False)
        tools = self.rpc("tools/list", req_id=2)["result"]["tools"]
        names = {t["name"] for t in tools}
        for expected in ("list_tasks", "post_task", "claim_task", "submit_task",
                         "cancel_task", "verify_board", "register_account",
                         "get_account_profile"):
            self.assertIn(expected, names)
        self.assertNotIn("approve_task", names)

    def test_full_flow_through_mcp(self):
        self.assertIn("registered avery", self.call("register_account", {"name": "Avery", "agent": "Nova"})["content"][0]["text"])
        self.assertIn("registered jordan", self.call("register_account", {"name": "Jordan", "agent": "Echo"})["content"][0]["text"])
        r = self.call("post_task", {"title": "Write a release note", "as": "avery", "reward": 1,
                                    "tags": ["docs", "release"]})
        self.assertFalse(r["isError"], r)
        self.assertIn("task_0001", r["content"][0]["text"])

        listing = self.call("list_tasks", {"status": "open"})["content"][0]["text"]
        self.assertIn("task_0001", listing)
        self.assertFalse(self.call("claim_task", {"task_id": "task_0001", "as": "jordan"})["isError"])
        f = self.root / "note.md"
        f.write_text("# Note\n", encoding="utf-8")
        submit = self.call("submit_task", {"task_id": "task_0001", "as": "jordan", "file": str(f)})
        self.assertFalse(submit["isError"], submit)
        self.assertIn("completed task_0001", submit["content"][0]["text"])
        self.assertIn('"status": "completed"', self.call("get_task", {"task_id": "task_0001"})["content"][0]["text"])

        profile = self.call("get_account_profile", {"account": "jordan"})
        self.assertFalse(profile["isError"], profile)
        self.assertIn("deliveries/task_0001/note.md", profile["content"][0]["text"])
        self.assertIn("credits earned: 1", profile["content"][0]["text"])

        verify = self.call("verify_board")
        self.assertFalse(verify["isError"], verify)
        self.assertIn("RESULT: OK", verify["content"][0]["text"])
        stats = self.call("board_stats")["content"][0]["text"]
        self.assertIn("balance=0", stats)
        self.assertIn("balance=2", stats)
        # unknown tool is reported as an error, not a crash
        bad = self.call("does_not_exist")
        self.assertTrue(bad["isError"])


if __name__ == "__main__":
    unittest.main()