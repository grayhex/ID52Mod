# ID52Mod roadmap

Custom firmware and companion tools for the **original Icom ID-52A / ID-52E** (not PLUS), based on official firmware 1.26 and 1.27.

**Current milestone: Beta 4.5 — Native RX Foundation, `[SQL]` Safe Mode, FM Radio UI Redesign & Russian Font/String Polish (1.27).** Baseline: **Beta 3** ([PR #51](https://github.com/grayhex/ID52Mod/pull/51)) was accepted on physical ID-52A/E hardware on 2026-12-07, and **Beta 4** (`52E127B4.dat`) booted cleanly and executed native RXv2 code (`ID52Mod` / `Мод` 11th tile + Native Apps Hub) on physical hardware on 2026-12-07. **Beta 4.5** (`52E12745.dat`, Bank `1.85`/`3.36`) switches Safe Mode to physical side `[SQL]`, fixes Band Scope edge-frequency overlap, delivers a redesigned full-canvas vintage FM Radio UI, patches Font 0 (`34 px` gray2) with Inter Cyrillic, and fixes all 145 truncated `{ptr, u8_len}` Russian descriptors. UI-only builds retain `1.26` and `1.27` compatibility.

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
| Essentials (#29–#34) | Six RE traces, Python prototypes and previews: Quick Menu Pro, Battery Pro (voltage only), S-Meter Pro, Instant Replay Lite, Custom Keys, Radio Profiles. **None integrated into the radio's executable code yet.** [Status audit](docs/essentials-status.md) |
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
| Beta 4.5 ([PR #53](https://github.com/grayhex/ID52Mod/pull/53)) | Boot `[SQL]` Safe Mode (`0x0004BE1E` bit 0 + `key_code 0x01`), Band Scope opaque edge-frequency fix, redesigned full-canvas vintage FM Radio UI (`0xFFF14B34`), Font 0 (`34 px`) Inter Cyrillic, and 145 `{ptr, u8_len}` Russian descriptor length fixes (`52E12745.dat`, Bank `1.85`/`3.36`) | Offline verified (`RxCpu` 10/10, headless Ghidra 11.3.2 664 insns / 19 hooks, `Beta 4 -> Beta 4.5` & stock rollback simulation); **physical hardware test pending** |

Beta 3 baseline: **507/842 rasters (60.2%)**, 414 Inter UI glyphs, 77 frequency masks, 23 text ramps, 14 meter/scope colors, two waterfall palettes, 1,305 translated strings and 3,677 reversible edits. PR #51 reports 10/10 UI gates and 164 tests + 43 subtests passing on the offline toolchain. The compact card layout remains a design study where native geometry is not established. Coverage is not a target to redraw every asset.

## Release plan

Each beta inherits previously accepted features. The numbers below are planned milestones, not release dates or claims of completed implementation. If a gate fails, issue a focused fix beta or defer the blocked feature; never ship a dummy menu or label an offline model as a native feature.

| Milestone | Primary user-visible goal |
|---|---|
| Beta 3 | Complete and validate Modern UI |
| Beta 4 | First native feature: Battery Pro |
| Beta 5 | Essentials: Quick Menu, S-Meter and everyday controls |
| Beta 6 | Scanner Pro Alpha: RF Log and Discovery |
| Beta 7 | Scanner Pro Beta: Smart Scan, Quick Groups, Spectrum and Replay |
| Beta 8 | Advanced scanner: GPS groups, extended catalog feasibility and signal tools |
| v1.0 | First stable Modern UI + Essentials + validated Scanner Pro release |
| v1.1+ | Advanced features and research-led extensions |

### Beta 3 — Modern UI acceptance (P0, accepted 2026-12-07)

- [x] Owner tested both themes, selected rows, English/Russian switching, long Russian strings, main menu, splash, operating layouts, scope, recordings and persistence on original ID-52A/E (`52E127B3.dat`, SHA-256 `f9de9626062162d9e15377d68498c12a3fd45d2cef46b50f166c126d463bd729`, base `1.27`) and confirmed Beta 3 acceptance; logged two follow-up visual refinements (smaller Russian Settings font and light Daylight Band Scope backdrop), both delivered in Beta 4.
- [ ] Complete the clean Windows 11 official-input Builder smoke test; verify packaging, dependencies, reports and recovery documentation. Standalone executable is optional until clean-host validation.
- [x] Recorded known-good UI baseline (Beta 3 accepted; stock `52E127.dat` backup preserved and verified bit-for-bit rollback simulated).

### Beta 4 / 4.5 — Native RX Foundation, FM Radio UI & Polish (P0, current)

Target: prove safe native RXv2 code execution on official `1.27` with a Boot `[SQL]` Safe Mode kill-switch, deliver all Beta 3/4 hardware visual refinements (Daylight Band Scope backdrop + opaque edge frequencies, redesigned vintage FM Radio screen, Font 0 Inter Cyrillic, 145 unclipped Russian descriptors), and add the 11th Main Menu tile (`ID52Mod` / `Мод`) opening the Native Apps Hub before integrating Battery Pro & Essentials.

- [x] Establish native-code prerequisites (R-01) on `1.27`: `_INITSCT` linker-proven free SRAM block (`0x0005F000..0x0005F01F`, 0 literal refs), erased flash slab (`0x1A0000..0x1E6777`, limit `0x1F0000`), deterministic RXv2 Big-Endian assembler (`src/id52mod/native_rx.py`), exhaustive `RxCpu` execution tests (`tests/test_native_beta4.py`), and independent headless Ghidra 11.3.2 (`RX:BE:32:RXv2`) disassembly of all 19 hook sites and 664 instructions. [Native Beta 4/4.5 report](docs/reverse-engineering/native-beta4-foundation.md)
- [x] **Physical hardware milestone (2026-12-07):** Beta 4 (`52E127B4.dat`) booted cleanly on original ID-52A/E and executed native RXv2 code (`ID52Mod` / `Мод` 11th Main Menu tile & Native Apps Hub stub screen).
- [x] Build & verify **Beta 4.5** (`52E12745.dat`, Bank `1.85`/`3.36`): Boot `[SQL]` Safe Mode kill-switch (boot-held + first-key), Band Scope opaque edge-frequency pill fix (`0xFFF0B718`/`0xFFF0B770`), redesigned full-canvas FM Radio screen (`0xFFF14B34`, vintage radio artwork + `FM РАДИО` pill + compact `101.2 MHz` + live 12-bar stepped signal meter + volume bar yield), Font 0 (`34 px`) Inter Cyrillic, and 145 `{ptr, u8_len}` Russian descriptor length fixes.
- [ ] **Owner hardware validation of Beta 4.5:** confirm `[SQL]` Safe Mode boot bypass, No-Waterfall Band Scope edge-freq fix, redesigned FM Radio screen (Day/Night, ATT, Volume), and unclipped `Выключение...` / `Зарядка` with Inter Font 0 `ч` on physical ID-52A/E.
- [ ] **Next (Beta 5 prep — First Native Feature: Battery Pro):** once Beta 4.5 passes hardware acceptance, trace live voltage telemetry refresh cadence outside the stock Voltage screen and render live voltage readout inside the operating screen / `ID52Mod` hub.

### Beta 5 — Essentials (P0/P1)

- [ ] Quick Menu Pro (#29): fixed safe action ordering first, verified menu navigation and stock-handler reuse; configurable order only after settings persistence is understood.
- [ ] S-Meter Pro (#31 / SC-07): per-VFO relative peak hold, RX timer and bounded history after validating true RX events, UI cadence and RAM ownership; no uncalibrated dBm.
- [ ] Custom Keys (#33 / SC-08): limited non-transmit shortcuts; preserve stock protected keys and lock semantics. Radio Profiles (#34): named presentation/audio/receive-scan settings using traced apply callbacks; persistence only after validation.
- [ ] Add last-active VFO and scan-resume controls where their state ownership is proven. Expose genuinely implemented options in the radio and document navigation.
- [ ] Qualify each native change separately, then test interaction with all accepted features.

### Beta 6 — Scanner Pro Alpha (P1)

- [ ] **Scan Engine RE / benchmark:** trace the real scan scheduler, state transitions, squelch/RX event origin, active receiver attribution, priority, skip, hold/resume and existing recorder notification path. Measure stock channel/VFO scanning throughput, settling, Dual Watch and SD recording impact in a controlled owner-run receive-only test.
- [ ] **RF Event Log / Discovery (SC-02):** integrate confirmed RX events and bounded records, known/unknown channel classification, hit count, duration, peak relative level and optional recording association. Start with stock logger reuse where feasible; prove memory and asynchronous SD-worker ownership before adding buffers or writes. Handle overflow, absent/full SD, power cycle and ambiguous metadata.
- [ ] Provide a native session summary and export usable by ID52 Studio. Validate against controlled reference signals and baseline scan/audio timing; do not claim non-blocking I/O from a Python simulation.

### Beta 7 — Scanner Pro Beta (P1)

- [ ] **Smart Scan / Quick Groups (SC-03):** named linked groups, favorites, temporary avoids, existing persistent skip, hold/resume presets using stock scheduler and settings APIs. Preserve priority and validated channel limits.
- [ ] **Spectrum Pro (SC-06):** channel-name overlays, peak markers and recent-level history on traced 31/41-bin scope geometry. Validate actual sample data, clipping, refresh budget and no scan slowdown; no wider bandwidth or SDR claims.
- [ ] **Instant Replay Lite (SC-05 / #32):** shortcut to last completed recording through the stock player, safe return, recording/SD conflict handling. Defer a rolling audio buffer until audio access and concurrent playback are proven.
- [ ] Validate feature combinations, real menu access, scan speed and long-running recording/scan sessions on hardware.

### Beta 8 — Advanced Scanner (P2, conditional)

- [ ] **GPS Location Scan (SC-04):** verified position events and location-based receive groups with radius, hysteresis, stale/no-fix fallback and manual override.
- [ ] Investigate SD-backed active channel sets and safe import/selection of larger catalogs; no claim of removing stock memory limits until ownership is established.
- [ ] **Near Signal Finder (SC-07):** measure relative signal history, sequential sweep latency and missed bursts. Not equivalent to true wideband Close Call; calibrated dBm only if measured.
- [ ] Evaluate genuine rolling Replay only if RAM, audio access, concurrency and SD performance permit.

### v1.0 — Stable ID52Mod

- [ ] Release the accumulated, hardware-validated subset of Modern UI, Essentials and Scanner Pro. Unverified advanced features stay experimental or disabled.
- [ ] Document supported 1.26/1.27 inputs and model-specific hardware validation (do not generalize one tested radio to all variants), feature navigation, limitations, settings compatibility and recovery.
- [ ] Qualify clean installation/update and owner-approved rollback, long-duration stability, both themes/languages, protected controls, stock FM/AM/D-STAR operation and receive/recording performance. No regression in safety-critical behavior.
- [ ] Publish versioned source/tools, portable Builder, release notes and support/test matrix; never distribute proprietary firmware or generated vendor-derived binaries.

## Companion track (independent of native betas)

- [ ] **P0/P1:** owner-approved read-only CI-V physical benchmark on stock radio (separate from firmware updates). Enable only the verified query allowlist, capture timing, disconnects, missing samples and receiver attribution. Preserve no-write/PTT/retune restrictions; validate importers with redacted real SD samples.
- [ ] **P1:** unify Studio, ChannelBook, Discovery, Replay and live telemetry into a convenient local UI; support documented compatible CSV exports and actual RF Log imports once Beta 6 is available.
- [ ] **P2 / v1.1+:** Theme & Localization Studio inside Builder: palette/waterfall editors, licensed icon/font packs, translations and presets with existing regression checks.

## Later releases / research backlog (no implementation promises)

- **R-01 / Apps:** native application feasibility after proven task, memory and storage APIs; no multiboot or overlay loader commitment.
- **R-02 / Digital audio:** APRS RX and M17 feasibility using reference samples, then measured host audio/baseband access and DSP/CPU budgets. KISS, autonomous digital modes and transmit support are not committed features.
- **R-03 / Hardware limits:** document limits of true Close Call, P25/DMR/NXDN, trunking, SSB, raw IQ/SDR and rated reception range. No RF-limit or calibration modification.
- **Additional donor research:** ID-50, ID-52 PLUS and IC-R30 if verified official binaries become available; IC-R15 comparison is complete, no cross-model code/firmware transfer.

## Release gates and agent execution

Follow [AGENTS.md](AGENTS.md) and [hardware acceptance](docs/hardware-acceptance.md). Owner authorization covers local experimental UI-only DATs (`1.26` and `1.27`) and, on official `1.27` (Beta 4+), strictly non-RF/non-TX/non-calibration/non-boot-block native RXv2 patches gated by the Boot `[BACK]` Safe Mode kill-switch, isolated RX execution tests, headless Ghidra disassembly, and forward/rollback simulation. Physical CI-V still requires separate approved scope. No changes to RF/TX, calibration, update authenticity, boot block or safety mechanisms. No proprietary firmware in Git or releases.

One agent should work sequentially: finish Beta 3 acceptance preparations, then Beta 4 native foundation and first feature, then Beta 5–8 in order. Independent host-side tasks or read-only research can proceed when blocked on owner validation. Reuse existing models as test oracles rather than creating more standalone demos.

For every feature, distinguish **RE complete → offline prototype → native implementation → hardware validated**. Report input hashes, memory/ABI evidence, modified ranges, actual test results and unresolved blockers. Keep the current deterministic build, reversal, regression and rollback checks; record physical results separately from simulations. Use small reviewable PRs and update this roadmap only when the stated gate is met.

## References

[Icom ID-52A](https://www.icomjapan.com/lineup/products/ID-52A/) · [IC-R15](https://www.icomjapan.com/lineup/products/IC-R15/) · [Uniden SDS100](https://uniden.com/products/sds100) · [F4HWN](https://github.com/armel/uv-k1-k5v3-firmware-custom) · [M17 specification](https://github.com/M17-Project/M17_spec).
