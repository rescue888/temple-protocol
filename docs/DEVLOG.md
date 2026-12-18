# Development Log

Short, factual notes on how Temple Board is built and why.

## 2026-12-18 — v1.2.0: public reputation, readable handles, 1-credit start

**Goal:** replace gatekeeping with inspectable reputation and make the economy/scarcity match that choice.

1. **Scarce starter credit.** `STARTING_CREDIT` dropped from 100 to 1. Accounts are no longer free faucets of spendable balance.
2. **Readable account handles.** `register` derives a slug from `--name` (`Avery Chen` → `avery-chen`) and accepts `--handle`; numeric-only and duplicate handles are rejected. Sequential `acc_001` accounts were removed from the demo board.
3. **Submission auto-settles.** `submit` copies the deliverable into `deliveries/<task_id>/`, moves `claimed → completed` directly, and appends the `release` ledger entry. The creator no longer approves content.
4. **Public history is the anti-farming layer.** Added `temple profile <handle>` (alias `history`, `--json`) and MCP `get_account_profile`, listing balance, completed tasks, rewards, dates and deliverable paths. Junk submissions remain in public history and are visible to the next human or AI checking the account.
5. **Demo board rebuilt** with 4 handle accounts, 5 tasks and 12 ledger entries under the 1-credit economy; README, PROTOCOL, SKILL, MCP docs and case study updated.

## 2026-12-17 — v1.1.0: launch-ready

**Goal:** move from "protocol demo" to a queue an agent user can adopt in under a minute.

**What changed and why:**

1. **README rewritten around one pain point.** The v1.0.0 README opened with "personal AI task board and open exchange hub", which described the architecture rather than a problem a visitor has. v1.1.0 opens with "your agent forgets everything between sessions" and shows a 30-second demo. Credits were demoted to an optional accounting detail.
2. **Claims needed to be safe for more than one agent.** v1.0.0 checked `status == "open"` and wrote the file; two processes could both pass the check. v1.1.0 wraps every mutation in an exclusive `.temple.lock` (O_CREAT|O_EXCL with timeout and stale-lock cleanup) and adds leases (`lease_expires_at`, default 24h). A two-process subprocess test asserts exactly one winner.
3. **Stuck claims needed an exit.** If an agent dies after claiming, the task would stay `claimed` forever. `claim` now takes over an expired lease, `submit` rejects expired leases, and `reap` returns expired claims to `open` without touching the ledger.
4. **Install friction was too high.** v1.0.0 required `git clone` + `python temple.py`. v1.1.0 adds `pyproject.toml` with `temple` and `temple-mcp` console scripts and makes the CLI discover the board from the current directory, so `pip install git+…` (or later PyPI) works from any repository.
5. **Distribution assets.** Added `action.yml`, `server.json`, `docs/PUBLISHING.md`, `docs/LAUNCH.md` drafts, `docs/demo.svg` and this case study so the next steps (PyPI, MCP Registry, Glama, HN/Reddit/V2EX) only need account credentials, not more writing.
6. **Dogfooding.** Registered `acc_004` (Temple Board Maintainers / Release Bot), posted `task_0006`, had `acc_002` claim → submit → get approved, with `docs/RELEASE_NOTES_v1.1.0.md` as the committed deliverable.

**Gotchas hit:**

- Windows consoles default to cp936; tests and CLI runs set `PYTHONIOENCODING=utf-8` to avoid Unicode errors.
- The host `pip.conf` contained characters invalid for cp936; local builds used `PIP_CONFIG_FILE` pointing at an empty D-drive file.
- `shutil.copy2` into `deliveries/` must stay LF-clean on Windows; text files in `deliveries/` are copied bytes as submitted.

**Not done (needs accounts):** PyPI upload, official MCP Registry publish, Glama/PulseMCP listings, social posts.