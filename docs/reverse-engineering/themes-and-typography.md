# Theme selection and operating typography

The [release manifests](../../manifests) identify the verified original ID-52A/E 1.26 and 1.27 inputs. Component 1 is mapped at `0xffe00000`. Image and glyph pointers reference decoded component 4 at `0x05000000`. Stored words, pointers and color samples are big-endian.

## Two native choices

The Background Color settings record at component 1 file offset `0x2e12c` lists two entries for each language. Its option pointer at `0x2e144` resolves to the table at `0x2a990`. Its four pointers reference `Black`, `White`, `黒` and `白`. The next word points to `OFF` in a separate option table. Both firmware releases have identical option records and strings.

The active theme byte at `0xffa7c3` is written by the Boolean `SCNE.B` at `0xfff2b6da` in 1.27 and `0xfff2b6e2` in 1.26. The image, text and rectangle renderers use that byte to index their two theme records. A third native choice would need a separate settings and renderer change. The combined recipe uses Daylight / Teal for the White resource bank and Night / Amber for the Black resource bank. Graphite / Cyan remains an original design study.

## Frequency glyphs

The operating-screen frequency caller at `0xfff1afd1` in 1.27 selects a 28-byte display row from the table at `0xffe3de20`. It reads the geometry index at row `+4`, the numeric font index at `+0x10` and the text ramp at `+0x14`. It passes the selected style, formatted frequency bytes, font index and inclusive rectangle from `0xffe159a8 + index * 8` to `0xfff127b8`. In the traced Dual Watch sample, row 0 supplies size 6 at `(10, 58, 310, 113)`. Row 3 supplies size 3 with local rectangle `(44, 55, 223, 88)`. The case with bit 7 clear in the secondary-band translation helper at `0xfff319a4` adds 162 pixels from C1 offset `0x15b8a`, yielding `(44, 217, 223, 250)`.

Both rows select ramp 0. The unhighlighted path at `0xfff127fa` reads the last RGB565 word of that ramp as paper, using `theme + 0x88 + 32 * style`. The draw at `0xfff12852` fills the rectangle with that word before dispatching the glyphs. The combined recipe tints the ramp ink toward blue-black in Daylight and cream in Night Amber. Both ramps retain their exact stock white or black paper endpoint, matching the surrounding opaque canvas in this case. Ramp 0 is shared with other text callers. The replacement affects those glyph colors as well.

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

The artwork uses one proportional scale per numeric size and aligns the ink to a common baseline inside the native cells. The 1× Dual Watch fixture decodes the final packed masks and maps each sample through the selected theme ramp. The rounded cards in the compact reference composition are a layout study. The traced fill path draws solid equal-color rectangles.

## Status strip and meter

The Bluetooth, GPS and SD states use opaque widget calls at `0xfff16665`, `0xfff1670b` and `0xfff16785` in 1.27. Their representative slots are `(112,1,128,22)`, `(180,1,200,22)` and `(215,1,232,22)`. They use role 128, roles 236–238 and roles 419–420, respectively. The bitmap replacements use the actual RGB565 stock status-strip matte from theme word 0. Battery rasters now use the same matte.

The native 14-segment S-meter draws at `0xfff11cfa`. The two callers at `0xfff14971` and `0xfff1b738` pass theme word 7 for active segments and 6 for idle segments. The Dual Watch path at `0xfff1b6e1` adds the Y offsets selected by `0xfff1b50a` and `0xfff1b5b4` to the rectangle at `0xffe159a8 + 0x248`. In the traced case, entries 0 and 5 in the table at `0xffe5a960` resolve to offsets 117 and 214. The meters start at `(58, 167)` and `(58, 264)`. Three width and height pairs at C1 offset `0x73e4` define groups of five, five and four segments, with widths of eight pixels, heights of six, nine and twelve pixels, and two-pixel gaps in this renderer. The patch changes only the two color words per bank. The fixture supplies sample levels.

## Main-menu rules

The draw at `0xfff2e09e` conditionally paints the one-pixel rules at `(1, 40, 318, 40)` and `(1, 278, 318, 278)` before drawing the nine stock menu slots. Both rules use shared theme word 18. The patch customizes the icon and label tiles, and the proof composes a heading above those tiles. The traced renderer supplies neither the reference heading treatment nor a separate card surface behind the frequency cells.

## Reproduce

Run the [pinned Ghidra setup](ghidra.md) against each verified unpacked component 1, imported at `0xffe00000` with the RX big-endian processor. Use `-noanalysis -scriptPath "$PWD/tools/ghidra" -postScript InspectId52ThemesAndTypography.py 127` and repeat with argument `126`. The audited instruction addresses in 1.26 are eight bytes above the corresponding 1.27 addresses. The [artwork workflow](../night-amber.md) generates the patch and local previews.
