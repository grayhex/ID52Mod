# Night Amber offline UI patches

The [design concepts](../design/ui-concepts/README.md) provide the palette, line-icon style and Inter typography. This example applies them to bounded resources in original ID-52A/E releases 1.26 and 1.27.

| Edit | Prepared replacement |
|---|---|
| Images 0–37 | Both complete banks of chrome: frame strips, chevrons, scroll arrows and folders |
| Images 38–56 | Nineteen original line-art motifs, including clock, satellite, sun, radio and warning symbols |
| Japanese display labels | Six fixed-size Russian substitutions in the existing Japanese branch |
| Font 3 | Inter SemiBold masks for all 66 Russian letters in the 21-pixel font |
| Theme 1 ramps 0 and 4 | RGB565 Night Amber text gradients from cream or amber to dark backgrounds |

The 57 authored image replacements use native sizes in both releases. The two masked indicator IDs 10 and 29 retain their declared white or black matte pixels. Coverage is 57 of the 842 catalogued images. The 320 × 280 Russian menu proof uses the patched font masks and the concept colors. The resource gallery shows the before and after pixels, glyphs and ramps at their original sizes. The gallery previews resource bytes. The separately composed menu proof demonstrates the style and translated text placement. Rendering on the radio also depends on the screen caller's positions, color key, palette choices and text mode.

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

## Author a recipe

- An image selector specifies a known native image ID and a `preserve` array of RGB565 words (decimal JSON integers). The image PNG must be opaque and exactly match the descriptor dimensions. The importer quantizes RGB with round-to-nearest into big-endian RGB565. It retains original occurrences of explicitly selected key words and rejects new occurrences. Use the empty array for a full replacement. Choose preserved words based on the image's use and the [observed color-key path](reverse-engineering/graphics.md).
- A glyph selector specifies the font ID and one printable character. Supply an opaque grayscale PNG matching the verified bitmap width and height. Black represents index 0 and white represents the maximum index. Native 2 bpp or 4 bpp quantization, row padding, geometry and advance are preserved. Shared and unresolved bitmap spans are excluded.
- A label selector accepts one of the six verified Japanese display keys and a printable Russian or ASCII `text`. The Shift-JIS encoding and terminator must fit in the original slot.
- A text ramp selector specifies a known theme index (0 or 1) and ramp index (0–34). Six-digit RGB `ink` and `paper` colors generate 16 words by interpolation and RGB565 quantization. Review the color use before modifying additional ramps.

Paths in `png` are relative to the recipe file. See [the example recipe](../examples/night-amber/recipe.json). The artwork generator adds 66 glyph operations to the base recipe and writes their PNGs beside it.

## Patch validation

A patch records its format version, exact release, SHA-256 for both original and modified components, and a list of typed edits with their derived extents and base64-encoded before and after bytes. Apply recalculates allowable ranges from the original fingerprinted component pair. Reverse reconstructs that original pair in memory, verifies the fingerprints, and revalidates all selectors against the recovered stock layout before writing either file. Both reject changed input fingerprints, invalid or overlapping spans, key mask shifts, and glyph padding changes.

The allowlist covers image pixels, uniquely owned glyph pixels, text color ramps, and six independently verified Japanese display string spans. Descriptors, pointers, palette selectors, language settings and executable code are outside the edit ranges. Keep patch JSON private because its reverse data contains original pixel and ramp bytes. All commands work on local decoded components and preview files.
