# ID52Mod

> **UI modernization, reverse-engineering & native RX firmware toolkit for the original Icom ID-52A / ID-52E (not PLUS)** — verified on official firmware **1.26** and **1.27** (UI-only builds), with **Beta 4/4.5 native RX execution & `[SQL]` Safe Mode confirmed on physical ID-52A/E hardware (2026-12-07)** and **Beta 4.9 (`1.27`)** delivering working native **Battery Pro**, the **retro analog FM Radio UI** with live `88–108 MHz` tuning needle, **proportional Russian menu typography**, mode-aware Band Scope edge frequencies, and the **Issue #54 BYOF release pipeline** (`.id52patch` + browser JS PoC). Remaining Essentials QOL items stay offline prototypes — see [Essentials Status](docs/essentials-status.md).

![Firmware 1.26 & 1.27](https://img.shields.io/badge/firmware-ID--52A%2FE%201.26%20%26%201.27-0d7a7a?style=flat-square)
![Coverage 507/842](https://img.shields.io/badge/UI%20rasters-507%20%2F%20842%20(60.2%25)-f5a623?style=flat-square)
![Typography Inter 4.1](https://img.shields.io/badge/typography-Inter%204.1%20(Fonts%200%2C%202--4%20%2B%20Freq)-1c1f24?style=flat-square)
![Russian 1,305 UI strings + EN/RU selector](https://img.shields.io/badge/Russian%20UI-1%2C305%20strings%20(0%20JP%20left)-2468b2?style=flat-square)
![Regression Audit Pass](https://img.shields.io/badge/UI--06%20audit-10%2F10%20WCAG%20%2B%201x%20PASS-2b7a4b?style=flat-square)
![Status Beta 4.9 Local DAT — 1.27 Native Battery Pro + FM UI + BYOF](https://img.shields.io/badge/beta%204.9-1.27%20Battery%20Pro%20%2B%20FM%20UI%20%2B%20BYOF-0d7a7a?style=flat-square)

ID52Mod unpacks official firmware archives, builds deterministic, byte-exact reversible patches for verified decoded UI resources, and renders 1× (`320 × 280`) before/after proofs across both native themes (**Daylight / Teal** and **Night / Amber**) and both display branches (**English** and **Russian**).

---

## Current Functionality & Graphics Status (Beta 4.9 · 2026-12-07)

| Area | Status | What is included right now |
|---|---|---|
| **Working Native Battery Pro** | **New in Beta 4.9 (`1.27` native)** | Live factory-calibrated voltage (`0xFFEC793B` + `0xFFEC8865`) rendered in the top status bar (`(40, 3, 86, 20)`, Font 2, Ramp 3, yielding to USB-COM) + live **Battery Pro Dashboard** inside the 11th Main Menu (`ID52Mod` / `Мод`) with 10-segment bar, session Min/Max, and live power/charging status. |
| **Retro Analog FM Radio UI** | **Upgraded in Beta 4.9 (`1.27` native)** | Hook at `0xFFF14B34` renders `FM РАДИО`/`FM RADIO` pill, golden-ebony vintage radio (`196×92`), fixed full-width `◄ 101.2 MHz ►` (`R2=cnt, R4=3`), and a dark obsidian lower console with an `88–108 MHz` scale, live moving orange-amber tuning needle, 4-bar signal icon, 10 amber signal blocks, and `FM`/`ATT` pill (yielding cleanly to the stock Volume bar). |
| **Boot `[SQL]` Safe Mode Kill-Switch** | **Beta 4.5 HW Confirmed** | Holding physical side **`[SQL]`** at power-on (`0x0004BE1E` bit 0) or pressing `[SQL]` (`key_code 0x01`) as the first key latches `safe_mode = 1`, bypassing 100% of custom native hooks back to pure stock code. |
| **Proportional Russian Typography & Localization** | **Upgraded in Beta 4.9** | **1,305 unique Russian strings** (**145** unclipped descriptors verified on hardware) + **dynamic `GLYPH_RECORD.width` narrowing** with unified Inter-SemiBold EN/RU sizing (`16.5 pt` Font 3, `20.5 pt` Font 4, `25.0 pt` Font 0) — tight natural Cyrillic kerning matching English baseline and height with zero clipping. |
| **Daylight Band Scope & Mode-Aware Edge Freqs** | **Refined in Beta 4.9 (`1.27` native)** | Light Daylight waterfall backdrop (`0xFFF0B8CB`) + transparent edge frequencies restored in Single-Band Waterfall mode (`R7 == 0x21`), keeping opaque paper pills strictly in No-Waterfall / Dual-Watch mode (`R7 == 0x00`). |
| **BYOF Release Pipeline & Browser JS PoC ([#54](https://github.com/grayhex/ID52Mod/issues/54))** | **New in Beta 4.9** | Centralized [`releases/registry.json`](releases/registry.json), compact zero-proprietary `.id52patch` (~478 KiB), unified [`tools/id52_release.py`](tools/id52_release.py) + `release-manifest.json`, zero-dependency browser JS patcher PoC ([`web/byof-poc/`](web/byof-poc/)) verified bit-for-bit identical in 0.47 s, and manual-approval CI workflow. See [Release Engineering](docs/release-engineering.md). |
| **Dual Themes & 3×3 Main Menu + 11th Tile** | **Beta 3/4 HW Confirmed** | Native `White` -> Daylight / Teal & `Black` -> Night / Amber, **507/842** UI rasters, coherent selected list rows ([#48](https://github.com/grayhex/ID52Mod/issues/48)), and glossy 3D 11th Main Menu tile (`ID52Mod` / `Мод`). |
| **Companion Tools (`ST-01`–`ST-07`) & Virtual Lab** | **Host-side Ready** | Offline SD log/CSV/GPS/WAV parsers, ID52 Studio RF Activity Center, ChannelBook & GPS planner, AF Scope/CTCSS audio analyzer, read-only CI-V telemetry poller, and loopback ID52 Virtual Lab browser harness. |
| **Other Essentials (`#29, #31–#34`) & Scanner Pro** | **Offline Prototypes** | Quick Menu Pro, S-Meter Pro, Instant Replay Lite, Custom Keys, Radio Profiles, RF Event Log, and Smart Scan are queued for Beta 5+. See [docs/essentials-status.md](docs/essentials-status.md). |

---

## Visual showcase

### Offline Card-Layout Study & Native 3×3 Main Menu (Daylight / Teal & Night / Amber)

![Offline card-layout operating study and compiled native 3x3 main menu in Daylight / Teal and Night / Amber](docs/media/current-ui.svg)

> *Top panels show the separate **offline card-panel visual study** (`reference-*.png`); actual native firmware Dual Watch renders on a flat white/black canvas with a 1-px horizontal divider (`Y=184` for A MAIN, `Y=119` for B MAIN — exported in the 10-state 1× native galleries). Bottom panels show the compiled native 3×3 Main Menu tiles.*

### Native `320 × 280` Operating Screens & Russian Settings (`SET`)

![ID52Mod native 320x280 Band Scope, D-STAR DR, Memory, and Russian Settings menu](docs/media/screens-showcase.svg)

> *In Beta 2 (`52E127B2.dat`, Issue #48), Settings (`SET`) and option-list selected rows use one coherent full-height gradient across the row strip, selected icon, `Ramp 12` text, and filled triangle chevron (`▶`) in both Daylight / Teal (`#0d7a7a`) and Night / Amber (`#ee9e1f`).*

### Band Scope, Active Scan & Separate SC-06 Concept Study (UI-05)

![ID52Mod UI-05 Band Scope with waterfall, no-waterfall scope, active Scan with SKIP and MUTE, and separate SC-06 concept study](docs/media/scope-scan-showcase.svg)

### ID52 Virtual Lab, Companion Scanner Tools & Native RX Verifier (`P0` / `ST-01`–`ST-07` / `SC-01`–`SC-03`)

![ID52Mod Virtual Lab simulation harness, Smart Scan Quick Groups, Companion Studio, Audio Tools, and Renesas RX Big-Endian verifier](docs/media/virtual-lab-and-companion-showcase.svg)

> *The vector illustrations above reflect the compiled Daylight / Teal and Night / Amber palettes, icons, and traced native layout geometry without distributing proprietary firmware pixels. The bottom-right SC-06 panel is explicitly marked as an offline concept study with no native runtime data bindings. Running the local Builder on your own verified 1.26 or 1.27 archive exports a 1× pixel-exact RGB565 **10-state release gallery** (`state-gallery.html` & `state-gallery-bank-*.png` covering Single VFO, Dual Watch A MAIN `Y=184`, Dual Watch B MAIN `Y=119` + `TSQL`, Memory, D-STAR DR, 31-bin & 41-bin Band Scope + WF, No-WF Scope, Active Scan, and Low Battery + Active REC + No GPS), the main menu, status strip, settings icons, UI-05 scope/scan assets, all 97 Russian titles, and an automated `regression-report.json`.*

---

## Current UI coverage (`3,677` reversible edits — Beta 3 UI-only)

| Surface | Verified patch coverage |
|---|---|
| **Dual Native Themes** | **Daylight / Teal** (via native **White** background) and **Night / Amber** (via native **Black** background) with **23** harmonized RGB565 text ramps (including `#1d2930` / `#f5a615` `Ramp 0`, unselected `Ramp 10`, and selected-row `Ramps 5, 6, 7, 12, 13, 21, 27` across both themes) and **14** verified S-meter & Band Scope palette color words. |
| **Typography Scope (`Inter 4.1`)** | **Inter 4.1 SemiBold** replaces **414** baseline-locked 4-bpp glyphs in **Fonts 2 (`18 px` ASCII), 3 (`21 px` ASCII + Russian), and 4 (`27 px` ASCII + Russian)**, plus **77** Inter frequency masks across all 7 native readout sizes. Native screens calling **Font 0** (`34 px` gray2 Memory/DR channel names, already has full Cyrillic) or **Font 1** (`14 px` DR `FROM` frequency) continue using the stock firmware bitmaps. |
| **Main Menu & Settings** | All **120** main-menu tiles (10 rich multi-gradient tactile 3D vector icons including custom `Память`, inner-glow 2 px selected borders, English & Russian Inter labels) and all **106** Settings (`SET`) list icons, checkboxes, and header folder with seamless full-height selected-row styling across icon, `1×37` row strip, `Ramp 12` text, and filled triangle chevron (`▶`) in both themes. |
| **Operating, Splash, DR & Media** | Opening Picture splash logo (`img 414` with dynamic `<release> mod by grayhex <beta>` banner), all **38** status-strip states, **50** operating pill/outlined mode/`144`/`430`/`MUTE`/`A⚡` badges, **64** D-STAR / DR `TO` & `FROM` widgets, **12** voice recording/playback icons, **8** speaker `ON`/`MUTE` icons, **8** channel-detail compact badges, **6** list right-indicators, **6** softkey caps (`QUICK`/`PTT`/`ENT`), **4** FM Radio headers (`FM RADIO` / `FM РАДИО`), and S-meter colors. |
| **Band Scope & Scan** | Contrast-audited `scope.grid`, `scope.center`, `scope.signal` (deep teal `#0b5e65` Day / golden amber `#f5ad1e` Night), `scope.sweep` (coral `#df6442` Day / luminous gold `#fff0a8` Night), and `scope.border`; color-keyed UP/LEFT/RIGHT tuning arrows (`0xf81f` preserved); outlined `[F]` FIX & `[S]` Scroll badges; separate obsidian-plum-gold / teal-coral 256-entry waterfalls; 31-bin & 41-bin scope proofs; and Ramp 2 `SKIP`/`PSKIP` + blinking-decimal Scan proofs. |
| **Complete Russian Localization & Selector** | **1,305 unique Russian strings** (**2,636** redirected data pointers -> verified pure-`0xFF` flash pool `0x190000`, `34.2 KiB`, **0** untranslated Japanese UI strings left) using clear, unambiguous Russian radio terminology (no cramped 5-byte abbreviations), plus the isolated `English / Russian` (`English / Русский`) option table at `0x18fe00` for **System Language** & **Display Language** (keeping **SPEECH Language** `English / Japanese` untouched). Activate via `SET -> Display -> System Language -> Russian`, then `SET -> Display -> Display Language -> Russian` (immediate redraw, no reboot). |
| **Inventory & Integrity** | **507 / 842** native rasters (**60.2%**), **0** partially patched duplicates, **0** half-patched theme pairs, **0** collapsed distinct stock pairs, **10/10** UI-06 regression checks (`selected_row_coherence` & cross-edit pointer-target validation included), zero executable instructions modified, and byte-exact reversal + forward/rollback radio simulation verified on **1.26** and **1.27**. |
| **Essentials & Scanner Pro** | All six Essentials (`#29–#34`) and Scanner Pro (`SC-01`–`SC-03`) are **offline prototypes only** — not yet integrated into native radio menus. See the honest status matrix & Phase 1 native Battery Pro plan in [docs/essentials-status.md](docs/essentials-status.md). |

---

## Quick start — Local Builder (CLI & Browser UI)

The [Builder guide](docs/builder.md) includes one-step Windows 11 setup (`builder.cmd`), a loopback web UI (`127.0.0.1`), and a portable Python CLI for Windows, macOS, and Linux. Supply your own official original ID-52A/E 1.26 or 1.27 ZIP/DAT and the pinned Inter 4.1 `Inter-SemiBold.otf`:

```sh
# 1. Verify Python dependencies, native Cairo, and pinned Inter / SVG assets
python3 tools/id52_builder.py doctor --font /path/to/Inter-SemiBold.otf

# 2. Build, verify reproducibility + byte-exact reverse, and render 1× before/after proofs
python3 tools/id52_builder.py build /path/to/52E127.zip \
  --font /path/to/Inter-SemiBold.otf --out work/build-127

# 3. Run standalone UI-06 regression, RGB565 contrast & clipping audit
python3 tools/id52_ui.py audit work/build-127/original/component1.bin \
  work/build-127/original/component4.bin work/build-127/patch.json

# 4. Or launch the local loopback browser UI (Windows users can double-click builder.cmd)
python3 tools/id52_builder.py serve --output-root work/builder

# 5. Launch the offline ID52 Virtual Lab simulation harness (all 6 Essentials + Smart Scan)
python3 tools/id52_virtual_lab.py serve --port 8766 --font /path/to/Inter-SemiBold.otf

# 6. Run Companion Scanner Tools (ST-01..ST-07), Studio Live (read-only CI-V), or Scanner Pro prototypes (SC-01..SC-03)
python3 tools/id52_companion.py studio --synthetic --out work/companion/studio
python3 tools/id52_studio_live.py serve --port-http 8767
python3 tools/id52_scanner.py smart-scan --preset link-1-local --out work/scanner
```

Every build checks the complete release manifest, repeats artwork generation to prove determinism, applies and reverses the patch byte-for-byte, runs the automated UI-06 contrast/clipping/legibility audit (`regression-report.json`), confirms components 2/3 and all non-UI bytes are untouched, and keeps all vendor-derived outputs strictly local.

---

## Reverse-engineering & project docs

| Topic | Documentation |
|---|---|
| **Operating & UI layouts** | [Operating-screen layouts & duplicates](docs/reverse-engineering/operating-layouts.md) · [UI-03 settings, list & media chrome](docs/reverse-engineering/ui03-chrome.md) · [UI-05 Band Scope & Scan](docs/reverse-engineering/ui05-scope-scan.md) · [UI-06 regression & release review](docs/reverse-engineering/ui06-regression-review.md) · [Theme palettes & 16 MiB component 4 map](docs/reverse-engineering/palettes-and-component4-map.md) · [Status strip](docs/reverse-engineering/status-strip.md) · [Main menu](docs/reverse-engineering/main-menu.md) · [Operator & Band Scope](docs/reverse-engineering/operator.md) |
| **Typography & Localization** | [Themes & typography](docs/reverse-engineering/themes-and-typography.md) · [Native fonts & localization](docs/reverse-engineering/localization.md) · [Language selector](docs/reverse-engineering/language-selector.md) · [UI-04 menu labels](docs/reverse-engineering/ui04-localization.md) |
| **Firmware & Container RE** | [Firmware update & boot recovery audit](docs/reverse-engineering/firmware-update.md) · [Container, startup, Sub CPU & DSP study (1.23–1.27)](docs/reverse-engineering/container-and-startup.md) · [Regional config & MARS feasibility (read-only, #42)](docs/reverse-engineering/regional-config-feasibility.md) · [Vendor recovery guidance](docs/reverse-engineering/update-recovery.md) · [UI-07 hardware acceptance & recovery gate](docs/hardware-acceptance.md) · [Pinned Ghidra setup](docs/reverse-engineering/ghidra.md) |
| **Essentials Prototypes** | **[Essentials Native Readiness Matrix (#48)](docs/essentials-status.md)** (offline prototypes only — not in UI-only beta) · [Quick Menu Pro (#29)](docs/reverse-engineering/essentials-01-quick-menu.md) · [Battery Pro (#30)](docs/reverse-engineering/essentials-02-battery.md) · [S-Meter Pro (#31)](docs/reverse-engineering/essentials-03-smeter.md) · [Instant Replay Lite (#32)](docs/reverse-engineering/essentials-04-instant-replay.md) · [Custom Keys (#33)](docs/reverse-engineering/essentials-05-custom-keys.md) · [Radio Profiles (#34)](docs/reverse-engineering/essentials-06-radio-profiles.md) (`tools/id52_essentials.py`) |
| **Companion Tools (`ST-01`–`ST-07`)** | [Companion Scanner Tools guide](docs/companion-tools.md) — stock microSD log/CSV/NMEA/WAV parsers, offline ID52 Studio RF Activity Center, ChannelBook & location-aware planner, Replay & Discovery review, read-only CI-V telemetry matrix/poller, and host-side AF Scope / Spectrogram / CTCSS tools (`tools/id52_companion.py`) |
| **Scanner Pro RE (`SC-01`–`SC-03`)** | [SC-01 IC-R15 donor comparison & ID-52 scan primitives](docs/reverse-engineering/sc01-donor-comparison.md) · [SC-02 Bounded RF Event Log & Discovery](docs/reverse-engineering/sc02-rf-event-log.md) · [SC-03 Smart Scan & Quick Groups](docs/reverse-engineering/sc03-smart-scan.md) (`tools/id52_scanner.py`) |
| **P0 Foundation & Virtual Lab** | **[Beta 4 Native RX Foundation, Safe Mode & Menu-11](docs/reverse-engineering/native-beta4-foundation.md)** · [P0.1 Native Development Toolkit & RX ABI Verifier](docs/reverse-engineering/native-dev-toolkit.md) · [P0.2 Windows 11 Acceptance & Hardware Lab Prerequisites](docs/windows11-acceptance.md) · [P0.3 ID52 Virtual Lab Simulation Harness](docs/virtual-lab.md) (`tools/id52_virtual_lab.py`) · [P1 ID52 Studio Live Read-Only CI-V](docs/studio-live.md) (`tools/id52_studio_live.py`) |
| **Workflows & Roadmap** | [Builder guide](docs/builder.md) · [Night Amber artwork workflow](docs/night-amber.md) · [UI resource inventory](docs/reverse-engineering/ui-inventory.md) · [Roadmap](ROADMAP.md) · [Research log](docs/RESEARCH_LOG.md) · [Third-party notices](THIRD_PARTY_NOTICES.md) |

---

## Safety & local-beta boundary

- **No proprietary firmware in Git:** All official archives, decoded binaries, and locally built experimental UI-only beta `.dat` images (`tools/id52_pack_beta.py --accept-hardware-risk`) stay strictly in ignored `work/`.
- **Strict safety boundary:** RF behavior, transmit limits, calibration, update authenticity checks, resident boot block (`0xffffe000`–`0xffffffff`), and components 2/3 are never modified. UI-only builds (`1.26` & `1.27`) contain zero executable changes; Beta 4 (`1.27` `--native-beta4`) contains strictly non-RF/non-TX UI hooks gated by the Boot `[BACK]` Safe Mode kill-switch and verified via `RxCpu` execution, headless Ghidra 11.3.2 disassembly, and forward/rollback simulation.
