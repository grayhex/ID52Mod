# Night Amber offline UI patches

The Night Amber offline UI suite provides unified palettes, Phosphor Duotone line icons, and baseline-locked Inter 4.1 SemiBold typography for original ID-52A/E releases 1.26 and 1.27. **White** selects Daylight / Teal and **Black** selects Night / Amber in the native Background Color setting. See the [selector trace](reverse-engineering/themes-and-typography.md#two-native-choices).

## Current combined recipe

Use the original archive verification and unpacking steps below. Install Pillow and CairoSVG 2.8.2, and set `INTER_SEMIBOLD` to the static Inter 4.1 SemiBold OTF. With the verified decoded files in `c1` and `c4`, run:

```sh
python3 examples/night-amber/artwork.py "$c1" "$c4" --current \
  --font "$INTER_SEMIBOLD" --out "$lab/current-ui"
python3 tools/id52_ui.py build "$c1" "$c4" "$lab/current-ui/recipe.json" "$lab/current-patch"
python3 tools/id52_ui.py audit "$c1" "$c4" "$lab/current-patch/patch.json" \
  --out "$lab/current-patch/regression-report.json"
python3 tools/id52_ui.py preview "$c1" "$c4" "$lab/current-patch/patch.json" "$lab/current-review"
```

The combined recipe contains 1095 edits. `current-ui/coverage.json` lists the geometry and coverage of all 842 stock raster IDs. It records 486 patched (57.7%) and 356 stock rasters, with zero partially patched identical-pixel duplicates (`partially_patched_duplicates == []`), plus 414 unified Inter-SemiBold UI glyphs, 77 frequency masks, 7 harmonized text ramps, 14 S-meter & Band Scope palette color words, 2 waterfall palettes, and 95 verified Russian titles. The menu and operator comparison directories contain local 1× fixtures from the compiled image, color and font data. Open `reference-english.png` or `reference-japanese-to-russian.png` for the offline compact operating design study beside the compiled menu tiles, and `operator/comparison/concept-scope-pro-bank-{0,1}.png` for the separate offline SC-06 Spectrum Pro concept study. Use `operator/comparison/state-gallery.html` and `operator/comparison/state-gallery-bank-{0,1}-{english,japanese-to-russian}.png` for the 1× native-resolution 8-state release gallery (covering `single-vfo`, `dual-watch`, `memory`, `dr`, `scope`, `scope-nowf`, `scan`, and `alert-rec` with low battery, active REC and no GPS), `operator/comparison/{single-vfo,dual-watch,memory,dr,scope,scope-nowf,scan,alert-rec}-bank-{0,1}-{english,japanese-to-russian}.png` for individual before/after pairs, `operator/comparison/ui03-{settings,chrome}-bank-{0,1}.png` for all 150 settings-list, checkbox, recording, speaker, FM Radio, band, and softkey rasters, and `operator/comparison/ui05-scope-scan-bank-{0,1}.png` for all UI-05 Band Scope arrows, mode badges, scan/mute chrome, palette words, and Ramp 2. The generic review shows the edited extents and all 95 Russian titles (`review/labels*.png`). The apply and reverse commands below work with the combined patch as well.

## Resource triage

The combined `coverage.json` records every image's traced screen uses, states, theme bindings, disposition and duplicate groups. The [inventory workflow](reverse-engineering/ui-inventory.md) explains the evidence fields and current per-screen coverage. To inspect the stock resources alongside those annotations, export a private searchable gallery with a fresh output directory.

```sh
python3 tools/id52_ui.py inventory "$c1" "$c4" "$lab/triage" \
  --recipe "$lab/current-ui/recipe.json"
```

## Chrome and Cyrillic subset

| Edit | Prepared replacement |
|---|---|
| Images 0–37 and Role 175 (`193` / `581`) | Both complete banks of chrome: frame strips, chevrons, scroll arrows, folders, and list-style-2 right-indicators |
| Images 38–56 | Nineteen original line-art motifs, including clock, satellite, sun, radio and geometric symbols |
| Japanese display labels | Six fixed-size Russian substitutions in the existing Japanese branch |
| Fonts 2, 3 and 4 | 414 baseline-locked Inter 4.1 SemiBold glyph masks across Font 2 (`18 px` ASCII), Font 3 (`21 px` ASCII + Russian) and Font 4 (`27 px` ASCII + Russian) |
| Ramps 0, 1 & 2 in both themes and Night Amber ramp 4 | Harmonized primary, secondary, and tertiary (`SKIP`/`PSKIP`) ink with stock white or black paper in ramps 0–2, plus an amber-on-obsidian accent ramp in Night Amber |

The 59 authored image replacements in the standalone chrome recipe (58 in the combined recipe, where clock ID 38 is owned by the operator pass) use native sizes in both releases: images 0–56 plus the list-style-2 right-indicator pair (role 175, IDs 193 and 581). The masked indicator pairs (IDs 10 / 193 and 29 / 581) retain their declared white or black matte pixels. The 320 × 280 Russian menu proof uses the patched font masks and the concept colors. The resource gallery shows the before and after pixels, glyphs and ramps at their original sizes. The gallery previews resource bytes. The separately composed menu proof demonstrates the style and translated text placement. Rendering on the radio also depends on the screen caller's positions, color key, palette choices and text mode.

## Run locally

Install Pillow for the artwork generator and PNG input. Set `INTER_SEMIBOLD` to the static Inter SemiBold OTF from the [Inter distribution](https://github.com/rsms/inter/releases/tag/v4.1). The example was tested with Inter 4.1. Use a fresh private output directory. Set `ID52_ORIGINAL_ZIP` to your official archive and `version` to `126` or `127`.

```sh
lab=$(mktemp -d)
python3 tools/id52_research.py verify "$ID52_ORIGINAL_ZIP" "manifests/52E$version.json"
python3 tools/id52_unpack.py "$ID52_ORIGINAL_ZIP" "$lab/original"

c1="$lab/original/component1.bin"
c4="$lab/original/component4.bin"
python3 examples/night-amber/artwork.py "$c1" "$c4" \
  --font "$INTER_SEMIBOLD" --out "$lab/artwork"
python3 tools/id52_ui.py build "$c1" "$c4" "$lab/artwork/recipe.json" "$lab/patch"
python3 tools/id52_ui.py preview "$c1" "$c4" "$lab/patch/patch.json" "$lab/review" \
  --menu examples/night-amber/menu.json
python3 tools/id52_ui.py apply "$c1" "$c4" "$lab/patch/patch.json" "$lab/edited"
python3 tools/id52_ui.py reverse "$lab/edited/component1.bin" "$lab/edited/component4.bin" \
  "$lab/patch/patch.json" "$lab/restored"
cmp "$c1" "$lab/restored/component1.bin"
cmp "$c4" "$lab/restored/component4.bin"
```

Open `review/resources/index.html` for before and after previews and `review/menu/menu.png` for the Russian menu study. The menu JSON report records missing glyphs, pixel widths and Shift-JIS byte counts. See `review/labels.json` and `review/labels.png` for the actual six bounded substitutions. The [language selector study](reverse-engineering/language-selector.md) documents how the Japanese display branch and shared option table are wired. Apply and reverse write copies of the two decoded components. The stock update archive remains usable as the baseline for independent verification.

## Main-menu artwork

The `--main-menu` recipe replaces 120 native RGB565 rasters for ten concepts across both banks. The 40 icon rasters use ten Phosphor Duotone SVGs. The 80 label rasters cover English and Russian with normal and selected versions. Russian appears in the existing Japanese display branch. The radio's selector continues to show **Japanese**. The stock flow requires Japanese under both **System Language** and **Display Language**. The recipe edits only these component 4 image spans.

| Role | Bank 0 | Bank 1 | Geometry |
|---|---|---|---|
| English label | 327–346 | 715–734 | 106 × 24 |
| Japanese branch label | 347–366 | 735–754 | 106 × 24 |
| Icon | 367–386 | 755–774 | 106 × 55 |

Each range contains ten normal rasters followed by the ten selected rasters. The [main-menu trace](reverse-engineering/main-menu.md) records the callers, exact stock positions, and opaque draw path. The [semantic manifest](../examples/night-amber/main-menu/manifest.json) pins the source revision, SVG hashes, role IDs per concept and bank, and rasterization settings.

Install CairoSVG 2.8.2 and Pillow before working offline. CairoSVG needs the system Cairo library. Use the static `extras/otf/Inter-SemiBold.otf` from the [Inter 4.1 release](https://github.com/rsms/inter/releases/tag/v4.1). The generator checks the pinned font and SVG hashes before rendering. The selected SVGs are already in the repository.

```sh
python3 -m pip install Pillow CairoSVG==2.8.2
python3 examples/night-amber/artwork.py "$c1" "$c4" --main-menu \
  --font "$INTER_SEMIBOLD" --out "$lab/main-menu-artwork"
python3 tools/id52_ui.py build "$c1" "$c4" \
  "$lab/main-menu-artwork/recipe.json" "$lab/main-menu-patch"
python3 tools/id52_ui.py preview "$c1" "$c4" \
  "$lab/main-menu-patch/patch.json" "$lab/main-menu-review"
```

Use the verified official inputs from the previous section. Use the same apply, reverse and `cmp` steps with the main-menu patch. Keep the artwork directory, catalog, patch JSON and decoded copies in private storage.

Open the four `comparison/bank-*.png` sheets that omit `-layout-` in their names at 100% zoom. Each sheet shows Original and Modern normal/selected pairs for every concept, with the SVG name and mapping status. Modern tiles are decoded from the quantized RGB565 bytes. The `-layout-1` and `-layout-2` images use the reported native 3 × 3 coordinates with explicit fixture role IDs and an illustrative selection. They cover all ten concepts across the two fixture orders. `comparison/coverage.json` records the source manifest, all slot rectangles and fixture inputs. Coverage is ten reused Phosphor icons, zero custom icons and zero unresolved concepts. The existing Resource Explorer under `main-menu-review/resources` also exports all 120 image pairs.

The design uses the two upstream Duotone shapes for each pictogram. GPS uses a navigation crosshair, DV GW uses a cloud upload, and Scope uses an ascending bar display. The renderer fits the shared alpha masks proportionally in a 36 × 36 box and tints the layers independently. It centers the 14 px Inter labels under the icons and carries the same card surface across the raster split. Each card has a two-pixel stock matte margin. Normal cards use flat RGB565-clean warm paper or obsidian surfaces with a one-pixel hairline border. Selected cards add a soft inset highlight and a two-pixel petrol-teal or amber-gold frame. Both banks and states were inspected at 1×. Device rendering and selector interaction still require hardware validation.

## Operator and Band Scope

The `--operator` recipe adds 308 status, operating, channel-detail, D-STAR/DR, settings-list, recording, audio, FM Radio, Band Scope/Scan, and softkey rasters, 77 frequency masks, 14 S-meter and Band Scope color words (`grid`, `center`, `signal`, `sweep`, `border`), two waterfall palettes and 89 Russian Quick, Settings, Scan, DR and scope titles (490 edits total). It retains the distinctive red low-battery, blue-filled and lightning states, preserves `0xf81f` color keys on the Band Scope tuning/edge arrows, and harmonizes both Day and Night scope/scan presentation. See the [operator trace](reverse-engineering/operator.md), [typography trace](reverse-engineering/themes-and-typography.md), [operating-layouts trace](reverse-engineering/operating-layouts.md), [UI-03 chrome trace](reverse-engineering/ui03-chrome.md), [UI-04 localization trace](reverse-engineering/ui04-localization.md) and [UI-05 scope & scan trace](reverse-engineering/ui05-scope-scan.md).

Use the verified inputs and Inter font from the earlier sections. This mode uses Pillow and the existing reversible patch workflow.

```sh
python3 examples/night-amber/artwork.py "$c1" "$c4" --operator \
  --font "$INTER_SEMIBOLD" --out "$lab/operator-artwork"
python3 tools/id52_ui.py build "$c1" "$c4" \
  "$lab/operator-artwork/recipe.json" "$lab/operator-patch"
python3 tools/id52_ui.py preview "$c1" "$c4" \
  "$lab/operator-patch/patch.json" "$lab/operator-review"
```

The private comparison directory contains 1× (`320 × 280`) before/after proofs for all five traced operating states (`single-vfo`, `dual-watch`, `memory`, `dr`, `scope`) across both themes (`bank-0`, `bank-1`) and both display branches (`english`, `japanese-to-russian`), plus a full-resolution comparison of the two waterfall palettes. Every widget, divider, frequency mask, native Font 2/3 glyph, ramp, and plot color is decoded directly from the compiled stock and modified component bytes using the exact traced `component1` geometry tables. The sample frequencies, channel names, DR callsigns, meter levels and scope samples are deterministic fixtures. The separate `reference-bank-*.png` files compose rounded cards, dividers and compact badge placement from the supplied visual reference; those layout changes remain an offline study rather than a native renderer path. The Resource Explorer shows the edited rasters and color tables individually. The review writes `labels.json` and numbered PNG pages for the Russian titles.

The complete status-strip trace and the 144-state widget gallery are described in the [status-strip study](reverse-engineering/status-strip.md) and [operating-layouts trace](reverse-engineering/operating-layouts.md). Open `widget-states-bank-*.png` for every individual stock/patched state and `status-strip-bank-*.png` for native-position header fixtures. The combined pass assigns clock image 38 to the operator renderer, so the chrome and operator recipes have independent ownership in this build.

The Japanese display branch supplies the Russian scope titles. In the stock flow select **Japanese** under **System Language** and **Display Language**. Scope mode controls, the complete operating-screen layout and on-device rendering remain validation targets.

## Author a recipe

- An image selector specifies a known native image ID and a `preserve` array of RGB565 words (decimal JSON integers). The image PNG must be opaque and exactly match the descriptor dimensions. The importer quantizes RGB with round-to-nearest into big-endian RGB565. It retains original occurrences of explicitly selected key words and rejects new occurrences. Use the empty array for a full replacement. Choose preserved words based on the image's use and the [observed color-key path](reverse-engineering/graphics.md).
- A glyph selector specifies the font ID and one printable character. Supply an opaque grayscale PNG matching the verified bitmap width and height. Black represents index 0 and white represents the maximum index. Native 2 bpp or 4 bpp quantization, row padding, geometry and advance are preserved. Shared and unresolved bitmap spans are excluded.
- A `frequency-glyph` selector specifies a native size index (0–6) and a digit or decimal point. The grayscale PNG uses the same import rules. The resolver checks the native packed bank and the explicitly expected font 5 aliases.
- A label selector accepts a verified Japanese display key and a printable Russian or ASCII `text`. The Shift-JIS encoding and terminator must fit in the original slot.
- A text ramp selector specifies a known theme index (0 or 1) and ramp index (0–34). Six-digit RGB `ink` and `paper` colors generate 16 words by interpolation and RGB565 quantization. Review the color use before modifying additional ramps.
- A `palette-color` selector specifies a theme index and a traced scope or S-meter color ID. Its `color` field encodes one RGB565 word.
- A `waterfall` selector specifies bank 0 or 1. Its `stops` list contains increasing pairs of a sample index and RGB color. Include indices 0 and 255. The importer interpolates and quantizes all 256 entries in native order.

Paths in `png` are relative to the recipe file. See [the example recipe](../examples/night-amber/recipe.json). The artwork generator adds 66 glyph operations to the base recipe and writes their PNGs beside it.

## Patch validation

A patch records its format version, exact release, SHA-256 for both original and modified components, and a list of typed edits with their derived extents and base64-encoded before and after bytes. Apply recalculates allowable ranges from the original fingerprinted component pair. Reverse reconstructs that original pair in memory, verifies the fingerprints, and revalidates all selectors against the recovered stock layout before writing either file. Both reject changed input fingerprints, invalid or overlapping spans, key mask shifts, and glyph padding changes.

The allowlist covers image pixels, uniquely owned glyph pixels, text color ramps, the traced Band Scope colors and waterfall tables, and independently verified Japanese display string spans. Descriptors, pointers, palette selectors, language settings and executable code are outside the edit ranges. Keep patch JSON private because its reverse data contains original pixel and palette bytes. All commands work on local decoded components and preview files.
