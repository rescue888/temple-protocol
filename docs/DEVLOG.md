# Development Log

Short, factual notes on how Temple Board is built and why.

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