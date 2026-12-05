# Theme selection and operating typography

The [release manifests](../../manifests) identify the verified original ID-52A/E 1.26 and 1.27 inputs. Component 1 is mapped at `0xffe00000`. Image and glyph pointers reference decoded component 4 at `0x05000000`. Stored words, pointers and color samples are big-endian.

## Two native choices

The Background Color settings record at component 1 file offset `0x2e12c` lists two entries for each language. Its option pointer at `0x2e144` resolves to the table at `0x2a990`. Its four pointers reference `Black`, `White`, `黒` and `白`. The next word points to `OFF` in a separate option table. Both firmware releases have identical option records and strings.

The active theme byte at `0xffa7c3` is written by the Boolean `SCNE.B` at `0xfff2b6da` in 1.27 and `0xfff2b6e2` in 1.26. The image, text and rectangle renderers use that byte to index their two theme records. A third native choice would need a separate settings and renderer change. The combined recipe uses Daylight / Teal for the White resource bank and Night / Amber for the Black resource bank. Graphite / Cyan remains an original design study.

## Frequency glyphs

The operating-screen frequency caller at `0xfff1afd1` in 1.27 selects a 28-byte display row from the table at `0xffe3de20`. It reads the geometry index at row `+4` and the numeric font index at row `+0x10`. It reads the inclusive rectangle from `0xffe159a8 + index * 8`, applies the native secondary-band Y offset when selected, and passes the formatted frequency bytes, font index and rectangle to `0xfff127b8`. For example, the first row provides size 6 at `(10, 58, 310, 113)`. The compact row at index 3 selects size 3 at `(44, 55, 223, 88)` before secondary-band translation.

The frequency renderer uses its own directory at `0xffe4d0e8`, seven eight-byte records containing line height, packing mode and a glyph descriptor pointer. It reads digits and the decimal point through `0xfff12129`. Digits occupy descriptor slots 0–9 and the decimal point occupies slot 10. Bitmap rows are four-bit grayscale. The renderer uses the descriptor width as horizontal advance and adds the top metric to the screen origin. The patch replaces the 77 digit and decimal masks. It preserves dimensions, stride, advance, and vertical metrics.

| Native size index | Line height | First descriptor, C4 | Packed bank, C4 file offsets |
|---:|---:|---:|---|
| 0 | 21 | `0xccd294` | `[0x33f8f8, 0x33fdd8)` |
| 1 | 23 | `0xccd31c` | `[0x33fdd8, 0x34059c)` |
| 2 | 34 | `0x3b20` | `[0x319c, 0x3b20)` |
| 3 | 34 | `0xccd3a4` | `[0x34059c, 0x3417de)` |
| 4 | 44 | `0xccd42c` | `[0x3417de, 0x343786)` |
| 5 | 50 | `0xccd4b4` | `[0x343786, 0x344ac3)` |
| 6 | 56 | `0xccd53c` | `[0x344ac3, 0x347d59)` |

Size 2 occupies the gap between the small image pixels and its own descriptor table. Its 16 nonempty glyphs cover the gap exactly. Size 3 digits also have a matching font 5 decimal digit descriptor at `0xd0c85c + digit * 8`. Those ten aliases share the exact bitmap, packing, width, height and vertical metrics. Both callers show the Inter replacements. The resolver checks the complete contiguous bank and the exact alias set before accepting an edit. It rejects additional aliases and omits special symbols in slots 11–16 from the frequency recipe.

The artwork uses one proportional scale per numeric size and aligns the ink to a common baseline inside the native cells. The source font size and layout coordinates remain firmware choices. The 1× fixtures read actual before/after packed masks. The larger frequency cards surrounding them are part of the illustrative composition.

## Status strip and meter

The Bluetooth, GPS and SD states use opaque widget calls at `0xfff16665`, `0xfff1670b` and `0xfff16785` in 1.27. Their representative slots are `(112,1,128,22)`, `(180,1,200,22)` and `(215,1,232,22)`. They use role 128, roles 236–238 and roles 419–420, respectively. The bitmap replacements use the actual RGB565 stock status-strip matte from theme word 0. Battery rasters now use the same matte.

The native 14-segment S-meter draws at `0xfff11cfa`. The two callers at `0xfff14971` and `0xfff1b738` pass theme word 7 for active segments and 6 for idle segments. The patch assigns Teal and Amber active tones and their matching idle tones. The sample levels, signal thresholds and rectangle geometry come from the original code.

## Reproduce

Run the [pinned Ghidra setup](ghidra.md) against each verified unpacked component 1, imported at `0xffe00000` with the RX big-endian processor. Use `-noanalysis -scriptPath "$PWD/tools/ghidra" -postScript InspectId52ThemesAndTypography.py 127` and repeat with argument `126`. The audited instruction addresses in 1.26 are eight bytes above the corresponding 1.27 addresses. The [artwork workflow](../night-amber.md) generates the patch and local previews.
