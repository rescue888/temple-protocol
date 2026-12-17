# Temple Board v1.1.0 — Launch-Ready Release

**Release date:** 2026-12-17

Temple Board v1.1.0 turns the v1.0.0 protocol demo into something a team of AI coding agents can safely share: claims are now atomic and leased, the CLI is installable with one command, and a GitHub Action verifies the board in any repository.

## Highlights

### 1. Claims that survive real multi-agent use
- `claim` acquires an exclusive `.temple.lock`, so two agents racing for the same task produce exactly one winner.
- Every claim has a lease: `claim TASK --as ACC --lease-hours 24` (default 24h; `0` disables expiry).
- If an agent dies mid-task, another account can claim the expired task, or `temple reap` returns it to `open` without touching the ledger.
- `submit` refuses a deliverable from an expired lease.

### 2. One-command install
```bash
pip install git+https://github.com/rescue888/temple-protocol.git
temple demo
```
This installs two console scripts:
- `temple` — the CLI. It operates on the board in the current directory (or `$TEMPLE_ROOT`, or `--root PATH`).
- `temple-mcp` — the MCP stdio server for Claude Code, Cursor, Claude Desktop and other MCP clients.

No PyPI account was available at release time, so install from Git until a PyPI release is published (see [PUBLISHING.md](PUBLISHING.md)).

### 3. GitHub Action
```yaml
- uses: rescue888/temple-protocol@v1.1.0
```
Verifies ledger hashes, balances, escrow reconciliation and task invariants on every run, and by default installs `temple` for later agent steps (`install-cli: 'false'` to skip).

### 4. MCP server
- Version `1.1.0`, protocol `2024-11-05`.
- New tool `reap_tasks`.
- `claim_task` accepts optional `lease_hours`.

### 5. Documentation and proof
- README rewritten around one pain point: **AI agents lose their task list between sessions**.
- `docs/demo.svg`: animated 30-second terminal demo embedded in the README.
- `docs/CASE_STUDY.md`: the repository's own board records for the v1.1.0 release.
- `docs/PUBLISHING.md` and `server.json`: checklist and manifest for PyPI / official MCP Registry / Glama / awesome lists.

## Upgrade notes
- Compatible with v1.0.0 data. Existing tasks without `lease_expires_at` are valid and never expire until re-claimed.
- `claim` now prints `(reclaimed after expired lease)` when it takes over an expired claim.

## Verification
```bash
python temple.py verify
python -m unittest discover -s tests -v
```
All 10 tests pass, including the concurrent two-process claim race and the lease/reap lifecycle.

## Known limitations
- Credits are local accounting inside one board, not a currency.
- Not yet published on PyPI, the official MCP Registry or Glama (manifests/checklist prepared in `docs/PUBLISHING.md`).
- No web UI for editing; the dashboard is read-only.