# ID52Mod roadmap

Custom firmware and companion tools for the **original Icom ID-52A / ID-52E** (not PLUS), based on official firmware 1.26 and 1.27.

**Current milestone · [Beta 7.2 DIAL/VOL fix, Operator UX & RX-Only Frequency Packs (#62)](https://github.com/grayhex/ID52Mod/issues/62)**

Beta 6.5 remains the tested comparison build. Beta 7.2 (`52E12772.dat`, Bank `1.93`/`3.44`, 46 Safe Mode gated hooks, SHA-256 `8222484b…`) fixes the Ghidra-proven root causes behind Beta 7.1's invisible `VOL` (`0xFFE8BBA2` live getter + Hook #45 `0xFFEB33AC` + Hook #46 `0xFFE8A510` unified hardware timer `[0x0004BA19]`), adds Band B A-only MR filtering on `DIAL`, separates the moving `SWP` cue from the live `RX` S-meter, updates RF Log sort labels (`NEW`/`TOP`, `НОВ`/`ТОП`), and connects **Frequency Packs** (`I52F v1`, 154 RU+MOW+MOS records) in verified **RX-Only Browse** mode (zero VFO retune per Gate #3 PTT proof, zero user-memory writes). Offline checks are complete; **physical hardware qualification on ID-52A/E is pending**. UI-only builds support 1.26 and 1.27.

Start with the [operator review and Neon 4 tasks](docs/operator-ux.md), [interactive design study](design/ui-concepts/operator.html) and [hardware checklist](docs/hardware-acceptance.md). Identify the tested image by SHA-256. Beta 7 and 7.1 share a filename and bank markers.

## Delivered work

Detailed evidence, offsets, commands and test results belong in the [research log](docs/RESEARCH_LOG.md), linked technical reports and PRs, rather than this roadmap.

| Area | Completed deliverables |
|---|---|
| Firmware research (P0/P1) | DAT/ZIP unpacking, Autokey/LZSS round trips, manifests for 1.23/1.25/1.26/1.27, header/trailer and bank map, RX startup and update path, settings backup and vendor recovery guidance. [Update audit](docs/reverse-engineering/firmware-update.md) |
| Architecture (P1) | Renesas RX BE main CPU, Cortex-M Sub CPU, TI C55x DSP families, 16 MiB ExtROM, pinned Ghidra import and ABI research. Exact silicon suffixes remain unverified. [Architecture](docs/reverse-engineering/container-and-startup.md) |
| Graphics & UI (UI-01–UI-06) | Inventory/explorer for all 842 images; native RGB565 and fonts, theme tables, menu callers, clipping and operating layouts; Daylight/Teal and Night/Amber; icons, Inter typography, D-STAR, media, settings, scope/waterfall and scan styling; deterministic galleries and regression gates. [UI reports](docs/reverse-engineering/ui06-regression-review.md) |
| Localization | Isolated English/Russian System & Display Language selectors, preserved speech options and English branch; relocated Russian string pool and 1,305 translated unique Japanese UI strings. [Language selector](docs/reverse-engineering/language-selector.md), [PR #51](https://github.com/grayhex/ID52Mod/pull/51) |
| Builder & beta packing (#16, #47) | Local CLI/browser UI, Windows launcher, pinned dependencies/assets, reversible patch builds, previews, reports, source ZIP packaging; owner-authorized local experimental UI-only DAT packer with bank coordination, independent unpack verification and forward/rollback simulation. [Builder](docs/builder.md), [hardware acceptance](docs/hardware-acceptance.md) |
| Hardware planning (UI-07, #39) | Recovery limits and acceptance protocol documented; first UI beta boot reported by owner. Full hardware qualification is not complete. |
| Native development foundation (#39) | RX instruction verifier, ABI, candidate RAM/flash audit, isolated routine tests, pinned compiler target (host compiler installation still optional/unverified). [Toolkit](docs/reverse-engineering/native-dev-toolkit.md) |
| Virtual Lab (#39) | Interactive event/state simulator combining Essentials and Scanner Pro models; deterministic replay and tests. Not full CPU/peripheral emulation. [Lab](docs/virtual-lab.md) |
| Essentials (#29–#34) | Six RE traces, Python prototypes and previews: Quick Menu Pro, Battery Pro (voltage only), S-Meter Pro, Instant Replay Lite, Custom Keys, Radio Profiles. **Beta 5 Final includes native Battery Pro, S-Meter Pro, Radio Profiles and QUICK theme switching;** full Quick Menu Pro, Custom Keys and Instant Replay Lite remain planned. Individual hardware acceptance is recorded separately from offline verification. [Historical status audit](docs/essentials-status.md), [PR #56](https://github.com/grayhex/ID52Mod/pull/56) |
| Companion scanner tools (ST-01–ST-07) | Host-side CSV/NMEA/WAV import/export, RF Activity Center, ChannelBook, RX profiles, location planning, Discovery/Replay review, AF Scope, spectrogram, CTCSS analysis and CI-V telemetry tools. [Companion guide](docs/companion-tools.md) |
| Studio Live (ST-06 / #39) | Read-only serial transport, query validation, local dashboard and CSV benchmark implemented/tested with mocks. Physical serial access remains gated; real timing and SUB attribution are unverified. [Studio Live](docs/studio-live.md) |
| Scanner Pro (SC-01–SC-03) | IC-R15 donor comparison and ID-52 scan primitives traced; RF Event Log/Discovery and Smart Scan/Quick Groups modeled offline. No native scanner runtime integration. [SC-01](docs/reverse-engineering/sc01-donor-comparison.md), [SC-02](docs/reverse-engineering/sc02-rf-event-log.md), [SC-03](docs/reverse-engineering/sc03-smart-scan.md) |
| Regional configuration (R-04 / #42) | Read-only architectural feasibility report; no supported software region-switch mechanism established, no TX-limit changes. [Report](docs/reverse-engineering/regional-config-feasibility.md) |

### Current beta history

| Build | Cumulative changes | Validation |
|---|---|---|
| Beta 1 ([#47](https://github.com/grayhex/ID52Mod/pull/47)) | First installable experimental UI-only build, two themes, resource patching | Owner reported successful boot; language and selected-row defects reported in [#48](https://github.com/grayhex/ID52Mod/issues/48) |
| Beta 2 ([#49](https://github.com/grayhex/ID52Mod/pull/49)) | English/Russian selectors and coherent full-height list selection | Existing roadmap records owner boot and UI fixes; full acceptance remains open |
| Beta 3 ([#51](https://github.com/grayhex/ID52Mod/pull/51)) | Redesigned main menu, operator badges, scope palettes, splash version banner and Russian string pool | **Hardware accepted by owner (2026-12-07)** on original ID-52A/E (`52E127B3.dat`, Bank `1.83`/`3.34`); closes [#48](https://github.com/grayhex/ID52Mod/issues/48) & [#50](https://github.com/grayhex/ID52Mod/issues/50) |
| Beta 4 ([PR #53](https://github.com/grayhex/ID52Mod/pull/53)) | Smaller Russian Font 3/4, Daylight light Band Scope backdrop, Safe Mode kill-switch, and 11th Main Menu `ID52Mod` / `Мод` tile + Native Stub Screen (`1.27` native RXv2) | **Boot & native RX execution confirmed on physical ID-52A/E hardware (2026-12-07)** (`52E127B4.dat`); owner logged 4 follow-up items addressed in Beta 4.5 |
| Beta 4.5 ([PR #53](https://github.com/grayhex/ID52Mod/pull/53)) | Boot `[SQL]` Safe Mode (`0x0004BE1E` bit 0 + `key_code 0x01`), Band Scope opaque edge-frequency fix, initial vintage FM Radio UI (`0xFFF14B34`), Font 0 (`34 px`) Inter Cyrillic, and 145 `{ptr, u8_len}` Russian descriptor length fixes (`52E12745.dat`, Bank `1.85`/`3.36`) | **Hardware tested on physical ID-52A/E (2026-12-07):** `[SQL]` Safe Mode and all 145 unclipped Russian strings confirmed working; FM frequency crop, Cyrillic kerning, and single-band waterfall edge-bg refined in Beta 4.9 |
| Beta 4.9 ([PR #53](https://github.com/grayhex/ID52Mod/pull/53)) | Working native **Battery Pro**, target retro analog FM Radio UI, proportional Russian menu typography, mode-aware Band Scope edge frequencies, and **Issue #54** BYOF release pipeline (`52E12749.dat`, Bank `1.86`/`3.37`) | **Hardware tested on physical ID-52A/E (2026-12-07):** live `8.0V` status bar and unclipped `102.5 MHz` FM Radio confirmed; Daylight FM console, `FM Radio Mode` gating, and live red needle fixed in Beta 5 |
| Beta 5 | **Beta 5 Final (`52E12750.dat`, Bank `1.89`/`3.40`, 29 hooks):** Scrollable 11-item **Main Menu List** (toggleable List/Grid) & scalable 9-item **ID52Mod Essentials List**, 1-tap **`[QUICK]` Daylight/Night Theme Switch**, unified single **Language (`Язык`)** item, clean English `ABC` Channel Name editor + 17 `MR/MW` Russian fixes, **Radio Profiles** (4 presets), **Battery Pro**, **S-Meter Pro** + RX Hits, and **FM Radio Mode** (`0xFFF1CD23`, hardware-verified!) with light Daylight console & live red needle | **Hardware tested on physical ID-52E (2026-12-07):** owner confirmed Beta 5 Final working on hardware and logged 5 refinements addressed in Beta 6 |
| Beta 6 | **Beta 6 (`52E12760.dat`, Bank `1.90`/`3.41`, 30 hooks, [PR #59](https://github.com/grayhex/ID52Mod/pull/59)):** **Scanner Pro Alpha** (native SC-02 `128 × 32 B` RF Event Log ring in verified SRAM `0x0005F100..0x000600FF`, **UX-01 Dedicated Scan Screen**, **UX-02 Quick Save**, **UX-03 Smart Quick Menu**, **UX-04 RF Discovery**), dedicated [Resource Budget](docs/reverse-engineering/resource-budget.md) guard (**+160.2 KiB Flash reclaimed**), Main Menu List `RIGHT`-to-enter, light ivory Daylight retro FM radio, and tightened Firmware Update Russian strings | Tested on hardware by owner; follow-up items (submenu Font 0 sizing, Quick Save `0xD3`/group Kanji, top-level Scanner & RF Log apps, Codex PR #59 fixes) addressed in Beta 6.5 |
| Beta 6.5 | **Beta 6.5 (`52E12765.dat`, Bank `1.91`/`3.42`, 37 hooks, SHA-256 `3fc8a555…`):** [Scanner Pro Unified Architecture](docs/reverse-engineering/scanner-pro-architecture.md), pre-qualification **#61 Scan / Sub Band Mute fix** (`0xFFEFAC60`), **#63 D-STAR `ON (GW)` & Faster Share Picture RX (`8 KiB` FATFS)**, real Scanner Pro start/stop/range/zero-mutation Hold (`0xFFE9BA3E`/`0xFFE9BA4B`)/big live freq digits (`0xFFF127B8`), 13-item Main Menu (`11 Scanner`, `12 RF Log`, `13 ID52Mod`), unified compact Font 0 (`17.0 pt`) stock submenus, and zero-Kanji Quick Save (`0xD3`) | Hardware tested on physical ID-52A/E by owner; pinned as Beta 6.5 reference (`3fc8a555…`); receive-only scan benchmark procedure documented in [hardware-acceptance.md](docs/hardware-acceptance.md) |
| Beta 7 | **Beta 7 (`52E12770.dat`, Bank `1.92`/`3.43`, 42 hooks, [#62](https://github.com/grayhex/ID52Mod/issues/62)):** Real **Unified Sweep Coordinator** (`0xFFEB59A0` + `0x0003D738` RF Log sweep suppression), **SC-06 + #62 MR/DR Memory Scope & Waterfall** inside stock `1.27` Band Scope (`0xFFEB6164`/`0xFFEB5BFF`/`0xFFEB5FAB`/`0xFFEFC84C`/`0xFFF0B718`/`0xFFF0B770`, `768 B` SRAM `0x00060100..0x000603FF`, 31/41 bins, dial pan, `MGG-CC`/`DR XXX` edge labels, Band-B AM/WFM gated via `0xFFEB1D0E`), **SC-03 Smart Scan Quick Groups & Temp Avoid Cancel (`0xFFE72333`)**, **UX-05 Channel Browser Pro**, **UX-06 Frequency Editor**, **UX-07 Tone & Squelch RX Panel**, and **SC-05 Instant Replay Lite** (`#32`, SD/rec guards -> `0xFFEAA56E`) | Offline verified (`196/196` unit tests, headless Ghidra 11.3.2 `42/42 hooks` & `0 bad bytes`, JS BYOF bit-exact parity, direct `1.91/3.42 -> 1.92/3.43` & stock `1.27` rollback sim, 12 EN/RU Day/Night visual proofs); physical hardware qualification pending |
| Beta 7.1 | 44 hooks, MR/DR scope revisions, Scanner DIAL and VOL, contextual QUICK. Follow-up patch adds persistent VOL, direction and step labels, first-row shortcuts and redraw fixes. | Owner tested 7.1. DIAL/VOL unresolved. Follow-up verified offline only. |
| Beta 7.2 | **Beta 7.2 (`52E12772.dat`, Bank `1.93`/`3.44`, 46 hooks, SHA-256 `8222484b…`):** Ghidra-proven physical `VOL` fix (`0xFFE8BBA2` live getter + Hook #45 `0xFFEB33AC`), universal hardware timer tick (`[0x0004BA19]` + Hook #46 `0xFFE8A510`), Band B MR `DIAL` A-only filter, separate `SWP` cue vs live `RX` S-meter, RF Log `NEW`/`TOP` (`НОВ`/`ТОП`), and RX-only browse **Frequency Packs** (`I52F v1`, 154 RU+MOW+MOS entries, Gate #3 PTT-safe, 0 user-memory writes) | Offline verified (`210/210` unit tests, Ghidra 11.3.2 `46/46 hooks / 0 bad bytes`, JS BYOF bit-exact, `1.92/3.43 -> 1.93/3.44` & stock `1.27` rollback sim); **not yet flashed/tested on physical hardware** |

Beta 3 baseline: **507/842 rasters (60.2%)**, 414 Inter UI glyphs, 77 frequency masks, 23 text ramps, 14 meter/scope colors, two waterfall palettes, 1,305 translated strings and 3,677 reversible edits. PR #51 reports 10/10 UI gates and 164 tests + 43 subtests passing on the offline toolchain. The compact card layout remains a design study where native geometry is not established. Coverage is not a target to redraw every asset.

## Release plan

Each beta inherits previously accepted features. The numbers below are planned milestones, not release dates or claims of completed implementation. If a gate fails, issue a focused fix beta or defer the blocked feature; never ship a dummy menu or label an offline model as a native feature.

| Milestone | Primary user-visible goal |
|---|---|
| Beta 3 | Complete and validate Modern UI |
| Beta 4 | First native feature: Battery Pro |
| Beta 5 | Essentials: Quick Menu, S-Meter and everyday controls |
| Beta 6 | Scanner Pro Alpha: RF Log, Discovery, dedicated Scan screen, Quick Save and contextual QUICK |
| Beta 7 | Scanner Pro Beta: Smart Scan, Quick Groups, Spectrum, Replay, Channel Browser and Frequency Editor |
| Beta 8 | Advanced scanner: GPS groups, catalog feasibility, signal tools and Monitor UI |
| Beta 9 | Everyday UX: shortcuts, display layouts, settings, diagnostics and final polish |
| v1.0 RC / v1.0 | Hardware qualification, Web Installer and stable Modern UI + Essentials + validated Scanner Pro |
| v1.1+ | Advanced features and research-led extensions |

### Beta 3 — Modern UI acceptance (P0, accepted 2026-12-07)

- [x] Owner tested both themes, selected rows, English/Russian switching, long Russian strings, main menu, splash, operating layouts, scope, recordings and persistence on original ID-52A/E (`52E127B3.dat`, SHA-256 `f9de9626062162d9e15377d68498c12a3fd45d2cef46b50f166c126d463bd729`, base `1.27`) and confirmed Beta 3 acceptance; logged two follow-up visual refinements (smaller Russian Settings font and light Daylight Band Scope backdrop), both delivered in Beta 4.
- [ ] Complete the clean Windows 11 official-input Builder smoke test; verify packaging, dependencies, reports and recovery documentation. Standalone executable is optional until clean-host validation.
- [x] Recorded known-good UI baseline (Beta 3 accepted; stock `52E127.dat` backup preserved and verified bit-for-bit rollback simulated).

### Beta 4 / 4.9 — First Native Feature (Battery Pro), Retro FM UI & Issue #54 Release Pipeline (P0)

Target: deliver working native **Battery Pro** (`1.27`), the finished retro analog FM Radio UI, proportional Russian menu typography, mode-aware Band Scope edge frequencies, and the **Issue #54** BYOF release pipeline gated by the hardware-verified Boot `[SQL]` Safe Mode kill-switch.

- [x] Establish native-code prerequisites (R-01) on `1.27`: `_INITSCT` linker-proven free SRAM block (`0x0005F000..0x0005F01F`), erased flash slab (`0x1A0000..0x1D7853`, limit `0x1F0000`), deterministic RXv2 Big-Endian assembler (`src/id52mod/native_rx.py`), exhaustive `RxCpu` execution tests (`tests/test_native_beta4.py`, 11/11), and independent headless Ghidra 11.3.2 (`RX:BE:32:RXv2`) disassembly of all 20 hook sites and 1,094 instructions. [Native Beta 4/4.9 report](docs/reverse-engineering/native-beta4-foundation.md)
- [x] **Physical hardware milestones (2026-12-07):** Beta 4 proved native RXv2 execution on physical ID-52A/E; Beta 4.5 confirmed physical **`[SQL]` Safe Mode kill-switch** and all 145 unclipped Russian strings.
- [x] **Native Battery Pro (`Beta 4.9`, `1.27`):** Live factory-calibrated voltage (`0xFFEC793B` + `0xFFEC8865`) in top status bar (`0xFFF168C7`, yielding to USB-COM) + live Battery Pro Dashboard inside 11th Main Menu (`ID52Mod` / `Мод`) with 10-segment voltage bar, session Min/Max, and live power/charging status.
- [x] **Retro Analog FM Radio UI & Proportional Russian Typography (`Beta 4.9`):** Fixed clipped FM frequency (`R2=cnt, R4=3`), live moving `88–108 MHz` tuning needle, 10-block amber meter, `FM`/`ATT` pill, dynamic `GLYPH_RECORD.width` proportional Cyrillic kerning, and transparent Single-Band Waterfall edge frequencies (`R7 == 0x21`).
- [x] **Release Engineering & Web Installer Readiness ([#54](https://github.com/grayhex/ID52Mod/issues/54)):** Centralized `releases/registry.json`, compact zero-proprietary `.id52patch` format, unified `tools/id52_release.py` + `release-manifest.json`, bit-exact browser JS BYOF PoC (`web/byof-poc/`), and manual-approval GitHub Actions workflow. [Release engineering docs](docs/release-engineering.md)
- [ ] **Owner hardware validation of Beta 4.9 (`52E12749.dat`):** confirm live status-bar & hub Battery Pro voltage/charging telemetry, retro analog FM Radio (`101.2 MHz` + live moving needle + 10-block meter + Volume bar), proportional Russian Settings menu, and Single-Band vs. Dual-Watch Band Scope edge frequencies on physical ID-52A/E.

### Beta 5 — Essentials (P0/P1)

- [ ] Quick Menu Pro (#29): fixed safe action ordering first, verified menu navigation and stock-handler reuse; configurable order only after settings persistence is understood.
- [ ] S-Meter Pro (#31 / SC-07): per-VFO relative peak hold, RX timer and bounded history after validating true RX events, UI cadence and RAM ownership; no uncalibrated dBm.
- [ ] Custom Keys (#33 / SC-08): limited non-transmit shortcuts; preserve stock protected keys and lock semantics. Radio Profiles (#34): named presentation/audio/receive-scan settings using traced apply callbacks; persistence only after validation.
- [ ] Add last-active VFO and scan-resume controls where their state ownership is proven. Expose genuinely implemented options in the radio and document navigation.
- [ ] Qualify each native change separately, then test interaction with all accepted features.

### Beta 6 / 6.5 — Scanner Pro Alpha & Pre-Qualification Alignment (P0/P1)

**UX objective:** find a signal → hold → inspect → save → resume, without navigating through unrelated settings. Architecture contract: [Scanner Pro Unified Architecture](docs/reverse-engineering/scanner-pro-architecture.md).

- [x] **Pre-qualification Scan / Sub Band Mute fix ([#61](https://github.com/grayhex/ID52Mod/issues/61)):** ported verified ID-52 PLUS `1.12` fix (`0xFFEFAC60`, `0xFFE70D7B(MAIN)` + `0x3F1F0` `+0x3D` bit 2 check) gated by Safe Mode before final Beta 6 hardware qualification.
- [x] **Immediate PLUS D-STAR & SD wins ([#63](https://github.com/grayhex/ID52Mod/issues/63)):** ported Digital Repeater Set `ON (GW)` RX RPT2-`'G'` auto-set (`0xFFEDD621`) and Faster Share Picture RX Display (`8 KiB` FATFS zero-fill chunks at `0xFFF36E7B`/`0xFFF36F9F`/`0xFFF37084`), configurable in `ID52Mod` Settings.
- [x] **Top-level Scanner Pro Apps & Sweep-Exclusion Guard:** promoted **Scanner (11)** and **RF Log (12)** to top-level Main Menu apps with dedicated vector icons (keeping **ID52Mod (13)** last for settings only), fixed Discovery Quick Save to pass the selected record to stock `Write to New CH` (`0xD3`), protected active RF Log slots during wrap, and added `MOD_OFF_SWEEP_LOCK` so internal sweep RSSI measurements are excluded from SC-02 RF Event Log / Discovery.
- [ ] **Scan Engine RE / benchmark:** measure stock channel/VFO scanning throughput, settling, Dual Watch (with #61 active) and SD recording impact in a controlled owner-run receive-only hardware test.
- [ ] **Hardware qualification of Beta 6.5 (`52E12765.dat`):** validate SC-02 RF Event Log (`128 × 32 B`), UX-01..UX-04, #61 Dual Watch + Scan Sub Band Mute, #63 D-STAR `ON (GW)` & Share Picture RX speed, unified compact Font 0/3/4 submenus, and zero-Kanji Quick Save / Group Creation on physical ID-52A/E hardware.

**UI/UX deliverables (implemented in Beta 6 / refined in Beta 6.5; hardware qualification pending)**

- [x] **UX-01 — Dedicated Scan Screen (P0):** top-level Main Menu app (`11`) and `[QUICK]` shortcut with real **Start/Stop Scan** (`0xFFE71C5E` / `0xFFE6FA68`), stock **Range Selector** (`VFO ALL` / `VFO BND` / `PRG P00..P24` probed via `0xFFE6EEA7` / `MR ALL` / `MR GRP` via `0xFFEB1A35`, `0xFFE9B0EF`, `0xFFE9B109`), big live 24×31 frequency digits (`VA_DRAW_FREQ_DIGITS`), exact `0xFFE98693` opmode decoding (`0=DR,1=VFO,2=MR,3=CALL,4=WX`), live hardware S-meter (`0x0004BD81+band`) + anti-false-hit RX Discovery while open, zero-mutation virtual **Hold/Resume** (`0xFFE9BA3E`/`0xFFE9BA4B` returning `HOLD` without ever writing `0x3D669`/`0x3D66B` + instant `0xFFE6FDE6` resume), real **Temp Skip Set** (`0xFFE722A1` guard + `0xFFE722FE`), state-aware action gating (`--` when unavailable), and seamless **Save Ch (`0xD3`) → Return to Scanner Pro → Resume** workflow.
- [x] **UX-02 — Quick Save Channel (P0):** one `[QUICK]` action from VFO/MR, UX-01 Scan Screen, or UX-04 RF Discovery initializes stock `0x4B29F` via `0xFFEA19C7` (overriding `freq_hz` & `mod_mode` for historical Discovery records + normalizing via `0xFFEA11E8`/`0xFFEA0FAA`) and opens stock `Write to New CH` (`0xD3`) with zero Japanese characters; when launched from Scanner Pro, locks Hold during channel naming and pops straight back to Scanner Pro (`OPT_SEL = 2` Resume).
- [x] **UX-03 — Smart Quick Menu (P0):** extends stock `[QUICK]` with Quick Save (`0xD3`, top) and 1-tap Daylight/Night Theme switch (bottom) without duplicating Main Menu Scanner/RF Log, and hides GPS-requiring items (`GPS Position`, `GPS Information`, `<<GPS Logger Only>>`) automatically whenever stock `GPS Select` (`0x0003D69A`) is `OFF` (preserving all stock items when GPS is ON or in Safe Mode).
- [x] **UX-04 — Discovery / Recent Activity (P1):** top-level Main Menu app (`12`) and `[QUICK]` shortcut backed by SC-02 `128 × 32 B` static SRAM ring (ASCII-converted `VA_FMT_FREQ_HZ`, exact opmode tags, active-stepping false-trigger suppression, Recent/Top Hits sort, active-slot wrap protection, 2-step Clear, `[ENT]` Quick Save of the highlighted historical record).

### Beta 7 — Scanner Pro, Memory Scope and channel workflow (#62)

- [ ] **P0 · Physical input path.** Trace DIAL and VOL from the first detent to a visible frame on both MAIN bands. Check stock readback, duplicate events, status cadence, focus retention and Safe Mode. Record exact image hash and latency.
- [ ] **P0 · Scanner hierarchy.** Evaluate the three-action design against the native five-row list at 320 × 280. Preserve all secondary actions, distinguish sweep from live RX and verify Hold → MW → Resume.
- [ ] **P1 · Workflow integrity.** Verify log timing independently of paints, sparse MR groups, Temp Avoid expiry, replay errors and cursor return. See [per-screen acceptance tasks through RC](docs/operator-ux.md).

**UX objective:** make browsing, tuning, organizing and replaying channels fast and predictable. Uses the centralized SRAM/Flash/Hook registry and unified RF Coordinator in [Scanner Pro Unified Architecture](docs/reverse-engineering/scanner-pro-architecture.md).

- [x] **Smart Scan / Quick Groups (SC-03):** real stock 13-byte MR Group Link bitmask presets (`0x0004B9A8 + band*13`, `MR Scan Type = 3`: `All` / `Link 1 (G00..03)` / `Link 2 (G04..07)` / `Link 3 (G08..11)`, saving/restoring owner's original mask on `All`) via `[LEFT]` on Scan Source, session Temp Avoid counter and last-request tick, and real stock Temp Avoid Cancel (`0xFFE72333`) via `[LEFT]` on Temp Skip coordinated through `0x0005F080..0x0005F0FF` (persistent IC-R15-style Favorites/Fav Scan explicitly deferred to `#62` follow-up; offline verified, hardware qualification pending).
- [x] **Spectrum Pro (SC-06) + Memory Scope & Waterfall ([#62](https://github.com/grayhex/ID52Mod/issues/62)):** single unified spectrum engine integrating an **MR/DR Memory Scope** channel-source adapter (`0xFFEB6164` / `0xFFEB5BFF` / `0xFFEB5FAB` / `0xFFEFC84C` / `0xFFF0B6B8`, `768 B` SRAM `0x00060100..0x000603FF`) into stock `1.27` Band Scope + shared `40 × 123 B = 4,920 B` waterfall ring (`0x00FF9471`) & RSSI bars (`0x00040118[band]+0x12`), 31/41-bin active-channel centering with real neighbor DR repeaters (`0xFFEED438`), stock-exact bidirectional bar/waterfall shift (`0xFFEB5A8C` `dir=1` LEFT / `dir=0` RIGHT, `41-bin: 0..122`, `31-bin: 10..102`) + `0x4BDA3` display sync, `MGG-CC` / `DR XXX` / `---` edge labels in both Center & Fixed modes (`0xFFF0B6B8`/`0xFFF0B718`/`0xFFF0B770`), real `MOD_OFF_SWEEP_LOCK` (`0xFFEB59A0`) + `0x0003D738` bit-0 active-sweep guard (zero false SC-02 RF Log entries while real RX after stopping continuous scope logs cleanly), and stock Band-B AM/Airband (`0xFFEB1D0E`) & WFM exclusion (offline verified, hardware qualification pending).
- [x] **Voice Player Shortcut (SC-05 / #32):** guarded shortcut from Scanner Pro to stock Voice Player (`0xFFEAA56E`) with explicit SD-mount (`0xFFEAA170`) and active-recording (`0xFFEAA2EC`) conflict guards and safe return (1-click auto-play of last recording and rolling audio buffer intentionally deferred; offline verified, hardware qualification pending).
- [ ] **Hardware qualification of Beta 7.1 (`52E12770.dat`, Bank `1.92`/`3.43`, 44 hooks):** validate MR/DR Memory Scope (31/41-bin, bidirectional waterfall pan, DR neighbors, Center & Fixed edge labels, Band B AM/WFM exclusion, zero false RF Log during sweep & normal RX logging after stop), Scanner Pro Main Dial (Ready VFO/MR/PRG, Active dir flip, Hold lock), Volume bar overlay, uncluttered layout + honest S-meter, QUICK GPS-OFF filtering, real MR Group Link presets, Channel Browser Pro, Frequency Editor Apply/Cancel, read-only Tone/SQL panel, guarded Voice Player shortcut, `[SQL]` Safe Mode, and receive-only scan benchmark on physical ID-52A/E hardware.

**UI/UX deliverables (implemented & offline verified in Beta 7; hardware qualification pending)**

- [x] **UX-05 — Channel Browser Pro (P1):** native scrollable MR channel browser (`sub_page 10`) reading real MR frequencies, modes, and SKIP flags via O(1) stock cache getters (`0xFFE9BAD2`/`0xFFE9BB84`/`0xFFE98DD3`) with direct Left/Right group navigation (00–99), persistent cursor across re-entry, and explicit `[ENT]` stock MR tuning (`0xFFE98D28`/`0xFFE98CD2`/`0xFFEB1E2C`).
- [x] **UX-06 — Frequency Editor (P1):** 7-digit D-pad frequency editor (`sub_page 11`) with clear cursor and `MHz` units, real stock `0xFFE6D673` band-range validation (`OUT OF BAND` refusal), explicit `[ENT]` receive-frequency Apply (`0xFFE98B90`/`0xFFEB31A6`/`0xFFF05D74`), and zero-mutation `[CLR]` Cancel preserving stock TX restrictions.
- [x] **UX-07 — Tone & Squelch Panel (P1):** consolidated read-only RX Tone/CTCSS/DTCS & Squelch inspection panel (`sub_page 12`, `0xFFE988D0`/`0xFFE98F14`/`0xFFE98F3B`/`0xFFE70B65`) showing active VFO and current state with zero TX/calibration mutation.
- [x] **UX-08 — Scan Group & Replay UX (P1):** scrollable 10-action Scanner Pro hub unifying Smart Scan Quick Groups, Temp Avoid Cancel, Memory Scope toggle (`ID52Mod` Page 4), Channel Browser, Frequency Editor, Tone/SQL, and guarded Instant Replay Lite (`NO SD CARD` / `REC ACTIVE` explicit messages).

### Frequency Packs · next beta ([#62](https://github.com/grayhex/ID52Mod/issues/62))

- [x] **Offline catalog & Beta 7.2 RX-only browse integration (`52E12772.dat`):** [Offline catalog, audit, update, Icom memory CSV and I52F v1](frequency-packs/README.md) (154 RU+MOW+MOS tunings in 2,855 B) embedded in `.rodata` (`0xFFFCC4FC`) with runtime IEEE CRC-32 validation, Region/Group selection, Band B `A_ONLY` exclusion, DIAL browsing, zero user-memory writes, and Gate #3 PTT-safe browse-only mode (`RX-ONLY BROWSE - NO TX`, verified offline).
- [ ] **Hardware qualification of Beta 7.2 (`52E12772.dat`, Bank `1.93`/`3.44`, 46 hooks):** physical on-device test on original ID-52A/E for both bands (A & B) DIAL/VOL (`00`/`01`/`18`/`39`), unified tick VOL expiry, Hold/Save return, RF Log `NEW`/`TOP`, Frequency Packs browse/Band-B exclusion/user-memory isolation, and `[SQL]` Safe Mode.

### Beta 8 — Advanced Scanner (P2, conditional)

**UX objective:** support location-aware and extended monitoring without cluttering everyday operation.

- [ ] **GPS Location Scan (SC-04):** verified position events and location-based receive groups with radius, hysteresis, stale/no-fix fallback and manual override.
- [ ] Investigate SD-backed active channel sets and safe import/selection of larger catalogs; no claim of removing stock memory limits until ownership is established.
- [ ] **Near Signal Finder (SC-07):** measure relative signal history, sequential sweep latency and missed bursts. Not equivalent to true wideband Close Call; calibrated dBm only if measured.
- [ ] Evaluate genuine rolling Replay only if RAM, audio access, concurrency and SD performance permit.

**UI/UX deliverables**

- [ ] **UX-09 — Nearby Pro (P2):** improve stock nearby-repeater presentation with distance, direction, mode, frequency and GPS validity/age. Optional compact relative-position radar based on verified coordinates, with manual selection and no external map dependency. Reuse SC-04 and stock repeater data; no automatic TX changes.
- [ ] **UX-10 — Monitor Layout (P2):** dual-VFO activity overview with relative signal history, last-active receiver, RX duration and hit counters. Reuse validated S-Meter Pro / RF Log sources; avoid implying simultaneous spectrum sampling or calibrated dBm. Provide an immediate return to the normal operating screen.
- [ ] **UX-11 — RX Diagnostics (P2):** read-only reason/status display for confirmed priority/weather watch, scan pause, squelch, power-save and recording states. Distinguish observed flags from inferred causes; display unknown when evidence is unavailable.

### Beta 9 — Everyday UX & polish (P1/P2)

Keep this milestone focused on ergonomics and stability, not new radio protocols. Smaller items may ship earlier if independently validated; blocked or memory-heavy items move to v1.1+.

- [ ] **UX-12 — Operating Layouts:** optional Operator, Minimal/Large Frequency and Monitor views; dedicated Scanner view from UX-01. Preserve classic layout as a fallback, legible MAIN/SUB and RX/TX status, protected indicators, scope/DR/recording behavior and physical-key navigation. Redesign native layout only where drawing and runtime ownership are verified.
- [ ] **UX-13 — Navigation & Favorites:** remember last menu/selection during a session, add Favorite Settings, recent frequencies, configurable QUICK shortcuts, and **Select from All Repeaters** in DR Quick Menu ([#65](https://github.com/grayhex/ID52Mod/issues/65)) where storage and callback behavior are validated. Keep a clear route back to the full stock menu.
- [ ] **UX-14 — Custom Keys & Lock Pro (#33 / SC-08):** offer a small allowlist of non-transmit short/long-press shortcuts including PLUS **`MAIN (B)`** band toggle ([#65](https://github.com/grayhex/ID52Mod/issues/65)) with visible assignments, stock reset and predictable cancel/lock behavior. Preserve PTT, SQL/Safe Mode, emergency and protected controls; never weaken stock safety locks.
- [ ] **UX-15 — Auto Theme, Screen Saver & Smart Backlight:** optional RTC-based day/night switching, PLUS **Screen Saver (`OFF / 1..60 min`)** ([#65](https://github.com/grayhex/ID52Mod/issues/65)), and configurable UI backlight behavior via verified stock display APIs. Preserve manual override, power-save behavior and low-battery constraints.
- [ ] **UX-16 — Status Bar Manager & System Dashboard:** configurable optional indicators while retaining critical warnings, live module status, version/build, Safe Mode state and supported diagnostics. Add SD Card Info (capacity/free space and recording status where available), clear USB/Bluetooth connection status and actionable stock error messages. No scanning of private recordings or unsupported connection claims.
- [ ] **UX-17 — Power & Profile UX:** refine Battery Pro and Radio Profiles controls, explain the difference between battery voltage and remaining capacity; estimate runtime only if load/voltage measurements support it. Investigate reported volume restoration surprises using stock settings APIs and safe bounds; no hidden gain or TX modifications.
- [ ] **UX-18 — Consistency pass:** unify lists, dialogs, confirmations, empty/error states, scrolling, focus, back/cancel semantics, EN/RU terminology, spacing and typography across all new and stock-facing screens. Remove redundant steps; document key shortcuts and actual navigation.

### v1.0 RC / v1.0 — Stable ID52Mod

- [ ] Release the accumulated, hardware-validated subset of Modern UI, Essentials and Scanner Pro. Unverified advanced features stay experimental or disabled.
- [ ] Document supported 1.26/1.27 inputs and model-specific hardware validation (do not generalize one tested radio to all variants), feature navigation, limitations, settings compatibility and recovery.
- [ ] Qualify clean installation/update and owner-approved rollback, long-duration stability, both themes/languages, protected controls, stock FM/AM/D-STAR operation and receive/recording performance. No regression in safety-critical behavior.
- [ ] Publish versioned source/tools, portable Builder, release notes and support/test matrix; never distribute proprietary firmware or generated vendor-derived binaries.
- [x] Implement the GitHub Pages BYOF builder (#54), reusing the release registry, verified patch format and browser patcher. Stage the public site with an empty release catalog and the build disabled.
- [ ] Approve the first public release and stage its hardware-verified patch and manifest. Check the published browser build against the reference DAT SHA-256 and the installation and rollback guide.
- [ ] Run an end-to-end usability acceptance pass: frequency entry, find/hold/save/resume, group selection, channel search, replay and theme switching. Verify both themes and languages, physical-key behavior, first-run discoverability and recovery documentation. No placeholder features in the stable build.

## Companion track (independent of native betas)

- [ ] **P0/P1:** owner-approved read-only CI-V physical benchmark on stock radio (separate from firmware updates). Enable only the verified query allowlist, capture timing, disconnects, missing samples and receiver attribution. Preserve no-write/PTT/retune restrictions; validate importers with redacted real SD samples.
- [ ] **P1:** unify Studio, ChannelBook, Discovery, Replay and live telemetry into a convenient local UI; support documented compatible CSV exports, **order-preserving Repeater List CSV import/merge ([#64](https://github.com/grayhex/ID52Mod/issues/64))**, and actual RF Log imports once Beta 6.5 is qualified.
- [ ] **P2 / v1.1+:** Theme & Localization Studio inside Builder: palette/waterfall editors, licensed icon/font packs, translations and presets with existing regression checks.

## Later releases / research backlog (no implementation promises)

- **R-01 / Apps:** native application feasibility after proven task, memory and storage APIs; no multiboot or overlay loader commitment.
- **R-02 / Digital audio:** APRS RX and M17 feasibility using reference samples, then measured host audio/baseband access and DSP/CPU budgets. KISS, autonomous digital modes and transmit support are not committed features.
- **R-03 / Hardware limits:** document limits of true Close Call, P25/DMR/NXDN, trunking, SSB, raw IQ/SDR and rated reception range. No RF-limit or calibration modification.
- **Additional donor research:** ID-52 PLUS comparison is complete ([id52-plus-portability.md](docs/research/id52-plus-portability.md), [#58](https://github.com/grayhex/ID52Mod/issues/58), actionable ports tracked in [#61](https://github.com/grayhex/ID52Mod/issues/61)–[#65](https://github.com/grayhex/ID52Mod/issues/65)); IC-R15 comparison is complete ([SC-01](docs/reverse-engineering/sc01-donor-comparison.md)). ID-50 and IC-R30 remain optional if verified official binaries become available; no cross-model firmware transfer.

## Release gates and agent execution

Follow [AGENTS.md](AGENTS.md) and [hardware acceptance](docs/hardware-acceptance.md). Owner authorization covers local experimental UI-only DATs (`1.26` and `1.27`) and, on official `1.27` (Beta 4+), strictly non-RF/non-TX/non-calibration/non-boot-block native RXv2 patches gated by the Boot `[SQL]` Safe Mode kill-switch, isolated RX execution tests, headless Ghidra disassembly, and forward/rollback simulation. Physical CI-V still requires separate approved scope. No changes to RF/TX, calibration, update authenticity, boot block or safety mechanisms. No proprietary firmware in Git or releases.

One agent should work sequentially: confirm Beta 5 Final hardware baseline, then Beta 6–9 in order and v1.0 qualification. Prioritize the core Scanner Pro runtime over cosmetic polish; ship small independently testable UI changes with their underlying functionality. Independent host-side tasks or read-only research can proceed when blocked on owner validation. Reuse existing models as test oracles rather than creating more standalone demos.

**UI/UX acceptance for UX-01–18:** native 320 × 280 RGB565 screens, Daylight Teal/Night Amber and EN/RU, dial/D-pad/ENT/CLR/QUICK navigation (no touch assumptions), explicit state and cancel/back behavior, safe empty/error states, no clipped text or lost focus, no dummy actions. Record actual key sequences and task completion steps before/after, memory/stack/flash budget and redraw latency. Reuse stock handlers where possible and test Safe Mode, return to stock UI and regression of receive/scan/recording performance. Validate on hardware separately from offline previews; defer unsupported controls rather than inventing live data.

For every feature, distinguish **RE complete → offline prototype → native implementation → hardware validated**. Report input hashes, memory/ABI evidence, modified ranges, actual test results and unresolved blockers. Keep the current deterministic build, reversal, regression and rollback checks; record physical results separately from simulations. Use small reviewable PRs and update this roadmap only when the stated gate is met.

## References

[Icom ID-52A](https://www.icomjapan.com/lineup/products/ID-52A/) · [IC-R15](https://www.icomjapan.com/lineup/products/IC-R15/) · [Uniden SDS100](https://uniden.com/products/sds100) · [F4HWN](https://github.com/armel/uv-k1-k5v3-firmware-custom) · [M17 specification](https://github.com/M17-Project/M17_spec).
