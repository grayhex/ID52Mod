# SC-03 — Smart Scan & Quick Groups (Offline Prototype)

> **Status:** Traced stock ID-52 scan settings/handlers + fixture-driven offline prototype & 1× previews complete ([src/id52mod/smart_scan.py](../../src/id52mod/smart_scan.py), [tests/test_smart_scan.py](../../tests/test_smart_scan.py)). Native runtime integration and dynamic SD-backed active sets remain gated on UI-07 and memory/storage ownership verification.

## Design Around Stock ID-52 Primitives

Rather than duplicating stock ID-52 scanning or copying IC-R15 code, `SmartScanController` wraps the traced stock settings from [SC-01](sc01-donor-comparison.md):
- **Stock timers preserved verbatim:** `Pause Timer` (`0x0003d66b`: `2sec..20sec`, `HOLD`), `Resume Timer` (`0x0003d6b8`: `0sec..5sec`, `HOLD`), `Temporary Skip Timer` (`0x0003d670`: `5min`, `10min`, `15min`, `While Scanning`, `While Powered ON`).
- **Named Quick Groups (clean-room evolution of IC-R15 Group Link 1/2/3 & Favorite Mode):** built-in presets `link-1-local` (`groups 00, 02`), `link-2-airband` (`group 01` + validated `118.0–136.975 MHz AM 8.33 kHz` edge), and `link-3-favorites` (`favorites_only=True`).
- **Quick toggles & non-persistent temporary avoids:** `toggle_group()`, `toggle_favorites_only()`, `set_hold_resume()`, and `add_temp_avoid()` with automatic TTL expiry (`expire_temp_avoids()`) and session clear (`end_scan_session()` for `While Scanning`).
- **Determinism & safety invariants:** every channel and Program Scan Edge is validated against stock ID-52A/E receive bands (`76–108` / `108–174` / `225–479 MHz`), modes, and steps; unsupported channels are deterministically excluded with reasons; `priority_watch_preserved = True`; `sd_backed_active_sets_enabled = False`.

## CLI Reproduction & 1× Previews

```sh
python3 tools/id52_scanner.py smart-scan --preset link-1-local --out work/scanner-verify
```
