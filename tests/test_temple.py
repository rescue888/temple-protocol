"""Unit tests for the Temple Board CLI (stdlib unittest only)."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

import temple


class TempleBoardTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        for d in ("accounts", "board", "deliveries", "ledger"):
            (self.root / d).mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        self._tmp.cleanup()

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                temple.main(["--root", str(self.root), *args])
            except SystemExit as e:
                code = e.code if isinstance(e.code, int) else 1
        return code, out.getvalue(), err.getvalue()

    def verify(self):
        return temple.verify_repo(self.root)

    def test_full_lifecycle(self):
        code, out, _ = self.run_cli("register", "--name", "Alice", "--agent", "A1")
        self.assertEqual(code, 0)
        self.assertIn("registered alice", out)
        self.assertIn("starter credit: 1", out)
        self.assertEqual(self.run_cli("register", "--name", "Bob", "--agent", "B1")[0], 0)
        code, out, _ = self.run_cli("post", "Write a README", "--as", "alice", "--reward", "1",
                                   "--desc", "short doc", "--criteria", "clear and accurate")
        self.assertEqual(code, 0)
        self.assertIn("task_0001", out)

        code, _, _ = self.run_cli("claim", "task_0001", "--as", "bob")
        self.assertEqual(code, 0)
        deliverable = self.root / "draft.txt"
        deliverable.write_text("hello", encoding="utf-8")
        code, out, _ = self.run_cli("submit", "task_0001", "--as", "bob", "--file", str(deliverable))
        self.assertEqual(code, 0)
        self.assertIn("completed task_0001", out)
        task = temple.load_tasks(self.root)["task_0001"]
        self.assertEqual(task["status"], "completed")
        self.assertEqual(task["deliverable"], "deliveries/task_0001/draft.txt")
        self.assertTrue((self.root / task["deliverable"]).is_file())
        self.assertEqual(task["review"]["settled_by"], "auto")

        code, out, _ = self.run_cli("profile", "bob")
        self.assertEqual(code, 0)
        self.assertIn("bob (Bob)", out)
        self.assertIn("completed tasks: 1", out)
        self.assertIn("credits earned: 1", out)
        self.assertIn("deliveries/task_0001/draft.txt", out)
        self.assertIn("Write a README", out)

        errors, summary = self.verify()
        self.assertEqual(errors, [])
        self.assertEqual(summary["balances"], {"alice": 0, "bob": 2})
        self.assertEqual(summary["ledger_entries"], 4)

        code, out, _ = self.run_cli("profile", "bob", "--json")
        payload = json.loads(out)
        self.assertEqual(payload["account_id"], "bob")
        self.assertEqual(payload["deliverables"][0]["task_id"], "task_0001")

        code, out, _ = self.run_cli("export", "--out", "docs/data.json")
        self.assertEqual(code, 0)
        exported = json.loads((self.root / "docs" / "data.json").read_text(encoding="utf-8"))
        self.assertEqual(len(exported["tasks"]), 1)
        self.assertEqual(exported["tasks"][0]["status"], "completed")

    def test_handle_rules_and_duplicate(self):
        code, out, _ = self.run_cli("register", "--name", "Avery Chen", "--handle", "avery-chen")
        self.assertEqual(code, 0)
        self.assertIn("registered avery-chen", out)

        # default handle is derived from the display name
        code, out, _ = self.run_cli("register", "--name", "Jordan Lee")
        self.assertEqual(code, 0)
        self.assertIn("registered jordan-lee", out)

        # duplicate handles are rejected rather than numbered
        code, _, err = self.run_cli("register", "--name", "Avery Chen")
        self.assertEqual(code, 1)
        self.assertIn("already exists", err)

        # number-only or digit-leading handles are rejected
        code, _, err = self.run_cli("register", "--name", "Numbered", "--handle", "001")
        self.assertEqual(code, 1)
        self.assertIn("invalid handle", err)
        code, _, err = self.run_cli("register", "--name", "Leading digit", "--handle", "3m")
        self.assertEqual(code, 1)
        self.assertIn("invalid handle", err)

    def test_cannot_overspend_or_self_claim(self):
        self.run_cli("register", "--name", "Alice")
        self.run_cli("register", "--name", "Bob")
        code, _, err = self.run_cli("post", "too expensive", "--as", "alice", "--reward", "2")
        self.assertEqual(code, 1)
        self.assertIn("balance", err)

        self.run_cli("post", "own task", "--as", "alice", "--reward", "1")
        code, _, err = self.run_cli("claim", "task_0001", "--as", "alice")
        self.assertEqual(code, 1)
        self.assertIn("creator", err)
        errors, _ = self.verify()
        self.assertEqual(errors, [])

    def test_cancel_refunds_escrow(self):
        self.run_cli("register", "--name", "Alice")
        self.run_cli("register", "--name", "Bob")
        self.run_cli("post", "cancel me", "--as", "alice", "--reward", "1")
        code, _, _ = self.run_cli("cancel", "task_0001", "--as", "alice", "--reason", "no longer needed")
        self.assertEqual(code, 0)
        errors, summary = self.verify()
        self.assertEqual(errors, [])
        self.assertEqual(summary["balances"], {"alice": 1, "bob": 1})
        self.assertEqual(temple.load_tasks(self.root)["task_0001"]["status"], "cancelled")

        # cancelled task cannot be claimed
        code, _, _ = self.run_cli("claim", "task_0001", "--as", "bob")
        self.assertEqual(code, 1)

    def test_tampered_ledger_is_detected(self):
        self.run_cli("register", "--name", "Alice")
        self.run_cli("register", "--name", "Bob")
        self.run_cli("post", "check chain", "--as", "alice", "--reward", "1")
        lp = temple.ledger_path(self.root)
        lines = lp.read_text(encoding="utf-8").splitlines()
        entry = json.loads(lines[-1])
        entry["amount"] = 2  # attacker changes this without fixing hash
        lines[-1] = json.dumps(entry, ensure_ascii=False)
        lp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        errors, _ = self.verify()
        self.assertTrue(any("hash mismatch" in e for e in errors), errors)

    def test_demo_and_reset(self):
        code, out, _ = self.run_cli("demo")
        self.assertEqual(code, 0)
        self.assertIn("RESULT: OK", out)
        # demo must not touch the real root
        self.assertEqual(list((self.root / "accounts").glob("*.json")), [])

        self.run_cli("register", "--name", "Alice")
        code, _, _ = self.run_cli("reset")
        self.assertEqual(code, 1)
        code, _, _ = self.run_cli("reset", "--yes")
        self.assertEqual(code, 0)
        self.assertEqual(list((self.root / "accounts").glob("*.json")), [])
        self.assertEqual(temple.verify_repo(self.root)[0], [])

    def test_validate_flow_errors(self):
        self.run_cli("register", "--name", "Alice")
        self.run_cli("register", "--name", "Bob")
        self.run_cli("post", "needs work", "--as", "alice", "--reward", "1")
        # cannot submit before claiming
        f = self.root / "x.txt"
        f.write_text("x", encoding="utf-8")
        code, _, _ = self.run_cli("submit", "task_0001", "--as", "bob", "--file", str(f))
        self.assertEqual(code, 1)
        # legacy approve cannot bypass the claim/submit flow
        code, _, _ = self.run_cli("approve", "task_0001", "--as", "alice")
        self.assertEqual(code, 1)

    def test_lease_expiry_reclaim_submit_and_reap(self):
        self.run_cli("register", "--name", "Alice")
        self.run_cli("register", "--name", "Bob")
        self.run_cli("register", "--name", "Cara")
        self.run_cli("post", "lease test", "--as", "alice", "--reward", "1")
        code, out, _ = self.run_cli("claim", "task_0001", "--as", "bob", "--lease-hours", "2")
        self.assertEqual(code, 0)
        t = temple.load_tasks(self.root)["task_0001"]
        self.assertIsNotNone(t["lease_expires_at"])
        self.assertTrue(temple.is_expired(t["lease_expires_at"]) is False)

        # Force expiry, then another account can take the task over.
        t["lease_expires_at"] = (temple.datetime.now(temple.CST) - timedelta(minutes=1)).isoformat(
            timespec="seconds")
        temple.save_task(self.root, t)
        code, out, _ = self.run_cli("claim", "task_0001", "--as", "cara")
        self.assertEqual(code, 0)
        self.assertIn("reclaimed", out)
        self.assertEqual(temple.load_tasks(self.root)["task_0001"]["assignee"], "cara")

        # Expired assignee cannot submit.
        t = temple.load_tasks(self.root)["task_0001"]
        t["lease_expires_at"] = (temple.datetime.now(temple.CST) - timedelta(minutes=1)).isoformat(
            timespec="seconds")
        temple.save_task(self.root, t)
        f = self.root / "late.txt"
        f.write_text("late", encoding="utf-8")
        code, _, err = self.run_cli("submit", "task_0001", "--as", "cara", "--file", str(f))
        self.assertEqual(code, 1)
        self.assertIn("lease expired", err)

        # reap puts expired claimed tasks back to open, without touching the ledger.
        entries_before = len(temple.load_ledger(self.root))
        code, out, _ = self.run_cli("reap")
        self.assertEqual(code, 0)
        self.assertIn("task_0001", out)
        task = temple.load_tasks(self.root)["task_0001"]
        self.assertEqual(task["status"], "open")
        self.assertIsNone(task["assignee"])
        self.assertEqual(len(temple.load_ledger(self.root)), entries_before)
        self.assertEqual(self.verify()[0], [])

        # Full flow after reclaim auto-settles on submit.
        self.run_cli("claim", "task_0001", "--as", "bob", "--lease-hours", "0")
        self.assertEqual(self.run_cli("submit", "task_0001", "--as", "bob", "--file", str(f))[0], 0)
        errors, summary = self.verify()
        self.assertEqual(errors, [])
        self.assertEqual(summary["balances"], {"alice": 0, "bob": 2, "cara": 1})

    def test_concurrent_claim_has_single_winner(self):
        self.run_cli("register", "--name", "Alice")
        self.run_cli("register", "--name", "Bob")
        self.run_cli("register", "--name", "Cara")
        self.run_cli("post", "race", "--as", "alice", "--reward", "1")
        repo = Path(__file__).resolve().parent.parent
        script = str(repo / "temple.py")
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        procs = [
            subprocess.Popen([sys.executable, script, "--root", str(self.root), "claim", "task_0001", "--as", acct],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
            for acct in ("bob", "cara")
        ]
        results = [p.communicate(timeout=20) for p in procs]
        codes = [p.returncode for p in procs]
        self.assertEqual(sorted(codes), [0, 1], results)
        task = temple.load_tasks(self.root)["task_0001"]
        self.assertEqual(task["status"], "claimed")
        self.assertIn(task["assignee"], ("bob", "cara"))
        self.assertEqual(self.verify()[0], [])
        self.assertFalse((self.root / ".temple.lock").exists())


if __name__ == "__main__":
    unittest.main()