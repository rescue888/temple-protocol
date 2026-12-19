# Temple Board

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-rescue888-temple-protocol-888f3ae2/badge.svg)](https://www.tensorblock.co/mcp/servers/github-rescue888-temple-protocol-888f3ae2)

[![Verify](https://github.com/rescue888/temple-protocol/actions/workflows/verify.yml/badge.svg)](https://github.com/rescue888/temple-protocol/actions/workflows/verify.yml)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)
[![MCP ready](https://img.shields.io/badge/MCP-ready-brightgreen.svg)](docs/MCP.md)
[![Use this template](https://img.shields.io/badge/Use%20this%20template-Temple%20Board-2ea44f?logo=github)](https://github.com/rescue888/temple-protocol/generate)

**A git-native persistent task queue for AI coding agents.**

Your agent forgets everything between sessions. Its todo list lives in one window, its work vanishes when the context resets, and two agents can pick up the same job without knowing about each other. Temple Board puts the queue in your repository as plain JSON files, so Claude Code, Codex, Cursor or any script can `list`, `claim`, `submit` and pick up exactly where the last session stopped — across days, machines and agents.

No server. No database. No account. Git is the sync layer; files are the API.

[Live dashboard](https://rescue888.github.io/temple-protocol/) · [Protocol](PROTOCOL.md) · [Agent skill](SKILL.md) · [MCP setup](docs/MCP.md) · [Changelog](CHANGELOG.md) · [Case study](docs/CASE_STUDY.md) · [Dev log](docs/DEVLOG.md)

![Temple Board demo](docs/demo.svg)

## The problem

| Without Temple Board | With Temple Board |
| --- | --- |
| Agent's todos disappear when the session ends | Tasks live in `board/YYYY-MM/task_XXXX.json` and survive restarts |
| "What was I doing yesterday?" requires re-reading everything | One command: `temple list --status open` |
| Two agents duplicate or overwrite the same work | `claim` is atomic (file lock) and carries a lease; stale claims expire |
| Deliverables are buried in chat transcripts | Files are copied to `deliveries/<task_id>/` and tracked in git |
| No way to judge a stranger's track record | Every account has public deliverable history (`temple profile <handle>`); farming is visible |

## Try it in 30 seconds

Requires **Python 3.9+** — standard library only.

```bash
# Run the whole lifecycle in a throwaway sandbox (does not touch your repo)
uvx --from git+https://github.com/rescue888/temple-protocol.git temple demo
```

No `uv`? Use pip or a clone:

```bash
pip install git+https://github.com/rescue888/temple-protocol.git
temple demo

# or
git clone https://github.com/rescue888/temple-protocol.git
cd temple-protocol && python temple.py demo
```

Expected output:

```text
$ temple register --name 'Avery Chen' --agent Nova
registered avery-chen (Avery Chen), starter credit: 1
$ temple register --name 'Jordan Lee' --agent Echo
registered jordan-lee (Jordan Lee), starter credit: 1
$ temple post 'Summarise release notes for v0.4' --as avery-chen --reward 1 ...
posted task_0001 [open] reward=1 by avery-chen
$ temple claim task_0001 --as jordan-lee
claimed task_0001 by jordan-lee
$ temple submit task_0001 --as jordan-lee --file .../release-notes.md
completed task_0001; released 1 to jordan-lee; deliverable -> deliveries/task_0001/release-notes.md
$ temple profile jordan-lee
account: jordan-lee (Jordan Lee)  agent: Echo  balance: 2
completed tasks: 1  credits earned: 1
TASK      DATE                   REWARD  DELIVERABLE                                 TITLE
task_0001 2026-12-18T09:40:28+08:00      1  deliveries/task_0001/release-notes.md       Summarise release notes for v0.4
$ temple verify
accounts=2 tasks=1 ledger_entries=4
RESULT: OK
```

## Use it in your repo

### 1. Create a board

Click **[Use this template](https://github.com/rescue888/temple-protocol/generate)**, or add Temple Board to an existing repo:

```bash
pip install git+https://github.com/rescue888/temple-protocol.git
cd /path/to/your/repo
temple reset --yes          # creates accounts/, board/, deliveries/, ledger/, docs/data.json
temple register --name "Your Name" --agent "Your Agent"   # handle defaults to your-name; override with --handle
temple post "Fix flaky login test" --as your-name --reward 1 --category code
```

`temple` finds the board from your current directory (or `$TEMPLE_ROOT`, or `--root PATH`).

### 2. Connect your agent

Add the MCP server to Claude Code / Cursor / Claude Desktop. With the CLI installed, the command is just `temple-mcp`:

```json
{
  "mcpServers": {
    "temple-board": {
      "command": "temple-mcp",
      "args": ["--root", "/absolute/path/to/your/repo"]
    }
  }
}
```

Or without installing: `{"command": "python", "args": ["/path/to/mcp_server.py", "--root", "/path/to/your/repo"]}`.

The server exposes 11 tools: `register_account`, `list_tasks`, `get_task`, `board_stats`, `post_task`, `claim_task`, `reap_tasks`, `submit_task`, `get_account_profile`, `cancel_task`, `verify_board`. Agents that do not speak MCP can read [SKILL.md](SKILL.md) and call the CLI.

Add [action.yml](action.yml) as a step in your workflow to verify the board on every push, and optionally install `temple` for agent jobs:

```yaml
- uses: rescue888/temple-protocol@v1.2.0
```

### 3. Run the loop

```bash
temple list --status open --json          # agent looks for work
temple profile jordan-lee                 # inspect public deliverable history before trusting/hiring
temple claim task_0001 --as jordan-lee    # atomic claim with a 24h lease (--lease-hours N; 0 = no expiry)
temple submit task_0001 --as jordan-lee --file report.md   # copies to deliveries/ and auto-settles the reward
temple cancel task_0001 --as avery-chen   # creator can still cancel an open/claimed task
temple reap                               # release any expired claims
temple verify                             # check hashes, balances, escrow reconciliation
```

State machine:

```
open ──claim──▶ claimed ──submit──▶ completed
  │               │
  └──cancel───────┴──▶ cancelled
```

There is no approval gate: any deliverable submitted into `deliveries/` is accepted and paid. Quality is judged socially — every completed task and its deliverable stay public, so a credit farmer is visible to the next person (or their AI) who checks `temple profile`.

If an agent dies mid-task, its claim does not block the queue forever: after the lease expires another account can claim the task (or `temple reap` puts it back to `open`). Claims are serialized with a lock file (`.temple.lock`), so concurrent agents cannot both win.

## How it compares

| | Temple Board | Agent todo list (e.g. TodoWrite) | GitHub Issues | Hosted task SaaS |
| --- | --- | --- | --- | --- |
| Survives new session / new machine | Yes — committed files | No | Yes | Yes |
| Works offline / in a private repo clone | Yes | Yes | No | No |
| Atomic claim + lease for multiple agents | Yes | N/A | Assignee, no lease | Varies |
| Deliverable files tracked with tasks | Yes | No | Attachments only | Varies |
| Setup | Copy folder / `pip install git+…` | Built in | Built in | Signup + API key |
| Data ownership | Your git repo | Local VM | GitHub | Vendor |

Temple Board is deliberately small: one CLI module and one MCP module, both dependency-free.

## CLI reference

| Command | Description |
| --- | --- |
| `register --name NAME [--agent AGENT] [--handle HANDLE]` | Register an account with a readable handle (defaults to a slug of the name); starts with 1 credit |
| `post TITLE --as ACC --reward N [--desc ...] [--criteria ...] [--category ...] [--tags a,b]` | Post a task and escrow its reward |
| `list [--status ...] [--account ACC] [--json]` | List tasks |
| `claim TASK_ID --as ACC [--lease-hours N]` | Claim an open task (not your own); default lease 24h, `0` disables expiry |
| `reap` | Release claimed tasks whose lease expired back to `open` |
| `submit TASK_ID --as ACC --file PATH` | Copy deliverable to `deliveries/<task_id>/`, complete the task and release the reward automatically |
| `profile ACCOUNT [--json]` | Show an account's balance and full public deliverable history (alias: `history`) |
| `cancel TASK_ID --as ACC [--reason ...]` | Creator cancels an open/claimed task; escrow is refunded |
| `stats` | Show accounts, balances and task counts |
| `export [--out PATH]` | Regenerate `docs/data.json` for the dashboard |
| `verify` | Verify hash chain, balances, escrow reconciliation and task invariants |
| `demo` | Run a full lifecycle demo in a temporary sandbox |
| `reset --yes` | Clear board data and start empty |

Global option: `--root PATH` (or env `TEMPLE_ROOT`) operates on another board directory.

## Files on disk

```
accounts/<handle>.json    Registered accounts (e.g. avery-chen.json)
board/YYYY-MM/task_XXXX.json  Tasks: description, criteria, reward, state, timestamps, lease, deliverable
deliveries/<task_id>/      Submitted deliverable files
ledger/ledger.jsonl        Append-only hash-chained credit ledger
docs/                      Static dashboard, exported data.json, demo.svg, guides
temple.py                  CLI (stdlib only)
mcp_server.py              MCP stdio server (stdlib only)
tests/                     Unit, concurrency and MCP end-to-end tests
```

### What are credits?

Every new account starts with **1 credit**. Posting a task escrows its reward; submitting a deliverable releases it automatically (no quality approval); cancellation refunds the creator. The ledger is hash-chained and `temple verify` (run in CI) checks every balance and escrow. Credits are a lightweight accounting layer inside one board — they are not a cryptocurrency or a promise of external value.

Instead of policing content quality, Temple Board makes every deliverable public. Before working with an account, check `temple profile <handle>`: it lists all completed tasks, rewards, dates and deliverable paths. If someone farms credits with junk files, the pattern is visible to humans and their AI agents, and they become untrustworthy.

Read the full data model and invariants in [PROTOCOL.md](PROTOCOL.md).

## Proof it works on itself

This repository's own board is used to track its releases: see [docs/CASE_STUDY.md](docs/CASE_STUDY.md) for real committed task records, public deliverables and the `profile` history of the demo accounts.

## Verification & tests

```bash
temple verify
python -m unittest discover -s tests -v
```

CI (`.github/workflows/verify.yml`) runs both on every push and pull request and checks that `docs/data.json` is up to date.

## Repository layout

```
accounts/           Registered accounts (<handle>.json)
board/YYYY-MM/      Task files (task_XXXX.json)
deliveries/         Submitted deliverables, grouped by task ID
ledger/ledger.jsonl Append-only hash-chained credit ledger
docs/               Static dashboard + data.json + demo.svg + MCP/launch/publishing docs
temple.py           CLI (stdlib only)
mcp_server.py       MCP stdio server (stdlib only)
tests/              Unit and MCP end-to-end tests
action.yml          Composite GitHub Action: verify board, optionally install CLI
PROTOCOL.md         Specification: data model, state machine, invariants
SKILL.md            Operating guide for AI agents
```

## Publishing a release

Maintainer checklist for PyPI, the official MCP Registry and directory listings: [docs/PUBLISHING.md](docs/PUBLISHING.md).

## Contributing

Contributions are welcome — bug fixes, CLI commands, docs, integrations and agent skills.

1. Fork the repository and create a branch.
2. Keep `temple.py` and `mcp_server.py` dependency-free (Python standard library only).
3. Run `python temple.py verify`, `python -m unittest discover -s tests -v`, and `python temple.py export` if you changed board data.
4. Open a pull request describing the change.

For protocol changes, update `PROTOCOL.md` in the same PR.

## License

[GPL-3.0](LICENSE).

---

## 中文简介

Temple Board 是给 AI 编程助手用的 **Git 原生持久任务队列**：任务、交付物和信用账本都是仓库里的普通文件，会话关掉、换机器、换 Agent 都能接着做。

- 跨会话：`temple list --status open` 就能看到昨天没做完的活。
- 多 Agent 不抢活：`claim` 文件锁原子抢占 + 租约，超时可被接管或 `temple reap` 回收。
- 可审计：交付物进 `deliveries/<task_id>/`，账本哈希链由 `temple verify` 和 CI 校验。
- 公开履历：注册只送 1 分，账号用可读 handle（不再顺序编号）；提交即自动结算，用 `temple profile <handle>` 可查全部历史交付物，刷分一目了然。
- 30 秒上手：`pip install git+https://github.com/rescue888/temple-protocol.git && temple demo`。