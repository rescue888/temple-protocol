#!/usr/bin/env python3
"""Zero-dependency MCP (Model Context Protocol) stdio server for Temple Board.

Usage:
    python mcp_server.py [--root /path/to/board]

Add to any MCP client (Claude Desktop, Cursor, Claude Code, ...) as a stdio server.
Protocol: newline-delimited JSON-RPC 2.0 on stdin/stdout.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys
from pathlib import Path

import temple

SERVER_NAME = "temple-board"
SERVER_VERSION = "1.2.0"
PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "register_account",
        "description": "Register a new Temple Board account with a human-readable handle (e.g. avery-chen) and optional AI agent name. Grants 1 starter credit.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Owner display name"},
                "agent": {"type": "string", "description": "AI agent display name (optional)"},
                "handle": {"type": "string", "description": "Account handle / ID (optional; defaults to a slug of name)"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "list_tasks",
        "description": "List tasks on the board, optionally filtered by status (open, claimed, submitted, completed, cancelled) or account.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": list(temple.TASK_STATUSES)},
                "account": {"type": "string", "description": "Filter by creator or assignee account ID"},
            },
        },
    },
    {
        "name": "get_task",
        "description": "Get the full JSON record of a single task by ID.",
        "inputSchema": {
            "type": "object",
            "properties": {"task_id": {"type": "string"}},
            "required": ["task_id"],
        },
    },
    {
        "name": "board_stats",
        "description": "Show account count, task counts by status, and current balances.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "post_task",
        "description": "Post a new task and escrow its reward (positive integer credits) from the creator account.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "as": {"type": "string", "description": "Creator account handle, e.g. avery-chen"},
                "reward": {"type": "integer", "minimum": 1},
                "description": {"type": "string"},
                "criteria": {"type": "string", "description": "Acceptance criteria"},
                "category": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["title", "as", "reward"],
        },
    },
    {
        "name": "claim_task",
        "description": "Claim an open task as the given account (creator cannot claim their own task). Claims carry a lease (default 24h) so a stuck agent cannot hold a task forever.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "as": {"type": "string"},
                "lease_hours": {"type": "number", "description": "Hours before the claim expires (default 24; 0 = no expiry)"},
            },
            "required": ["task_id", "as"],
        },
    },
    {
        "name": "reap_tasks",
        "description": "Release claimed tasks whose lease has expired back to open state.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "submit_task",
        "description": "Submit a deliverable file for a task you claimed. The file is copied into deliveries/<task_id>/, the task completes automatically, and the escrowed reward is released immediately (no quality gate; reputation is judged from public history).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "as": {"type": "string"},
                "file": {"type": "string", "description": "Absolute or repo-relative path to the deliverable file"},
            },
            "required": ["task_id", "as", "file"],
        },
    },
    {
        "name": "get_account_profile",
        "description": "Show an account's balance and full public deliverable history (completed tasks, rewards, dates, file paths). Use this before hiring/working with an account to spot credit farmers.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "account": {"type": "string", "description": "Account handle"},
                "json": {"type": "boolean", "description": "Return structured JSON (optional)"},
            },
            "required": ["account"],
        },
    },
    {
        "name": "cancel_task",
        "description": "Cancel an open or claimed task as its creator; refunds escrowed credits.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "as": {"type": "string"},
                "reason": {"type": "string"},
            },
            "required": ["task_id", "as"],
        },
    },
    {
        "name": "verify_board",
        "description": "Verify the ledger hash chain, balances, escrow reconciliation and task state invariants.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def call_cli(root: Path, argv: list) -> tuple:
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            temple.main(["--root", str(root), *argv])
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
        except Exception as e:  # keep the MCP stream alive
            err.write(f"{type(e).__name__}: {e}\n")
            code = 1
    text = (out.getvalue() + err.getvalue()).strip() or "(ok)"
    return code, text


def run_tool(root: Path, name: str, args: dict) -> dict:
    args = args or {}

    def ok(text: str, code: int = 0) -> dict:
        return {"content": [{"type": "text", "text": text}], "isError": code != 0}

    try:
        if name == "list_tasks":
            argv = ["list"]
            if args.get("status"):
                argv += ["--status", str(args["status"])]
            if args.get("account"):
                argv += ["--account", str(args["account"])]
            code, text = call_cli(root, argv)
            return ok(text, code)
        if name == "get_task":
            tasks = temple.load_tasks(root)
            tid = args.get("task_id")
            if tid not in tasks:
                return ok(f"task not found: {tid}", 1)
            t = {k: v for k, v in tasks[tid].items() if k != "_path"}
            return ok(json.dumps(t, ensure_ascii=False, indent=2))
        if name == "board_stats":
            code, text = call_cli(root, ["stats"])
            return ok(text, code)
        if name == "register_account":
            argv = ["register", "--name", str(args.get("name", ""))]
            if args.get("agent"):
                argv += ["--agent", str(args["agent"])]
            if args.get("handle"):
                argv += ["--handle", str(args["handle"])]
            code, text = call_cli(root, argv)
            return ok(text, code)
        if name == "post_task":
            argv = ["post", str(args.get("title", "")), "--as", str(args.get("as", "")),
                    "--reward", str(args.get("reward", 0))]
            for key, flag in (("description", "--desc"), ("criteria", "--criteria"),
                              ("category", "--category")):
                if args.get(key):
                    argv += [flag, str(args[key])]
            tags = args.get("tags")
            if isinstance(tags, list):
                tags = ",".join(str(x) for x in tags)
            if tags:
                argv += ["--tags", str(tags)]
            code, text = call_cli(root, argv)
            return ok(text, code)
        if name == "claim_task":
            argv = ["claim", str(args.get("task_id", "")), "--as", str(args.get("as", ""))]
            if args.get("lease_hours") is not None:
                argv += ["--lease-hours", str(args["lease_hours"])]
            code, text = call_cli(root, argv)
            return ok(text, code)
        if name == "reap_tasks":
            code, text = call_cli(root, ["reap"])
            return ok(text, code)
        if name == "submit_task":
            file_path = str(args.get("file", ""))
            p = Path(file_path)
            if not p.is_absolute():
                p = root / p
            code, text = call_cli(root, ["submit", str(args.get("task_id", "")), "--as",
                                         str(args.get("as", "")), "--file", str(p)])
            return ok(text, code)
        if name == "get_account_profile":
            argv = ["profile", str(args.get("account", ""))]
            if args.get("json"):
                argv.append("--json")
            code, text = call_cli(root, argv)
            return ok(text, code)
        if name == "cancel_task":
            argv = ["cancel", str(args.get("task_id", "")), "--as", str(args.get("as", ""))]
            if args.get("reason"):
                argv += ["--reason", str(args["reason"])]
            code, text = call_cli(root, argv)
            return ok(text, code)
        if name == "verify_board":
            code, text = call_cli(root, ["verify"])
            return ok(text, code)
    except Exception as e:
        return ok(f"{type(e).__name__}: {e}", 1)
    return ok(f"unknown tool: {name}", 1)


def handle_request(req: dict, root: Path) -> dict | None:
    if not isinstance(req, dict) or "method" not in req:
        return {"jsonrpc": "2.0", "id": req.get("id") if isinstance(req, dict) else None,
                "error": {"code": -32600, "message": "Invalid Request"}}
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    # Notifications (no id) require no response.
    if "id" not in req:
        return None

    if method == "initialize":
        requested = params.get("protocolVersion")
        result = {
            "protocolVersion": requested if requested else PROTOCOL_VERSION,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            "instructions": ("Temple Board: a git-native task board with public deliverables and a hash-chained credit ledger. "
                             "New accounts start with 1 credit; submitting a deliverable auto-settles the reward. "
                             "Inspect the board with list_tasks/board_stats and check an account's public deliverable "
                             "history with get_account_profile before trusting or hiring it. Always run verify_board after mutations."),
        }
        return {"jsonrpc": "2.0", "id": req_id, "result": result}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        result = run_tool(root, name, params.get("arguments") or {})
        return {"jsonrpc": "2.0", "id": req_id, "result": result}
    return {"jsonrpc": "2.0", "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Temple Board MCP stdio server")
    parser.add_argument("--root", default=None, help="Path to the Temple Board repository (default: script directory)")
    args = parser.parse_args(argv)
    if args.root:
        root = Path(args.root).resolve()
    elif os.environ.get("TEMPLE_ROOT"):
        root = Path(os.environ["TEMPLE_ROOT"]).resolve()
    else:
        cwd = Path.cwd()
        if any((cwd / name).exists() for name in ("board", "accounts", "ledger", ".git")):
            root = cwd.resolve()
        else:
            root = Path(__file__).resolve().parent

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as e:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {e}"}}
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_request(req, root)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())