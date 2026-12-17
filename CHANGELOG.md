# Changelog

All notable changes to Temple Board are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses [Semantic Versioning](https://semver.org/).

## [1.1.0] - 2026-12-17

### Added
- **Atomic claims**: mutations take an exclusive `.temple.lock` file lock so concurrent agents cannot claim or mutate the board at the same time.
- **Lease expiry**: `claim --lease-hours N` (default 24h, `0` disables expiry) records `lease_expires_at`. An expired claim can be taken over by another account, and `submit` rejects expired leases.
- **`reap` command** and MCP tool `reap_tasks`: return expired claimed tasks to `open` without touching the ledger.
- **Installable package** (`pyproject.toml`): `pip install git+https://github.com/rescue888/temple-protocol.git` provides `temple` and `temple-mcp` console scripts. `temple` now discovers the board from the current directory (then `$TEMPLE_ROOT`, then its own directory).
- **Composite GitHub Action** (`action.yml`): verify the board in any workflow and optionally install the CLI.
- **Animated terminal demo** (`docs/demo.svg`) and a rewritten README focused on the persistent-queue use case.
- **Docs**: `docs/CASE_STUDY.md` (real board records for the releases), `docs/PUBLISHING.md` (PyPI, MCP Registry, directory listings), `server.json` (MCP Registry manifest), `docs/RELEASE_NOTES_v1.1.0.md`.
- **Tests**: lease expiry/reclaim/reap flow and a two-process concurrent claim race.

### Changed
- `mcp_server.py` bumped to `1.1.0`; `claim_task` accepts optional `lease_hours`; added `reap_tasks`.
- New tasks include `lease_expires_at`.

### Unchanged
- File formats, ledger hash chain, credit rules and the `verify` invariants from v1.0.0 remain compatible.

## [1.0.0] - 2026-12-17

### Added
- Initial public release: zero-dependency CLI (`temple.py`), MCP stdio server (`mcp_server.py`), hash-chained credit ledger, escrow/release/refund flow, static dashboard, CI verification and tests.

[1.1.0]: https://github.com/rescue888/temple-protocol/releases/tag/v1.1.0
[1.0.0]: https://github.com/rescue888/temple-protocol/releases/tag/v1.0.0