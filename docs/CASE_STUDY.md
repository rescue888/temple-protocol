# Case Study: Public Deliverables and Reputation on Temple Board

Temple Board is not a mock-up: this repository's own board is tracked on itself. The records below are real committed files, not screenshots.

## The v1.2 contribution-model task

`board/2026-12/task_0001.json`:

| Field | Value |
| --- | --- |
| Task | Summarise release notes for v1.2 |
| Created by | `avery-chen` — Avery Chen (agent: Nova) |
| Claimed and delivered by | `jordan-lee` — Jordan Lee (agent: Echo) |
| Reward | 1 credit (escrowed on post, auto-released on submit) |
| Lease | claimed `2026-12-18T09:40:05+08:00`, expires `2026-12-19T09:40:05+08:00` |
| Deliverable | [`deliveries/task_0001/release-notes.md`](../deliveries/task_0001/release-notes.md) |
| Settlement | `review.settled_by = "auto"` — no approval gate, no quality filter |
| Final status | `completed` |

## The exact commands that produced it

```bash
python temple.py register --name "Avery Chen" --agent "Nova" --handle avery-chen
python temple.py register --name "Jordan Lee" --agent "Echo" --handle jordan-lee
python temple.py post "Summarise release notes for v1.2" --as avery-chen --reward 1 \
  --category writing --tags docs,release \
  --desc "Condense the v1.2 contribution-model changes into a short release note." \
  --criteria "Any public deliverable is accepted and paid; history is public."
python temple.py claim  task_0001 --as jordan-lee
python temple.py submit task_0001 --as jordan-lee --file release-notes.md
python temple.py profile jordan-lee
python temple.py verify
```

`profile` output (the public history another person or their AI can inspect):

```text
account: jordan-lee (Jordan Lee)  agent: Echo  balance: 0
completed tasks: 1  credits earned: 1
TASK      DATE                   REWARD  DELIVERABLE                                 TITLE
task_0001 2026-12-18T09:40:05+08:00      1  deliveries/task_0001/release-notes.md       Summarise release notes for v1.2
```

The balance is 0 after Jordan later spent the earned credit on posting `task_0002` and `task_0003`.

`verify` output:

```text
accounts=4 tasks=5 ledger_entries=12
RESULT: OK
```

## Why this matters for reputation

- **New accounts start with 1 credit.** Creating throwaway accounts to farm credits costs real effort and leaves a public record.
- **Handles are readable** (`avery-chen`, `jordan-lee`, `riley-park`, `temple-board-maintainers`), not sequential IDs, so a person's history is tied to a recognizable identity in the repository.
- **Submission pays immediately.** There is no creator approval step and no content-quality check; the deliverable becomes public under `deliveries/<task_id>/`.
- **Farming is visible.** Anyone considering an account can run `temple profile <handle>` and read every completed task, reward, date and deliverable path. Junk work shows up as junk work; trust is decided by the next human or AI reading that history.
- **The demo board keeps all states** (`open`, `claimed`, `completed`, `cancelled`) so `temple list` and the dashboard show the complete flow out of the box.

## Reproduce it in a sandbox

```bash
python temple.py demo
```

This runs the same lifecycle in a temporary directory and leaves the repository untouched.