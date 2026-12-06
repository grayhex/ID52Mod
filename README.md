# ID52Mod

Offline UI project for the original Icom ID-52A and ID-52E, verified on official firmware **1.26** and **1.27**. It builds and reviews reversible patches for decoded interface resources.

![Daylight and Night Amber operator display and main menu](docs/media/current-ui.svg)

The illustration shows the compact operating screen study and menu direction. The [artwork workflow](docs/night-amber.md) generates side-by-side boards in English and Russian, along with separate 320 × 280 comparisons for the traced Dual Watch positions.

## Current UI

| Area | Offline patch coverage |
|---|---|
| Themes | **Daylight / Teal** through White and **Night / Amber** through Black. The native setting offers two choices. Graphite / Cyan remains a [design study](design/ui-concepts/README.md). |
| Main menu | All 120 icon and label rasters across both banks, with duotone tiles, highlighted selection and English or Russian Inter labels |
| Operating screen | Battery and all traced status-strip states, band and mode widgets, S-meter colors, and tinted Inter frequency digits in all seven native sizes |
| Band Scope | Grid, center marker, signal columns, both waterfall palettes and Russian settings |
| Coverage | 252 of 842 native images, 77 frequency masks, 66 Cyrillic masks and 17 fixed-width Russian titles |

Russian strings use the stock **Japanese** display branch. The [state gallery](docs/reverse-engineering/status-strip.md) reviews 76 operator widget rasters at native size. The combined recipe reports every patched and stock raster, with traced screen uses and unresolved roles. A [resource triage gallery](docs/reverse-engineering/ui-inventory.md) groups theme pairs and identical images for the next redraws. Frequency cards, the remaining screen layouts and on-radio validation are tracked in the [roadmap](ROADMAP.md).

## Local builder

The [Builder quick start](docs/builder.md) provides Windows 11 setup, a local browser UI and a portable CLI. It accepts official original ID-52A/E 1.26/1.27 ZIP or DAT inputs and produces verified, reversible UI artifacts labelled **OFFLINE ONLY — NOT FLASHABLE**.

```sh
python3 tools/id52_builder.py doctor --font /path/to/Inter-SemiBold.otf
python3 tools/id52_builder.py build /path/to/52E127.zip \
  --font /path/to/Inter-SemiBold.otf --out work/build-127
python3 tools/id52_builder.py serve --output-root work/builder
```

Install the pinned dependencies and native Cairo using the [setup instructions](docs/builder.md). On Windows, run `builder.cmd` after setup. The builder verifies the source and pinned artwork, repeats generation, checks the patch in both directions and exports previews, decoded components and a detailed build report. Completed outputs stay on your computer.

The [artwork workflow](docs/night-amber.md) retains the individual research commands. See the [UI trace](docs/reverse-engineering/themes-and-typography.md), [research log](docs/RESEARCH_LOG.md) and [third-party notices](THIRD_PARTY_NOTICES.md) for implementation details.

The [container and startup study](docs/reverse-engineering/container-and-startup.md) extends read-only research to official 1.23 and 1.25, traces the RX application entry and records the [vendor repair guidance](docs/reverse-engineering/update-recovery.md) for interrupted updates.
