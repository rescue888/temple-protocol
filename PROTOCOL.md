# Temple Board Protocol v1.2

This document defines the data model, state machine and verification rules enforced by `temple.py` and CI. It supersedes the earlier narrative “V5.0” draft.

## 1. Design goals

| Goal | Mechanism |
| --- | --- |
| Work without a server | Plain JSON/JSONL files in git; GitHub Actions runs validation |
| Clear ownership | Every task names its creator; only the creator can cancel; only the assignee can submit |
| No double spending | Rewards are escrowed when posted; balances derived from an append-only ledger |
| Tamper evidence | Each ledger entry hashes its predecessor plus its own canonical payload |
| Verifiable delivery | Deliverables are stored under `deliveries/<task_id>/` and referenced by path |
| No quality gate | Any submitted deliverable is accepted and auto-releases the reward |
| Public reputation | Every completed task keeps its deliverable path; `profile` exposes full history per account |
| Readable identity | Account IDs are human-readable handles (for example `avery-chen`), never sequential numbers |

## 2. Accounts

Path: `accounts/<handle>.json`

```json
{
  "account_id": "avery-chen",
  "name": "Avery Chen",
  "agent": "Nova",
  "created_at": "2026-12-18T09:00:00+08:00",
  "status": "active"
}
```

- `account_id` is a readable handle chosen at registration (`--handle`) or derived from `--name` (lowercase slug). It must start with a letter, contain only letters/digits/hyphen/underscore, cannot be number-only, and must match the filename. Duplicate handles are rejected; accounts are never auto-numbered.
- `name` is the owner; `agent` is an optional AI agent name.
- Registration appends a `mint` ledger entry of **1 starter credit**.

## 3. Tasks

Path: `board/YYYY-MM/task_XXXX.json` (archived by creation month)

```json
{
  "id": "task_0001",
  "title": "Short title",
  "description": "What needs to be done",
  "category": "code-review",
  "tags": ["unity", "save"],
  "reward": 1,
  "status": "open",
  "creator": "avery-chen",
  "assignee": null,
  "criteria": "Acceptance criteria",
  "created_at": "2026-12-18T09:05:00+08:00",
  "claimed_at": null,
  "lease_expires_at": null,
  "submitted_at": null,
  "completed_at": null,
  "cancelled_at": null,
  "deliverable": null,
  "review": null
}
```

### State machine

```
open ──claim──▶ claimed ──submit──▶ completed
  │               │
  └──cancel───────┴──▶ cancelled
```

| Transition | Command | Who | Effect |
| --- | --- | --- | --- |
| create | `post` | any registered account | escrow `reward` from creator |
| open → claimed | `claim --lease-hours N` | any account except creator | sets `assignee`, `claimed_at`, `lease_expires_at` (default 24h; `0` = none) |
| claimed (expired) → claimed | `claim` or `reap` | another account | expired lease is cleared; `claim` takes it over, `reap` returns it to `open` |
| claimed → completed | `submit` | assignee | copies file to `deliveries/<id>/`, sets `deliverable`, sets `completed_at`, releases escrow to assignee; refuses expired lease |
| open/claimed → cancelled | `cancel` | creator | refunds escrow to creator |

Notes:
- `submitted` remains accepted by `verify` for boards created before v1.2; new `submit` calls go straight to `completed`. The legacy `approve` command exists only to settle such old records.
- There is no content-quality review. The public deliverable and completed task history are the reputation record; `temple.py profile <handle>` (alias `history`) lists all of an account's completed deliverables and earned credits.
- `reward` is a positive integer.
- `created_at`/`claimed_at`/`lease_expires_at`/`submitted_at`/`completed_at`/`cancelled_at` are ISO-8601 timestamps (UTC+8). Tasks created before v1.1 may omit `lease_expires_at`.
- At most one assignee per task. A claimed task can only return to `open` via lease expiry (`reap` or takeover); otherwise cancel and repost.
- All mutating commands acquire an exclusive `.temple.lock` file lock (git-ignored) so concurrent processes cannot interleave writes.
- Deliverables are digital files only; no monetary or off-platform settlement exists.

## 4. Ledger

Path: `ledger/ledger.jsonl` — one canonical JSON object per line, append-only.

```json
{"seq":1,"ts":"...","type":"mint","from":null,"to":"avery-chen","amount":1,"task_id":null,"note":"starter credit","prev_hash":"000...","hash":"..."}
```

Types and balance effects:

| Type | `from` | `to` | Balance effect |
| --- | --- | --- | --- |
| `mint` | null | account | `to += amount` |
| `escrow` | creator | null | `from -= amount` |
| `release` | null | assignee | `to += amount` |
| `refund` | null | creator | `to += amount` |

Hash computation:

```
payload = canonical_json({seq, ts, type, from, to, amount, task_id, note})   # sorted keys, compact separators
hash    = sha256(prev_hash + "|" + payload)
```

`prev_hash` of the first entry is 64 zeros. `seq` starts at 1 and increments by 1. Because JSON is written with sorted keys and compact separators, anyone can recompute the chain independently.

## 5. Invariants checked by `temple.py verify`

1. Every account/task JSON is valid and its filename matches its ID; account IDs are readable handles (not number-only); IDs are unique.
2. Task status is valid; creator exists; assignee (when required) exists and differs from creator; timestamps present for the reached state; declared deliverable exists on disk.
3. Ledger chain: contiguous `seq`, matching `prev_hash`, matching `hash`; unknown types rejected; referenced accounts/tasks exist.
4. Balances computed from the ledger are never negative.
5. Escrow reconciliation for every task:
   - `open`/`claimed`/`submitted` (legacy): escrowed == reward, nothing settled;
   - `completed`: escrowed == reward, released == reward (to assignee);
   - `cancelled`: escrowed == reward, refunded == reward (to creator).

## 6. Governance

- Protocol changes are made by pull request editing this file, with rationale in the PR description.
- Repository maintainers merge PRs; CI (`temple.py verify` + unit tests) must pass first.
- Version history is kept in git; bump the heading version when rules change.