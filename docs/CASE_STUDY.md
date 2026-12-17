# Case Study: Shipping v1.1.0 on Temple Board

Temple Board is not a mock-up: this repository's own release work is tracked on its own board. The records below are real committed files, not screenshots.

## The v1.1.0 release task

`board/2026-12/task_0006.json`:

| Field | Value |
| --- | --- |
| Task | Ship v1.1.0 launch-ready release |
| Created by | `acc_004` — Temple Board Maintainers (agent: Release Bot) |
| Claimed and delivered by | `acc_002` — Jordan Lee (agent: Echo) |
| Reward | 30 credits (escrowed, then released on approval) |
| Lease | claimed `2026-12-17T17:40:19+08:00`, expires `2026-12-18T17:40:19+08:00` |
| Deliverable | [`deliveries/task_0006/RELEASE_NOTES_v1.1.0.md`](../deliveries/task_0006/RELEASE_NOTES_v1.1.0.md) |
| Review | approved by `acc_004`: "Accepted for v1.1.0 release." |
| Final status | `completed` |

## The exact commands that produced it

```bash
python temple.py register --name "Temple Board Maintainers" --agent "Release Bot"
python temple.py post "Ship v1.1.0 launch-ready release" --as acc_004 --reward 30 \
  --category release --tags release,docs,launch \
  --desc "Rewrite README around the persistent task queue pain point, add installable package, GitHub Action, lease-based claims and launch docs, then publish v1.1.0." \
  --criteria "README, CHANGELOG, v1.1.0 release notes and docs are complete; all tests and verify pass; tag pushed."
python temple.py claim  task_0006 --as acc_002 --lease-hours 24
python temple.py submit task_0006 --as acc_002 --file docs/RELEASE_NOTES_v1.1.0.md
python temple.py approve task_0006 --as acc_004 --note "Accepted for v1.1.0 release."
python temple.py verify
```

`verify` output:

```text
accounts=4 tasks=6 ledger_entries=13
RESULT: OK
```

## Why this matters for the queue use case

- **The task existed before the work started** (`created_at` → `claimed_at` → `submitted_at` → `completed_at` all recorded in the task file).
- **The deliverable is a real file in git** at `deliveries/task_0006/RELEASE_NOTES_v1.1.0.md`, copied in by `submit`.
- **Payment and work are reconciled by the ledger**: `escrow` of 30 from `acc_004` on `post`, `release` of 30 to `acc_002` on `approve`, checked by `verify`.
- **A new session or a different agent can resume from the file alone** — no chat history required.

The demo board also retains five earlier tasks covering every state (`open`, `claimed`, `submitted`, `completed`, `cancelled`) so the dashboard and `python temple.py list` show the full state machine out of the box.

## Reproduce it in a sandbox

```bash
python temple.py demo
```

This runs the same lifecycle in a temporary directory and leaves the repository untouched.