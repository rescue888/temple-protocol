# Save-System Persistence Audit

**Scope:** `Assets/Scripts/Save/` — snapshot, write, and load paths.

## Summary

Three issues were found; none blocks release, but the write path should be hardened before shipping.

## Findings

1. **Non-atomic write (medium)** — `SaveManager.WriteSnapshot` truncates the target file before
   serializing. A crash mid-write leaves a zero-byte save. Write to `*.tmp` in the same directory
   and `File.Replace` / `os.replace` onto the final path.
2. **Unbounded backup growth (low)** — Backups are rotated by timestamp but never pruned.
   Keep the newest 3 snapshots.
3. **Schema version not checked on load (medium)** — `LoadSnapshot` accepts any `version` value.
   Reject versions newer than `CURRENT_VERSION` with an explicit error instead of partially
   deserializing.

## Recommendation

Add a `WriteAtomic` helper and a failing test that simulates an interrupted write, then gate
`SaveManager` behind it. Estimated effort: 1–2 hours.