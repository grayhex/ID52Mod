<div align="center">
  <h1>ID52Mod</h1>

  <p><strong>Modern UI &amp; native Essentials firmware mod for the original Icom ID-52A / ID-52E.</strong></p>
  <p>Daylight Teal &amp; Night Amber themes, full Russian localization, retro analog FM Radio, live Battery &amp; S-Meter telemetry — all controlled from a dedicated menu with one-button Safe Mode.</p>

  <p>
    <a href="#what-you-get">Features</a> ·
    <a href="#screenshots">Screenshots</a> ·
    <a href="#installation">Installation</a> ·
    <a href="#safe-mode--rollback">Safe Mode &amp; Rollback</a> ·
    <a href="ROADMAP.md">Roadmap</a> ·
    <a href="https://github.com/grayhex/ID52Mod/releases">Releases</a> ·
    <a href="README.ru.md">Русский</a>
  </p>

  <p>
    <a href="releases/registry.json"><img src="https://img.shields.io/badge/target-Icom%20ID--52A%2FE%201.27-0c6d76" alt="Target: Icom ID-52A/E 1.27"></a>
    <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/release-Beta%206-f5a623" alt="Release: Beta 6"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT license"></a>
  </p>

  <p><img src="docs/media/hero-showcase.png" alt="ID52Mod Beta 5 Showcase" width="840"></p>
</div>

> **Important:** ID52Mod targets the **original Icom ID-52A / ID-52E only** (not ID-52A/E PLUS). RF behavior, transmit limits, calibration, resident boot block, and update safety checks are never modified.

## What you get

- **Scanner Pro Alpha (Beta 6): Dedicated Scan Screen, RF Event Log / Discovery & Quick Save.** Track active RX carriers in a zero-heap static `128 × 32 B` SRAM ring (deduplicated by frequency with hit count, duration, peak S-meter, VFO A/B, mode, and known MR vs unknown VFO tags), inspect live signal/scan telemetry on the **Dedicated Scan Screen** (with stock Pause Timer **Hold/Resume**, stock **Temp Skip**, **Quick Save**, and **RF Discovery**), and jump straight into stock **Add Write** (`MW` next free slot) from **`[QUICK]`**, **Scan Screen**, or **RF Discovery**.
- **Smart `[QUICK]` Menu + 1-tap Theme switch.** Top contextual actions (**`<<Scan Screen>>`**, **`<<RF Discovery>>`**, **`<<Quick Save Ch>>`**) plus **`<<Theme: Daylight/Night>>`** at the bottom of `[QUICK]` (100% hidden in Safe Mode) — keeping `ID52Mod` focused on features without redundant theme toggles.
- **Scrollable Main Menu List (`RIGHT` enters item) & unified crisp submenu typography.** All 11 Main Menu items render in a scrollable 6-row list where **D-pad `RIGHT`** enters the highlighted item (just like `[ENT]`, while the Main Dial still scrolls and 3×3 Grid keeps arrow selection), and stock submenus + all procedural `ID52Mod` pages share the same crisp compact Inter typography (`16.5–17.0 pt`).
- **Native Battery Pro & S-Meter Pro.** Factory-calibrated status-bar voltage (`8.0V`, Live/10s/1m cadence, Min/Max), dual-VFO S-Meter peak-hold (`1s/3s/Hold`), and carrier-accurate RX hit counting driven by real squelch-open transitions (`[R6] & 0x06`).
- **Radio Profiles.** Four one-tap non-TX presets (**Daylight Field**, **Night Stealth**, **Bench Monitor**, **Classic Minimal**) applying theme, Battery Pro, S-Meter Pro, FM Radio, Scope, and Menu Style together.
- **Retro Analog FM Radio Mode.** Light ivory/brushed-silver tabletop radio in **Daylight Teal** and dark ebony/amber console in **Night Amber**, with live red moving needle (`88–108` / `76–108 MHz`), 10-block meter, and `FM`/`ATT` badge — while **FM Radio ON** stays 100% stock.
- **Unified Language, Clean Channel Naming & Unclipped Russian Dialogs.** Single **Language (`Язык`)** setting, clean English `ABC` Channel Name editor, 17 `MR/MW` Russian fixes, and tightened Firmware Update / SD Card Russian dialogs.
- **Resource Budget Guard & Hardware Safe Mode (`[SQL]`).** Dedicated Flash/SRAM/Stack/Redraw budget tracking ([Resource Budget](docs/reverse-engineering/resource-budget.md), `162.4 KiB` free native Flash, `63.9 KiB` free static SRAM); hold **`[SQL]`** at power-on to bypass all native hooks cleanly.

**[Frequency Packs](frequency-packs/README.md)** · Offline Russian RX catalog with Moscow and Moscow Oblast, 154 distinct tunings, a compact binary and optional Icom memory CSV. Firmware integration is pending.

## Screenshots

### Essentials Hub & Live Module Controls (11th Main Menu)

<div align="center">
  <img src="docs/media/essentials-hub.png" alt="ID52Mod Essentials 2x2 Hub and Modules" width="840">
</div>

### Retro Analog FM Radio Mode (Daylight & Night)

<div align="center">
  <img src="docs/media/fm-radio-themes.png" alt="ID52Mod FM Radio Daylight and Night" width="840">
</div>

### Vector Main Menu Icons & 11th `ID52Mod` Tile

<div align="center">
  <img src="docs/media/menu-icons-showcase.png" alt="ID52Mod Vector Main Menu Icons" width="840">
</div>

## Installation

ID52Mod follows a strict **Bring Your Own Firmware (BYOF)** policy — this repository and its releases **never distribute proprietary Icom `.dat` binaries**. You combine your own official `52E127.dat` with a compact `.id52patch` diff locally to produce an installable firmware file.

### Firmware Builder on GitHub Pages

Open the [ID52Mod Firmware Builder](https://grayhex.github.io/ID52Mod/) and select the original DAT extracted from Icom's ZIP. Choose a published ID52Mod release, then build and download the verified DAT. The firmware is processed in your browser. The release selector and build are disabled until a public release is approved.

### Option 1 — Local browser BYOF patcher

1. Download the official Icom **ID-52A/E `1.27`** firmware (`52E127.dat`) from Icom's website.
2. Download `id52mod-beta5-1.27.id52patch` from [Releases](https://github.com/grayhex/ID52Mod/releases).
3. Serve `web/byof-poc` over `http://localhost` (browsers block ES module imports on `file://` URLs):

```bash
python3 -m http.server 8000 --directory web/byof-poc
```

4. Open `http://localhost:8000` in any modern browser, select `52E127.dat` and `id52mod-beta5-1.27.id52patch`, and download the generated `52E12750.dat` (SHA-256 verified automatically in-browser).

### Option 2 — Local CLI Builder (Python 3.10+)

```bash
# Apply a release .id52patch locally to your official 52E127.dat
python3 tools/id52_release.py apply 52E127.dat id52mod-beta5-1.27.id52patch --out 52E12750.dat
```

Or build everything from source (requires Pillow + CairoSVG + `Inter-SemiBold.otf`):

```bash
python3 tools/id52_release.py build 52E127.dat --font Inter-SemiBold.otf --out work/release_b5 --accept-hardware-risk
```

### Flashing onto the radio (microSD card)

1. **Back up your settings first:** `MENU → SET → SD Card → Save Setting` (saves `.icf` on your microSD card).
2. Copy the generated `52E12750.dat` into the **`ID-52`** folder on the microSD card (keep a copy of the official `52E127.dat` on the card too for instant rollback).
3. Charge the battery above 70% or connect external DC power.
4. On the radio, open **`MENU → SET → SD Card → Firmware Update`**, select `52E12750.dat`, and confirm.
5. Wait until the update completes and the radio reboots cleanly to the `1.27 mod by grayhex beta 5` splash screen.

## Safe Mode & Rollback

- **Instant Safe Mode:** Power off the radio, then **hold the side `[SQL]` button while turning it on**. Every custom native hook (Menu-11, Battery Pro, S-Meter Pro, Retro FM Radio, and Scope tweaks) is bypassed back to stock code for that session.
- **Full rollback to official Icom firmware:** Select your original `52E127.dat` in **`MENU → SET → SD Card → Firmware Update`**. ID52Mod preserves the radio's resident boot block (`0xffffe000–0xffffffff`) and rollback floor untouched, so returning to stock `1.27` is always supported.

## Compatibility

| Official base firmware | UI-only build | Native RX Essentials (`Beta 5`) | Status |
|---|---|---|---|
| **Icom ID-52A / ID-52E `1.27`** | Yes | **Yes** (`Battery Pro`, `S-Meter Pro`, `FM Radio Pro`, `Scope & UI`, `[SQL]` Safe Mode) | Primary target |
| **Icom ID-52A / ID-52E `1.26`** | Yes (`beta-3-ui`) | No | UI-only supported |
| **Icom ID-52A / ID-52E PLUS** | No | No | Not supported |

## For developers & contributors

All reverse-engineering documentation, architecture notes, research logs, offline companion tools, and tests live inside the repository:

- **[Roadmap](ROADMAP.md)** · **[Changelog](CHANGELOG.md)** · **[Release Registry](releases/registry.json)**
- **[Technical Docs & Research Log](docs/RESEARCH_LOG.md)** · **[Native RX Architecture](docs/reverse-engineering/native-beta4-foundation.md)** · **[Builder Guide](docs/builder.md)**
- **[Companion Scanner Tools](docs/companion-tools.md)** · **[Virtual Lab](docs/virtual-lab.md)** · **[Contributor Rules](AGENTS.md)**

```bash
# Run the full test suite (179 unit tests including RXv2 execution & BYOF parity)
python3 -m unittest discover -s tests -v
```

## Legal & safety

ID52Mod is an independent open-source project not affiliated with Icom Inc. Installing modified firmware is at the owner's own risk. No copyrighted Icom firmware binaries or extracted proprietary assets are hosted in this repository. Licensed under the [MIT License](LICENSE).
