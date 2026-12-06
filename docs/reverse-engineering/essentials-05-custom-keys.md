# Essentials 05 — Custom Keys (Issue #33)

> **Status:** Offline trace, non-transmit allowlist dispatcher, 1× native preview, and test suite complete (**OFFLINE ONLY — NOT FLASHABLE**). PTT, PWR, LOCK, VOL, SQL, MENU, BACK, and DIAL remain strictly preserved.

## 1. Verified 1.26 & 1.27 Reverse-Engineering Trace

Reproduced across official original ID-52A/E **1.26** and **1.27** via [tools/ghidra/InspectId52EssentialsBlock2.py](../../tools/ghidra/InspectId52EssentialsBlock2.py). All settings records in `0x28000`–`0x33000` are byte-identical in both releases.

### A. Existing Stock Programmable-Key Persistence (`0x0003d640`–`0x0003d720`)
Stock firmware **already** persists seven programmable external/headset key assignments in the settings RAM block automatically saved/loaded by `.icf` files (`Save Setting` / `Load Setting`):

| Stock key record | Offset (`c1`) | RAM byte (`+0x2c`) | Option table (`+0x28`) | Stock persistence |
|---|---:|---:|---|---|
| `[A] Key` (HM-75LS) | `0x2b5d0` | `0x0003d6d2` | `0xffe29f10` (29 choices) | Stock `.icf` |
| `[B] Key` (HM-75LS) | `0x2b614` | `0x0003d6d3` | `0xffe29f10` (29 choices) | Stock `.icf` |
| `[△] Key` (HM-75LS) | `0x2b658` | `0x0003d6d4` | `0xffe29f10` (29 choices) | Stock `.icf` |
| `[▽] Key` (HM-75LS) | `0x2b69c` | `0x0003d6d8` | `0xffe29f10` (29 choices) | Stock `.icf` |
| `[PLAY] Key` (Bluetooth) | `0x2f43c` | `0x0003d6d6` | `0xffe2a028` (29 choices) | Stock `.icf` |
| `[FWD] Key` (Bluetooth) | `0x2f480` | `0x0003d6d7` | `0xffe2a028` (29 choices) | Stock `.icf` |
| `[RWD] Key` (Bluetooth) | `0x2f4c4` | `0x0003d6f7` | `0xffe2a028` (29 choices) | Stock `.icf` |

### B. Lock & Front-Panel Key Behavior Records
- `Key Lock` (`0x2b7f0`, RAM `0x0003d643`, `0xffe2a158`): `Normal`, `No SQL`, `No VOL`, `ALL`.
- `PTT Lock` (`0x2b834`, RAM `0x0003d644`): `OFF`, `ON`.
- `LO/CALL Key Actions` (`0x2bc30`, RAM `0x0003d6ac`): `Standard`, `ID-51 Compatible (CS/LOW)`.
- `Screen Capture [PWR]Key` (`0x2bba8`, RAM `0x0003d70f`): `OFF`, `ON`.
- `Custom Key Beep` (`0x2f3f8`, RAM `0x0003d6d5`): `OFF`, `ON`.

## 2. Offline Prototype, Allowlist & Blockers

Implemented in [src/id52mod/custom_keys.py](../../src/id52mod/custom_keys.py), tested in [tests/test_custom_keys.py](../../tests/test_custom_keys.py), and runnable via:

```sh
python3 tools/id52_essentials.py custom-keys --key MIC_A --duration-ms 1100 --out work/preview
```

- **Protected keys & non-TX allowlist:** Strictly forbids remapping `PTT`, `PWR`, `LOCK`, `VOL`, `SQL`, `MENU`, `BACK`, `DIAL`; restricts custom actions to `stock_default`, `brightness`, `scope`, `favorites`, and `last_recording`.
- **Event state machine:** Verifies short (`< 1000 ms`) vs long (`>= 1000 ms`) press thresholds, deterministic auto-repeat (`1200 ms` start, `250 ms` interval, repeatable actions only), gesture cancellation, PTT transmit inhibit, Key Lock enforcement (`Normal`/`No SQL`/`No VOL`/`ALL` with `LOCK` unlock preserved), screen-specific availability, and stock default fallback.
- **Native integration blockers:** External/BT key slots already have stock `.icf` RAM persistence (`0x0003d6d2..0x0003d6f7`), whereas adding saved mappings for front-panel long-presses (`QUICK_LONG`, `DR_LONG`) requires locating unused checksummed settings bytes and hooking the main matrix-key scan task (gated on UI-07).
