# Operator widgets and Band Scope

The verified original ID-52A/E releases 1.26 and 1.27 have identical resource tables for these surfaces. The [release manifests](../../manifests) identify both DAT files and decoded components. Addresses beginning with `0xffe` and `0xfff` are mapped component 1 addresses. Subtract `0xffe00000` for file offsets. Words, descriptors and RGB565 samples are big-endian.

## Native operator widgets

| Widget | Role table, component 1 offset | Bank 0 image IDs | Bank 1 image IDs | Native size |
|---|---:|---|---|---|
| Battery states | `0x3d954` | 139–145 | 527–533 | 34 × 22 |
| MAIN, A, B, AP, TM | `0x40a08` | 265–273 | 653–661 | 49 × 16 |
| DR, VFO, MR, CALL, WX | `0x40d58`, `0x40d88` | 195–196, 442–443, 406–407, 147–148, 460–461 | 583–584, 822–823, 794–795, 535–536, 840–841 | 50 × 18 and 43 × 16 |

Each widget record contains a 32-bit role and two 16-bit origin adjustments. The edited records have zero adjustments. The status-strip code at `0xfff165a4` in 1.27 selects the battery role with the high nibble of its status byte. It starts from rectangle base `0xffe159a8 + 0x120`, yielding inclusive bounds `(3, 1, 36, 22)`. Its role sequence is `121, 122, 123, 124, 126, 127, 125` after the empty entry. The replacement artwork preserves the distinct low, blue-filled and lightning states.

The band chip code at `0xfff1a8e9` loads the rectangle at `0xffe159a8 + 0x178` with bounds `(2, 26, 50, 41)` before translating its Y coordinates through `0xfff319a4` for the secondary slot. The role table contains five highlighted entries, four neutral entries and one empty marker. The mode chip at `0xfff1b9c2` indexes two six-entry groups, each with five raster modes and one empty marker. The group stride is 48 bytes.

All three calls pass opaque mode to `0xfff11a61`. It resolves the active theme and descriptor, fills any surrounding rectangle, and calls the opaque RGB565 copy. The palette and the renderer's state inputs determine contrast and placement. The patch keeps the original raster dimensions and outer matte. See the [follow-up trace](themes-and-typography.md) for Bluetooth, GPS, SD, shared frequency-digit bitmaps and the S-meter, and the [operating-layouts trace](operating-layouts.md) for Single/Dual VFO, Memory, DR, Band Scope draw order and the resolved channel-detail `MR`/`CALL` compact badges (roles 174 and 148).

## Band Scope and waterfall

The Band Scope display path uses independent presentation fields for the grid, center marker and signal columns. The 1.27 rectangle dispatcher at `0xfff11cb9` reads one word from `0xffe41790 + 0xbbc * theme + 2 * index`. The following addresses shift by eight bytes in 1.26.

| Role | 1.27 evidence | Theme word | Theme 0 offset and value | Theme 1 offset and value |
|---|---|---:|---|---|
| Grid | `0xfff0bb48–0xfff0bb58`, `0xfff0b6a8–0xfff0b6ac` | 8 | `0x417a0` / `0x528a` | `0x4235c` / `0x94b2` |
| Center marker | `0xfff0b517–0xfff0b528`, `0xfff0b569–0xfff0b56d` | 9 | `0x417a2` / `0xa514` | `0x4235e` / `0x4228` |
| Signal level | `0xfff0b54b–0xfff0b553`, `0xfff0b57f–0xfff0b587` | 10 | `0x417a4` / `0x3b72` | `0x42360` / `0xadf7` |

The waterfall route at `0xfff0c1be` calls `0xfff0b8c6`. The draw loop reads unsigned signal samples from RAM, passes each to `0xfff0b8b3`, then advances the existing rectangles through 40 two-pixel rows. The color lookup computes `0xffe154f2 + (palette << 9) + 2 * sample` and passes the selected 16-bit word to the raw rectangle fill at `0xfff11c8e`. The two complete 256-word tables occupy `[0x154f2, 0x156f2)` and `[0x156f2, 0x158f2)`. Their ramps start at `0x0002` and `0xffff` in stock. The patch preserves that dark/light polarity and replaces only the two RGB565 tables. The three theme words and two waterfall table extents are independent of the sample buffers and scan logic.

One traced 31-bin layout has graph origin `(24, 164)`, 8-pixel columns with a one-pixel gap, and the waterfall rectangle `(24, 197, 301, 276)` at geometry offset `0x1a18`. The other path uses rectangle `(22, 197, 307, 276)` at `0x1a28`. Native positions and mode selection come from the same stock code after applying the patch. See the [operating-layouts trace](operating-layouts.md) for the complete Layout 2 waterfall coordinates (upper frequency `(10, 56, 310, 111)`, S-meter `(58, 144)`, compact mode chip `(209, 142)`) and the no-waterfall bottom-panel geometry. The offline comparisons use synthetic levels at exact 1× coordinates; `reference-bank-*.png` remains a separate offline visual design study.

## Russian text

The first six pairs are in the operating screen's Quick menu records. The other five are scope or waterfall settings. Both releases have the same offsets, one aligned pointer to each Japanese string start, and no aligned interior pointers. The replacement bytes fit the existing Shift-JIS span with a terminator. Latin abbreviations remain available where they identify a specific mode. The English strings and firmware's language choices stay available.

| Stock English | Japanese pointer slot | String offset | Capacity with NUL | Russian |
|---|---:|---:|---:|---|
| Band Scope | `0x1c608` | `0x52824` | 15 | Спектр |
| Scope OFF | `0x1c680` | `0x5283d` | 12 | Выкл. |
| Scope Mode | `0x1c6bc` | `0x52854` | 15 | Режим |
| Single Sweep | `0x1c6f8` | `0x52870` | 13 | Разово |
| Continuous Sweep | `0x1c734` | `0x5288e` | 13 | Циклом |
| Stop Sweeping | `0x1c770` | `0x528a9` | 13 | Стоп |
| Scope Mode | `0x2b348` | `0x56cfc` | 15 | Режим |
| Displayed Steps | `0x2b38c` | `0x56d1b` | 15 | Шаги |
| Waterfall Function | `0x2b3d0` | `0x56d3d` | 23 | Водопад |
| Waterfall Speed | `0x2b414` | `0x56d64` | 23 | Темп строк |
| FIX Mode Center Frequency | `0x28100` | `0x558b2` | 18 | Центр FIX |

The 21 px and 27 px source fonts contain the Cyrillic masks needed by these substitutions. The local label comparison uses font 3. The display menu's runtime font selection, string placement and visual behavior on the radio remain to be tested.

## Reproduce

Follow the [pinned Ghidra setup](ghidra.md). Verify the official input archives and unpack them into private `v126` and `v127` directories under `lab`.

```sh
mkdir -p "$lab/projects"
for version in 126 127; do
  "$GHIDRA_DIR/support/analyzeHeadless" "$lab/projects" "id52-operator$version" \
    -import "$lab/v$version/component1.bin" \
    -loader BinaryLoader -loader-baseAddr 0xffe00000 \
    -processor RX:BE:32:RXv2 -noanalysis \
    -scriptPath "$PWD/tools/ghidra" -postScript InspectId52Operator.py "$version"
done
```

See the [Night Amber workflow](../night-amber.md#operator-and-band-scope) for the recipe and local comparisons.
