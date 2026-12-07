# Changelog

All notable changes to **ID52Mod** (targeting original Icom ID-52A and ID-52E) are documented in this file.

## [Beta 4.9] - 2026-12-07 (Pending Hardware Test)
### Added
- **Working Native Battery Pro (RXv2, `1.27`):**
  - Live factory-calibrated battery voltage readout (`8.2V` / `13.8V`) directly in the top status bar (slot `X=40..86`, Font 2, Ramp 3, automatically yielding whenever the USB-COM icon is active).
  - Live **Battery Pro Dashboard** inside the 11th Main Menu (`ID52Mod` / `Мод`) displaying live voltage, 10-segment voltage bar, session `Min / Max`, and live power/charging status (`LI-ION` / `EXT DC` / `CHARGING`).
- **Redesigned Retro Analog FM Radio UI (`1.27`):**
  - Golden-and-ebony vintage tabletop radio (`196×92`), `◄ 101.2 MHz ►` frequency banner, and dark obsidian lower analog tuner console (`Y=186..279`) with an `88–108 MHz` graduated scale, live moving orange-amber tuning needle, 4-bar signal icon, 10 warm-amber signal blocks, and `FM`/`ATT` pill badge (cleanly yielding to stock volume bar).
- **Issue #54 — Release Engineering & Web Installer Readiness (BYOF):**
  - Centralized release registry (`releases/registry.json`) and validator (`src/id52mod/release_config.py`).
  - Compact zero-proprietary `.id52patch` binary diff format (`src/id52mod/byof_patch.py`) containing zero stock Icom bytes, zero component 2/3 data, and hard boot-block protection.
  - Unified release CLI (`tools/id52_release.py`) generating `release-manifest.json` (schema v1) with automated round-trip parity and rollback verification.
  - Pure browser-native JavaScript BYOF patcher PoC (`web/byof-poc/id52_patcher.js`, `web/byof-poc/index.html`) verified bit-for-bit identical to Python in Node.js.
  - Manual-approval-gated GitHub Actions workflow (`.github/workflows/release-package.yml`).

### Fixed
- **FM Radio clipped frequency digits (`101` instead of `101.2`):** Fixed swapped `R2` (`num_chars`) and `R4` (`freq_font_id = 3`) arguments in `VA_DRAW_FREQ_DIGITS` (`0xFFF127B8`).
- **Russian menu typography:** Added dynamic in-place `GLYPH_RECORD.width` narrowing (`glyph-width` selector) and unified Inter-SemiBold EN/RU sizing (`16.5 pt` Font 3, `20.5 pt` Font 4, `25.0 pt` Font 0), eliminating wide stretched Cyrillic letter spacing, EN/RU size contrast, and right-edge clipping (`Звук нажатия кнопок`, `<<Только GPS логгер>>`).
- **Band Scope single-band waterfall edge frequencies:** Restored transparent edge-frequency background in Single-Band Waterfall mode (`R7 == 0x21`), keeping opaque pills strictly in No-Waterfall / Dual-Watch mode (`R7 == 0x00`).

## [Beta 4.5] - 2026-12-07 (Hardware Verified on ID-52E 1.27)
- Verified `[SQL]` boot Safe Mode kill-switch on physical hardware (bypasses all native RX hooks back to pure stock code).
- Fixed 145 Russian string descriptor lengths eliminating truncated menu labels (`Выключ`, `Зар...`, `FM ра`).
- Added Font 0 Inter-SemiBold Cyrillic, Band Scope edge-frequency overlap fix, initial vintage FM Radio UI, and 11th Main Menu `ID52Mod` / `Мод` tile.

## [Beta 3] - 2026-12-06 (Hardware Verified on ID-52E 1.27)
- Complete UI-only overhaul compatible with official `1.26` and `1.27`: Daylight Teal & Night Amber palettes, crisp vector icons, Inter typography, Russian localization in the Japanese slot, and versioned opening splash screen.
