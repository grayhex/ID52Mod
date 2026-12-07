# Changelog

All notable changes to **ID52Mod** (targeting original Icom ID-52A and ID-52E) are documented in this file.

## [Beta 5] - 2026-12-07 (Beta 5 Final — Bank `1.89` / `3.40`)
### Added
- **Scrollable 11-item Main Menu List & Scalable 9-item `ID52Mod` Essentials List (Daylight/Night × EN/RU):**
  - Replaced the fixed 2×2 card hub with a scalable 9-item scrollable list (`Theme`, `Main Menu`, `Quick Theme`, `Battery Pro`, `S-Meter Pro`, `FM Radio Pro`, `Scope & UI`, `Profiles`, `About & Safe`) featuring `24×24` vector icons, live right-side value badges, and inline 1-tap toggles.
  - Added a procedural 11-item **Scrollable Main Menu List** (6 visible rows with `28×28` vector icons, native Teal/Amber row strips, `01/11` counter, and proportional scrollbar) toggleable live between **List** and classic **3×3 Grid**.
- **1-Tap `[QUICK]` Menu Theme Switch (`QM[1]` VFO/MR & `QM[2]` DR):**
  - Injects dynamic `<<Theme: Daylight>>` / `<<Theme: Night>>` (`<<Тема: Светлая>>` / `<<Тема: Темная>>`) at the top of `[QUICK]` (hooks `0xFFE945E5`, `0xFFE947A8`, `0xFFE92BD3`, `0xFFF2A0D3`), flipping `0x0003D686` and triggering immediate full redraw (toggleable ON/OFF in `ID52Mod`, hidden in `[SQL]` Safe Mode).
- **Radio Profiles (`sub_page == 5`) & About/Safe Mode (`sub_page == 6`):**
  - Four 1-tap non-TX presets (`Daylight Field`, `Night Stealth`, `Bench Monitor`, `Classic Minimal`) + session RX Hit Counter (`MOD_OFF_SM_RX_HITS`) tracked by S-Meter Pro.
- **Battery Pro, S-Meter Pro & Scope Controls:**
  - Status-bar voltage `ON`/`OFF` + `LIVE` / `10 SEC` / `1 MIN` cadence + Reset Min/Max; independent VFO A/B S-Meter peak-hold (`0xFFF1B718` & `0xFFF1B738`) with `1 SEC` / `3 SEC` / `HOLD` decay, lossless 16-bit live signature (`MOD_OFF_SM_LIVE_SIG = 0x28`), and RX hit counter; live Daylight Waterfall & Dual-Watch edge-pill toggles.
- **User-Facing Documentation:**
  - Rewrote `README.md` (English) and added `README.ru.md` (Russian) with zero-proprietary showcase screenshots in `docs/media/`.

### Fixed
- **Unified single `"Language"` / `"Язык"` menu item:** Hooked `0xFFE7606D` (`fn_lang_hide_disp`) to hide the redundant `Display Language` (`0xd1`) row in `SET -> Display` and hooked `0xFFE7738A` (`fn_lang_eff_sync`) to sync `0x0003D683` with `0x0003D684` in 1 click (renamed `システム言語` -> `Язык`).
- **Japanese symbols on `MR/MW` Hold & hieroglyphs in Channel Name input:** Redirected all 17 verified code-immediate `MOV.L #0xFFE53xxx, Rn` Japanese strings (`(グループなし)`, `メモリー`, `グループ`, `移動先`, `-- ネームなし --`, `ラジオ グループ`, `グループ一覧`, `<<最後に移動>>`, etc.) to Russian Shift-JIS strings, and hooked `0xFFEA36CA` (`fn_editor_force_en`) so Channel Name editing opens cleanly in English `ABC / abc / 123 / !"#` (zero Japanese Kana/Kanji).
- **FM Radio Mode vs FM Radio ON (hardware verified on ID-52E!):** Left `FM Radio ON` (`0xFFF14B34`) 100% stock and hooked `FM Radio Mode` directly in `0xFFF1CC79` at `0xFFF1CD23` (`0x10[0x00FF8000] == 3`, Scope `0x274 == 0`), with light Daylight `#eef3f2` console and exact-Hz (`DIVU #100000`) interactive RED moving needle (`88–108` & `76–108 MHz`).

## [Beta 4.9] - 2026-12-07 (Hardware Verified on ID-52E 1.27)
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
