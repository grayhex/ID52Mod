# ID52Mod

Offline UI modernization and reverse-engineering toolkit for the **original Icom ID-52A and ID-52E** (not PLUS), verified on official firmware **1.26** and **1.27**. It unpacks official archives, builds deterministic, byte-exact reversible patches for verified decoded UI resources, and renders 1× (`320 × 280`) before/after proofs — strictly **OFFLINE ONLY — NOT FLASHABLE**.

![Daylight / Teal and Night / Amber operator display and main menu](docs/media/current-ui.svg)

The illustration above shows the two native theme directions and compiled main-menu tiles. The [artwork workflow](docs/night-amber.md) and [local Builder](docs/builder.md) generate side-by-side 1× (`320 × 280`) native-coordinate before/after proofs for **Single VFO**, **Dual Watch**, **Memory**, **D-STAR / DR**, **Band Scope**, **Main Menu**, **Status Strip**, and Russian display labels across both themes and both display branches.

## Current UI coverage

| Area | Verified offline patch coverage (997 reversible edits) |
|---|---|
| Themes | **Daylight / Teal** (via native **White** background) and **Night / Amber** (via native **Black** background) with five harmonized RGB565 text ramps (primary, secondary and accent). |
| Typography | Unified **Inter 4.1 SemiBold** across the entire interface: **414** baseline-locked glyphs across native 4-bpp UI Fonts 2 (`18 px` ASCII), 3 (`21 px` ASCII + Russian) and 4 (`27 px` ASCII + Russian), plus **77** Inter frequency masks across all seven native readout sizes. |
| Main menu & Settings | All **120** main-menu tiles (Phosphor Duotone + English/Russian Inter labels) and all **106** Settings (`SET`) list icons, checkboxes and header folder (normal & selected with seamless stock row-gradient matching). |
| Operating, DR & Media | All **38** status-strip states, **46** band/mode/`144`/`430` badges, **64** D-STAR / DR `TO` & `FROM` widgets, **12** voice recording/playback icons, **8** speaker `ON`/`MUTE` icons, **8** channel-detail compact badges, **6** shared list right-indicators, **6** softkey caps (`QUICK`/`PTT`/`ENT`), **4** FM Radio headers (`FM RADIO` / `FM РАДИО`), and S-meter colors. |
| Band Scope | Subdued grid, center marker, signal bars, dark/light 256-entry waterfall palettes and 11 Russian Quick/scope settings. |
| Inventory & integrity | **472 of 842** native rasters (56.1%, **418** caller-qualified), **17** fixed-width Russian titles, **0** partially patched identical-pixel duplicates (`partially_patched_duplicates == []`), zero bytes modified outside approved UI spans, and byte-exact reverse verified on both 1.26 and 1.27. |

Russian labels reuse the stock **Japanese** display branch (selected via **Japanese** under both **System Language** and **Display Language**); English strings and stock speech/language options remain untouched. See the [operating-layouts trace](docs/reverse-engineering/operating-layouts.md), [status-strip study](docs/reverse-engineering/status-strip.md), and [resource inventory](docs/reverse-engineering/ui-inventory.md) for exact 1.26/1.27 coordinates and coverage details.

## Local Builder (CLI & browser UI)

The [Builder quick start](docs/builder.md) provides Windows 11 setup (`builder.cmd`), a loopback browser UI, and a portable Python CLI. It accepts your own official ID-52A/E 1.26 or 1.27 ZIP/DAT, checks the full reference manifest and pinned assets, verifies patch reproducibility and byte-exact reversal, and keeps all vendor-derived outputs strictly local.

```sh
python3 tools/id52_builder.py doctor --font /path/to/Inter-SemiBold.otf
python3 tools/id52_builder.py build /path/to/52E127.zip \
  --font /path/to/Inter-SemiBold.otf --out work/build-127
python3 tools/id52_builder.py serve --output-root work/builder
```

## Reverse-engineering documentation

- [Operating-screen layouts & duplicate resolution](docs/reverse-engineering/operating-layouts.md) — Single/Dual VFO, Memory, D-STAR/DR, Band Scope draw order and exact coordinates.
- [Firmware update & boot recovery audit](docs/reverse-engineering/firmware-update.md) — DAT validation, `38 67` trailer, external NOR flash bank map, and resident boot-block analysis across 1.25–1.27.
- [Container & startup study](docs/reverse-engineering/container-and-startup.md) and [vendor recovery guidance](docs/reverse-engineering/update-recovery.md) — read-only research across 1.23–1.27.
- [UI-03 chrome, settings & media trace](docs/reverse-engineering/ui03-chrome.md) — 150 settings-list, checkbox, recording, speaker, FM Radio, `144`/`430`, and softkey-cap rasters.
- [Themes & typography](docs/reverse-engineering/themes-and-typography.md), [main menu](docs/reverse-engineering/main-menu.md), [operator & Band Scope](docs/reverse-engineering/operator.md), [status strip](docs/reverse-engineering/status-strip.md), [language selector](docs/reverse-engineering/language-selector.md), and [UI inventory](docs/reverse-engineering/ui-inventory.md).
- [Roadmap](ROADMAP.md), [research log](docs/RESEARCH_LOG.md), and [third-party notices](THIRD_PARTY_NOTICES.md).

## Safety & offline boundary

This project modifies **only** verified decoded UI resource spans offline. It does **not** distribute proprietary firmware, does **not** generate flashable DAT files, and leaves RF behavior, transmit limits, calibration, authenticity checks, bootloader code, and components 2/3 untouched.
