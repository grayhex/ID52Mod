# ID52Mod UI concepts

Original, offline design studies for the Icom ID-52A/E (not PLUS). These are not screenshots of a running radio, not firmware patches, and do not contain extracted Icom artwork. Graphite Cyan is the recommended first target; Daylight and Night Amber are alternatives.

## Render locally

Install Python 3.10+, Pillow, NumPy, and the Inter static OTF font family (Regular, Medium, SemiBold, Bold; [Inter](https://github.com/rsms/inter), SIL OFL). On Debian-based systems the font package is fonts-inter; specify the directory containing the four OTF files if necessary. No font files are distributed here.

```sh
python3 -m pip install Pillow numpy
python3 design/ui-concepts/render.py --out work/ui-concepts --font-dir /usr/share/fonts/opentype/inter
```

The renderer outputs twelve 320 × 280 PNG screens, four presentation boards, and a ZIP of the native screens. RGB888 PNG values are quantized to RGB565 levels without dithering. Exact raster output may vary with Pillow, FreeType, and font versions. Keep generated output in the ignored work directory as required by AGENTS.md.

| Theme | Screens |
| --- | --- |
| Graphite Cyan | Dual watch, main menu, scope, D-STAR DR, memory list, display settings |
| Daylight | Dual watch, main menu, scope |
| Night Amber | Dual watch, main menu, scope |

## Implementation priorities

1. Reproduce the verified 1.26/1.27 resource catalog and map the conceptual icons to native image IDs and dimensions. Confirm image draw call sites, compositing behavior, variants, clipping, and palette ownership.
2. Start with same-size original artwork replacements and existing color ramps, not layout changes. RGB565 image storage is big-endian. Add reversible offline patching, expected original hashes, allowed-range checks, exact size validation, and round-trip tests.
3. Investigate font roles, numeric glyph metrics, menu layout and Shift-JIS Russian strings. Existing glyph bitmaps use 2 or 4 bpp; Inter in this study is a visual reference only.
4. Distinguish proven native features from proposed layout changes. The [Band Scope trace](../../docs/reverse-engineering/operator.md) identifies the stock waterfall and its two palettes. Trace the other proposed screen changes independently. Preserve physical-key navigation and legible RX/TX indicators.

See [graphics resource map](../../docs/reverse-engineering/component4-resources.md), [localization notes](../../docs/reverse-engineering/localization.md), and [roadmap](../../ROADMAP.md). Keep this phase offline; do not generate or flash an installable update or modify RF, calibration, authenticity checks, or safety behavior.
