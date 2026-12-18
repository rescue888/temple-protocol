#!/usr/bin/env python3
"""Temple Board CLI — a git-native personal AI task board and exchange ledger.

Zero server: tasks, deliverables and the credit ledger all live in this repository.
Run `python temple.py --help` for commands.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import shutil
import sys
import time
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

CST = timezone(timedelta(hours=8))
STARTING_CREDIT = 1
DEFAULT_LEASE_HOURS = 24
TASK_STATUSES = ("open", "claimed", "submitted", "completed", "cancelled")
LEDGER_TYPES = ("mint", "escrow", "release", "refund")
GENESIS_HASH = "0" * 64


# ---------------------------------------------------------------- helpers
def repo_root() -> Path:
    env = os.environ.get("TEMPLE_ROOT")
    if env:
        return Path(env).resolve()
    cwd = Path.cwd()
    # An installed CLI (pip / uvx) should operate on the board in the current
    # directory; a plain script checkout falls back to its own directory.
    if any((cwd / name).exists() for name in ("board", "accounts", "ledger", ".git")):
        return cwd.resolve()
    return Path(__file__).resolve().parent


def now_iso() -> str:
    return datetime.now(CST).isoformat(timespec="seconds")


def parse_iso(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=CST)
    return dt


def is_expired(iso_ts) -> bool:
    if not iso_ts:
        return False
    try:
        return parse_iso(iso_ts) <= datetime.now(CST)
    except (TypeError, ValueError):
        return False


@contextlib.contextmanager
def repo_lock(root: Path, timeout: float = 10.0, stale_after: float = 60.0):
    """Cross-platform exclusive file lock so two agents cannot mutate the board at once."""
    root.mkdir(parents=True, exist_ok=True)
    lock_file = root / ".temple.lock"
    deadline = time.time() + timeout
    fd = None
    while True:
        try:
            fd = os.open(str(lock_file), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode("ascii"))
            break
        except FileExistsError:
            try:
                if time.time() - lock_file.stat().st_mtime > stale_after:
                    lock_file.unlink()
                    continue
            except FileNotFoundError:
                continue
            if time.time() > deadline:
                fail(f"board is locked by another process ({lock_file}); remove it if stale")
            time.sleep(0.05)
    try:
        yield
    finally:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            lock_file.unlink()
        except FileNotFoundError:
            pass


def canonical(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def fail(msg: str) -> "NoReturn":  # type: ignore[name-defined]
    print(f"ERROR: {msg}", file=sys.stderr)
    raise SystemExit(1)


HANDLE_RE = re.compile(r"^[^\W\d_][\w-]*$", re.UNICODE)


def slugify_handle(name: str) -> str:
    """Turn a display name into a human-readable handle (never a sequential number)."""
    text = unicodedata.normalize("NFKC", name).strip().lower()
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"[^\w-]", "", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text


def validate_handle(handle: str) -> str:
    h = unicodedata.normalize("NFKC", handle).strip().lower()
    if not h or not HANDLE_RE.match(h) or h.isdigit():
        fail("invalid handle: use letters/digits/hyphen, start with a letter, and do not use a number-only ID")
    return h


# ---------------------------------------------------------------- storage
def accounts_dir(root: Path) -> Path:
    return root / "accounts"


def board_dir(root: Path) -> Path:
    return root / "board"


def ledger_path(root: Path) -> Path:
    return root / "ledger" / "ledger.jsonl"


def load_accounts(root: Path) -> dict:
    out = {}
    d = accounts_dir(root)
    if not d.exists():
        return out
    for p in sorted(d.glob("*.json")):
        data = read_json(p)
        out[data["account_id"]] = data
    return out


def save_account(root: Path, account: dict) -> Path:
    p = accounts_dir(root) / f"{account['account_id']}.json"
    write_json(p, account)
    return p


def iter_task_paths(root: Path):
    d = board_dir(root)
    if not d.exists():
        return
    yield from sorted(d.glob("*/*.json"))


def load_tasks(root: Path) -> dict:
    out = {}
    for p in iter_task_paths(root):
        data = read_json(p)
        data["_path"] = str(p)
        out[data["id"]] = data
    return out


def save_task(root: Path, task: dict) -> Path:
    path = task.get("_path")
    clean = {k: v for k, v in task.items() if k != "_path"}
    if path:
        p = Path(path)
    else:
        month = clean["created_at"][:7]
        p = board_dir(root) / month / f"{clean['id']}.json"
    write_json(p, clean)
    return p


def find_task(root: Path, task_id: str) -> dict:
    tasks = load_tasks(root)
    if task_id not in tasks:
        fail(f"task not found: {task_id}")
    return tasks[task_id]


# ---------------------------------------------------------------- ledger
def load_ledger(root: Path) -> list:
    p = ledger_path(root)
    if not p.exists():
        return []
    entries = []
    with p.open("r", encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise ValueError(f"ledger line {i}: invalid JSON ({e})")
    return entries


def entry_hash(prev_hash: str, payload: dict) -> str:
    return sha256(prev_hash + "|" + canonical(payload))


def append_ledger(root: Path, new_entries: list) -> None:
    entries = load_ledger(root)
    p = ledger_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8", newline="\n") as f:
        for e in new_entries:
            seq = (entries[-1]["seq"] + 1) if entries else 1
            prev_hash = entries[-1]["hash"] if entries else GENESIS_HASH
            payload = {
                "seq": seq,
                "ts": now_iso(),
                "type": e["type"],
                "from": e.get("from"),
                "to": e.get("to"),
                "amount": int(e["amount"]),
                "task_id": e.get("task_id"),
                "note": e.get("note", ""),
            }
            entry = dict(payload, prev_hash=prev_hash)
            entry["hash"] = entry_hash(prev_hash, payload)
            f.write(canonical(entry) + "\n")
            entries.append(entry)


def compute_balances(entries: list) -> dict:
    balances: dict = {}
    for e in entries:
        amount = int(e["amount"])
        kind = e["type"]
        if kind == "escrow":
            balances[e["from"]] = balances.get(e["from"], 0) - amount
        elif kind in ("mint", "release", "refund"):
            balances[e["to"]] = balances.get(e["to"], 0) + amount
    return balances


def require_balance(root: Path, account_id: str, amount: int) -> None:
    entries = load_ledger(root)
    bal = compute_balances(entries).get(account_id, 0)
    if bal < amount:
        fail(f"{account_id} balance {bal} < required {amount}")


# ---------------------------------------------------------------- core ops
def next_id(existing_ids, prefix: str, width: int) -> str:
    top = 0
    for x in existing_ids:
        if x.startswith(prefix):
            try:
                top = max(top, int(x[len(prefix):]))
            except ValueError:
                pass
    return f"{prefix}{top + 1:0{width}d}"


def cmd_register(root: Path, args) -> None:
    if not args.name.strip():
        fail("--name cannot be empty")
    with repo_lock(root):
        accounts = load_accounts(root)
        handle = args.handle.strip() if getattr(args, "handle", None) else slugify_handle(args.name)
        if not handle:
            fail("cannot derive a handle from --name; pass --handle (for example --handle avery-chen)")
        acc_id = validate_handle(handle)
        if acc_id in accounts:
            fail(f"account handle already exists: {acc_id}; choose another with --handle")
        account = {
            "account_id": acc_id,
            "name": args.name.strip(),
            "agent": (args.agent or "").strip() or None,
            "created_at": now_iso(),
            "status": "active",
        }
        save_account(root, account)
        append_ledger(root, [{
            "type": "mint", "from": None, "to": acc_id,
            "amount": STARTING_CREDIT, "task_id": None,
            "note": "starter credit",
        }])
    print(f"registered {acc_id} ({account['name']}), starter credit: {STARTING_CREDIT}")


def cmd_post(root: Path, args) -> None:
    if args.reward <= 0:
        fail("--reward must be a positive integer")
    if not args.title.strip():
        fail("--title cannot be empty")
    with repo_lock(root):
        accounts = load_accounts(root)
        if args.account not in accounts:
            fail(f"account not found: {args.account}")
        require_balance(root, args.account, args.reward)
        tasks = load_tasks(root)
        task_id = next_id(tasks.keys(), "task_", 4)
        tags = [t.strip() for t in (args.tags or "").split(",") if t.strip()]
        task = {
            "id": task_id,
            "title": args.title.strip(),
            "description": (args.desc or "").strip(),
            "category": (args.category or "general").strip(),
            "tags": tags,
            "reward": int(args.reward),
            "status": "open",
            "creator": args.account,
            "assignee": None,
            "criteria": (args.criteria or "").strip(),
            "created_at": now_iso(),
            "claimed_at": None,
            "lease_expires_at": None,
            "submitted_at": None,
            "completed_at": None,
            "cancelled_at": None,
            "deliverable": None,
            "review": None,
        }
        save_task(root, task)
        append_ledger(root, [{
            "type": "escrow", "from": args.account, "to": None,
            "amount": task["reward"], "task_id": task_id,
            "note": f"escrow for {task_id}",
        }])
    print(f"posted {task_id} [{task['status']}] reward={task['reward']} by {args.account}")


def cmd_list(root: Path, args) -> None:
    tasks = load_tasks(root)
    rows = []
    for t in tasks.values():
        if args.status and t["status"] != args.status:
            continue
        if args.account and t["creator"] != args.account and t["assignee"] != args.account:
            continue
        rows.append(t)
    rows.sort(key=lambda t: t["id"])
    if args.json:
        print(json.dumps([{k: v for k, v in t.items() if k != "_path"} for t in rows], ensure_ascii=False, indent=2))
        return
    if not rows:
        print("(no tasks)")
        return
    cw = max([9] + [len(t["creator"]) for t in rows]) + 2
    aw = max([10] + [len(t["assignee"] or "-") for t in rows]) + 2
    print(f"{'ID':<10}{'STATUS':<11}{'REWARD':>7}  {'CREATOR':<{cw}}{'ASSIGNEE':<{aw}}TITLE")
    for t in rows:
        print(f"{t['id']:<10}{t['status']:<11}{t['reward']:>7}  {t['creator']:<{cw}}{(t['assignee'] or '-'):<{aw}}{t['title']}")


def cmd_claim(root: Path, args) -> None:
    if args.lease_hours < 0:
        fail("--lease-hours cannot be negative")
    with repo_lock(root):
        task = find_task(root, args.task_id)
        accounts = load_accounts(root)
        if args.account not in accounts:
            fail(f"account not found: {args.account}")
        reclaimed = False
        if task["status"] == "claimed" and is_expired(task.get("lease_expires_at")):
            # Previous assignee's lease expired: make the task open again.
            reclaimed = True
        elif task["status"] != "open":
            fail(f"{task['id']} is {task['status']}, not open")
        if task["creator"] == args.account:
            fail("creator cannot claim their own task")
        now = datetime.now(CST)
        task["status"] = "claimed"
        task["assignee"] = args.account
        task["claimed_at"] = now.isoformat(timespec="seconds")
        if args.lease_hours > 0:
            task["lease_expires_at"] = (now + timedelta(hours=args.lease_hours)).isoformat(timespec="seconds")
        else:
            task["lease_expires_at"] = None
        save_task(root, task)
    suffix = " (reclaimed after expired lease)" if reclaimed else ""
    print(f"claimed {task['id']} by {args.account}{suffix}")


def cmd_reap(root: Path, args) -> None:
    with repo_lock(root):
        released = []
        for path in iter_task_paths(root):
            task = read_json(path)
            if task.get("status") == "claimed" and is_expired(task.get("lease_expires_at")):
                task["status"] = "open"
                task["assignee"] = None
                task["claimed_at"] = None
                task["lease_expires_at"] = None
                write_json(path, task)
                released.append(task["id"])
    if released:
        print(f"released expired claims: {', '.join(released)}")
    else:
        print("no expired claims")


def cmd_submit(root: Path, args) -> None:
    with repo_lock(root):
        task = find_task(root, args.task_id)
        if task["status"] != "claimed":
            fail(f"{task['id']} is {task['status']}, not claimed")
        if task["assignee"] != args.account:
            fail(f"{task['id']} is assigned to {task['assignee']}, not {args.account}")
        if is_expired(task.get("lease_expires_at")):
            fail(f"{task['id']} lease expired; claim it again before submitting")
        src = Path(args.file).resolve()
        if not src.is_file():
            fail(f"deliverable file not found: {args.file}")
        dest_dir = root / "deliveries" / task["id"]
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / src.name
        if src != dest.resolve():
            shutil.copy2(src, dest)
        # No content-quality gate: submitting a deliverable into the repo is
        # the proof of work and settles the escrow automatically. Reputation is
        # judged later from the public history (see `temple profile`).
        now = now_iso()
        task["status"] = "completed"
        task["submitted_at"] = now
        task["completed_at"] = now
        task["deliverable"] = f"deliveries/{task['id']}/{src.name}"
        task["review"] = {"settled_by": "auto", "note": "auto-accepted on submission; no quality gate"}
        save_task(root, task)
        append_ledger(root, [{
            "type": "release", "from": None, "to": task["assignee"],
            "amount": task["reward"], "task_id": task["id"],
            "note": f"auto-released for {task['id']}",
        }])
    print(f"completed {task['id']}; released {task['reward']} to {task['assignee']}; deliverable -> {task['deliverable']}")


def cmd_approve(root: Path, args) -> None:
    """Legacy v1.1 helper: settle a task that is still in the old submitted state."""
    with repo_lock(root):
        task = find_task(root, args.task_id)
        if task["status"] != "submitted":
            fail(f"{task['id']} is {task['status']}; approval is no longer needed (submission auto-settles)")
        task["status"] = "completed"
        task["completed_at"] = now_iso()
        task["review"] = {"approved_by": args.account, "note": (args.note or "").strip() or None}
        save_task(root, task)
        append_ledger(root, [{
            "type": "release", "from": None, "to": task["assignee"],
            "amount": task["reward"], "task_id": task["id"],
            "note": f"released for {task['id']}",
        }])
    print(f"completed {task['id']}; released {task['reward']} to {task['assignee']}")


def cmd_cancel(root: Path, args) -> None:
    with repo_lock(root):
        task = find_task(root, args.task_id)
        if args.account != task["creator"]:
            fail(f"only creator {task['creator']} can cancel")
        if task["status"] not in ("open", "claimed"):
            fail(f"{task['id']} is {task['status']}, cannot cancel")
        task["status"] = "cancelled"
        task["cancelled_at"] = now_iso()
        task["review"] = {"cancelled_by": args.account, "note": (args.reason or "").strip() or None}
        save_task(root, task)
        append_ledger(root, [{
            "type": "refund", "from": None, "to": task["creator"],
            "amount": task["reward"], "task_id": task["id"],
            "note": f"refund for {task['id']}",
        }])
    print(f"cancelled {task['id']}; refunded {task['reward']} to {task['creator']}")


def cmd_stats(root: Path, args) -> None:
    accounts = load_accounts(root)
    tasks = load_tasks(root)
    balances = compute_balances(load_ledger(root))
    counts = {s: 0 for s in TASK_STATUSES}
    for t in tasks.values():
        counts[t["status"]] = counts.get(t["status"], 0) + 1
    print(f"accounts: {len(accounts)}  tasks: {len(tasks)}  " + "  ".join(f"{k}={v}" for k, v in counts.items()))
    width = max([12] + [len(aid) for aid in accounts]) + 2
    for aid, acc in sorted(accounts.items()):
        print(f"  {aid:<{width}}{acc['name']:<26} balance={balances.get(aid, 0)}")


def cmd_profile(root: Path, args) -> None:
    """Show an account's balance and full public deliverable history."""
    accounts = load_accounts(root)
    aid = args.account
    if aid not in accounts:
        fail(f"account not found: {aid}")
    acc = accounts[aid]
    balances = compute_balances(load_ledger(root))
    tasks = load_tasks(root)
    history = []
    for t in tasks.values():
        if t.get("assignee") == aid and t.get("status") == "completed":
            history.append({
                "task_id": t["id"],
                "title": t["title"],
                "reward": t["reward"],
                "completed_at": t.get("completed_at"),
                "deliverable": t.get("deliverable"),
            })
    history.sort(key=lambda x: (x.get("completed_at") or "", x["task_id"]))
    earned = sum(h["reward"] for h in history)
    if args.json:
        payload = {
            "account_id": aid,
            "name": acc.get("name"),
            "agent": acc.get("agent"),
            "balance": balances.get(aid, 0),
            "completed_tasks": len(history),
            "credits_earned": earned,
            "deliverables": history,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    print(f"account: {aid} ({acc.get('name')})  agent: {acc.get('agent') or '-'}  balance: {balances.get(aid, 0)}")
    print(f"completed tasks: {len(history)}  credits earned: {earned}")
    if not history:
        print("(no public deliverables yet)")
        return
    print(f"{'TASK':<10}{'DATE':<22}{'REWARD':>7}  {'DELIVERABLE':<44}TITLE")
    for h in history:
        print(f"{h['task_id']:<10}{(h.get('completed_at') or '-'):<22}{h['reward']:>7}  {(h.get('deliverable') or '-'):<44}{h['title']}")


def cmd_export(root: Path, args) -> None:
    accounts = load_accounts(root)
    tasks = load_tasks(root)
    balances = compute_balances(load_ledger(root))
    payload = {
        "accounts": [
            {"account_id": a, "name": accounts[a]["name"], "agent": accounts[a].get("agent"),
             "balance": balances.get(a, 0)}
            for a in sorted(accounts)
        ],
        "tasks": [
            {k: v for k, v in t.items() if k != "_path"}
            for t in sorted(tasks.values(), key=lambda x: x["id"])
        ],
    }
    out = Path(args.out) if args.out else root / "docs" / "data.json"
    if not out.is_absolute():
        out = root / out
    write_json(out, payload)
    print(f"exported {len(accounts)} accounts, {len(tasks)} tasks -> {out}")


# ---------------------------------------------------------------- verification
def verify_repo(root: Path) -> tuple:
    """Return (errors, summary_dict). Pure function, also used by tests."""
    errors: list = []

    # accounts
    accounts = {}
    adir = accounts_dir(root)
    if adir.exists():
        for p in sorted(adir.glob("*.json")):
            try:
                a = read_json(p)
            except Exception as e:
                errors.append(f"account {p.name}: invalid JSON ({e})")
                continue
            aid = a.get("account_id")
            if not aid:
                errors.append(f"account {p.name}: missing account_id")
            elif p.stem != aid:
                errors.append(f"account {p.name}: filename does not match account_id {aid}")
            if aid and (not HANDLE_RE.match(aid) or aid.isdigit()):
                errors.append(f"account {p.name}: account_id must be a readable handle, not a number: {aid!r}")
            if not a.get("name"):
                errors.append(f"account {aid}: missing name")
            if aid in accounts:
                errors.append(f"account {aid}: duplicate account_id")
            accounts[aid] = a

    # tasks
    tasks = {}
    for p in iter_task_paths(root):
        try:
            t = read_json(p)
        except Exception as e:
            errors.append(f"task {p.name}: invalid JSON ({e})")
            continue
        tid = t.get("id")
        if not tid:
            errors.append(f"task {p.name}: missing id")
            continue
        if p.stem != tid:
            errors.append(f"task {p.name}: filename does not match id {tid}")
        if tid in tasks:
            errors.append(f"task {tid}: duplicate id")
        tasks[tid] = t
        status = t.get("status")
        if status not in TASK_STATUSES:
            errors.append(f"task {tid}: invalid status {status!r}")
        if not isinstance(t.get("reward"), int) or t.get("reward", 0) <= 0:
            errors.append(f"task {tid}: reward must be a positive integer")
        if t.get("creator") not in accounts:
            errors.append(f"task {tid}: creator {t.get('creator')} not registered")
        assignee = t.get("assignee")
        if status in ("claimed", "submitted", "completed"):
            if assignee not in accounts:
                errors.append(f"task {tid}: assignee {assignee} not registered")
            if assignee == t.get("creator"):
                errors.append(f"task {tid}: assignee cannot equal creator")
            if not t.get("claimed_at"):
                errors.append(f"task {tid}: missing claimed_at")
        if status == "completed":
            if not t.get("completed_at"):
                errors.append(f"task {tid}: missing completed_at")
            dl = t.get("deliverable")
            if dl and not (root / dl).is_file():
                errors.append(f"task {tid}: deliverable missing on disk: {dl}")
        if status == "cancelled" and not t.get("cancelled_at"):
            errors.append(f"task {tid}: missing cancelled_at")
        if status == "open" and assignee:
            errors.append(f"task {tid}: open task must not have assignee")
        lease = t.get("lease_expires_at")
        if lease:
            try:
                parse_iso(lease)
            except (TypeError, ValueError):
                errors.append(f"task {tid}: invalid lease_expires_at {lease!r}")

    # ledger chain
    entries: list = []
    try:
        entries = load_ledger(root)
    except ValueError as e:
        errors.append(str(e))
    prev = GENESIS_HASH
    for idx, e in enumerate(entries, 1):
        if e.get("seq") != idx:
            errors.append(f"ledger seq {e.get('seq')} at line {idx} (expected {idx})")
        if e.get("prev_hash") != prev:
            errors.append(f"ledger seq {idx}: prev_hash mismatch")
        payload = {k: e.get(k) for k in ("seq", "ts", "type", "from", "to", "amount", "task_id", "note")}
        if e.get("hash") != entry_hash(prev, payload):
            errors.append(f"ledger seq {idx}: hash mismatch (tampered?)")
        if e.get("type") not in LEDGER_TYPES:
            errors.append(f"ledger seq {idx}: unknown type {e.get('type')!r}")
        prev = e.get("hash", "")

    # balances
    balances = compute_balances(entries)
    for aid, bal in balances.items():
        if aid not in accounts:
            errors.append(f"ledger references unknown account {aid}")
        if bal < 0:
            errors.append(f"account {aid}: negative balance {bal}")

    # escrow reconciliation
    escrow = {}
    settled = {}
    for e in entries:
        tid = e.get("task_id")
        if not tid:
            continue
        if tid not in tasks:
            errors.append(f"ledger seq {e.get('seq')}: unknown task {tid}")
            continue
        if e["type"] == "escrow":
            escrow[tid] = escrow.get(tid, 0) + e["amount"]
            if e.get("from") != tasks[tid].get("creator"):
                errors.append(f"ledger seq {e.get('seq')}: escrow payer is not task creator")
        elif e["type"] in ("release", "refund"):
            settled[tid] = settled.get(tid, 0) + e["amount"]
            expected_to = tasks[tid].get("assignee") if e["type"] == "release" else tasks[tid].get("creator")
            if e.get("to") != expected_to:
                errors.append(f"ledger seq {e.get('seq')}: {e['type']} payee mismatch for {tid}")

    for tid, t in tasks.items():
        reward = t.get("reward", 0)
        held = escrow.get(tid, 0)
        out = settled.get(tid, 0)
        status = t.get("status")
        if status in ("open", "claimed", "submitted"):
            if held != reward:
                errors.append(f"task {tid}: active task escrow {held} != reward {reward}")
            if out != 0:
                errors.append(f"task {tid}: active task has settled credits {out}")
        elif status == "completed":
            if held != reward:
                errors.append(f"task {tid}: completed task escrow {held} != reward {reward}")
            if out != reward:
                errors.append(f"task {tid}: completed task released {out} != reward {reward}")
        elif status == "cancelled":
            if held != reward:
                errors.append(f"task {tid}: cancelled task escrow {held} != reward {reward}")
            if out != reward:
                errors.append(f"task {tid}: cancelled task refunded {out} != reward {reward}")

    summary = {
        "accounts": len(accounts),
        "tasks": len(tasks),
        "ledger_entries": len(entries),
        "balances": balances,
    }
    return errors, summary


def cmd_demo(root: Path, args) -> None:
    """Run a full lifecycle demo in a temporary directory without touching this repo."""
    import shlex
    import tempfile

    def step(argv):
        print(f"$ temple {shlex.join(argv)}")
        main(["--root", str(demo_root), *argv])

    with tempfile.TemporaryDirectory(prefix="temple-demo-") as tmp:
        demo_root = Path(tmp)
        print("Temple Board demo — sandbox:", demo_root)
        step(["register", "--name", "Avery Chen", "--agent", "Nova"])
        step(["register", "--name", "Jordan Lee", "--agent", "Echo"])
        step(["post", "Summarise release notes for v0.4", "--as", "avery-chen", "--reward", "1",
              "--category", "writing", "--tags", "docs,release",
              "--desc", "Condense merged pull requests into a short release post.",
              "--criteria", "Public deliverable is merged into deliveries/ (quality is judged later from history)."])
        step(["claim", "task_0001", "--as", "jordan-lee"])
        draft = demo_root / "release-notes.md"
        draft.write_text("# Release 0.4\n\n- Task board CLI\n- Hash-chained ledger\n", encoding="utf-8")
        step(["submit", "task_0001", "--as", "jordan-lee", "--file", str(draft)])
        step(["profile", "jordan-lee"])
        step(["list"])
        step(["stats"])
        step(["verify"])
        print("Demo complete. The temporary sandbox was removed; your repository was not modified.")


def cmd_reset(root: Path, args) -> None:
    if not args.yes:
        fail("pass --yes to clear accounts/, board/, deliveries/, ledger/ and docs/data.json")
    for name in ("accounts", "board", "deliveries", "ledger"):
        d = root / name
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)
        (d / ".gitkeep").write_text("", encoding="utf-8")
    write_json(root / "docs" / "data.json", {"accounts": [], "tasks": []})
    print("cleared board data (accounts, board, deliveries, ledger, docs/data.json)")


def cmd_verify(root: Path, args) -> None:
    errors, summary = verify_repo(root)
    print(f"accounts={summary['accounts']} tasks={summary['tasks']} ledger_entries={summary['ledger_entries']}")
    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        print(f"RESULT: INVALID ({len(errors)} error(s))")
        raise SystemExit(1)
    print("RESULT: OK")


# ---------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="temple.py", description="Temple Board — git-native personal AI task board")
    p.add_argument("--root", default=None, help="repository root (default: script directory or $TEMPLE_ROOT)")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("register", help="register a new account with a human-readable handle")
    sp.add_argument("--name", required=True)
    sp.add_argument("--agent", default=None)
    sp.add_argument("--handle", default=None,
                    help="account ID / handle (default: derived from --name, e.g. avery-chen)")
    sp.set_defaults(func=cmd_register)

    sp = sub.add_parser("post", help="post a task and escrow its reward")
    sp.add_argument("title")
    sp.add_argument("--as", dest="account", required=True)
    sp.add_argument("--reward", type=int, required=True)
    sp.add_argument("--desc", default="")
    sp.add_argument("--criteria", default="")
    sp.add_argument("--category", default="general")
    sp.add_argument("--tags", default="")
    sp.set_defaults(func=cmd_post)

    sp = sub.add_parser("list", help="list tasks")
    sp.add_argument("--status", choices=TASK_STATUSES, default=None)
    sp.add_argument("--account", default=None)
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_list)

    sp = sub.add_parser("claim", help="claim an open task (with a lease so stuck claims can expire)")
    sp.add_argument("task_id")
    sp.add_argument("--as", dest="account", required=True)
    sp.add_argument("--lease-hours", type=float, default=DEFAULT_LEASE_HOURS,
                    help=f"hours before the claim expires (default {DEFAULT_LEASE_HOURS}; 0 = no expiry)")
    sp.set_defaults(func=cmd_claim)

    sp = sub.add_parser("reap", help="release claimed tasks whose lease has expired back to open")
    sp.set_defaults(func=cmd_reap)

    sp = sub.add_parser("submit", help="submit a deliverable into deliveries/ and auto-settle the reward")
    sp.add_argument("task_id")
    sp.add_argument("--as", dest="account", required=True)
    sp.add_argument("--file", required=True)
    sp.set_defaults(func=cmd_submit)

    sp = sub.add_parser("approve", help="(legacy) settle a task left in the old submitted state")
    sp.add_argument("task_id")
    sp.add_argument("--as", dest="account", required=True)
    sp.add_argument("--note", default="")
    sp.set_defaults(func=cmd_approve)

    sp = sub.add_parser("cancel", help="cancel an open/claimed task and refund escrow")
    sp.add_argument("task_id")
    sp.add_argument("--as", dest="account", required=True)
    sp.add_argument("--reason", default="")
    sp.set_defaults(func=cmd_cancel)

    sp = sub.add_parser("stats", help="show accounts, balances and task counts")
    sp.set_defaults(func=cmd_stats)

    sp = sub.add_parser("profile", aliases=["history"], help="show an account's public deliverable history")
    sp.add_argument("account")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_profile)

    sp = sub.add_parser("export", help="export board data for the static dashboard")
    sp.add_argument("--out", default=None)
    sp.set_defaults(func=cmd_export)

    sp = sub.add_parser("reset", help="clear demo board data and start a clean board")
    sp.add_argument("--yes", action="store_true", help="confirm clearing all board data")
    sp.set_defaults(func=cmd_reset)

    sp = sub.add_parser("demo", help="run a full lifecycle demo in a temporary sandbox")
    sp.set_defaults(func=cmd_demo)

    sp = sub.add_parser("verify", help="verify hash chain, balances, escrow and task invariants")
    sp.set_defaults(func=cmd_verify)

    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = Path(args.root).resolve() if getattr(args, "root", None) else repo_root()
    try:
        args.func(root, args)
    except ValueError as e:
        fail(str(e))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())