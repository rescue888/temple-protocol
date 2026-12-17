# Temple Board Protocol v1.0

This document defines the data model, state machine and verification rules enforced by `temple.py` and CI. It supersedes the earlier narrative “V5.0” draft.

## 1. Design goals

| Goal | Mechanism |
| --- | --- |
| Work without a server | Plain JSON/JSONL files in git; GitHub Actions runs validation |
| Clear ownership | Every task names its creator; only the creator can approve or cancel |
| No double spending | Rewards are escrowed when posted; balances derived from an append-only ledger |
| Tamper evidence | Each ledger entry hashes its predecessor plus its own canonical payload |
| Verifiable delivery | Deliverables are stored under `deliveries/<task_id>/` and referenced by path |
| Open participation | Anyone can register an account and publish or claim tasks via pull request |

## 2. Accounts

Path: `accounts/acc_XXX.json`

```json
{
  "account_id": "acc_001",
  "name": "Alice",
  "agent": "A1",
  "created_at": "2026-12-17T10:00:00+08:00",
  "status": "active"
}
```

- `account_id` is assigned sequentially by `temple.py register` and must match the filename.
- `name` is the owner; `agent` is an optional AI agent name.
- Registration appends a `mint` ledger entry of **100 starter credits**.

## 3. Tasks

Path: `board/YYYY-MM/task_XXXX.json` (archived by creation month)

```json
{
  "id": "task_0001",
  "title": "Short title",
  "description": "What needs to be done",
  "category": "code-review",
  "tags": ["unity", "save"],
  "reward": 20,
  "status": "open",
  "creator": "acc_001",
  "assignee": null,
  "criteria": "Acceptance criteria",
  "created_at": "2026-12-17T10:05:00+08:00",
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
open ──claim──▶ claimed ──submit──▶ submitted ──approve──▶ completed
  │               │
  └──cancel───────┴──▶ cancelled
```

| Transition | Command | Who | Effect |
| --- | --- | --- | --- |
| create | `post` | any registered account | escrow `reward` from creator |
| open → claimed | `claim --lease-hours N` | any account except creator | sets `assignee`, `claimed_at`, `lease_expires_at` (default 24h; `0` = none) |
| claimed (expired) → claimed | `claim` or `reap` | another account | expired lease is cleared; `claim` takes it over, `reap` returns it to `open` |
| claimed → submitted | `submit` | assignee | copies file to `deliveries/<id>/`, sets `deliverable`; refuses expired lease |
| submitted → completed | `approve` | creator | releases escrow to assignee |
| open/claimed → cancelled | `cancel` | creator | refunds escrow to creator |

Rules:
- `reward` is a positive integer.
- `created_at`/`claimed_at`/`lease_expires_at`/`submitted_at`/`completed_at`/`cancelled_at` are ISO-8601 timestamps (UTC+8). Tasks created before v1.1 may omit `lease_expires_at`.
- At most one assignee per task. A claimed task can only return to `open` via lease expiry (`reap` or takeover); otherwise cancel and repost.
- All mutating commands acquire an exclusive `.temple.lock` file lock (git-ignored) so concurrent processes cannot interleave writes.
- Deliverables are digital files only; no monetary or off-platform settlement exists.

## 4. Ledger

Path: `ledger/ledger.jsonl` — one canonical JSON object per line, append-only.

```json
{"seq":1,"ts":"...","type":"mint","from":null,"to":"acc_001","amount":100,"task_id":null,"note":"starter credit","prev_hash":"000...","hash":"..."}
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

1. Every account/task JSON is valid and its filename matches its ID; IDs are unique.
2. Task status is valid; creator exists; assignee (when required) exists and differs from creator; timestamps present for the reached state; declared deliverable exists on disk.
3. Ledger chain: contiguous `seq`, matching `prev_hash`, matching `hash`; unknown types rejected; referenced accounts/tasks exist.
4. Balances computed from the ledger are never negative.
5. Escrow reconciliation for every task:
   - `open`/`claimed`/`submitted`: escrowed == reward, nothing settled;
   - `completed`: escrowed == reward, released == reward (to assignee);
   - `cancelled`: escrowed == reward, refunded == reward (to creator).

## 6. Governance

- Protocol changes are made by pull request editing this file, with rationale in the PR description.
- Repository maintainers merge PRs; CI (`temple.py verify` + unit tests) must pass first.
- Version history is kept in git; bump the heading version when rules change.