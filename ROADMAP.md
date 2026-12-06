# ID52Mod roadmap

## P0 · Firmware Research Toolkit

- [x] Preserve the DAT/ZIP unpacker CLI and test container failures, Autokey and LZSS with synthetic fixtures.
- [x] Match complete reference manifests for official 1.26 and 1.27 and compare stored hashes and decoded bytes.
- [x] Verify experimental in-memory codec round trips and run synthetic tests in GitHub Actions.
- [x] Document the official settings backup and restoration workflow.
- [x] Expand container verification to official 1.23, 1.25, 1.26 and 1.27. Add reproducible header-marker and trailer-control reports with decoded component identity groups.
- [x] Locate vendor guidance for interrupted updates. The Advanced Manual directs damaged-firmware cases to Icom distributor repair. See [the reviewed recovery sources](docs/reverse-engineering/update-recovery.md).
- [x] Determine the meaning of the DAT trailer and the runtime roles of the payload banks associated with header fields 5–7. Disassembly confirms `38 67` is a static 2-byte `memcmp` constant (`0xffe034b4`), resolves header fields 4–7 to four exact 128 KiB-aligned external NOR flash banks (`0x05000000`–`0x05fbffff`), and documents the full update validation and resident boot-block behavior in [the firmware update audit](docs/reverse-engineering/firmware-update.md).

## P1 · Reverse engineering

- [x] Reproduce the RX big-endian headless import with a pinned Ghidra and processor extension.
- [x] Corroborate the component 1 base and vector locations with boot disassembly and literal references. Record component 2 Thumb evidence.
- [x] Trace the generic text decoder, font lookup and measurement code, plus a 4 bpp text compositing path.
- [x] Identify the separate speech, display and system language records and their shared option directory.
- [ ] Follow individual menu call sites to determine their font IDs, decoder modes, text ownership and clipping constraints.
- [x] Trace the reset-to-application transfer in official 1.23, 1.25, 1.26 and 1.27. The bounded RX probe verifies the direct call at 0xffffe2ed to 0xffe00430 and the application vector-base setup.
- [x] Trace the Firmware Update path, DAT authenticity checks, Autokey key derivation, and resident 8 KiB boot-block recovery behavior across official 1.25, 1.26 and 1.27 ([issue #18](https://github.com/grayhex/ID52Mod/issues/18)). Confirmed unkeyed per-component MD5 + static constants (no cryptographic signature on the Main CPU path) and power-loss bank-copy resume only (no owner SD/USB recovery loader in `0xffffe000`–`0xffffffff`). See [the firmware update audit](docs/reverse-engineering/firmware-update.md).
- [ ] Confirm component 3 architecture and exact hardware identities. The [four-release container and startup study](docs/reverse-engineering/container-and-startup.md) records the current evidence and unresolved version-bank roles.
- [x] Trace the component 1 image-ID lookup into both component 4 image tables and verify the image record boundaries.
- [x] Trace native image descriptors into opaque and color-keyed draws, the 320 × 280 framebuffer geometry, and theme-dependent image selection.
- [ ] Trace individual screens and callers for image roles, keys and horizontal clipping.

## P1 · Graphics and Resource Explorer

- [x] Survey 16-bit pixel row periods and validate 55- and 36-pixel RGB565 raster regions with byte-level and visual evidence.
- [x] Generate a local searchable contact sheet with offsets, dimensions, format and confidence. Include raw stride and pixel format controls in the CLI.
- [x] Export the 842 native RGB565 images and identify the component 4 glyph table and its 2-bit and 4-bit packed formats.
- [x] Resolve native glyph metrics, determine Shift-JIS coverage for Russian and identify RGB565 text color ramps.
- [ ] Map menu and image palettes to individual elements. Locate any compressed graphics.

## P2 · UI modding

- [x] Add an offline Russian menu study with byte-budget and pixel-width checks.
- [x] Build a reversible offline patch format and before/after preview for fixed-size RGB565 images, uniquely owned glyphs, and text ramps.
- [x] Generate the initial Night Amber artwork, palette and Inter Cyrillic subset within native resource bounds.
- [x] Patch six bounded Japanese display labels with Russian text while preserving the original settings and speech options. Preview the intended two-choice UI offline.
- [ ] Isolate the display option table from speech and verify storage and validation for the native selector name.
- [ ] Expand Russian label coverage and establish safe relocation for longer strings.
- [x] Redraw the 38-image chrome bank and all 19 motifs in the first native image group.
- [x] Trace the native main-menu layout and replace all 120 icon and label rasters across both banks. Provide Russian rasters through the Japanese display branch and local 1× comparisons.
- [x] Restyle verified battery, channel and mode badges on the operating screen. Recolor the native Band Scope and waterfall and add Russian Quick and scope settings titles.
- [x] Confirm two native theme choices and produce Daylight / Teal and Night / Amber through one reversible recipe.
- [x] Restyle frequency digits and decimal points across seven verified sizes, qualify the font 5 aliases, and update S-meter and Bluetooth, GPS and SD states.
- [x] Trace and redraw status, settings, D-STAR/DR, recording, audio, FM Radio, band (`144`/`430`), and softkey chrome (**472 of 842** native rasters, **418** caller-qualified, `partially_patched_duplicates == []`). See [ui03-chrome.md](docs/reverse-engineering/ui03-chrome.md).
- [x] Trace and validate the five core operating-screen layouts (Single VFO, Dual Watch, Memory, D-STAR / DR, Band Scope) and resolve all six partially patched identical-pixel groups ([issue #19](https://github.com/grayhex/ID52Mod/issues/19)). See [the operating-layouts trace](docs/reverse-engineering/operating-layouts.md).
- [x] Unify UI typography across all three 4-bpp native text fonts (Fonts 2, 3 and 4: 414 baseline-locked Inter 4.1 SemiBold ASCII + Russian glyphs), harmonize secondary Ramp 1, and redraw all 32 traced D-STAR / DR `TO` and `FROM` widget roles (64 rasters).
- [ ] Validate the Night Amber menu appearance and display-language behavior on hardware when an authorized test path is available.

## Current milestone and evidence (2026-12-06)

The current combined UI recipe covers **486/842 native rasters (57.7%)**, **414 baseline-locked Inter-SemiBold UI glyphs** (Fonts 2, 3 and 4 across ASCII and Russian), **77 Inter frequency masks** (all 7 sizes), **7 harmonized RGB565 text ramps**, **14 S-meter & Band Scope palette color words**, **2 waterfall palettes**, and **95 verified bounded Russian titles** through **1,095 reversible edits**, with zero partially patched identical-pixel duplicates (`partially_patched_duplicates == []`). Native 320 × 280 proofs cover Single VFO, Dual Watch, Memory, D-STAR / DR, Band Scope (with and without waterfall), and Active Scan across both themes and both display branches using traced geometry, dividers, ramps and meter origins, plus 1× state galleries for all status, settings, recording, audio, DR, and Band Scope/Scan widgets. The compact frequency cards (`reference-*.png`) and SC-06 Spectrum Pro annotations (`concept-scope-pro-bank-*.png`) remain separate offline visual studies with no native data bindings. Russian uses the stock Japanese display branch. Hardware validation remains open.

Prioritize finishing the existing UI slice over adding native applications. A checked offline task does not imply runtime support. The 356 stock rasters include GPS waypoint/compass motifs, splash banners and secondary layouts; coverage is an inventory metric, not a target to redraw every pixel asset.

## P2 · Finish Modern UI (next implementation milestone)

- [x] **UI-01 — Resource triage and coverage.** Added a hash-bound inventory for all 842 images with per-screen recipe coverage, traced roles and states, theme bindings, rendering modes, priorities and explicit unresolved dispositions. It groups theme pairs, physical aliases and exact pixel duplicates independently. The [inventory workflow](docs/reverse-engineering/ui-inventory.md) exports a private searchable gallery and flags partially patched duplicates for caller research.
- [x] **UI-02 — Operating screen layout.** Traced the master operating-screen dispatcher (`0xfff1cc79` in 1.27 / `+8` in 1.26) and exact draw order, clipping, text ramps, theme bindings and coordinates for Single VFO, Dual Watch, Memory, D-STAR / DR and Band Scope (both waterfall Layout 2 and no-waterfall bottom-panel modes), and resolved all six previously partially patched duplicate-pixel groups (`[10, 193]`, `[29, 581]`, `[148, 166]`, `[536, 554]`, `[192, 407]`, `[580, 795]`) so `partially_patched_duplicates == []`. Generated deterministic 1× (`320 × 280`) native proofs for all five states across both themes and both display branches, keeping the compact frequency cards explicitly separated as an offline visual study. See [operating-layouts.md](docs/reverse-engineering/operating-layouts.md).
- [x] **UI-03 — Status, settings, D-STAR and media chrome.** Qualified and redrew every traced status-strip family (38 rasters, [status-strip.md](docs/reverse-engineering/status-strip.md)), all 32 D-STAR / DR `TO` & `FROM` roles (64 rasters, [operating-layouts.md](docs/reverse-engineering/operating-layouts.md)), and all 75 settings-list, checkbox, selected list-chevron, voice recording/playback, speaker `ON`/`MUTE`, FM Radio (`FM RADIO` / `FM РАДИО`), `144`/`430` band/channel-detail (closing 4 more duplicate groups), and softkey-cap roles (150 rasters, [ui03-chrome.md](docs/reverse-engineering/ui03-chrome.md)), verified by headless Ghidra disassembly on 1.26 and 1.27 with exact matte/row-gradient preservation and 1× normal/selected/idle/active comparison galleries in both banks.
- [x] **UI-04 — Localization completion.** All 414 ASCII and Russian glyphs across Fonts 2, 3 and 4 render on locked Inter 4.1 SemiBold baselines, and verified unique-ownership Japanese-branch Russian titles expanded from 17 to **95** across Settings (`SET`) root headers/icon-prefixed items (automatically preserving the 1-byte `0x01..0x1f` icon prefix), Quick Menu, Scan, D-STAR / DR, Display, Sounds, Time, SD Card, Bluetooth, Recording, and Band Scope with automated byte-budget and `<= 240 px` Font 3 pixel-width gates. English strings, speech/system-language behavior, selector renaming, and longer-string relocation remain untouched/gated. See [ui04-localization.md](docs/reverse-engineering/ui04-localization.md).
- [x] **UI-05 — Scope and scan presentation.** Traced the complete Band Scope (`0xfff0b4a3..0xfff0c28e`) and operating Scan/`SKIP` (`0xfff1b077`, `0xfff1b2ea`, `0xfff1b607`, `0xfff1ad0e`) presentation across 1.26 and 1.27 (`InspectId52ScopeScan.py`). Added two Band-Scope-exclusive palette words (`scope.sweep` word `11`, `scope.border` word `46`), contrast-audited `scope.grid`/`scope.center`/`scope.signal` and Ramp 2 (`SKIP`/`PSKIP`) across Daylight / Teal and Night / Amber, and qualified & redrew 7 dual-bank roles (14 rasters: color-keyed UP/LEFT/RIGHT tuning arrows `412–414` preserving `0xf81f`, `[F]` FIX `415`, `[S]` Scroll `416`, S-meter `MUTE` `390`, and top-row `A⚡` `231`), reaching **486/842 rasters (57.7%)** and **1,095 edits** with zero partial duplicates. Added native 1× proofs for Waterfall Band Scope, No-Waterfall Band Scope, and Active Scan, plus an explicitly separated offline SC-06 concept study (`concept-scope-pro-bank-*.png` and `docs/media/scope-scan-showcase.svg`) showing mocked channel-name annotations, peak markers, and frequency-hit summaries with no implied native data bindings. See [ui05-scope-scan.md](docs/reverse-engineering/ui05-scope-scan.md).
- [ ] **UI-06 — UI regression and release review.** The operator pass exports all 308 authored widget/chrome rasters, three native-position header fixtures, 1× settings/chrome/scope-scan state sheets and all seven traced operating/scope/scan screens across both themes and display branches. Build a native-resolution state gallery for both banks and both display branches, including low battery, active recording, no GPS, dual watch, D-STAR, scan and scope. Test clipping, RGB565 contrast, icon legibility, descriptor bounds, unchanged non-UI bytes, deterministic generation and byte-exact reverse on 1.26/1.27. Keep generated vendor-derived assets private. Publish tools and documentation, not flashable updates.
- [ ] **UI-07 — Hardware acceptance gate.** Document vendor recovery options and an owner-approved validation plan for display, controls, recordings, settings persistence and untouched normal radio operation. Until a safe authorized path is established, label all previews and patches offline-only; do not attempt flashing.

## P1 · Local Builder MVP ([issue #16](https://github.com/grayhex/ID52Mod/issues/16))

- [x] Add one portable CLI and a shared build service for verified official original ID-52A/E 1.26/1.27 ZIP/DAT inputs.
- [x] Check the full reference manifest, pinned font/SVG assets, Python dependencies and native Cairo, including a Windows setup and launcher.
- [x] Orchestrate independent recipe profiles, repeated generation, patch validation, before/after review, apply and exact reverse. Report input/output hashes, tools, options and approved spans.
- [x] Add a loopback browser UI with local file selection, build progress, cancellation, validation results, theme boards and output links. Clean temporary uploads and failed builds.
- [x] Add synthetic orchestration and HTTP tests, a Windows native-Cairo CI job, portable source ZIP packaging and [builder documentation](docs/builder.md).
- [ ] Smoke-test setup and a complete official-input build on a clean Windows 11 installation. Validate any standalone executable with its native DLLs and notices before distributing it.
- [ ] Establish the complete installable DAT format and integrity requirements and an owner-approved hardware acceptance/recovery path before adding installable output. Current builder artifacts are offline-only decoded resources and previews.

## P1 · Companion scanner tools (independent of native firmware changes)

These tasks can start now in parallel with UI work using stock exports, synthetic fixtures and documented interfaces. Icom documents QSO recording, GPS logs, microSD, USB audio and CI-V for the original ID-52. Exact fields, CSV/WAV metadata, command support, event cadence and access to individual receivers must be checked against the ID-52A/E manuals and samples rather than assumed.

- [ ] **ST-01 — Stock capability and data inventory.** Collect owner-supplied, redacted samples of QSO logs, audio recordings, GPS logs, memory/repeater CSV and settings exports where supported. Record schema, timestamps, receiver identifiers, frequency, mode, tone and signal metadata only when present. Build read-only parsers, synthetic fixtures and round-trip tests for supported exports. No vendor blobs or personal recordings in Git.
- [ ] **ST-02 — ID52 Studio / RF Activity Center.** Extend the local web explorer or add a small companion view for imported logs and recordings: timeline, hits per frequency/channel, duration, first/last seen, filters, playback and CSV export. Link recordings and GPS only where identifiers/timestamps support it; preserve unknown fields and distinguish incomplete sessions. Acceptance: deterministic import of fixtures, deduplication, correct counts and local-only processing.
- [ ] **ST-03 — ChannelBook and profiles.** Build an offline channel catalog with search, favorites, tags, categories, temporary/permanent avoid state, scan groups and named profiles. Validate against documented stock channel counts, allowed receive modes/steps and import formats; preview diffs and export only compatible subsets. Do not alter transmit parameters, calibration or settings on the device.
- [ ] **ST-04 — Location-aware channel planning.** Add coordinate/radius filtering and profile suggestions using imported GPS logs or manually selected positions. Use a user-maintained local channel catalog; validate coordinates, deduplicate and preview memory usage. No automatic retuning or device writes in this phase.
- [ ] **ST-05 — Replay and Discovery review.** Build playback of recent recorded clips and an offline discovery-session report that compares observed frequencies to a known catalog, ranks by hit count/duration and allows promotion to favorites. If stock recordings lack the required frequency metadata, show that limitation rather than infer it. Acceptance: useful review without live firmware modification.
- [ ] **ST-06 — Read-only CI-V telemetry feasibility.** Build a command/capability matrix from the exact original ID-52 reference guide; implement a mocked transport and a read-only polling prototype for documented status/frequency/mode/meter queries where available. Owner-approved hardware tests should measure latency, receiver attribution and missing samples; no PTT, retuning, settings writes or undocumented commands. Use imported logs when live data is unavailable.
- [ ] **ST-07 — Audio tools.** Prototype AF Scope, spectrogram and tone visualization using synthetic signals and owner-provided local audio or documented USB audio. Measure sample rate and signal path limitations; do not assume raw discriminator/IQ access. The first deliverable is a host-side tool, not native DSP code.

## P3 · Native Scanner Pro (gated by runtime reverse engineering)

Do not treat the existing fixed-size artwork editor as a native application SDK. All native behavior changes require a separate evidence gate: identify RX state/event callbacks, scan scheduler and input dispatch, storage ownership, memory/stack/timing budgets, and safe integration with stock UI. Maintain the offline-only boundary in AGENTS.md until a separately approved hardware path exists. First deliverable for each task is a documented trace plus a fixture-driven prototype; use host-side fallbacks where firmware support is not established.

- [ ] **SC-01 — Scanner primitives and donor comparison.** Compare official IC-R15 (and optionally IC-R30, ID-50 or ID-52 PLUS) containers, processor/OS evidence, resource formats and scan-related strings/call graphs. Establish similarity using hashes, structures and call-site evidence, not shared branding or USB drivers. Use official binaries locally; do not copy proprietary code or flash cross-model images. Trace stock ID-52 scan start/stop/hold, skip, squelch, receiver selection and recorder notifications. Produce a version-specific capability matrix.
- [ ] **SC-02 — RF event log / conventional Discovery.** Once events are corroborated, design a bounded RX activity record with frequency, receiver, time, duration and only available meter/tone/recording fields. Prototype aggregation, duplicate suppression, session summaries and known/unknown channel comparison. Establish storage limits, failure handling and receive/audio timing impact. Reuse stock scan and recording paths rather than changing RF behavior.
- [ ] **SC-03 — Smart Scan / Quick Groups.** Trace existing linked banks, scan edges, priority and skip behavior first. Prototype named multi-group selection, favorites, quick toggles, temporary avoids and hold/resume presets around stock scan behavior; avoid duplicating existing functions. Acceptance: deterministic selection, no unsupported channels and unchanged priority/receive timing until measured. Dynamic SD-backed active sets remain conditional on safe memory/storage ownership.
- [ ] **SC-04 — GPS Location Scan.** Determine whether the stock position and nearby-repeater logic can safely supply location events to a receive-only active-group selector. Prototype radius/hysteresis, stale/no-fix fallback and manual override. No automatic channel updates until scheduling and memory APIs are verified.
- [ ] **SC-05 — Instant Replay.** Prefer an index of existing closed recordings and a replay shortcut before attempting a rolling buffer. A native buffer requires proven audio access, concurrent storage/playback support and measured RAM/SD budgets. Preserve recording integrity and receiver behavior; fail safely on absent/full SD. Prototype recent-clip selection on synthetic fixtures first.
- [ ] **SC-06 — Spectrum Pro.** Use traced native scope sample and bin geometry to research channel-name overlays, peak/hold markers and recent level history. Measure refresh time and display budget; do not claim extra bandwidth, simultaneous FFT or true SDR. Acceptance: replayed stock-shaped sample fixtures and proven safe drawing bounds before runtime integration.
- [ ] **SC-07 — RX-only signal strength tools.** Prototype a signal-history graph and relative-strength meter using supported telemetry or traced samples. A calibrated dBm scale requires measurement against known reference signals; retain stock units otherwise. Near Signal Finder is a sequential search feasibility study only, not Uniden Close Call equivalence. Measure missed short signals and retune/settling time; no speed claims based on IC-R15.
- [ ] **SC-08 — Everyday controls.** Evaluate RX timers, last-active receiver indicator, scan-state resume, battery voltage/percentage (only if supported telemetry and calibration are available), and configurable non-transmit shortcuts. Trace each data source and state transition; mock up and test offline. Preserve stock PTT, alarms, transmit timers and safety behavior.

## Research backlog · capability probes, not committed features

- [ ] **R-01 — Native app feasibility.** Establish executable architecture, memory map, task ownership, drawing/input/storage interfaces and measurable free RAM before proposing an app ABI. Use host-side utility prototypes and licensed algorithms as a first step. No native overlay loader, multiboot or bootloader changes in the current scope.
- [ ] **R-02 — APRS / KISS and digital audio.** Assess documented host audio paths and access to appropriate baseband samples, sampling rate, CPU/DSP budget and coexistence with stock D-STAR. Start with offline APRS receive decoding on synthetic or permitted samples; evaluate host-side alternatives. Native APRS TX, digipeating and a native KISS TNC are not implementation commitments.
- [ ] **R-03 — Explicit hardware limits.** Document why true wideband Close Call, P25/DMR/NXDN, trunking, SSB, raw IQ/SDR and reception outside the rated hardware range are not promised. Do not change RF limits, calibration, transmission, authenticity checks or safety mechanisms. Revisit receive-only decoder feasibility only with independently verified hardware and data-path evidence.

### Feature references

- [Original ID-52A specifications and support documents](https://www.icomjapan.com/lineup/products/ID-52A/) — stock capability baseline; do not substitute PLUS specifications.
- [Icom IC-R15](https://www.icomjapan.com/lineup/products/IC-R15/) — auto-memory-write, group-link and favorite scanning concepts; not evidence of shared firmware.
- [Uniden SDS100](https://uniden.com/products/sds100) — conventional scanner workflow, discovery, replay and location-based scanning references.
- [F4HWN / Armel](https://github.com/armel/uv-k1-k5v3-firmware-custom) — RF Log, ChannelBook, profiles, spectrum and overlay-app inspiration; different architecture, no binary compatibility.

### Suggested agent execution order

1. UI-01 and UI-02, followed by UI-03/04/05 and the UI-06 regression gate.
2. In parallel, ST-01 → ST-02/03/05 → ST-04/06/07; these provide useful host-side features without native code changes.
3. SC-01 before any native Scanner Pro task. Prioritize SC-02 and SC-03 if the necessary paths are evidenced; otherwise retain companion implementations.
4. Keep the hardware gate and research backlog explicit. Each PR should report observed evidence, test results, remaining blockers and the next narrow experiment.
