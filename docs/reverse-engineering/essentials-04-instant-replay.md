# Essentials 04 — Instant Replay Lite (Issue #32)

> **Status:** Offline trace, read-only completed-recording replay prototype, 1× native preview, and test suite complete (**OFFLINE ONLY — NOT FLASHABLE**). Reuses the stock WAV playback path rather than a rolling audio buffer.

## 1. Verified 1.26 & 1.27 Reverse-Engineering Trace

Reproduced across official original ID-52A/E **1.26** (`52E126.dat`, SHA-256 `34be0c4eeb755e3c42dc4822c1b94e566327359fe30a4704f353075ee19dc8f2`) and **1.27** (`52E127.dat`, SHA-256 `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce`) via [tools/ghidra/InspectId52EssentialsBlock2.py](../../tools/ghidra/InspectId52EssentialsBlock2.py) (`+8` byte code shift in 1.26; data strings and settings records are byte-identical).

- **FATFS Voice Recorder Paths (`component1.bin`):**
  - `0x647f8` / `0x64850`: `C:\ID-52\VoiceRec` (code callers `0xfff6ca73`, `0xfff71007`, `0xfff71a43`, `0xfff72654`, `0xfff72c56`)
  - `0x647e4`: `.wav` (code caller `0xfff6c816`)
  - `0x264d8` (`Voice Recorder`), `0x26478` / `0x26538` / `0x1dcfc` (`Play Files`), `0x2c208` (`File Split`, RAM `0x0003d6a4`), `0x2dbcc` (`RX Record (RPT)`, RAM `0x0003d6ef`).
- **Live Voice Player Transport UI (`0xfff297d9`–`0xfff29846`, RAM `0x00ff8000`):**
  - `0x00ff803c` (`u32`): current playback position.
  - `0x00ff8040` (`u32`): total recording duration.
  - `0x00ff8044` (`u8`): valid-file flag.
  - `0x00ff8046` (`u8`): playback-active flag (`0` clears progress bar at `0xffe159a8 + 0x37a0` via `0xfff11b81`).
  - Transport icon roles: `408` (`0x198`, play), `409` (`0x199`, pause), `410`, `411` (`ui03-chrome.md`).

## 2. Offline Prototype, Safety Guards & Blockers

Implemented in [src/id52mod/instant_replay.py](../../src/id52mod/instant_replay.py), tested in [tests/test_instant_replay.py](../../tests/test_instant_replay.py), and runnable via:

```sh
python3 tools/id52_essentials.py instant-replay --out work/preview
```

- **Read-only index selection:** Picks the newest completed `.wav` (`completed == True`, `size_bytes >= 44`, `duration_ms > 0`) without altering, renaming, or deleting any file on microSD.
- **Verified edge cases:**
  - Missing SD card -> clear empty state (`no-sd`), returns to `previous_screen`.
  - Full SD card with completed recordings -> read-only playback remains allowed with `SD RO` advisory.
  - No completed recordings (empty, only in-progress, or corrupt `< 44 B` stub) -> clear `empty` state and clean return.
  - Active recording -> strictly refuses interruption (`conflict-recording`).
  - Active playback -> returns `conflict-playback` without double-opening the player.
  - Live receive active -> yields/pauses playback (`paused-for-rx`) so live RX is never blocked.
- **Native integration blockers:** Triggering the stock `Play Files` player entry with a pre-selected newest filename (bypassing manual folder browsing) requires tracing the FATFS directory enumeration cache and screen-stack return handle on hardware under UI-07.
