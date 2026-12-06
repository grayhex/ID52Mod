# Operating-screen layouts and duplicate-pixel resolution

This trace documents the remaining native operating-screen layouts (Single VFO, Dual Watch, Memory, D-STAR / DR, and Band Scope) and resolves all six previously partially patched identical-pixel groups across original ID-52A/E releases 1.26 and 1.27. The [release manifests](../../manifests) record the verified DAT and decoded-component SHA-256 hashes. Addresses beginning with `0xffe` and `0xfff` are mapped component 1 virtual addresses (`file_offset = va - 0xffe00000`). All 16-bit and 32-bit table words and RGB565 pixels are big-endian. Every traced data table is byte-identical between 1.26 and 1.27; every traced code address in 1.26 shifts by `+8` bytes relative to 1.27.

## Master operating-screen dispatcher and draw order

The top-level operating-screen renderer enters at `0xfff1cc79` (1.27) / `0xfff1cc81` (1.26). It compares live UI state at `0xff8000` against the cached copy at `0xff8a38` and redraws in a fixed painter's order:

1. **Background clears (`0xfff11cb9`):** On full redraw (`R1 != 0`), fills the status strip `(0, 0, 319, 23)` (`0x159a8 + 0x08`) with theme word `0`, and fills the main canvas `(0, 24, 319, 279)` (`0x159a8 + 0x30`) with theme word `2`. Theme words are read from `0x41790 + 0xbbc * bank + 2 * word_index`.
2. **Status strip (`0xfff1684c`):** Draws the header icons documented in the [status-strip trace](status-strip.md).
3. **Single vs. Dual Watch split:** Tests `0xff8008` bit 6 (`0x40`: `0 = Single`, `1 = Dual Watch`), bit 7 (`0x80`: active band `0 = A`, `1 = B`), and `0xff8274` (`0 = Normal`, `1 = Enlarged`, `2 = Band Scope / Compact`).
4. **Dual Watch divider (`0xfff1cf47`):** When bit 6 is set, draws a 2-pixel horizontal divider using theme word `3` (`0x41796` / `0x42352`) from slot table `0x40e9c`:
   - Normal, Band A active (`0x40e9c`): `(0, 184, 319, 185)`
   - Normal, Band B active (`0x40ea0`): `(0, 119, 319, 120)`
5. **Per-band sequence (Single once; Dual twice for `band = 0, 1` with `0xb4` state stride starting at `0xff80c4`):**
   - Top-row indicators (`0xfff1ae3e`): band chip, RF mode, DUP, Tone/SQL, TX/EMR/BK, ATT. In Dual Watch, the inactive lower band translates every Y coordinate by `+162 px` (`0x159a8 + 0x1e2`) via `0xfff319a4`.
   - Operating mode body (keyed on mode byte `0xff8010` Single / `0xff80c4 + band * 0xb4` Dual):
     - `0`: VFO / Memory / Call (`0xfff1b36e`)
     - `1`: D-STAR / DR (`0xfff0f096` Single, `0xfff0e489` Dual active, `0xfff0f4e1` Dual inactive)
     - `2`: Weather (`0xfff1c9ea`)
     - `3`: FM Broadcast Radio (`0xfff1cc56`)
   - S-meter / TX-power bar (`0xfff1b741`): 14 segments from base `(58, 50, 195, 61)` (`0x159a8 + 0x248`) shifted vertically by the 3×12 table at `0x5a960` (`0x30`-byte stride per layout bank `0..2`).
   - Mode chip and memory channel number (`0xfff1bdb0`): selects full `50 × 18` (`0x159a8 + 0x370` = `(202, 164, 251, 181)`) or compact `43 × 16` (`0x159a8 + 0x398` = `(209, 48, 251, 63)`) and its Y shift from the 3×12 table at `0x5a9f0` (`0x60`-byte stride; each 8-byte entry is `(rect_va, compact_flag << 24)`).
   - Single-band bottom panel (`0xfff1c2a2`, called when Dual Watch is off and `0xff8274 == 0`): clears `(2, 208, 317, 279)` and dispatches `0 = Date/Time`, `1 = GPS/Compass` (`0xfff1bf75`), `2 = Band Scope` (`0xfff0bc33`), `3 = Access Point`, or `4 = Terminal`.

## Top-row band indicators (`0xfff1ae3e`)

All coordinates are inclusive `(x0, y0, x1, y1)` in the `320 × 280` framebuffer. Dual Watch Band B adds `+162` to `y0` and `y1`.

| Element | Geometry offset (`0x159a8 + off`) | Active Band A / Single rect | Dual Band B (`+162`) | Renderer / resource |
|---|---:|---|---|---|
| Band chip (`MAIN`, `A`, `B`, `AP`, `TM`) | `0x178` | `(2, 26, 50, 41)` | `(2, 188, 50, 203)` | `0xfff1a8e9` -> opaque `49 × 16` table `0x40a08` |
| RF mode (`FM`, `FM-N`, `AM`, `AM-N`, `DV`) | `0x188` | `(53, 24, 104, 42)` | `(53, 186, 104, 204)` | Native text (Font 2 `18 px`, ramp 0) |
| Duplex (`D-`, `D+`) | `0x198` | `(111, 24, 133, 42)` | `(111, 186, 133, 204)` | Native text (Font 2, ramp 0) |
| Tone / SQL | `0x1a0` | `(141, 24, 208, 42)` | `(141, 186, 208, 204)` | Native text |
| TX / EMR / BK | `0x1a8` | `(215, 24, 254, 42)` | `(215, 186, 254, 204)` | Native text |
| ATT | `0x1b0` | `(262, 24, 297, 42)` | `(262, 186, 297, 204)` | Native text |

## Verified geometry for all five operating states

### 1. Single VFO (`0xfff1cc79` -> `0xfff1b36e` + `0xfff1c2a2`)

| Element | Table / offset | Inclusive rect | Size / font / ramp / binding |
|---|---|---|---|
| Frequency readout | `0x3de20` row 1 (`+28`) | `(10, 58, 310, 113)` | Frequency size 6 (`56 px`), ramp 0 |
| S-meter (14 segments) | `0x248` + `0x5a960` `[0][2]` (`+141`) | `(58, 191, 195, 202)` | Segments `0x73e4..0x73ea`, theme words 6/7 |
| Mode chip (`VFO`) | `0x370` + `0x5a9f0` `[0][2]` (`+24`, `compact=0`) | `(202, 188, 251, 205)` | Full `50 × 18` role 424 |
| Bottom panel (Date/Time) | `0x159a8 + 0x1738` | `(2, 226, 317, 259)` | Native text inside clear `(2, 208, 317, 279)` |

### 2. Dual Watch (`0xfff1cf3d..0xfff1d160`, Band A active / Band B inactive)

| Element | Table / offset | Inclusive rect | Size / font / ramp / binding |
|---|---|---|---|
| Band A frequency | `0x3de20` row 0 | `(10, 58, 310, 113)` | Frequency size 6 (`56 px`), ramp 0 |
| Band A S-meter | `0x248` + `0x5a960` `[0][0]` (`+117`) | `(58, 167, 195, 178)` | Theme words 6/7 |
| Band A mode chip | `0x370` + `0x5a9f0` `[0][0]` (`+0`, `compact=0`) | `(202, 164, 251, 181)` | Full `50 × 18` role 424 |
| Horizontal divider | `0x40e9c` | `(0, 184, 319, 185)` | Theme word 3 (Band B active uses `0x40ea0`: `(0, 119, 319, 120)`) |
| Band B frequency | `0x3de20` row 3 + `dual_shift` (`+162`) | `(44, 217, 223, 250)` | Frequency size 3 (`34 px`), ramp 0 |
| Band B S-meter | `0x248` + `0x5a960` `[0][5]` (`+214`) | `(58, 264, 195, 275)` | Theme words 6/7 |
| Band B mode chip | `0x398` + `0x5a9f0` `[0][5]` (`+214`, `compact=1`) | `(209, 262, 251, 277)` | Compact `43 × 16` role 425 |

### 3. Memory mode (`0xfff1b36e` + `0xfff1b0fd` + `0xfff1b9d5`, Single normal)

| Element | Table / offset | Inclusive rect | Size / font / ramp / binding |
|---|---|---|---|
| Frequency readout | `0x3de20` row 0 | `(10, 58, 310, 113)` | Frequency size 6 (`56 px`), ramp 0 |
| Channel name | `0x3e9f0` row 0 (`0xfff1b0fd`) | `(2, 126, 317, 159)` | Native text (table font 0, ramp 1; Russian proofs render Font 3) |
| S-meter | `0x248` + `0x5a960` `[0][2]` (`+141`) | `(58, 191, 195, 202)` | Theme words 6/7 |
| Mode chip (`MR`) | `0x370` + `0x5a9f0` `[0][2]` (`+24`, `compact=0`) | `(202, 188, 251, 205)` | Full `50 × 18` role 388 |
| Channel number (`012`) | `0x378` + `+24` (`0xfff1b9d5`) | `(254, 183, 317, 206)` | Right-aligned native text, ramp 0 |

### 4. D-STAR / DR mode (`0xfff0f096` Single / `0xfff0e489` Dual active / `0xfff0f4e1` Dual inactive)

| Element | Table / offset | Inclusive rect | Size / font / ramp / binding |
|---|---|---|---|
| Outer frame | `0x3b700` (`0xfff0e4ef`) | `(1, 54, 318, 174)` | 1 px border, theme word 4 (`0x41798` / `0x42354`) |
| Horizontal divider | `0x3b6c0` (`0xfff0e4ef`) | `(1, 114, 318, 114)` | Theme word 4 |
| Vertical divider | `0x3b6e0` (`0xfff0e4ef`) | `(55, 54, 55, 174)` | Theme word 4 |
| `TO` cell fill | `0x3bd60` (`0xfff0e5c8`) | `(2, 55, 54, 113)` | Theme word from `0x3ad28` (`2` idle / `5` active) |
| `TO` icon | `0x3bd40` (`0xfff0e5c8`) | `(2, 65, 54, 102)` | Opaque `53 × 38` roles `181–185` (idle) / `186–190` (selected), plus `53 × 23` compact (`201–210`) and `53 × 36` enlarged (`221–230`); all 30 `TO` roles (60 rasters) qualified & redrawn |
| `TO` name | `0x3c040` (`+4`) | `(58, 57, 315, 90)` | Native text (table font 0; ramp 0) |
| `TO` callsign | `0x3bfc0` (`+4`) | `(58, 91, 315, 113)` | Native text (table font 4; ramp 1) |
| `FROM` cell fill | `0x3c180` (`0xfff0e9d3`) | `(2, 115, 54, 173)` | Theme word from `0x3ad28` (`2` idle / `5` active) |
| `FROM` icon | `0x3c160` (`0xfff0e9d3`) | `(2, 135, 54, 153)` | Opaque `53 × 19` roles `179` (idle) / `180` (selected) at `0x3ad48` (4 rasters, qualified & redrawn) |
| `FROM` name | `0x3c740` (`+4`) | `(58, 117, 315, 150)` | Native text (table font 0; ramp 0) |
| `FROM` frequency | `0x3c8e0` (`+4`) | `(58, 151, 162, 173)` | Native text (table font 1; ramp 1) |
| `FROM` callsign | `0x3c640` (`+4`) | `(173, 153, 315, 173)` | Native text (table font 3; ramp 1) |
| S-meter & `DR` badge | `0x5a960` `[0][2]`, `0x5a9f0` `[0][2]` | `(58, 191)` / `(202, 188, 251, 205)` | Theme words 6/7; full `50 × 18` role 177 |

In Dual Watch inactive DR (`0xfff0f4e1`), the band shows either the DR name/callsign at `(2, 217, 317, 250)` (`0x3cb80` / `0x3cc40` + `162`) or the frequency at `(44, 217, 223, 250)` (`0x3ccc0` + `162`, size 3).

### 5. Band Scope (`0xfff0bc33`, Layout 2 with Waterfall vs. Bottom-Panel No Waterfall)

When Band Scope runs with waterfall enabled (`0xff8274 == 2`), the upper band shifts to **Layout 2** (`0x3e600`, `0x5a960` bank 2, `0x5a9f0` bank 2), eliminating any overlap with the frequency area:

| Element | Table / offset | Inclusive rect (31-bin WF) | Notes (41-bin WF / No-WF) |
|---|---|---|---|
| Upper frequency | `0x3e600` row 0 | `(10, 56, 310, 111)` | Size 6 (`56 px`), ramp 0 |
| Upper S-meter | `0x248` + `0x5a960` `[2][2]` (`+94`) | `(58, 144, 195, 155)` | Theme words 6/7 |
| Upper compact mode chip | `0x398` + `0x5a9f0` `[2][2]` (`+94`, `compact=1`) | `(209, 142, 251, 157)` | Compact `43 × 16` role 425 (`VFO`) |
| Top scope divider | `0x159a8 + 0x1778` | `(0, 159, 319, 161)` | Theme word 8 (`scope.grid`); No-WF top border `0x17e8`: `(0, 209, 319, 211)` |
| Center marker | `0xfff0bc33` | `(162, 164, 163, 188)` | Theme word 9 (`scope.center`); No-WF: `(162, 214, 163, 270)` |
| Signal bars | 31 bins × `8 px` + `1 px` gap | `x = 24..301`, `y = 164..187` | Theme word 10 (`scope.signal`); 41-bin: `6 px` wide + `1 px` gap (`x = 22..307`); No-WF: `y = 214..269` |
| Baseline & 7 ticks | `0xfff0bc33` | `(24, 189, 301, 190)`, ticks `y = 191..194` | 41-bin baseline `(22, 189, 307, 190)`; No-WF baseline `(24, 271, 301, 272)` |
| 40-row waterfall | `0x159a8 + 0x1a18` | `(24, 197, 301, 276)` | 41-bin at `0x1a28`: `(22, 197, 307, 276)`; palettes at `0x154f2` |

## Native rendering vs. offline design study

- **Verified native rendering (`operator/comparison/{single-vfo,dual-watch,memory,dr,scope}-bank-{0,1}-{english,japanese-to-russian}.png`):** Every rectangle, divider, S-meter origin, mode chip, frequency digit mask, text ramp, and native Font 2/3 glyph is read directly from the compiled `component1.bin` and `component4.bin` bytes at exact 1× (`320 × 280`) coordinates. No rounded panel cards or gradients exist in stock component 1 code for these five screens.
- **Offline visual design study (`reference-bank-{0,1}.png` and `reference-{english,japanese-to-russian}.png`):** Separately composed design boards showing rounded frequency cards, soft gloss highlights, and rearranged badges. Those layouts are **not** backed by a native renderer path and remain an offline concept only.
- **Open unknowns:** Exact runtime selection of the Enlarged (`0xff8274 == 1`), Access Point, Terminal, Weather, and FM Radio sub-layouts, as well as the exact on-hardware clipping behavior when Font 0 (`gray2`, `34 px`) vs. Font 3 (`gray4`, `21 px`) renders long Russian channel names, remain to be validated in UI-04 / UI-07.

## Resolution of all six partially patched identical-pixel groups

The UI-01 inventory flagged six `partially_patched_duplicates` groups (`[10, 193]`, `[29, 581]`, `[148, 166]`, `[536, 554]`, `[192, 407]`, `[580, 795]`). Disassembly across both 1.27 and 1.26 confirms these are **three theme pairs (six image descriptors)**, all drawn through the opaque image wrapper `0xfff117b4` -> `0xfff11810` -> `0xfff1023d` (which reads the active theme directory at `0x41790 + 0xbbc * bank + 0x4cc + 4 * role` and executes the direct RGB565 row copy):

| Duplicate group (IDs) | Size | Previously patched | Previously stock | Traced caller (1.27 / 1.26) | Render path | Resolution & disposition |
|---|---|---|---|---|---|---|
| `[10, 193]` | `12 × 34` | ID `10` (Daylight role `11`) | ID `193` (Daylight role `175`) | `0xfff0918e` -> `0xfff091d6` (`MOV.L #0xaf, R1`) / `+8`; 45 menu/list callers (`0xfff1df70..0xfff2a2ea`), unselected list-style 2 right-chevron | `0xfff117b4` -> `0xfff1023d` (opaque; stock matte `0xffff`) | Qualified Role `175` (`shared-chrome / right-indicator / list-style-2`) in `ui_inventory.py`; patched ID `193` in `artwork.py` (`preserve: [65535]`) |
| `[29, 581]` | `12 × 34` | ID `29` (Night role `11`) | ID `581` (Night role `175`) | `0xfff0918e` -> `0xfff091d6` / `+8` | `0xfff117b4` -> `0xfff1023d` (opaque; stock matte `0x0000`) | Qualified Role `175`; patched ID `581` in `artwork.py` (`preserve: [0]`) |
| `[148, 166]` | `43 × 16` | ID `148` (Daylight role `130`) | ID `166` (Daylight role `148`) | `0xfff2eeb9` -> `0xfff2f07b` (`MOV.L #0x94, R1`) / `+8`; channel detail/select panel `CALL` badge at `(193, 207, 235, 222)` (`0x159a8 + 0x2490`) | `0xfff117b4` -> `0xfff1023d` (opaque; stock white matte) | Qualified Role `148` (`channel-detail / compact-mode / call`) in `ui_inventory.py`; patched ID `166` in `operator_ui.py` (`preserve: []`) |
| `[536, 554]` | `43 × 16` | ID `536` (Night role `130`) | ID `554` (Night role `148`) | `0xfff2eeb9` -> `0xfff2f07b` / `+8` | `0xfff117b4` -> `0xfff1023d` (opaque; stock black matte) | Qualified Role `148`; patched ID `554` in `operator_ui.py` (`preserve: []`) |
| `[192, 407]` | `43 × 16` | ID `407` (Daylight role `389`) | ID `192` (Daylight role `174`) | `0xfff2eeb9` -> `0xfff2f06f` (`MOV.L #0xae, R1`) / `+8`; channel detail/select panel `MR` badge at `(193, 207, 235, 222)` (`0x159a8 + 0x2490`) | `0xfff117b4` -> `0xfff1023d` (opaque; stock white matte) | Qualified Role `174` (`channel-detail / compact-mode / mr`) in `ui_inventory.py`; patched ID `192` in `operator_ui.py` (`preserve: []`) |
| `[580, 795]` | `43 × 16` | ID `795` (Night role `389`) | ID `580` (Night role `174`) | `0xfff2eeb9` -> `0xfff2f06f` / `+8` | `0xfff117b4` -> `0xfff1023d` (opaque; stock black matte) | Qualified Role `174`; patched ID `580` in `operator_ui.py` (`preserve: []`) |

**Competing explanation ruled out:** None of the six descriptors share physical byte extents (`shared_extents == []`); each owns an independent extent in component 4. Keeping them stock would have caused list-style 2 menus and the channel detail screen to flash stock blue/gray chevrons and badges next to Night Amber / Daylight Teal chrome. Patching the six qualified descriptors brings `partially_patched_duplicates` to `[]` (`0`) while modifying zero untraceable or unresolved duplicate groups.

## Reproduce

Follow the [pinned Ghidra setup](ghidra.md). Verify and unpack official ID-52A/E 1.26 and 1.27 into private `v126` and `v127` directories under `$lab`, then run:

```sh
mkdir -p "$lab/projects"
for version in 126 127; do
  "$GHIDRA_DIR/support/analyzeHeadless" "$lab/projects" "id52-operating$version" \
    -import "$lab/v$version/component1.bin" \
    -loader BinaryLoader -loader-baseAddr 0xffe00000 \
    -processor RX:BE:32:RXv2 -noanalysis \
    -scriptPath "$PWD/tools/ghidra" -postScript InspectId52OperatingLayouts.py "$version"
done
```

The script disassembles all 18 dispatchers and helpers for both releases (automatically applying the `+8` byte offset for 1.26) and dumps the geometry, meter-shift, DR-frame, Band Scope, and duplicate-role tables for direct verification.
