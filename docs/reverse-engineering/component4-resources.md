# Native component 4 graphics and glyphs

This map applies to the original ID-52A and ID-52E releases 1.26 and 1.27. In both, decoded component 4 is 16 MiB and has SHA-256 `ab2e0c1535faffc23d36bc49a85c07a7a96ad037ead93fbffe2b9fb5f754ff94`. All file offsets below are within the decoded component. A mapped pointer minus `0x05000000` gives the component offset.

## Image IDs and exact extents

Each image descriptor contains a big-endian 16-bit width, a big-endian 16-bit height, and a big-endian 32-bit pointer. Each row is `width * 2` bytes of big-endian RGB565. The two tables partition the 842 accepted IDs. Each image exactly reaches the next pixel address in its own bank, and the final record reaches the bank end shown below. This accounts for all 840 neighboring pairs within a bank.

| IDs | Descriptor range, end exclusive | Pixel range, end exclusive |
|---|---|---|
| 0–37 | `0x003ba8–0x003cd8` | `0x000000–0x00319c` |
| 38–841 | `0xd3676c–0xd3808c` | `0x020000–0x33f8f8` |

Component 1 independently corroborates the indices, address base and record width. The RX lookup entry is `0xfff102e5` in 1.27 and `0xfff102ed` in 1.26. It compares the ID in R1 against `0x25` (37) and `0x349` (841), shifts it left by three, and returns a descriptor address. For the upper bank it subtracts `0x130` (38 × 8). These are the resulting formulas for nonnegative IDs.

- IDs 0–37 use `0x05003ba8 + id * 8`.
- IDs 38–841 use `0x05d3676c + (id - 38) * 8`.

The order of dimensions is also visible in nonsquare resources. For example, ID 38 renders as a 20 × 22 clock at offset `0x20000`. Swapping the dimensions shears the raster. ID 838 renders a 132 × 50 USB icon at `0x33b2fc`.

| ID | Image | Pixel offset | Dimensions |
|---:|---|---:|---:|
| 39 | Green star | `0x20370` | 55 × 55 |
| 40 | Diamond with G | `0x21b12` | 55 × 55 |
| 45 | Orange sun | `0x2913c` | 55 × 55 |
| 682 | Headset | `0x2a01b2` | 36 × 34 |
| 683 | Headset with microphone | `0x2a0b42` | 36 × 34 |

The [earlier five-crop catalog](../RESEARCH_LOG.md#component-4-graphics) deliberately used manually selected windows. The star and diamond match their native records. The earlier sun window starts inside the preceding satellite image, and each earlier headset window starts one pixel before its native record.

## Glyph descriptors

The table at `0xccd294–0xd3676c` has 53,915 eight-byte slots. Nonzero pointers address packed bitmap bytes in `0x33f8f8–0xccd294`. Each populated record contains four single-byte fields followed by the mapped 32-bit pointer in big-endian order. The first and fourth bytes are bitmap width and height. The middle two bytes are retained as raw metrics because their meaning in the renderer is still open.

Component 1 contains a consecutive series of aligned glyph-table pointers. In 1.27, the word at file offset `0x4d0ec` points to the first group at `0x05ccd294`, and the word at `0x4d0f4` points to the next group at `0x05ccd31c`, 17 records later. The first group renders as digits 0–9, a small mark, and the two-digit glyphs 25, 50, 75, 33 and 66. Its final descriptor has a zero pointer. A 96-slot group at indices 21703–21798 maps visually to the order of slots `0x20–0x7f`, with 94 rendered 2 bpp glyphs between two zero-pointer slots. For example, index 21768 (slot `0x61`) renders `a`. Slot `0x5c` renders a yen sign. This is a visual mapping within one group. A trace of the firmware character-to-slot translation remains open.

Preview decoding uses high bits first in each byte and rounds each scanline up to a whole byte. The export only assigns a packing where exactly one of `ceil(width * 2 / 8) * height` or `ceil(width * 4 / 8) * height` equals the interval to the next **distinct** mapped pointer in address order. Sorting addresses matters because a later group reuses ten earlier digit bitmaps. Based on this rule, 21,339 slots use 2 bpp, 14,444 use 4 bpp, and 18,131 have zero pointers. One slot is left unresolved because its interval is 89 bytes and the 4 bpp bitmap would occupy 88 bytes. The preview uses grayscale levels to display packed values. Glyph placement, code-point mapping, compositing colors and the final trailing byte remain unverified.

## Reproduce the exports

From the repository root, set `ID52_INPUT` to the directory containing the official ZIPs. Keep extracted files and generated previews in private scratch storage.

```sh
lab=$(mktemp -d)
for version in 126 127; do
  python3 tools/id52_research.py verify "$ID52_INPUT/52E$version.zip" "manifests/52E$version.json"
  python3 tools/id52_unpack.py "$ID52_INPUT/52E$version.zip" "$lab/v$version"
  python3 tools/id52_research.py native-catalog "$lab/v$version/component4.bin" \
    "$lab/images$version" --count 842
  python3 tools/id52_research.py native-catalog "$lab/v$version/component4.bin" \
    "$lab/digits$version" --kind glyphs --count 17
  python3 tools/id52_research.py native-catalog "$lab/v$version/component4.bin" \
    "$lab/glyphs$version" --kind glyphs --first 21703 --count 96
done
diff -rq "$lab/images126" "$lab/images127"
diff -rq "$lab/digits126" "$lab/digits127"
diff -rq "$lab/glyphs126" "$lab/glyphs127"
```

Open the generated `index.html` files locally. The JSON sidecar records the descriptor ID, offsets, dimensions, and packed-pixel SHA-256 for each exported bitmap. The glyph selection reports skipped slots in CLI output and preserves the original slot indices on rendered cards.

To reproduce the lookup disassembly, use the [pinned Ghidra setup](ghidra.md), with `GHIDRA_DIR` and `JAVA_HOME` configured. The targeted probe avoids a full-image analysis, which exceeded the 180-second analysis budget.

```sh
mkdir -p "$lab/projects"
for version in 126 127; do
  "$GHIDRA_DIR/support/analyzeHeadless" "$lab/projects" "id52-lookup$version" \
    -import "$lab/v$version/component1.bin" \
    -loader BinaryLoader -loader-baseAddr 0xffe00000 \
    -processor RX:BE:32:RXv2 -noanalysis \
    -scriptPath "$PWD/tools/ghidra" -postScript InspectId52ImageLookup.py "$version"
done
```
