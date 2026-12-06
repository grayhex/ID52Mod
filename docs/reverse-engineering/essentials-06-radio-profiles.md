# Essentials 06 — Radio Profiles (Issue #34)

> **Status:** Offline trace, 5-preset profile editor/rollback engine, 1× native diff preview, and test suite complete (**OFFLINE ONLY — NOT FLASHABLE**). Transmit parameters, RF calibration, lock/safety controls, and memory channels are strictly protected.

## 1. Verified 1.26 & 1.27 Settings Table Trace

Reproduced across official original ID-52A/E **1.26** and **1.27** via [tools/ghidra/InspectId52EssentialsBlock2.py](../../tools/ghidra/InspectId52EssentialsBlock2.py). The 68-byte (`0x44`) settings descriptor array (`0x28000`–`0x33000`) is **100% byte-identical** in both releases.

| Category | Setting | Record offset (`c1`) | Live RAM (`+0x2c`) | Verified stock option values |
|---|---|---:|---:|---|
| Display | `Background Color` | `0x2e11c` | `0x0003d715` | `Black`, `White` |
| Display | `Backlight` | `0x2df84` | `0x0003d677` | `OFF`, `ON`, `Auto`, `Auto (DC IN:ON)` |
| Display | `Backlight Timer` | `0x2dfc8` | `0x0003d67a` | `5sec`, `10sec`, `30sec` |
| Display | `Contrast` | `0x2e160` | `0x0003d676` | `Light`, `Standard`, `Dark` |
| Display | `Busy LED` | `0x2e1a4` | `0x0003d67b` | `OFF`, `ON` |
| Display | `DV RX Backlight` | `0x2e380` | `0x0003d67c` | `OFF`, `ON` |
| Display | `Voltage (Power ON)` | `0x2e490` | `0x0003d685` | `OFF`, `ON` |
| Audio | `Key-Touch Beep` | `0x2e8d0` | `0x0003d6df` | `OFF`, `ON` |
| Audio | `Scan Stop Beep` | `0x2e99c` | `0x0003d68a` | `OFF`, `ON` |
| Audio | `Standby Beep` | `0x2e9e0` | `0x0003d6b7` | `OFF`, `ON`, `ON (to me:High Tone)`, `ON (to me:Alarm/High Tone)` |
| Audio | `Beep/Vol Level Link` | `0x2e88c` | `0x0003d688` | `OFF`, `ON` |
| Scan | `Pause Timer` | `0x2b1d4` | `0x0003d66b` | `2sec`..`20sec`, `HOLD` |
| Scan | `Resume Timer` | `0x2b218` | `0x0003d6b8` | `0sec`..`5sec`, `HOLD` |
| Scan | `Temporary Skip Timer` | `0x2b25c` | `0x0003d670` | `5min`, `10min`, `15min`, `While Scanning`, `While Powered ON` |
| Scan | `Program Skip` | `0x2b2a0` | `0x0003d672` | `OFF`, `ON` |
| Power/GPS | `Power Save` | `0x2b47c` | `0x0003d649` | `OFF`, `Auto (Short)`, `Auto (Middle)`, `Auto (Long)` |
| Power/GPS | `GPS Select` | `0x2c428` | `0x00047684` | `OFF`, `ON`, `Manual` |

All bytes in `0x0003d640`–`0x0003d720` are persisted natively by the stock `.icf` settings backup/restore workflow (`Save Setting` at `0x27678`, `Load Setting` at `0x27638`).

## 2. Named Presets, Validation, Rollback & Blockers

Implemented in [src/id52mod/radio_profiles.py](../../src/id52mod/radio_profiles.py), tested in [tests/test_radio_profiles.py](../../tests/test_radio_profiles.py), and runnable via:

```sh
python3 tools/id52_essentials.py profiles --preset Outdoor --out work/preview
```

- **Five built-in presets:** `Everyday`, `Airband`, `Travel`, `Outdoor` (Daylight / Teal `White` + `Dark` contrast), and `D-STAR` (`DV RX Backlight ON` + `Standby Beep ON (to me:High Tone)`).
- **Strict safety & rollback:** `validate_profile()` rejects any protected TX/RF/calibration/safety setting (`tx_power`, `repeater_tone`, `tone_burst`, `ptt_lock`, `busy_lockout`, `gps_auto_tx`, `rf_calibration`, `memories`), unknown keys, or out-of-range values. `apply_profile()` and `rollback_profile()` are deterministic and leave all unrelated keys byte/value-identical.
- **Native integration blockers:** Triggering side-effecting apply hooks (e.g., LCD theme/contrast refresh on `0x0003d715` / `0x0003d676` and EEPROM/NV commit) rather than raw RAM writes requires tracing each setting's post-write callback before native runtime integration (UI-07). Full independent configuration banks remain intentionally deferred.
