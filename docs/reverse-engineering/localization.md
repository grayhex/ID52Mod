# Native fonts and Russian menu preparation

This study covers original ID-52A and ID-52E releases 1.26 and 1.27. The commands verify the decoded component 1 and 4 SHA-256 values against the researched inputs. The official archive SHA-256 values and DAT hashes are in [the research log](../RESEARCH_LOG.md#2026-12-05--official-firmware-126-and-127). The prototype creates a PNG and an edit-budget report in a private local directory.

## Font directory and Cyrillic coverage

Component 1 stores nine 24-byte font records beginning at file offset `0x4d010` (mapped `0xffe4d010`). The directory bytes and the component 4 glyph data are identical in the two releases. The directory SHA-256 is `fdeb872c6b3e1005c2ba5ed322ae49c3165cb28a4b1e9843c4c1ef0bb2a65c0b`.

Each record contains one-byte line height and mode, one-byte lower and upper bounds for the single-byte region, then two 16-bit lower bounds and two 16-bit upper bounds for double-byte regions. Three big-endian pointers at offsets `0xc`, `0x10` and `0x14` point to the respective descriptor groups. The lookup uses `pointer + 8 * (code - lower_bound)`. Subtract `0x05000000` from the pointer to obtain a file offset in decoded component 4. Mode 1 reads nibble-packed rows and computes stride as `(width + 1) >> 1`. Mode 0 computes `(width + 3) >> 2` for two bits per pixel.

The glyph descriptor's first byte is the horizontal advance used by the text measurement path and is also read as the bitmap width. The next two bytes are the vertical padding above and below the bitmap. The fourth byte is the bitmap height. The renderer reads the leading padding before setting the row origin, and uses the trailing padding when handling the end of a clipped line. For the entire tested Russian repertoire, these three vertical fields sum to the font line height. The prototype uses baseline advances with zero extra character spacing.

| Font ID | Line height | Packing | Russian letters with glyphs |
|---:|---:|---|---:|
| 0 | 34 | 2 bpp | 66 of 66 |
| 1 | 14 | 4 bpp | 0 of 66 |
| 2 | 18 | 4 bpp | 0 of 66 |
| 3 | 21 | 4 bpp | 66 of 66 |
| 4 | 27 | 4 bpp | 66 of 66 |
| 5 | 34 | 4 bpp | 0 of 66 |
| 6 | 50 | 2 bpp | 66 of 66 |
| 7 | 68 | 2 bpp | 66 of 66 |
| 8 | 18 | 4 bpp | 0 of 66 |

The Russian characters use double-byte Shift-JIS values. For example, `А` is `84 40`, `Ё` is `84 46` and `ё` is `84 76`. Glyph masks for all 66 letters rendered in all five fonts with coverage. For font 3, `А` uses the descriptor at component 4 offset `0xccf8ac`, with width 14, top padding 4, bottom padding 3 and bitmap height 14.

The 1.27 measurement loop calls the character decoder at `0xfff10f3a` and then the glyph lookup at `0xfff120a8`. At `0xfff10fa1` the decoder shifts the lead byte by eight bits and ORs the trail byte into the value. Another decoder branch uses a fallback for double-byte characters based on a caller-supplied mode. A call-site trace is still needed for each menu screen to establish the mode, selected font, optional spacing and clipping rectangle actually used there.

## Text colors and an offline menu study

The 1.27 4 bpp pixel writer at `0xfff11063` addresses a text color ramp using this mapped address expression.

```text
0xffe41790 + theme_index * 0xbbc + 0x6a + ramp_index * 0x20 + pixel_index * 2
```

The writer reads a big-endian RGB565 word for each nibble and skips nibble 15 in this compositing path. The first 16-word ramp reads from component 1 file offset `0x417fa` for theme index 0 and `0x423b6` for theme index 1. The first starts at `0000` and ends at `ffff`. The second is the reverse of the first. The two full `0xbbc`-byte regions at `[0x41790, 0x42f08)` are identical across releases and together have SHA-256 `a575976cd3c9457c1338b34fe95fc5106bba6f7dd0a571e2e72a5c0c72e66524`. The relation between menu theme settings and every ramp remains open.

The [Russian display example](../../examples/ru-display-menu.json) uses the native 21-pixel bitmap masks on a newly composed 320 × 240 menu study. It blends them with editable RGB colors and clips them to the proof layout. The text advance and byte count come from the firmware font data and Shift-JIS encoding. The 260-pixel label budget belongs to the prototype. The byte span is the located English string plus its NUL terminator.

| Source label | Component 1 offset | Russian label | Source bytes | Russian bytes | Advance |
|---|---:|---|---:|---:|---:|
| Backlight | `0x57a79` | Подсветка | 10 | 19 | 93 px |
| Background Color | `0x57b19` | Цвет фона | 17 | 18 | 97 px |
| Contrast | `0x57b31` | Контраст | 9 | 17 | 84 px |
| Opening Picture | `0x53741` | Заставка | 16 | 17 | 79 px |

The entries fit visually in the prototype and exceed their original occupied byte spans. A second occurrence of `Opening Picture` at `0x552a2` illustrates why each entry specifies an exact source offset. Establish the complete pointer ownership and the storage allocation for each string before designing relocation. The current proof works from the verified original inputs and outputs a PNG and JSON report.

## Reproduce

From the checkout, set `ID52_INPUT` to the directory containing the official ZIP files. Keep the output in private local storage.

```sh
lab=$(mktemp -d)
for version in 126 127; do
  python3 tools/id52_research.py verify "$ID52_INPUT/52E$version.zip" "manifests/52E$version.json"
  python3 tools/id52_unpack.py "$ID52_INPUT/52E$version.zip" "$lab/v$version"
  python3 tools/id52_research.py fonts "$lab/v$version/component1.bin" "$lab/v$version/component4.bin"
  python3 tools/id52_research.py menu-proof \
    "$lab/v$version/component1.bin" "$lab/v$version/component4.bin" \
    examples/ru-display-menu.json "$lab/menu$version"
done
cmp "$lab/menu126/menu.png" "$lab/menu127/menu.png"
```

Use the [pinned Ghidra setup](ghidra.md) to reproduce the descriptor lookup, decoder, measurements and pixel writer. Set `GHIDRA_DIR` and `JAVA_HOME` first.

```sh
mkdir -p "$lab/projects"
for version in 126 127; do
  "$GHIDRA_DIR/support/analyzeHeadless" "$lab/projects" "id52-text$version" \
    -import "$lab/v$version/component1.bin" -loader BinaryLoader -loader-baseAddr 0xffe00000 \
    -processor RX:BE:32:RXv2 -noanalysis \
    -scriptPath "$PWD/tools/ghidra" -postScript InspectId52Text.py "$version"
done
```
