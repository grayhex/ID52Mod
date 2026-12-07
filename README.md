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
    <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/release-Beta%205-f5a623" alt="Release: Beta 5"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT license"></a>
  </p>

  <p><img src="docs/media/hero-showcase.png" alt="ID52Mod Beta 5 Showcase" width="840"></p>
</div>

> **Important:** ID52Mod targets the **original Icom ID-52A / ID-52E only** (not ID-52A/E PLUS). RF behavior, transmit limits, calibration, resident boot block, and update safety checks are never modified.

## What you get

- **Two cohesive visual themes.** Switch freely between **Daylight Teal** (crisp high-contrast daytime palette with light waterfall and light FM console) and **Night Amber** (low-glare night palette designed for field and mobile operation).
- **Custom vector Main Menu + 11th `ID52Mod` tile.** Rebuilt vector icon pack with an integrated 11th Main Menu hub (**ID52Mod / Мод**) that opens an interactive 2×2 icon submenu.
- **Native Battery Pro.** Displays factory-calibrated battery voltage (`8.0V` / `13.8V`) directly in the top status bar (automatically yielding to the USB-COM icon), with live **ON/OFF** toggle, **Live / 10 sec / 1 min** refresh cadence, live 10-segment bar, session **Min / Max**, and **LI-ION / CHARGE / EXT DC** telemetry.
- **Native S-Meter Pro.** Independent **VFO A & VFO B peak-hold marker** drawn on top of the stock 14-segment S-meter, with **ON/OFF** toggle, **1 sec / 3 sec / Hold** decay rate, and one-press peak reset.
- **Retro Analog FM Radio Mode.** Opening **FM Radio Mode** launches a redesigned vintage tabletop FM tuner with a **theme-matched lower console** (light in Daylight, dark obsidian in Night), a **live red moving tuning needle** (`88–108 MHz` or `76–108 MHz`), 10-block signal meter, and `FM`/`ATT` badge — while **FM Radio ON** stays 100% stock.
- **Full Russian UI localization.** Clean proportional Cyrillic typography (`Inter-SemiBold`) in the Japanese language slot with over 1,300 translated menu strings, zero truncated labels, and an untouched English interface.
- **Scope & Display controls.** Toggle the Daylight light waterfall backdrop and Dual-Watch edge-frequency pills live from the `ID52Mod` menu without reflashing.
- **Hardware Safe Mode (`[SQL]`).** Hold the physical **`[SQL]`** side key while powering on to disable every native code hook and boot straight into stock firmware behavior.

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

### Option 1 — Browser BYOF Patcher (no Python builder required)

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
