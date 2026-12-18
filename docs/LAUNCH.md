# Launch & Promotion Guide

Practical playbook for putting Temple Board in front of AI-agent developers. Lead with one pain point — **agents forget their task list between sessions** — and one command that proves it works.

## 1. Positioning

> **Temple Board is a git-native persistent task queue for AI coding agents.** Your agent forgets everything between sessions; its todo list vanishes with the context window. Temple Board keeps tasks, deliverables and claim leases as plain files in your repo, so Claude Code, Codex, Cursor or any script can list, claim and submit work across sessions — and two agents cannot grab the same task.

Primary audiences:
1. People running **Claude Code / Codex / Cursor** who want durable, resumable work queues.
2. **Multi-agent / self-hosted** builders who need atomic claims without a server.
3. **OSS maintainers** tracking bounties/credits transparently in git.

Do **not** lead with "decentralized information hub" or credits/cryptocurrency framing. Credits are an optional accounting detail.

## 2. Pre-launch checklist

- [x] README first screen: one-liner, 30-second demo (`docs/demo.svg`), one-command install.
- [x] `pyproject.toml` with `temple` and `temple-mcp` console scripts; local wheel build verified.
- [x] `action.yml` composite GitHub Action.
- [x] Claim file lock + lease + `reap`; concurrency test in CI.
- [x] Dogfooding case study (`docs/CASE_STUDY.md`) with real board records.
- [x] Release notes and CHANGELOG for `v1.2.0`.
- [x] Repository description and topics set (`ai-agents`, `task-board`, `mcp`, `mcp-server`, `git-native`, `claude-code`, `cursor`).
- [x] GitHub Pages enabled from `/docs`.
- [ ] PyPI release `temple-board` (needs account/token — see `docs/PUBLISHING.md`).
- [ ] Official MCP Registry publish (needs `mcp-publisher login github`).
- [ ] Glama / PulseMCP / mcp.so listings.
- [ ] Social preview image uploaded (`Settings → General → Social preview`).
- [ ] Tag and GitHub Release `v1.2.0`.

## 3. 30-second demo asset

- Animated terminal: `docs/demo.svg` (embedded at the top of README).
- Spoken/screen-recording script:
  1. "My agent wrote three todos yesterday. Today it's a new session and it has no idea."
  2. Run `temple list --status open` → the task is still there.
  3. Run `temple claim task_0001 --as jordan-lee` → shows lease timestamp.
  4. Run the same claim from a second terminal → rejected: already claimed.
  5. `temple submit` (auto-settles the reward) + `temple profile jordan-lee` + `temple verify` → `RESULT: OK`.
- One-command proof: `uvx --from git+https://github.com/rescue888/temple-protocol.git temple demo`.

## 4. Awesome-list submissions

Open one small PR per list following its contributing guide.

| Repository | Status | Notes |
| --- | --- | --- |
| TensorBlock/awesome-mcp-servers | Merged (#10356) | task-management section |
| Sagargupta16/awesome-mcp-servers | Merged (#1243) | Productivity table |
| AIAnytime/Awesome-MCP-Servers | Merged (#1208) | `servers/temple-board.json` |
| YuzeHao2023/Awesome-MCP-Servers | PR open (#1437) | Workflow Automation bullet |
| mcpHQ/awesome-mcp-servers | Merged (#1700) | `data/servers.json` + generated files |
| punkpeye/awesome-mcp-servers | Blocked | requires a Glama listing first |
| hesreallyhim/awesome-claude-code | Blocked | repo must be ≥14 days old or ≥100 stars |
| helloianneo/awesome-claude-code-skills | Blocked | requires >10 stars |
| appcypher/awesome-mcp-servers | Archived | not accepting entries |

Suggested one-liner for new lists:

```markdown
- [temple-board](https://github.com/rescue888/temple-protocol) - Git-native persistent task queue for AI coding agents: atomic leased claims, deliverables in git, MCP stdio server, zero dependencies.
```

PR body template:

```markdown
## What I'm adding

Temple Board — a git-native persistent task queue for AI coding agents.

- Survives session resets: tasks live in `board/YYYY-MM/*.json` in the user's repo.
- Multi-agent safe: atomic file-locked claims with leases and `reap`.
- Agent-ready: zero-dependency CLI, `SKILL.md`, MCP stdio server (11 tools).
- Auditable: deliverables committed under `deliveries/<task_id>/`, hash-chained ledger verified in CI.
- Try it: `pip install git+https://github.com/rescue888/temple-protocol.git && temple demo`
- Live dashboard: https://rescue888.github.io/temple-protocol/
- License: GPL-3.0 (stdlib only).

## Checklist

- [x] Entry follows the existing format and placement.
- [x] Link resolves to the repository.
- [x] I have read the contributing guidelines.
```

## 5. Community launch posts

### Hacker News — Show HN

- Title: `Show HN: Temple Board – a git-native task queue for AI coding agents`
- Body:
  ```text
  My coding agent forgets its todo list every time the context resets. I wanted a queue that survives sessions, machines and agents without adding another SaaS or database, so I put it in git as plain JSON.

  Temple Board ships a zero-dependency Python CLI, an SKILL.md, and an MCP stdio server. Claims are atomic (file lock) and carry a 24h lease, so two agents can't take the same task and a dead agent doesn't block the queue.

  Try the full lifecycle in a throwaway sandbox:
      uvx --from git+https://github.com/rescue888/temple-protocol.git temple demo

  Dashboard: https://rescue888.github.io/temple-protocol/
  Feedback welcome — especially on the task/lease model and MCP tool design.
  ```

### Reddit

- **r/ClaudeAI / r/ClaudeCode**: `I gave my coding agent a task queue that survives context resets (git files + MCP, no server)`
- **r/cursor**: `Persistent todo queue for Cursor/Claude Code agents — git-native, atomic claims, MCP server`
- **r/LocalLLaMA**: `Git-native task queue for local coding agents (stdlib CLI + MCP, no database)`
- **r/AI_Agents**: `Temple Board: leased task claims and deliverables in git for multi-agent workflows`
- **r/selfhosted**: `A task board that lives entirely in your git repo — no server, no account`

Always share the MCP config snippet + a short transcript, and follow each subreddit's self-promotion rules.

### Chinese communities

- **V2EX（分享创造）**：「给 AI 编程助手做了个 Git 任务队列：会话清零也能接着干，支持 MCP」
- **掘金 / 知乎**：《AI Agent 一关会话就忘掉待办？我把任务队列放进了 Git 仓库》
- **小红书 / B 站**：1–2 分钟演示，标题突出“让 AI 自己记住没干完的活”。

## 6. Growth loop

1. Reply to every issue/PR within 24–48h during launch week.
2. Convert real feedback into board tasks (dogfooding).
3. Add a "Boards built with Temple Board" section once real forks exist.
4. Publish `v1.x` release notes; each release is a reason to post again.
5. Check GitHub Traffic weekly and fix the step where visitors drop off.
6. Never buy stars or use fake accounts.

## 7. Two-week sequence

| Day | Action |
| --- | --- |
| 0 | Publish PyPI `temple-board`, tag `v1.2.0`, create Release, upload social preview |
| 1 | Publish MCP Registry + Glama, then open `punkpeye` PR; check the remaining open awesome-list PR |
| 2 | Show HN post (Tue–Thu morning US Eastern) |
| 3 | Reddit posts (staggered) |
| 4 | V2EX + 掘金 article |
| 5 | Record 60–90s demo video, post to B 站 / X |
| 6–14 | Answer feedback, merge fixes, publish `v1.1.1` if needed |