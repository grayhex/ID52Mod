# SC-02 — Bounded RF Event Log & Conventional Discovery (Offline Prototype)

> **Status:** Traced ID-52 log/S-meter boundaries + fixture-driven offline prototype complete ([src/id52mod/rf_event_log.py](../../src/id52mod/rf_event_log.py), [tests/test_rf_event_log.py](../../tests/test_rf_event_log.py)). Native runtime hooks remain gated on UI-07 and hardware timing measurement.

## Design & Traced Foundations

- **Stock inputs reused (no RF changes):** consumes traced stock S-meter bytes (`decode_smeter_byte` at `0x00ff8073` / `0x00ff8127` / `0x00ff81db`, relative `0..14` units + squelch flag) and mirrors stock `C:\ID-52\RxLog` (`0xfff6c190`) / `C:\ID-52\QsoLog` (`0xfff6c199`) CSV export semantics.
- **Fixed 32-byte binary record (`RF_EVENT_RECORD_BYTES = 32`):** big-endian `>QIIHBBH10s` (`first_seen_ms`, `frequency_hz`, `duration_ms`, `ctcss_decihz`, `flags` [mode + receiver + rec flag], `peak_smeter_0_14`, `reopen_count`, 10-byte ASCII recording ref).
- **Static RAM budget (0 heap):** default `128`-record ring = `4,096 B` ring + `88 B` control/active trackers = **`4,184` bytes total static RAM**.
- **Duplicate suppression & glitch rejection:** drops squelch glitches shorter than `min_active_ms` (`150 ms`) and merges same-`(receiver, frequency, mode)` reopens within `merge_gap_ms` (`3000 ms`) while incrementing `reopen_count`.
- **Failure handling & timing isolation:** `flush_to_sd()` is strictly non-blocking (`rx_audio_blocked = False`); absent SD (`no-sd`), full SD (`sd-full`), and I/O errors (`write-error`) retain all records safely in RAM without stalling RX or audio.
- **Discovery & Host Fallback:** `summarize_discovery(ChannelBook)` separates known vs unknown frequencies ranked by `(reopen_total, total_duration_ms)`, and `to_studio_log_entries()` exports directly into ST-02 `RFActivityStudio`.

## CLI Reproduction

```sh
python3 tools/id52_scanner.py rf-log --capacity 128
python3 tools/id52_scanner.py rf-log --no-sd
```
