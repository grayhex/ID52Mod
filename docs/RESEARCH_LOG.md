# ID52Mod research log

## 2026-12-05 · Official firmware 1.26 and 1.27

Both samples came from Icom's original ID-52A/ID-52E download pages, [1.26](https://www.icomjapan.com/support/firmware_driver/4247/) and [1.27](https://www.icomjapan.com/support/firmware_driver/4273/). The original ZIPs, decoded images, generated previews, and Ghidra project files stayed in private scratch storage.

| Release | ZIP SHA-256 | DAT SHA-256 |
|---|---|---|
| 1.26 | `7d5d7835f6f685bd3472dc14b901242e08d24b7a464bfc1d25eb3f4d3e319b90` | `34be0c4eeb755e3c42dc4822c1b94e566327359fe30a4704f353075ee19dc8f2` |
| 1.27 | `f1ed829ad48a9805786eff17da965f9f89619dab0ce9f31a47f96f2cad108532` | `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce` |

### Container and codecs

Set `ID52_INPUT` to the directory containing the two official ZIPs and run from the repo root.

```sh
lab=$(mktemp -d)
for version in 126 127; do
  python3 tools/id52_research.py verify "$ID52_INPUT/52E$version.zip" "manifests/52E$version.json"
  python3 tools/id52_unpack.py "$ID52_INPUT/52E$version.zip" "$lab/v$version" > "$lab/manifest-$version.json"
  diff -u "manifests/52E$version.json" "$lab/v$version/manifest.json"
  python3 tools/id52_research.py roundtrip "$ID52_INPUT/52E$version.zip"
done
python3 tools/id52_research.py compare "$ID52_INPUT/52E126.zip" "$ID52_INPUT/52E127.zip"
```

All four component MD5 checks passed for each DAT. The 1.27 output matched its independently recorded manifest byte-for-byte. The 1.26 manifest records the newly unpacked release and is checked by the same verifier. Components 2, 3 and 4 have identical stored MD5 values and byte-identical decoded images across the two releases. The first stored stream shrank by nine bytes, which shifts the later offsets by nine bytes. Decoded component 1 has 685,469 differing byte positions. This count compares bytes at the same offsets and includes displacement from code layout changes.

The first header version changed from `3.91` to `4.01`, matching the `DX3867 V…` string at component 1 offset `0x1c`. The fourth header field `1.80` matches the component 4 text at offset `0x1fff0`. Component 2 contains exact `3.02-E00` bytes at offset `0x7ff0`, matching the second field. Its adjacent `1.01-E00` remains unexplained. Component 3 ends with the UTF-16BE string `3.61-000`, matching the third field. The meanings of fields five through seven have yet to be established.

Both trailers equal `38 67`. That is compatible with a packed-decimal encoding of the `3867` part of the observed identifier. The samples share a model, so they cannot distinguish this hypothesis from another constant. As a negative check, `sum(body) & 0xffff`, `binascii.crc_hqx(body, 0)` and `binascii.crc_hqx(body, 0xffff)` over the DAT bytes before the last two returned `2d7f/a4db/6e41` for 1.26 and `8523/2e6f/566a` for 1.27. None matched the trailer in either byte order.

The experimental compressor uses a literal first group to preserve the known `0xff` Autokey anchor. Its streams decoded to byte-identical copies of all four components in both releases. It was not tuned to reproduce the vendor's match choices.

| Component | 1.26 experimental bytes | 1.27 experimental bytes |
|---|---:|---:|
| 1 | 1,445,274 | 1,445,252 |
| 2 | 20,051 | 20,051 |
| 3 | 150,583 | 150,583 |
| 4 | 7,972,836 | 7,972,836 |

The vendor instructions document backing up settings and memories to microSD before updating, normal restart after the update, and restoring those settings with **Load Setting** if reset. Those steps cover settings restoration on a working radio. An interrupted-update recovery procedure and the device's update authenticity checks remain unverified. Component MD5 checks establish stored-stream integrity against the container fields.

### Component 1 and 2

The component 1 load-map hypothesis `0xffe00000` maps its 2 MiB to the top of the 32-bit address space. Three observations support this mapping:

1. At file offset `0x1ffffc`, a big-endian word points to `0xffffe281`. The pinned RX decoder disassembles that target into coherent startup instructions. It writes `ISP = 0x404`, `INTB = 0xfffffb00` and `EXTB = 0xffffff00`. The first big-endian interrupt table word at `0xfffffb00` points to `0xffffe000`. The word at `0xffffff9c` is `1`. Its role was not tested.
2. At file offset `0x430` a second coherent RX startup sequence clears the interrupt enable, loads `0xffe00030` and writes it to `INTB`. The preceding 256-word table at file offset `0x30` contains 232 instances of `0xffe9f3a3`. That address disassembles as `RTE`. The transfer from reset to the sequence at `0xffe00430` has yet to be traced.
3. Aligned big-endian words in component 1 equal the mapped addresses of UI text. These are candidate data references. Callers and rendering functions have yet to be traced.

| UI text | File offset | Mapped address | Example aligned word offsets |
|---|---:|---:|---|
| Band Scope | `0x52819` | `0xffe52819` | `0x1c604` |
| Firmware Update | `0x535da` | `0xffe535da` | `0x20a2c` |
| Opening Picture | `0x53741` | `0xffe53741` | `0x20cc0` |
| RX History | `0x54cfd` | `0xffe54cfd` | `0x26fd8`, `0x271d8`, `0x27d78` |
| Background Color | `0x57b19` | `0xffe57b19` | `0x2e130` |

```sh
python3 tools/id52_research.py inspect "$lab/v127/component1.bin" \
  'Band Scope' 'Firmware Update' 'Opening Picture' 'RX History' 'Background Color' \
  --base 0xffe00000
```

Component 2 begins with little-endian words `0x20002000` and `0x08001019`. In an ARM Cortex import at `0x08000000`, the Thumb target at `0x08001018` decodes to a literal load and `MSR MSP,R0`. The startup stack and odd code pointers provide independent support for the Cortex-M family hypothesis. The exact RX and ARM parts, hardware layout beyond these mapped regions, and component 3 instruction set remain open. See [the pinned Ghidra setup](reverse-engineering/ghidra.md) for reproduction.

### Component 4 graphics

Five crops from repeated raw 16-bit pixel bands are recorded in [the hash-bound catalog](../manifests/component4-1.26-1.27-resources.json). The offsets are within the decoded component. The catalog checks the component SHA-256 and each cropped raster's packed pixel SHA-256 before exporting a PNG. Its dimensions are reproducible crop bounds. A native asset table or exact object boundaries have yet to be established.

| Offset | Crop | Byte pitch | Evidence |
|---:|---:|---:|---|
| `0x20370` | 55 × 55 | 110 | Green star motif, white border at both ends of all 55 rows |
| `0x21b12` | 55 × 55 | 110 | Adjacent diamond-with-G motif, same border and exactly 6,050 bytes from the star |
| `0x28f78` | 55 × 55 | 110 | Sun motif in a second 55-pixel band, same border structure |
| `0x2a01b0` | 36 × 34 | 72 | Headset, black border at both ends of all 34 rows |
| `0x2a0b40` | 36 × 34 | 72 | Headset variant, same border and exactly 2,448 bytes from the previous crop |

The 16-bit words support big-endian RGB565. For example, the frequent neutral gray `a5 34` produces RGB `(164,165,164)`, whereas interpreting it as little-endian RGB565 gives `(49,149,41)` and big-endian RGB555 gives `(74,74,164)`. The dense `fc 64` color in the sun motif produces `(255,141,32)` under RGB565 and `(32,141,255)` with swapped red and blue channels. Several crops show coherent geometry, repeated row pitch, flat borders, and matching grayscale and chromatic values. This supports a raster identification for these regions. The renderer's interpretation of the full component remains unverified.

Sampling 4,096 words at `0x2a01b0` ranked width 36 first in the interval 24–85 (275 exact matches over 1,578 compared nonblank pairs). Width 72 was a harmonic with 176/1,697, and widths 35 and 37 gave 54/1,678 and 35/1,687. Exact agreement is useful for ranking but can over-rank repeated motifs, their harmonics or uniform backgrounds. A naive 320-pixel rendering at `0x20000` interleaves rows and gives no coherent full-screen raster.

The signature scan found no PNG, JFIF JPEG, GIF, or WebP magic in component 4. It found 15 `BM` hits, several inside repeated pixel sequences. For example, offset `0x111424` begins `42 4d 3a ae 3a 6c 42 4d 3b 0c 3b 0c`. The purported BMP file length exceeds the component, and the reserved fields would be nonzero. Component 1 has JFIF headers at `0x7402`, `0x7671` and `0x78e0` whose frame headers describe 16 × 16 images. A strict Pillow decode of each suffix failed. In the first two cases the following JFIF header immediately follows the scan header. Treat them as incomplete streams or templates. There is no confirmed standalone JPEG at these offsets.

```sh
python3 tools/id52_research.py catalog "$lab/v127/component4.bin" \
  manifests/component4-1.26-1.27-resources.json "$lab/catalog"
python3 tools/id52_research.py scan "$lab/v127/component4.bin" \
  --offset 0x2a01b0 --min-width 24 --max-width 85 --outdir "$lab/survey"
python3 tools/id52_research.py preview "$lab/v127/component4.bin" "$lab/little-endian" \
  --offset 0x20370 --width 55 --height 55 --format rgb565le
```

These commands create local contact sheets. The catalog was checked in Chromium for decoded image dimensions, filtering by offset and format, expanded evidence and a narrow layout. The managed browser blocks direct file URLs. The same static output works when served for testing on loopback with `python3 -m http.server --bind 127.0.0.1 --directory "$lab/catalog" 8765`.

### Prior work reviewed

- SQ6EMM's [Icom format research at `a91231f`](https://github.com/sq6emm/ic705-ic9700-ic905-bring-your-own-firmware/tree/a91231f64e8afbe34353994786e8276a3b54f1a9) documents the per-domain Autokey anchor and Okumura LZSS ring. Those are the codec foundations preserved from the original unpacker. The MIT notice remains in the repository.
- SQ6EMM's [IC-705 / IC-9700 custom firmware at `5adb7ef`](https://github.com/sq6emm/icom-custom-firmware/tree/5adb7ef961c25dcfc1d8ab73c032138988145660) targets other container and CPU layouts. Its packer and patch sets were not applied to ID-52.
- The [RX Ghidra extension at `a8f8d89`](https://github.com/redballoonsecurity/rx-proc-ghidra/tree/a8f8d898aca9f2558b73ad5461bf805e96a025d1) documents word-swapped instruction fetch when RX data is big-endian. The probes use the pinned v0.2.1 release as an external analysis tool.

## 2026-12-05 · Native image and glyph descriptors

The two image directories contain 842 RGB565 records with exact pixel extents. A targeted Ghidra probe confirmed the two table bases, the eight-byte record stride and the ID bias in both official releases. See the [component 4 resource map](reverse-engineering/component4-resources.md) for the read-only export, corrected bounds of the earlier crops, evidence and disassembly commands.

The adjacent glyph directory contains 53,915 slots. Physical pixel intervals and bitmap dimensions distinguish 2-bit and 4-bit packing for 35,783 populated slots. Later records can alias earlier pixel addresses. One populated slot remains unresolved, and media interpretation outside these asset banks remains open.

The earlier log left header fields five through seven unmatched. In both releases, component 4 contains the marker `DX3867 V3.31` at file offset `0xeffff0` and `DX3867 V1.00` at `0xf9fff0` and `0xfbfff0`. These match those three fields in order. The marker positions do not independently establish the purpose or exact bounds of the associated banks.

```sh
for version in 126 127; do
  for offset in 0xeffff0 0xf9fff0 0xfbfff0; do
    od -An -tc -j "$((offset))" -N 16 "$lab/v$version/component4.bin"
  done
done
```

## 2026-12-05 · Russian font coverage and menu feasibility

The native font directory maps single- and double-byte character ranges to component 4 glyph descriptors. The 1.26 and 1.27 RX probes confirm descriptor indexing, packed row stride, vertical padding, horizontal advance and a path from the encoded string to RGB565 text ramps.

Five native fonts render all 66 modern Russian letters, including Ё and ё. The local 21-pixel menu proof uses these glyph masks with a custom preview palette. Its four sample translations fit the study's width, and all four exceed the original English byte spans. Both releases produced identical preview PNGs and reports that differ only by release identification. See the [localization notes](reverse-engineering/localization.md) for measurements and unresolved menu call-site questions.

## 2026-12-05 · Night Amber and native draw paths

Targeted Ghidra traces identified the opaque RGB565 row copy, a caller-supplied color-key writer, inclusive image rectangles, and theme-relative image IDs. The row copy advances by 640 bytes and clips its height to 280 at the bottom edge. The themed indicator role 11 uses images 10 and 29 in the two theme records. See [graphics trace and reproduction](reverse-engineering/graphics.md).

The Night Amber example builds reversible offline replacement spans for three images, 66 Cyrillic glyphs, and two RGB565 text ramps. The examples generated the same 142 before/after rasters and Russian menu PNG for official 1.26 and 1.27. Each release needs its own patch fingerprints. Apply/reverse reproduced the original component files byte-for-byte, and an independent diff confined the changes to the verified extents. See [the offline workflow](night-amber.md).

## 2026-12-05 · Night Amber chrome and language choice

Both native chrome banks and the first motif group now have authored Night Amber replacements. The recipe covers image IDs 0–56, 66 Cyrillic masks, two text ramps, and six bounded Japanese display labels. The matte words for the two themed arrow variants are preserved.

The stock speech, display, and system language descriptors share one option directory. Its adjacent words reference separate Date/GPS options. The English/Russian offline picker previews reusing the Japanese display choice. The actual data patch covers six uniquely referenced Japanese UI label spans in that path. The native option names, speech selection, and language setting fields retain their stock behavior. See [the language selector study](reverse-engineering/language-selector.md).

## 2026-12-06 · Night Amber main-menu tiles

Verified both official archives against the release manifests. Ghidra reproduced the nine stock slot rectangles, both language and render-state branches, and the ten role records in both themes. The main-menu callers reach the opaque RGB565 row copy. The stock slot rectangles fit the framebuffer and use the entire 106 × 55 icon and 106 × 24 label. Details and reproduction are in the [main-menu trace](reverse-engineering/main-menu.md).

The [main-menu artwork workflow](night-amber.md#main-menu-artwork) built and previewed 120 edits per release with Pillow 13.0.0, CairoSVG 2.8.2 and Inter 4.1. Each local gallery exported 240 images. A separate comparison read the stock descriptor records directly and compared the rest of each decoded component byte-for-byte. The two modified component 4 copies were identical, with 820,254 differing bytes inside the 120 approved spans. Component 1 was identical before and after applying. Reversal restored both inputs byte-for-byte for each release.

The 1× native RGB565 comparisons were used to review both theme banks, language branches and selection states. The final style uses Phosphor Duotone paths, a shallow card gradient and a stronger selected frame. The composed tiles follow the stock coordinates with explicit fixture role orders. Runtime menu population, device display behavior and the selector's on-device interaction remain unverified.

## 2026-12-06 · Night Amber operator and Band Scope

Both official 1.26 and 1.27 archives passed manifest verification. The [operator trace](reverse-engineering/operator.md) follows the battery, channel and mode widgets into the opaque bitmap dispatcher. It also identifies three themed rectangle colors and two independently stored waterfall palettes used by the native Band Scope. The font 5 frequency digits show shared bitmap references. A separate caller and alias trace is needed for changes to those glyphs.

The [operator recipe](night-amber.md#operator-and-band-scope) produced 71 edits for each release. The independent byte comparison found 1,188 changed bytes within 19 component 1 ranges and 78,148 changed bytes within 52 component 4 ranges. Apply and reverse restored both input components byte-for-byte. The generated PNGs and recipes matched across releases. Review exported 120 before/after raster and palette images and two pages covering all 11 Russian label spans.

The 1× scope fixtures use synthetic samples through the verified 31-bin waterfall geometry. The card treatments and numeric layout in the operator fixtures remain design studies. Hardware interaction and runtime font selection remain unverified.

## 2026-12-06 · Daylight / Teal, Night / Amber and frequency typography

The [selector and typography trace](reverse-engineering/themes-and-typography.md) reproduced the two-option Background Color record and Boolean theme selector in verified 1.26 and 1.27. It also tied the operating frequency formatter to a seven-size 4 bpp glyph directory, qualified the exact size 3 font 5 aliases, and traced the meter colors and the Bluetooth, GPS and SD draw calls.

The combined artwork recipe recorded 241 patched and 601 stock raster IDs. It produced 415 edits, including 77 frequency masks and the 66 existing Cyrillic masks. A byte comparison against independently decoded descriptors and palette and label addresses found 1,324 changed bytes in the 31 component 1 ranges and 1,041,644 changed bytes in the 384 component 4 ranges. Reversal restored both components for each release. Repeated generation and generation across releases matched for all 401 PNGs.

The 1× comparisons validate the two color directions, the appearance of the packed numerals, and the geometry of the patched elements. Full panel layout and runtime behavior remain separate validation targets.

## 2026-12-06 · Dual Watch and reference menu polish

The official 1.26 and 1.27 DAT inputs match the [release SHA-256 manifests](../manifests). The expanded [typography probe](reverse-engineering/themes-and-typography.md#reproduce) confirmed the same Dual Watch sample rectangles, text ramp, meter origins and big-endian segment dimensions in both decoded component 1 files. It also found the menu's two shared-color divider rules. Those calls reach solid fills and opaque tiles. The compact cards with gradients and the caption above the menu remain composition choices in the reference proof.

The updated [combined workflow](night-amber.md#current-combined-recipe) exports reference boards in English and the Russian display branch. The native-coordinate Dual Watch comparison renders the patched frequency masks through the compiled RGB565 text ramps. Ramp 0 reuses the factory paper endpoints in both themes. The menu's original 120 raster extents hold the redesigned normal and highlighted tiles.

Verification covered 416 edits in each release. The independent diff found 1,341 changed bytes in 32 decoded component 1 spans and 1,039,698 changed bytes in 384 decoded component 4 spans. The apply/reverse cycle restored every input byte in both components. The 405 artwork and proof PNGs matched across releases and across repeated builds. The verification used the offline command sequence in the [artwork workflow](night-amber.md).

## 2026-12-06 · Screen-aware image triage

The new [inventory workflow](reverse-engineering/ui-inventory.md) records all 842 image IDs and reads the 444-entry image directory in each theme. It resolves the previously traced menu, operator and shared indicator roles, attaches table offsets and separates physical aliases, identical pixels and theme pairs. Each unresolved screen use remains visible in the report, including 55 images with existing replacement artwork.

Both official archives passed the release SHA-256 checks. All 842 inventory rows matched across 1.26 and 1.27. The current report qualifies 186 images by screen caller and leaves 656 screen assignments open. It found 24 identical-pixel groups, six groups containing both selected and stock descriptors, and zero shared image extents. Exact duplicate pixels alone leave each descriptor's caller open.

The `inventory --recipe` command validated the combined recipe and exported 842 stock previews per release. The integrated generator produced the same report. Both regenerated patch JSON files and all 405 artwork/proof PNGs matched the merged PR #12 baseline exactly. All 53 synthetic tests passed, including alias-versus-duplicate handling, unresolved replacement coverage, invalid bindings and private gallery metadata.

## 2026-12-06 · Four-release container audit and RX application entry

Downloaded official original ID-52A/E 1.23 and 1.25 from the vendor pages linked in the [container and startup study](reverse-engineering/container-and-startup.md). Added their DAT manifests and reproduced verification alongside the existing 1.26/1.27 inputs. The derived four-release audit contains input/component SHA-256 values, version-marker offsets, identity groups and three trailer checksum controls in both byte orders.

Component 2 and component 4 are byte-identical across all four releases. Component 3 changes twice while its UTF-16BE version advances from 3.41-000 through 3.51-000 to 3.61-000. Header fields 6 and 7 both match the same two component 4 markers. The tool retains that ambiguity. All trailers are 3867 and all three tested checksum controls differ from it. Trailer meaning and the runtime roles of the final versioned banks remain open.

The bounded Ghidra probe reproduced all four reset paths. Each reset vector targets 0xffffe281 and each path directly calls 0xffe00430 from 0xffffe2ed. The reset blocks match byte-for-byte and instruction-for-instruction. The application installs INTB from 0xffe00030 before its release-specific initialization calls. Component 3 architecture and exact physical processor identities remain open.

The [recovery-source review](reverse-engineering/update-recovery.md) located the original Advanced Manual's interruption guidance on printed page 16-4, PDF page 252. It directs damaged-firmware cases to Icom distributor repair. The reviewed update-information sheet adds no owner recovery sequence. The document hashes and source links are recorded for reproduction.

All 56 synthetic tests passed, including repeated-marker ambiguity, different version numbering spaces, trailer controls, component grouping, CLI reporting and stored-stream corruption. Both newly acquired releases also passed the in-memory four-component codec round trip. Repeated container audit output matched the committed derived report exactly.

## 2026-12-06 · Complete traced status strip and widget state gallery

Verified the official 1.26 and 1.27 DAT inputs against the existing SHA-256 manifests. The expanded operator probe qualifies six additional header helpers, their snapshot bit selectors, widget records and native rectangles. Both releases use identical records. The six helper bodies match with the previously observed eight-byte code displacement. See the [status-strip trace](reverse-engineering/status-strip.md).

The combined recipe adds USB COM, VOX, radio, picture, sound and clock artwork in both themes. The day-clock ID 38 moves from the generic motif pass to the operator pass. The result is 252 patched image IDs, 590 stock IDs and 427 total reversible edits. The screen inventory now qualifies 198 image IDs by caller, including every raster family in the traced header dispatcher.

The operator state gallery decodes all 76 authored battery, band, mode and status rasters from stock and compiled RGB565 bytes. It also composes three native-position header fixtures in each theme. These stress combinations and the sample clock text remain offline fixtures. On-device coexistence, setters and the runtime clock font remain open.

The independent descriptor/ramp/label diff confined changes to 32 decoded component 1 spans and 395 decoded component 4 spans. The two releases had 1,341 changed component 1 bytes and 1,046,049 changed component 4 bytes each. Reversal restored both originals byte-for-byte. The repeated and cross-release outputs matched for all 420 artwork and proof PNGs. All 58 synthetic tests passed, including distinct battery/GPS states and status-cell matte checks.


### Mapping review after the status-strip comparison

A magnified inspection of stock IDs 423/803 shows a radio with an aerial, tuning scale and speaker grille. Their initial keyboard classification was incorrect. The registry, renderer and state gallery now use the radio symbol. IDs 422/802 retain their framed landscape. Reviewing the first motif group also removed the added tent detail from image 48 and the exclamation mark from image 53. Both now preserve the stock geometric symbols. The main-menu concepts, status/battery states, mode badges and chrome directions were checked against stock rasters.

The correction changes only image IDs 48, 53, 423 and 803 relative to the preceding status patch. Both component 1 outputs are identical to the preceding build. The 427 edit spans and exact reverse were verified on 1.26 and 1.27. All 420 generated PNGs match across releases and all 58 tests pass.

## 2026-12-06 · Local offline Builder MVP

Added the shared builder service, a portable CLI and a loopback browser UI for issue #16. Official 1.26/1.27 DAT fingerprints select the existing complete reference manifests. The workflow reuses the artwork generator and patch engine, validates pinned assets and dependencies, repeats generation, checks both patch directions, compares bytes outside approved spans, and exports all four decoded components plus a detailed build report. Components 2 and 3 remain byte-identical.

The pinned environment uses Pillow 12.3.0, CairoSVG 2.8.2 and cairocffi 1.7.1. Pillow 12.3.0 was selected after dependency resolution showed that Pillow 13.0.0 is unavailable for Python 3.10. A fresh virtual environment passed setup and the 68-test synthetic suite. The tests cover real patch validation, reproducibility failure, cancellation, child-process termination, existing-output preservation, loopback session/path restrictions, upload cleanup and repeatable source packaging.

Local integration completed the current profile on official 1.26 and 1.27, plus independent chrome, main-menu and operator profiles on 1.27. Their edit counts were 427, 132, 120 and 176 respectively. An HTTP build of official 1.27 completed through the same service; its patch and edited components matched the CLI build byte-for-byte, and authenticated report/gallery/PNG/component downloads succeeded.

The [builder guide](builder.md) documents Windows setup, the launcher, private outputs and source distribution. Native-Cairo Windows CI and source ZIP artifacts accompany the implementation. A clean Windows 11 build with official firmware and a standalone executable remains an explicit release gate. Installable DAT output remains a separate future milestone.

## 2026-12-06 · Firmware update flow, DAT validation, trailer (38 67), and boot recovery audit

Verified official original ID-52A/E 1.25 (`279a326de2b301ee66a7ebc4b20e30c90e0ee457bca76efd57e373ebae766567`), 1.26 (`34be0c4eeb755e3c42dc4822c1b94e566327359fe30a4704f353075ee19dc8f2`), and 1.27 (`e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce`) DAT inputs against the [release manifests](../manifests) and ran the new headless Ghidra probes (`tools/ghidra/InspectId52FirmwareUpdate.py` and `tools/ghidra/InspectId52RamFlasher.py`) with pinned JDK 21, Ghidra 11.3.2, and `rx-proc-ghidra` v0.2.1.

The `"Firmware Update"` menu record (`0xffe20a2c` → `0xffe535da`) dispatches through `0xffeaad1a`/`0xffeaad08` → `0xffeaad1e` (building `C:\ID-52\` + filename and setting state `0x58`), the UI state machine `0xffea81d8` (states `0x56`–`0x5b`), SD worker commands `0x31` (`0xffeac862`, header/trailer validation) and `0x32` (`0xffeacc3f`, pre-flash MD5 check), `0xffeacffb`, main-loop gate `0xffead080`, and executor `0xffead14f` (staging Component 1 to lower internal flash `0xffc00000`–`0xffdfffff`, updating Sub CPU `0xffe6539b`, DSP `0xffe8f60b`, and 16 MiB external NOR flash `0xffe80ca3` at `0x05000000`–`0x05ffffff`, then committing via RAM flasher `0x0007d300`). Core updater, MD5, Autokey, LZSS, and boot-block addresses are identical in 1.26 and 1.27; only the SD dispatcher (`0xfff75313`/`0xfff75318` vs. `+8`) and `memcmp` (`0xfff8bb06` vs. `+8`) shift by eight bytes.

- **Authenticity:** No cryptographic signature or MAC check exists on the traced Main CPU update path. Validation consists of static `memcmp` checks (`33 88 66 77`, `38 67`, 10-byte edition tag `"CTCSS AGC"`/`"P-SCAN ON"`, and 8-byte ASCII minimum-version floor `>= "3.31    "` unless bypassed by `"P-SCAN ON"` or MMIO `0x8c050` bit 5 → `0x4be14`) plus unkeyed RFC 1321 MD5 (`0xffe72cbe`/`0xffe72ce1`/`0xffe72d59`) over each component's stored bytes. Whole-image scans of `component1.bin` across 1.25/1.26/1.27 found zero SHA-1 `K0..K3`, SHA-256 `H0`/`K0`, AES S-box, or XTEA constants. A separate MD5 call site at `0xffe916a6` prefixed with `0xffe0324a` (`33 88 66 77 38 67`) belongs to `.icf` clone/settings files, not firmware updates.
- **DAT trailer (`38 67`), Autokey keys, and header fields 4–7:** `0xffeac862` seeks `EOF - 2` and `0xffeac780` compares the 2-byte trailer via `memcmp` against static constant `38 67` at `0xffe034b4` (not a checksum). All four component updaters initialize Autokey with `counter = 0x43` and `feedback = sum(header_version_bytes) & 0xff`, removing the earlier `0xff` first-LZSS-flag heuristic. Header fields 4–7 map in exact order to four 128 KiB-aligned external NOR banks: Bank 0 (`0x00`, `0x0501fff0`), Bank 1 (`0x01`–`0x77`, `0x05effff0`, holding all 842 UI images and 53,915 glyphs), Bank 2 (`0x78`–`0x7c`, `0x05f9fff0`), and Bank 3 (`0x7d`, `0x05fbfff0`, empty except its marker), leaving sectors `0x7e`–`0x7f` unbanked and untouched.
- **Resident boot block (`0xffffe000`–`0xffffffff`, `DX3867 V0.10-000`):** Byte-identical across 1.25, 1.26, and 1.27. At reset (`0xffffe281`), `0xffffe89f` compares `0xffdffff0`–`0xffdfffff` against 16 × `0xff` and, if non-`0xff`, copies the 948-byte RAM flasher (`0xfffff3e0` → `0x0007d300`) to resume copying `0xffc00000` → `0xffe00000`, erases `0xffdf8000`, and triggers `SWRR = 0xa501`. Otherwise reset unconditionally calls `0xffe00430`. There is no SD-card, USB/UART, or key-combo recovery loader in the boot block. Note that `0x0007d442` permits erasing up to offset `0x3fe000` (`0xffffe000` inclusive) if a staged block differs from `0xffffe000`–`0xffffffff`.

See [the firmware update and boot recovery audit](reverse-engineering/firmware-update.md) for full call graphs, validation tables, and reproduction commands. Sub CPU/DSP internal boot ROMs, physical RX flash lockbit configuration, and exact MCU silicon markings remain open; installable DAT generation remains out of scope for this phase.

## 2026-12-06 · UI Polish: Daylight/Teal & Night/Amber palettes, Main/Sub hierarchy, Band Scope, and 3×3 Main Menu

Refined the visual styling of both native theme banks (Daylight / Teal on White bank 0 and Night / Amber on Black bank 1) across the 3×3 main menu, Dual Watch operating widgets, Band Scope / waterfall palettes, status strip, and paired chrome bank while staying strictly within the 427 verified offline UI edit spans (issue #20).

- **Achieved via verified native spans:**
  - **3×3 Main Menu (`examples/night-amber/main-menu/manifest.json`):** Flat RGB565-clean normal card surfaces (`#F2F5F3` Daylight, `#19191B` Night) with 1 px hairline borders (`#CAD6D5` / `#36332E`), 2 px accent selected borders (`#0D7A7A` petrol-teal / `#F5A623` warm amber-gold) with soft inner tint/glow, calibrated Phosphor Duotone icon layers and Inter labels, and preserved 2 px stock matte margins (`#FFFFFF` / `#000000`) and continuous seams across the 55 + 24 px raster split.
  - **Operating widgets & status strip (`examples/night-amber/operator_ui.py`):** Saturated active channel pills (`#0D7A7A` + white ink in Daylight; `#F5A623` + `#0E1012` ink in Night) contrasted against attenuated idle/Sub (`B`) and mode (`VFO`/`DR`/`MR`/`CALL`/`WX`) badges; crisp rectangular 3-bar battery states; filled chamfered `SD` badge with 1× pixel lettering vs. muted `sd-idle`; uniform optical weight and vertical centering across BT, GPS (search/receive/fix), radio, picture, sound, clock, USB COM, and VOX while preserving factory status-strip matte words.
  - **Text ramps, S-meter, Band Scope & waterfall (`examples/night-amber/recipe.json`, `operator.json`, `icons.py`):** Calibrated ramp 0 inks (`#142024` Daylight, `#F2C46D` Night) preserving factory `#FFFFFF`/`#000000` paper endpoints; Night ramp 4 `#F5A623` on `#171A1E`; calibrated S-meter active/idle and scope grid/center/signal palette words; dual-tone 256-entry RGB565 waterfalls (Daylight cool aqua-teal with warm amber-coral peaks; Night deep obsidian-umber floor with warm amber-gold to ember-orange peaks); harmonized chrome/motif tokens.
- **Deferred pending UI-02 renderer confirmation:**
  - Rounded operating-screen card containers/hairline borders behind frequency cells (native `0xfff12852` draws solid rectangular fills).
  - Independent dimmed Sub-band frequency numeral color on Dual Watch (both row 0 and row 3 select shared text ramp 0 at `0xffe3de20`).
  - Per-segment S-meter color gradients and per-bar Band Scope coral peak tips (native S-meter uses single `operator.meter-active` / `operator.meter-idle` words; native scope bars use a single `scope.signal` word).

Verified end-to-end offline through `id52_builder` (`Pillow 12.3.0`, `CairoSVG 2.8.2`, `cairocffi 1.7.1`, Cairo `1.18.6`, pinned `Inter-SemiBold.otf` SHA-256 `0a4d30778fa2dc239368d90fd854b88b27e7ede737450da72686a90eca66f02c`) on official ID-52A/E 1.26 (`34be0c4eeb755e3c42dc4822c1b94e566327359fe30a4704f353075ee19dc8f2`) and 1.27 (`e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce`):

| Release / Profile | Edits | C1 spans / diff bytes | C4 spans / diff bytes | PNGs | Verification |
|---|---:|---:|---:|---:|---|
| 1.26 · `current` | 427 | 32 / 1,358 B | 395 / 1,043,472 B | 420 | Manifest, repeat, reverse, span-bound, C2/C3 unchanged |
| 1.27 · `current` | 427 | 32 / 1,358 B | 395 / 1,043,472 B | 420 | Identical across repeat run & identical 420 PNGs + C4 vs 1.26 |
| 1.27 · `chrome` | 132 | 9 / 152 B | 123 / 124,970 B | 123 | Manifest, repeat, reverse, span-bound, C2/C3 unchanged |
| 1.27 · `main-menu` | 120 | 0 / 0 B | 120 / 818,489 B | 132 | Manifest, repeat, reverse, span-bound, C2/C3 unchanged |
| 1.27 · `operator` | 176 | 23 / 1,206 B | 153 / 100,885 B | 164 | Manifest, repeat, reverse, span-bound, C2/C3 unchanged |

All 68 synthetic tests (`python -m unittest discover -s tests -v` and `pytest tests -v`, 0 skipped) passed, including new assertions for 1 px normal / 2 px selected menu borders, exact matte margins, and distinct active/idle channel & SD states.

### 2026-12-06 — UI-02 operating-screen layouts and duplicate-pixel resolution (issue #19)

- **Inputs verified:** Original ID-52E 1.26 (`52E126.dat`, component 1 SHA-256 `0f79d26ad3f407f67f7f6624cc4c5509bcf39a7a301bf24eff2e6e4fc858a5c9`) and 1.27 (`52E127.dat`, component 1 SHA-256 `75bee0f8cd4ee512d83a22c27ad9d9881ac40e5c4abab40137bcb2902783a1ad`; identical component 4 SHA-256 `04493b7b59a32200a3f9d601e0f2726259aa200237d8c19e09145a5ba8c59e0d`).
- **Headless Ghidra probe:** Added [tools/ghidra/InspectId52OperatingLayouts.py](../tools/ghidra/InspectId52OperatingLayouts.py) and ran it across both `id52-v127` and `id52-v126` (exit code 0). Confirmed all traced data tables (`0x159a8`, `0x3de20`, `0x3e600`, `0x3e9f0`, `0x3b6c0..0x3c8e0`, `0x40e9c`, `0x5a960`, `0x5a9f0`, `0x41790`) are byte-identical in both releases, and all 18 traced functions in 1.26 shift by exactly `+8` bytes relative to 1.27.
- **Operating-screen traces (`docs/reverse-engineering/operating-layouts.md`):** Traced the master operating-screen dispatcher (`0xfff1cc79`), Dual Watch divider (`0x40e9c`: `(0, 184, 319, 185)` Band A active / `(0, 119, 319, 120)` Band B active), top-row indicators (`0xfff1ae3e`, `+162 px` in Dual Band B), Single VFO (`0x3de20` row 1, meter `(58, 191)`, mode `(202, 188)`, bottom panel `0xfff1c2a2`), Memory (`0x3e9f0` name `(2, 126, 317, 159)`, CH number `(254, 183, 317, 206)`), D-STAR / DR (`0xfff0f096` / `0xfff0e489` / `0xfff0f4e1`, frame `(1, 54, 318, 174)`, dividers `(1, 114, 318, 114)` and `(55, 54, 55, 174)`, `TO`/`FROM` widgets roles `181`/`179` and text rects), and Band Scope (`0xfff0bc33`, Layout 2 with waterfall shifting upper frequency to `(10, 56, 310, 111)`, meter to `(58, 144)`, and compact mode chip to `(209, 142)`, resolving the earlier `0x978` fixture placement). Confirmed stock component 1 draws flat rectangles and hairlines; the rounded cards in `reference-*.png` remain an offline design study.
- **Duplicate-pixel resolution (`partially_patched_duplicates`: `6 -> 0`):** Traced all six mixed identical-pixel groups to three theme pairs drawn through the opaque wrapper `0xfff117b4 -> 0xfff11810 -> 0xfff1023d`:
  - Role `175` (IDs `193` / `581`, `12 × 34`): list-style-2 unselected right-chevron at `0xfff0918e -> 0xfff091d6` (45 menu/list callers); qualified in `ui_inventory.py` and patched in `artwork.py` with `preserve: [65535]` / `[0]`.
  - Roles `174` (`MR`, IDs `192` / `580`, `43 × 16`) and `148` (`CALL`, IDs `166` / `554`, `43 × 16`): channel-detail panel badges at `0xfff2eeb9 -> 0xfff2f06f` / `0xfff2f07b` (`(193, 207, 235, 222)`); qualified in `ui_inventory.py` and patched in `operator_ui.py`.
- **Coverage & native proofs:** Combined recipe expanded from 427 to 433 reversible edits (`chrome`: 134, `main-menu`: 120, `operator`: 180; `current`: 433), covering 258/842 rasters (30.6%, 204 qualified, `partially_patched_duplicates == []`). Added deterministic 1× (`320 × 280`) before/after proofs for Single VFO, Dual Watch, Memory, DR, and Band Scope across both themes and both display branches (`english` and `japanese-to-russian`).
- **Verification:** Verified all Builder MVP profiles on official 1.26 and 1.27 (reproducible patches, deterministic PNGs, byte-exact reverse, zero changes outside UI spans, byte-identical components 2 and 3), portable source ZIP packaging, and all 71 synthetic tests (`unittest` + `pytest tests`).

### 2026-12-06 — Unified Inter-SemiBold typography, D-STAR / DR widgets, Builder UI & repo cleanup

- **Font uniformity fix (Fonts 2, 3, 4):** Visual inspection of `review/labels*.png` and `dr-bank-1-japanese-to-russian.png` showed severe vertical height distortion and baseline drift in the original Font 3 Cyrillic renderer (`artwork.py` scaled each glyph's tight bbox independently into its `raster.width × raster.height` box, producing mixed letter heights like `РуссКИЙ` / `ВсеМ стАНЦИЯМ`, and leaving ASCII characters in thin stock font). Replaced with `render_native_glyph()` and `ui_font_edits()` in [examples/night-amber/typography.py](../examples/night-amber/typography.py), rendering all **414** uniquely owned 4-bpp UI glyphs across **Font 2** (`18 px`, 94 ASCII, baseline `15`), **Font 3** (`21 px`, 94 ASCII + 66 Russian, baseline `18`), and **Font 4** (`27 px`, 94 ASCII + 66 Russian, baseline `23`) on locked Inter 4.1 SemiBold baselines with horizontal-only condensation when needed. Verified visually across all Russian display/scope labels and all 5 operating screens.
- **Secondary text ramp harmonization:** Added Ramp 1 edits in [examples/night-amber/recipe.json](../examples/night-amber/recipe.json) (`#475a5e` on `#ffffff` for Daylight / Teal; `#d8cfc0` on `#000000` for Night / Amber) so memory names, DR callsigns, clock, and scope metadata match the theme palettes instead of cool stock gray.
- **Complete D-STAR / DR `TO` & `FROM` widget family (64 rasters):** Qualified all 32 traced roles in `0x3aa58..0x3ad50` (`179–180` `FROM` `53 × 19`, `181–190` `TO` normal `53 × 38`, `201–210` `TO` compact `53 × 23`, `221–230` `TO` enlarged `53 × 36`; zero duplicate-group collisions) in [src/id52mod/ui_inventory.py](../src/id52mod/ui_inventory.py) and redrew all 64 rasters in [examples/night-amber/operator_ui.py](../examples/night-amber/operator_ui.py) with exact stock idle (`theme word 2`) and selected (`theme word 5`) matte preservation. Coverage increased to **322/842** rasters (38.2%, **268** qualified, `partially_patched_duplicates == []`) across **847** reversible edits (`chrome`: 484, `main-menu`: 120, `operator`: 244; `current`: 847).
- **Builder preview UI, README & repo cleanup:** Updated [builder/index.html](../builder/index.html) to display both the 1× native 5-state proofs and status-strip boards alongside the compact study; harmonized [docs/media/current-ui.svg](../docs/media/current-ui.svg) and refreshed [README.md](../README.md); removed superseded early Graphite/Cyan concept files (`design/ui-concepts/*` and `examples/ru-display-menu.json`); closed completed GitHub issues #18 (PR #21) and #16 (PR #17 + local Windows verification).
- **Verification:** Verified all Builder profiles on official 1.26 and 1.27 (`edited/component4.bin` SHA-256 `e82b25171bbb6195...` identical across repeat 1.27 and 1.26/1.27; 31/31 operator PNGs byte-identical; span-bound diff clean; byte-exact reverse; components 2 & 3 untouched), portable source ZIP build, and all **74** synthetic tests (`unittest` + `pytest tests`).

### 2026-12-06 — UI-03 settings, list chrome, recording, audio, FM Radio and key-hint rasters

- **Headless Ghidra probe (`tools/ghidra/InspectId52Ui03Chrome.py`):** Verified across official original ID-52E 1.26 and 1.27 (exit code `0` on both, `+8` byte code displacement in 1.26, identical tables). Traced the Settings (`SET`) list icon dispatcher (`0xfff1e257..0xfff1e272`: `role = icon_idx + 0x100` idle / `+ 0x11a` selected -> roles `257–280` & `283–306`), checkbox dispatcher (`0xfff1ea1d..0xfff1ea40`: `281`, `282`, `307`, `308`), header folder (`0xfff1de29`: `369`), selected list-style-2 chevron (`0xfff091c3`: `176`), recording status table (`0x40c58`: `406`, `407`), voice recorder transport (`0xfff297db..0xfff29990`: `408–411`), speaker `ON`/`MUTE` table (`0x433f8`: `426–429`), FM Radio header (`0xfff1aa42..0xfff1aa56`: `421` `FM RADIO` / `422` `FM РАДИО`), operating & channel-detail `144`/`430` badges (`0x40db0`: `131–134` & `0xfff2f089`: `149–150`, resolving 4 more identical-pixel duplicate groups cleanly), and softkey caps (`244–246`). Documented in [docs/reverse-engineering/ui03-chrome.md](reverse-engineering/ui03-chrome.md).
- **Artwork & coverage:** Added [examples/night-amber/ui03_chrome.py](../examples/night-amber/ui03_chrome.py) authoring all 75 dual-bank roles (150 rasters) with exact stock row-gradient preservation for selected list rows (`x = 0` column copy) and exact corner matte preservation for header/softkey bars. Combined coverage reached **472/842 native rasters (56.1%)**, **418** caller-qualified, `partially_patched_duplicates == []`, across **997** reversible edits (`chrome`: 484, `main-menu`: 120, `operator`: 394; `current`: 997).
- **Verification:** Verified all Builder profiles on official 1.26 and 1.27 (reproducible patches, byte-identical `edited/component4.bin` and 35 operator comparison PNGs across repeat 1.27 and 1.26/1.27, span-bound diff clean, byte-exact reverse, components 2 & 3 untouched), visually inspected `ui03-settings-bank-{0,1}.png` and `ui03-chrome-bank-{0,1}.png`, and passed all **76** synthetic tests (`unittest` + `pytest tests`) and portable source ZIP packaging.

### 2026-12-06 — UI-04 Russian localization expansion & modern README visual showcase

- **Headless Ghidra probe (`tools/ghidra/InspectId52MenuLabels.py`):** Verified across official 1.26 and 1.27 (`rc127=0`, `rc126=0`). Confirmed `0xfff1e231` / `0xfff090bc` menu-list rendering and the 1-byte `0x01..0x18` leading icon-prefix convention on top-level `SET` menu item strings (`0x26d64..0x27ba4`). Updated `resolve_label()` in [src/id52mod/ui_labels.py](../src/id52mod/ui_labels.py) to automatically preserve leading `0x01..0x1f` icon-prefix bytes untouched.
- **UI-04 Russian labels (`17 -> 95` titles):** Added 78 unique-ownership Japanese-branch pointers (`LABEL_POINTERS`) and Russian substitutions in [examples/night-amber/operator.json](../examples/night-amber/operator.json) covering Settings (`SET`) root headers & items, Quick Menu, Scan, Recording, FM Radio, SD Card, Display, Sounds, Time, Bluetooth, D-STAR / DR, and Audio (`max Font 3 width = 119 px`, automated `<= 240 px` and missing-glyph gates in `operator_ui.py`; zero changes to English strings, speech options, or selector names). Combined recipe now contains **1,075** reversible edits (`chrome`: 484, `main-menu`: 120, `operator`: 472; `current`: 1,075). Documented in [docs/reverse-engineering/ui04-localization.md](reverse-engineering/ui04-localization.md).
- **Modern README & vector showcase:** Added [docs/media/screens-showcase.svg](media/screens-showcase.svg) (2×2 vector showcase of Band Scope + Waterfall, D-STAR / DR, Daylight Memory, and Russian Settings menu, visually verified via `cairosvg`) and modernized [README.md](../README.md) with status badges, visual gallery, coverage summary, and quick-start CLI/Builder instructions.
- **Verification:** Verified all Builder profiles on official 1.26 and 1.27 (reproducible patches, span-bound diff clean, byte-exact reverse, components 2 & 3 untouched, identical `edited/component4.bin` and 35 operator PNGs), portable source ZIP build, and all **77** synthetic tests (`unittest` + `pytest tests`).

### 2026-12-06 — UI-05 Band Scope & Scan presentation and separate SC-06 concept study

- **Headless Ghidra probe (`tools/ghidra/InspectId52ScopeScan.py`):** Verified across official original ID-52E 1.26 and 1.27 (`rc127=0`, `rc126=0`, exact `+8` code shift in 1.26, byte-identical tables). Audited all 461 `BSR.A 0xfff11cb9` callers in `0xffe80000..0xffff0000` and confirmed two additional Band-Scope-exclusive theme words: **word `11`** (`scope.sweep`, live vertical sweep cursor at `0xfff0b9a2 -> 0xfff0b9ca`) and **word `46`** (`scope.border`, 4-edge active/focus border at `0xfff0b788 -> 0xfff0b798` via `0xfff0c28b`). Traced the full Band Scope waterfall/no-waterfall geometry (`0x1728..0x1ae8`), edge frequency labels (`0xfff0b6b8`, Font 3, Ramp 0 / Ramp 33), waterfall side time-ticks (`0xfff0b9e4`), active scan decimal blanking (`0xfff1b080`), `SKIP`/`PSKIP` indicator (`0xfff1b2ea`, table `0xffe3ffe0`, Ramp 2), S-meter left `MUTE` badge (`0xfff1b607`, `0xffe40d14`, role `390`), and top-row `A⚡` indicator (`0xfff1ad0e`, `0xffe40c08`, role `231`).
- **Negative result logged:** Static 32-bit hits `0x3af34` (`417`) and `0x3af64` (`418`) were traced to `0xfff0d55b..0xfff0d653` and proved to be D-STAR / DR geometry rectangle slot indices (`slot 417 = (2, 55, 54, 92)`, `slot 418 = (2, 65, 54, 102)`), not callers of stock ruler rasters `r417`/`r418`; native Band Scope draws its scale baseline and ticks via themed rectangles (`0xfff0bc33`). Roles `417` and `418` therefore remain unresolved/stock.
- **UI-05 assets, palettes & proofs:** Added `scope.sweep` (`11`) and `scope.border` (`46`) to `PALETTE_COLORS` in [src/id52mod/ui_patch.py](../src/id52mod/ui_patch.py); qualified 7 dual-bank roles (14 rasters: `412–414` color-keyed `0xf81f` UP/LEFT/RIGHT scope arrows, `415` `[F]` FIX, `416` `[S]` Scroll, `390` S-meter `MUTE`, `231` top-row `A⚡`) in [src/id52mod/ui_inventory.py](../src/id52mod/ui_inventory.py); authored them in [examples/night-amber/ui05_scope.py](../examples/night-amber/ui05_scope.py); harmonized Ramp 2 (`SKIP`/`PSKIP`) and contrast-audited all 5 Band Scope palette words in both themes. Combined recipe reached **1,095 reversible edits** (`chrome`: 486, `main-menu`: 120, `operator`: 490; `current`: 1,095) covering **486/842 rasters (57.7%, 432 qualified across 12 screens, `partially_patched_duplicates == []`)**. Added native 1× proofs for Waterfall Band Scope, No-Waterfall Band Scope, and Active Scan, plus a clearly separated offline SC-06 concept study (`concept-scope-pro-bank-{0,1}.png` and [docs/media/scope-scan-showcase.svg](media/scope-scan-showcase.svg)) with no implied native data bindings. Documented in [docs/reverse-engineering/ui05-scope-scan.md](reverse-engineering/ui05-scope-scan.md) and refreshed [README.md](../README.md).
- **Verification:** Verified all Builder profiles on official 1.26 (`52E126.dat`) and 1.27 (`52E127.dat`): `edited/component4.bin` SHA-256 `e17d501a1883dbc3...` identical across repeat 1.27 and cross-release 1.26/1.27, all 47 operator comparison PNGs byte-identical, span-bound diff clean, byte-exact reversal confirmed, components 2 & 3 untouched, portable source ZIP clean (`253,731` bytes), and all **80** synthetic tests (`unittest` + `pytest tests`) passing.

### 2026-12-06 — UI-06 automated UI regression gate & 1× 8-state release gallery

- **Inputs verified:** Original ID-52E 1.26 (`52E126.dat`, SHA-256 `34be0c4eeb755e3c42dc4822c1b94e566327359fe30a4704f353075ee19dc8f2`) and 1.27 (`52E127.dat`, SHA-256 `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce`); big-endian `RGB565BE` and Shift-JIS decoded `component1.bin` / `component4.bin` spans only.
- **Automated regression module & CLI:** Added [src/id52mod/ui_regression.py](../src/id52mod/ui_regression.py) (`audit_patch()`), wired into [src/id52mod/builder.py](../src/id52mod/builder.py) (writes `regression-report.json` and records `ui_regression_audit: true` + `regression_summary` in `build-report.json`), exposed standalone as `tools/id52_ui.py audit`, and linked from [builder/index.html](../builder/index.html). Enforces descriptor bounds, byte-exact reversal, unchanged non-UI bytes, WCAG 2.1 RGB565 contrast (`>= 4.5:1` text ramps, `>= 3.0:1` foreground palette words, `>= 1.3:1` subdued grid/idle words, palette distinctness), label clipping & missing-glyph checks (`<= 240 px` Font 3), `>= 2.5:1` icon legibility across `>= 8 × 8` rasters, and `partially_patched_duplicates == []`.
- **Contrast regression caught & resolved:** The initial full-build audit flagged 5 status-strip icons below `2.5:1` on the unpatched stock status-strip matte (`#a4a5a4` Bank 0 / `#393c39` Bank 1): Bank 0 `bt` (`ID 146`, `2.10:1`), Bank 0 `gps-search`/`sd-idle` (`IDs 254, 438`, `2.20:1`), and Bank 1 `gps-search`/`sd-idle` (`IDs 642, 818`, `2.24:1`). Added dedicated `status_accent` (`#085757` Day / `#f5a623` Night) and `status_muted` (`#36464a` Day / `#9b8e7e` Night) tokens in [examples/night-amber/operator_ui.py](../examples/night-amber/operator_ui.py), lifting all status-strip icons to `>= 3.0:1` on factory mattes and raising global minimum icon contrast across all 486 rasters to **2.58:1** (ramps **6.13–16.81:1**, foreground palette words **3.58–16.81:1**, max Font 3 label **119 px**).
- **1× Native-Resolution 8-State Gallery:** Added the 8th traced operating state `alert-rec` (low battery role `125` at `(3, 1)`, no-GPS `gps-search` role `236` at `(176, 1)`, active recording `rec-small` role `406` at traced `+0x1b8 = (302, 26, 317, 41)`) and `write_state_gallery()` in [examples/night-amber/operator_preview.py](../examples/night-amber/operator_preview.py), exporting four exact 1× (`320 × 280` per state) 2×4 state galleries (`state-gallery-bank-{0,1}-{english,japanese-to-russian}.png`) and a private local `state-gallery.html` dashboard. Documented in [docs/reverse-engineering/ui06-regression-review.md](reverse-engineering/ui06-regression-review.md).
- **Verification:** All 7 Builder runs across official 1.26 & 1.27 (`v127-current-a/b`, `v127-chrome`, `v127-main-menu`, `v127-operator`, `v126-current-a/b`) passed with `ui_regression_audit: true` and `0` failures (`patch.json` SHA-256 `eada9776046d1e30...` on 1.26, `778c938b8b07bdac...` on 1.27); repeated runs were byte-identical across patches, edited components, and all state-gallery/alert-rec/status-strip PNGs; standalone `tools/id52_ui.py audit`, `tools/id52_unpack.py`, `tools/package_builder.py`, and all **86** synthetic tests (**43** subtests) passed. Hardware acceptance (**UI-07**) remains open.

### 2026-12-06 — UI-07 hardware acceptance gate & P1/P2 research closure

- **Inputs verified:** Official original ID-52E **1.25** (`52E125.dat`), **1.26** (`52E126.dat`, SHA-256 `34be0c4eeb755e3c42dc4822c1b94e566327359fe30a4704f353075ee19dc8f2`), and **1.27** (`52E127.dat`, SHA-256 `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce`); RX big-endian (`0xffe00000` base, `+8` byte code shift in 1.26), Cortex-M LE (`component2.bin`), TI TMS320C55x BE boot table (`component3.bin`), and external NOR `0x05000000` (`component4.bin`).
- **Component 2 & Component 3 architecture corroboration ([container-and-startup.md](reverse-engineering/container-and-startup.md)):**
  - `component2.bin` (`32 KiB`, identical across 1.23–1.27): ARM Cortex-M Thumb image (`SP = 0x20002000`, `Reset = 0x08001019`) carrying `1.01-E00` at `0x7fe8` (official Icom **Sub CPU 1.01**) + `3.02-E00` at `0x7ff0`.
  - `component3.bin` (`256 KiB`): **TI TMS320C55x (`C5505`/`C5515`/`C5535`) DSP** firmware with two `0x09AA` big-endian boot images: `0x00000` (entry `0x00F1EE`, 9 register-init pairs writing `0x1C00 EBSR = 0x173F`, `0x1C1F..0x1C23` C5515/C5535 PLL `CCR2`/`CGCR1–4`, `0xFFFF = 0xC000` ROM bootloader delay, `0x1C1F = 0x0001`) and `0x10000` (entry `0x00A8AC`, first section `0x0012` bytes -> `0x000060` storing 16-bit word-packed public DSP version **`1.04-000`** in 1.25 / **`1.05-000`** in 1.26–1.27, matching official Icom **DSP 1.04 / 1.05**, plus `3.51-000`/`3.61-000` and D-STAR `DIRECT  DIRECT`). Exact silicon part suffixes remain unverified without PCB teardown.
- **Exhaustive theme palette, menu text call-site & 16 MiB `component4.bin` map ([palettes-and-component4-map.md](reverse-engineering/palettes-and-component4-map.md)):**
  - Added [tools/ghidra/InspectId52PalettesAndMenus.py](../tools/ghidra/InspectId52PalettesAndMenus.py) and ran on both `id52-v127` and `id52-v126` (`rc=0` on both). Mapped all 28 `THEME_BASE` (`0xffe41790`, stride `0xbbc`) code references (all inside `0xfff1031c..0xfff133f9`), all 461 `BSR.A 0xfff11cb9` palette-fill callers across the 53 theme words, and all 152 `BSR.A 0xfff121d7` clipped text-draw callers (`0xfff121d7 -> 0xfff12219 -> 0xfff10fae`, Fonts `0/2/3/4`, `ramp[15]` paper fill at `+0x88`, Shift-JIS decoder `0xfff10f3a`, and `rect.right` horizontal clipping).
  - Mapped all 16 MiB of `component4.bin` (`0x000000..0x01ffff` Bank 4 `V1.80`, `0x020000..0xefffff` Bank 5 `V3.31` containing 842 uncompressed RGB565 images + 7 frequency banks + Fonts 0–8 bitmaps/tables + `1,792 KiB` `0xFF` padding, `0xf00000..0xf9ffff` Bank 6 `V1.00` containing `566,704` bytes voice/speech data, `0xfa0000..0xfbffff` Bank 7 `V1.00` `0xFF` + marker). **Negative result:** `0` high-entropy (`> 7.5`) pages and `0` PNG/JPEG/GIF/BMP/WebP/zlib graphics (`0x5ef35a` `1f 8b 08` is inside uncompressed 2-bpp Kanji glyph bitmaps) — no compressed UI graphics exist.
- **Language option-table isolation & safe string relocation proof ([language-selector.md](reverse-engineering/language-selector.md)):** Verified the 68-byte settings records (`0x2bd84`, `0x2e6f4`, `0x2e738`), confirmed `0xffe29d70` has `0` code literals in `0xffe80000..0xfff90000` and only 3 data pointers (`0x2bdac`, `0x2e71c`, `0x2e760`), and identified `449,076` bytes (`438.5 KiB`) of candidate `0xFF` erased flash at `0x18fdcc..0x1fd800` (`VA 0xfff8fdcc..0xffffd800`, pending full cross-image reference audit across `0xffe00430..0xffe80000` and `0xffffe000..0xffffffff` plus hardware validation), establishing pointer-only isolation & relocation architecture while keeping default patches strictly in-place.
- **UI-07 Hardware Acceptance Gate ([docs/hardware-acceptance.md](hardware-acceptance.md)):** Published the owner-approved 5-phase hardware validation plan, hard recovery disclosure (no SD/USB recovery loader in `0xffffe000..0xffffffff`; distributor repair per Advanced Manual p. 16-4), mandatory pre-flight checklist, and immediate stock-firmware rollback procedure, maintaining the strict **OFFLINE ONLY — NOT FLASHABLE** boundary.
- **Verification:** Ran `InspectId52PalettesAndMenus.py` on both 1.27 & 1.26 (`rc=0`), verified all **86** synthetic tests (**43** subtests) via `unittest` + `pytest tests`, and verified `tools/package_builder.py` portable source ZIP packaging.

### 2026-12-06 — Essentials Block 1: Quick Menu Pro (#29), Battery Pro (#30), S-Meter Pro (#31)

- **Inputs verified:** Official original ID-52E **1.26** (`52E126.dat`, SHA-256 `34be0c4eeb755e3c42dc4822c1b94e566327359fe30a4704f353075ee19dc8f2`) and **1.27** (`52E127.dat`, SHA-256 `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce`); RX big-endian (`0xffe00000`, `+8` code shift in 1.26; data tables byte-identical across 1.26 & 1.27).
- **Headless Ghidra probe ([tools/ghidra/InspectId52Essentials.py](../tools/ghidra/InspectId52Essentials.py)):** Verified on both `id52-v127` and `id52-v126` (`rc=0` on both):
  - **Quick Menu (#29, [essentials-01-quick-menu.md](reverse-engineering/essentials-01-quick-menu.md)):** Master Quick Menu table at `0xffe1b8f4` (53 code refs, stride `0x3c` = 60 bytes, 208 populated stock records parsed from `component1.bin`), RAM state at `0x0003f754`, visibility masks (`+0x00`), flag pointers (`+0x04/+0x08`), EN/JP title pointers (`+0x10/+0x14`), and 5 handler pointers (`+0x24..+0x34`, e.g., Band Scope `0xffe95237`). Built offline non-TX prototype [quick_menu_pro.py](../src/id52mod/quick_menu_pro.py) with TX action blocklist, context filtering, dynamic REC Start/Stop label, safe fallback to stock order, and 1× `320 × 280` preview.
  - **Battery Pro (#30, [essentials-02-battery.md](reverse-engineering/essentials-02-battery.md)):** Voltage info screen (`0xfff15f86`–`0xfff163f0`) and exact numeric formatter (`0xfff1610e`–`0xfff16231`) store voltage as unsigned 8-bit decivolts (`0.1 V`: `0x00` -> `" ---V"`, `0xFF` -> `"HI Voltage"`, `1..254` -> `" 7.8V"`/`"13.8V"` via `DIVU #0xa`); status-strip battery dispatcher (`0xfff16599`–`0xfff165c9`) decodes upper nibble `0..7` into `0xffe3d94c` at `(3, 1, 36, 22)`. Confirmed no stock chemistry `%` lookup table exists; built voltage-only prototype [battery_pro.py](../src/id52mod/battery_pro.py) with collision-free status-strip `(40, 2, 72, 21)` + USB-COM fallback `(242, 26, 298, 42)` slots, cadence gating, and 1× `320 × 280` preview.
  - **S-Meter Pro (#31, [essentials-03-smeter.md](reverse-engineering/essentials-03-smeter.md)):** Traced 14-segment primitive `0xfff11cfa` (`0xffe073e4` = `(8,6,8,9,8,12)`, `138 × 12` px) back through `0xfff1b741 -> 0xfff1b6b2` to live RAM snapshot `0x00ff8000` (vs cached `0x00ff8a38`, stride `0xa38`): Single VFO `0x00ff8073`, Dual Watch Band A `0x00ff8127` and Band B `0x00ff81db` (stride `0xb4`), bitfields `bits 7..4` = relative level `0..14`, `bit 3` = squelch/seg-0 blanking, `bits 2..1` = active/visible gate. Built bounded dual-VFO prototype [smeter_pro.py](../src/id52mod/smeter_pro.py) (`96` bytes static RAM at `history_len=32`, 0 heap, peak hold + decay/reset, relative `0..14` history, `MM:SS` RX duration, no uncalibrated dBm) and 1× Dual-Watch `320 × 280` preview.
- **Verification:** Added unified CLI [tools/id52_essentials.py](../tools/id52_essentials.py) and unit tests (`test_quick_menu_pro.py`, `test_battery_pro.py`, `test_smeter_pro.py`); visually inspected all 6 private 1× previews in both Daylight / Teal and Night / Amber; all **101** synthetic tests (**43** subtests) pass via `unittest` and `pytest tests`. Native runtime integration remains gated on UI-07.

### 2026-12-06 — Essentials Block 2: Instant Replay Lite (#32), Custom Keys (#33), Radio Profiles (#34)

- **Inputs verified:** Official original ID-52E **1.26** (`52E126.dat`, SHA-256 `34be0c4eeb755e3c42dc4822c1b94e566327359fe30a4704f353075ee19dc8f2`) and **1.27** (`52E127.dat`, SHA-256 `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce`); RX big-endian (`0xffe00000`, `+8` code shift in 1.26; settings array `0x28000`–`0x33000` 100% byte-identical across 1.26 & 1.27).
- **Headless Ghidra probe ([tools/ghidra/InspectId52EssentialsBlock2.py](../tools/ghidra/InspectId52EssentialsBlock2.py)):** Verified on both `id52-v127` and `id52-v126` (`rc=0` on both, 32 settings records decoded):
  - **Instant Replay Lite (#32, [essentials-04-instant-replay.md](reverse-engineering/essentials-04-instant-replay.md)):** Traced FATFS `C:\ID-52\VoiceRec` (`0x647f8`/`0x64850` -> `0xfff6ca73`, `0xfff71007`..`0xfff72c56`), `.wav` (`0x647e4` -> `0xfff6c816`), and live player transport RAM state at `0xfff297d9`–`0xfff29846` (`0x00ff803c` pos, `0x00ff8040` total, `0x00ff8044` valid, `0x00ff8046` playing, progress bar `0xffe159a8 + 0x37a0`). Built read-only offline prototype [instant_replay.py](../src/id52mod/instant_replay.py) reusing stock WAV playback (zero rolling buffer), covering missing/full SD, empty/corrupt files, active recording/playback conflicts, live-RX yield, and return to previous screen.
  - **Custom Keys (#33, [essentials-05-custom-keys.md](reverse-engineering/essentials-05-custom-keys.md)):** Located stock `.icf`-persisted programmable external/BT key records (`[A]` `0x2b5d0 -> 0x0003d6d2` through `[RWD]` `0x2f4c4 -> 0x0003d6f7`, 29 choices each) and Lock/front-panel records (`Key Lock` `0x2b7f0 -> 0x0003d643`: `Normal`/`No SQL`/`No VOL`/`ALL`, `PTT Lock` `0x2b834 -> 0x0003d644`). Built non-TX allowlist key dispatcher [custom_keys.py](../src/id52mod/custom_keys.py) preserving `PTT`/`PWR`/`LOCK`/`VOL`/`SQL`/`MENU`/`BACK`/`DIAL` and testing short/long press, repeat, cancel, lock modes, PTT inhibit, screen availability, and stock default fallback.
  - **Radio Profiles (#34, [essentials-06-radio-profiles.md](reverse-engineering/essentials-06-radio-profiles.md)):** Extracted 17 verified non-TX presentation, audio, and receive-only scan/power settings with exact RAM addresses (`0x0003d649`–`0x0003d715` + `0x00047684`) and option tables. Built [radio_profiles.py](../src/id52mod/radio_profiles.py) with all 5 named presets (`Everyday`, `Airband`, `Travel`, `Outdoor`, `D-STAR`), strict rejection of TX/calibration/memory keys, deterministic apply/diff, and exact rollback.
- **Verification:** Extended [tools/id52_essentials.py](../tools/id52_essentials.py) (`instant-replay`, `custom-keys`, `profiles`), added unit tests (`test_instant_replay.py`, `test_custom_keys.py`, `test_radio_profiles.py`), visually inspected all 1× `320 × 280` previews (catching and fixing a footer overlap in `instant_replay.py`), and passed all **113** synthetic tests (**43** subtests) via `unittest` and `pytest tests`. Native runtime integration remains gated on UI-07.

### 2026-12-06 — P1 Companion Scanner Tools (`ST-01`–`ST-07`) & PR #35–#37 Review Fixes

- **Baseline:** Original Icom ID-52A / ID-52E stock microSD structure (`ID-52/RxLog`, `ID-52/QsoLog`, `ID-52/VoiceRec`, `ID-52/Gps`, `ID-52/Csv`), original ID-52A/E regular memory limits (`500` channels, `26` groups, `100`/group, `76–108` / `108–174` / `225–479 MHz`), and original ID-52A/E CI-V reference baseline (`0xA6`). Strictly host-side / offline; zero firmware modifications, zero radio writes, zero personal recordings in Git.
- **Codex review fixes addressed (PRs #35, #36, #37):**
  1. `src/id52mod/instant_replay.py`: Added `_active` lifecycle flag in `InstantReplayController` so `advance()` returns `"idle"` after `close_and_return()` or natural completion instead of continuing playback or repeating `"completed-returned"`.
  2. `src/id52mod/smeter_pro.py`: Fixed peak-hold decay to anchor on `hold_end = peak_timestamp_ms + peak_hold_ms` with exact fractional step preservation (`_decay_started` + `last_decay_ms += steps * decay_step_ms`), making decay completely invariant across 100 ms, 250 ms, and single-jump sampling cadences.
  3. `src/id52mod/quick_menu_pro.py`: Fixed `render_quick_menu_preview()` to scroll its 7-row viewport window so `selected_index >= 7` renders and highlights the true selected item instead of clamping to row 6.
  4. `tools/ghidra/InspectId52PalettesAndMenus.py`: Normalized operand comma spacing (`MOV.L R2,R1`) and checked `getResultObjects()` in `find_reg_imm()`; expanded flash-slack literal scan to cover `startup_data_code` (`0xffe00430..0xffe80000`), `main_code` (`0xffe80000..0xfff90000`), and `resident_boot` (`0xffffe000..0x100000000`) and included `slack_literal_hits` in the JSON report.
  5. `docs/reverse-engineering/language-selector.md`, `ROADMAP.md`, and `docs/RESEARCH_LOG.md`: Qualified `0x18fdcc..0x1fd800` (`VA 0xfff8fdcc..0xffffd800`) accurately as candidate erased `0xFF` flash space pending full cross-image reference audit and hardware validation.
- **Companion Scanner Tools (`ST-01`–`ST-07`, [docs/companion-tools.md](companion-tools.md)):**
  - `ST-01` ([companion_io.py](../src/id52mod/companion_io.py)): Read-only parsers & lossless round-trip writers for QSO/RX log CSV, memory/repeater CSV, NMEA-0183 GPS logs (`*XX` XOR checksum), and VoiceRec WAV header inspection explicitly surfacing missing frequency metadata.
  - `ST-02` & `ST-05` ([studio.py](../src/id52mod/studio.py)): Local-only ID52 Studio RF Activity Center (deterministic import, exact deduplication, conservative WAV/GPS timestamp linking, incomplete-session marking, frequency hit aggregation, CSV + zero-CDN HTML export), recent WAV replay index, and Discovery report vs `ChannelBook` with promotion to favorites.
  - `ST-03` & `ST-04` ([channelbook.py](../src/id52mod/channelbook.py)): Offline `ChannelBook` with search, favorites, tags, categories, temporary/permanent avoid, scan groups, named RX profiles, diff preview, stock ID-52A/E validation, safe CS-52 CSV subset export preserving TX fields untouched, and WGS-84 Haversine location planner with deduplication and memory-usage preview.
  - `ST-06` ([civ_telemetry.py](../src/id52mod/civ_telemetry.py)): Original ID-52A/E CI-V capability matrix, BCD frequency/mode/squelch/S-meter codecs, strict read-only allowlist hard-blocking TX/PTT/retune/settings-write/undocumented commands, mocked transport with latency & missing-sample tracking, and ST-01 log fallback.
  - `ST-07` ([audio_tools.py](../src/id52mod/audio_tools.py)): Pure-Python PCM WAV reader/synthesizer, AF Scope, Hann-windowed spectrogram, 50-tone EIA CTCSS Goertzel SNR detector, Pillow PNG visualizer, and explicit AF bandpass/Nyquist limitations.
  - Unified CLI: [tools/id52_companion.py](../tools/id52_companion.py).

### 2026-12-06 — PR #38 Codex Review Fixes & P3 Native Scanner Pro (`SC-01`, `SC-02`, `SC-03`)

- **PR #38 Codex review fixes addressed:**
  1. `src/id52mod/channelbook.py`: Preserved TX fields (`DUP`, `Offset`, `TONE`, `Repeater Tone`, `TSQL Frequency`) through full header-alias normalization in `from_memory_csv()` (e.g., `Duplex`, `Offset(mhz)`, `tx tone`) instead of falling back to defaults.
  2. `src/id52mod/channelbook.py`: Enforced stock per-group (`<= 100`) and total (`<= 500`) capacity limits in `export_compatible_csv(strict=False)` as well as `strict=True`.
  3. `src/id52mod/studio.py`: Replaced greedy WAV-to-session assignment with full ambiguity detection across sessions in `_resolve_wav_links()`; competing frequencies within `wav_tolerance_s` now leave the WAV unlinked with an explicit `"Ambiguous timestamp match"` limitation rather than arbitrarily assigning it to the first-sorted frequency.
- **SC-01 Donor Comparison & Stock Scan Primitives ([sc01-donor-comparison.md](reverse-engineering/sc01-donor-comparison.md)):**
  - Verified official **IC-R15 1.02E** (`R15E102.dat`, `7,675,411` B, SHA-256 `f2cf3c4dc03fdc5f2351a1aa69e66f7e0d3907834ceee83b9dc8b216b77b3a8c`) vs official **ID-52E 1.26 / 1.27**. Decoded privately in `work/decoded/r15-102/` using Autokey constant `0xEA` (`iv = 0x44` / `0x88`) + identical Okumura 4 KiB LZSS: `component1.bin` (`0x1f8000` B, SHA-256 `5381e8b0...`, `RX4322 V3.12`) and `component2.bin` (`16 MiB`, SHA-256 `a2fdd423...`, `RX4322 V1.50` / `V3.03`).
  - Established shared Icom Renesas RX Big-Endian BSP lineage (byte-identical 15-byte startup prefix at `0x430`, 232/256 RTE vectors at `0x30`, 5,368 shared ASCII strings, shared VoiceRec `LIST/INFO/ICMT` template, `0xa534` strip matte) alongside strict binary incompatibility (magic `44332222` vs `33886677`, 2 vs 4 components, three 256-byte integrity/signature blocks vs 16-byte MD5, no Sub CPU or C55x DSP, only 1/2,130 identical 4 KiB resource pages).
  - Traced stock ID-52 scan primitives via headless Ghidra ([InspectId52ScannerPrimitives.py](../tools/ghidra/InspectId52ScannerPrimitives.py), `rc=0` on `1.27` & `1.26`): RAM settings base `0x0003BBD4`, active band helper `0xffeaf503`, Pause/Resume/Temp Skip timers (`0x0003d66b`/`0x0003d6b8`/`0x0003d670`), Quick Menu handlers (`SKIP` `0xffe93524`, `Temp Skip Set/Cancel` `0xffe94e6b`/`0xffe94ed0`, `Adds to SKIP MR Group` `0xffe94fc5`, `PRIO Watch` `0xffe95226`, `Edge Select` `0xffe95a1d`, `<<REC Stop>>` `0xffe9654d -> 0xffee3e52`), and SD CSV log writer `0xfff6c189`.
- **SC-02 & SC-03 Offline Prototypes:**
  - `SC-02` ([rf_event_log.py](../src/id52mod/rf_event_log.py), [sc02-rf-event-log.md](reverse-engineering/sc02-rf-event-log.md)): Fixed 32-byte C-packable `RfEventRecord` ring (`4,184 B` static RAM for 128 records, 0 heap), 150 ms glitch filter, 3 s reopen dedup, non-blocking SD failure handling (`no-sd`/`sd-full`/`write-error`), `ChannelBook` Discovery summary, and ST-02 Studio export.
  - `SC-03` ([smart_scan.py](../src/id52mod/smart_scan.py), [sc03-smart-scan.md](reverse-engineering/sc03-smart-scan.md)): Named Quick Groups (`Link 1/2/3`), validated stock Pause/Resume/Temp Skip presets, validated Program Scan Edges, quick toggles, TTL temporary avoids, unsupported-channel rejection, preserved stock PRIO/RX timing, and 1× `320 × 280` previews in both themes (`tools/id52_scanner.py`). Native runtime hooks remain gated on UI-07.

### 2026-12-06 — PR #40 Review Fix & Issue #39 P0 Block (Native Dev Toolkit, Hardware Lab Verification, ID52 Virtual Lab)

- **PR #40 Codex review fix:** Fixed `RfEventLogger.to_studio_log_entries()` in [rf_event_log.py](../src/id52mod/rf_event_log.py) to add `timedelta(milliseconds=ev.first_seen_ms)` to `base_date_iso` rather than wrapping `% 24` on a fixed calendar day, preserving multi-day sessions and preventing false deduplication in `RFActivityStudio` (regression test in [test_rf_event_log.py](../tests/test_rf_event_log.py)).
- **P0.1 Native Development Toolkit ([rx_toolkit.py](../src/id52mod/rx_toolkit.py), [native-dev-toolkit.md](reverse-engineering/native-dev-toolkit.md)):**
  - Documented pinned Renesas RX Big-Endian toolchain (`GCC for Renesas RX 8.3.0.202405-GNURX-ELF` `-mbig-endian-data -mcpu=rx600`, `Ghidra 11.3.2` + `rx-proc-ghidra v0.2.1`) and host detection (`detect_host_rx_toolchain()`).
  - Ran full cross-image flash-slack & RAM literal audit on official 1.26 & 1.27 (`InspectId52PalettesAndMenus.py` `rc=0` on both): confirmed `15,284` literal hits across all 32 16 KiB pages of `0x00000000..0x0007ffff`, `885` hits in `0x00ff8000..0x00ff9fff`, and raw-byte false positives from negative `BSR.A`/`BRA.A` displacements in `0xfff8fdcc..0xffffd800` (`1,042` main / `384` startup / `9` boot), reinforcing that neither erased flash nor RAM may be assumed free without full operand/RTOS verification.
  - Built deterministic word-swapped RX Big-Endian instruction verifier (`RxCpu`/`RxMemory`): verified `256/256` S-meter bitfield decodes vs `smeter_pro.py`, `254/254` `DIVU #10` decivolt splits vs `battery_pro.py`, and executed isolated original ID-52 `1.27` non-RF routines `0xffe95a1d` (`Edge Select`) and `0xffe95226` (`PRIO Watch`) directly from decoded `component1.bin`.
- **P0.2 Firmware Foundation & Hardware Lab ([windows11-acceptance.md](windows11-acceptance.md)):** Re-verified `id52_builder.py doctor` (`Pillow 12.3.0`, `CairoSVG 2.8.2`, `Cairo 1.18.6`, pinned Inter-SemiBold) and a full `current` build on official `52E127.dat` (`reference_manifest`, `reproducible_patch`, `byte_exact_reverse`, `outside_ui_spans_unchanged`, `components_2_3_unchanged`, `ui_regression_audit`: all `true`, **OFFLINE ONLY — NOT FLASHABLE**), and documented the clean Windows 11 owner acceptance checklist & hardware prerequisites.
- **P0.3 ID52 Virtual Lab ([virtual_lab.py](../src/id52mod/virtual_lab.py), [tools/id52_virtual_lab.py](../tools/id52_virtual_lab.py), [virtual-lab.md](virtual-lab.md)):** Integrated all 6 Essentials prototypes + SC-02 `RfEventLogger` + SC-03 `SmartScanController` into a unified deterministic event/state simulation harness (explicitly marked `SIMULATION HARNESS — NOT CPU EMULATION`) with loopback-only (`127.0.0.1`) HTTP UI, 1× `320 × 280` live rendering, cross-feature regression tests, and a new README vector showcase ([virtual-lab-and-companion-showcase.svg](media/virtual-lab-and-companion-showcase.svg)).

### 2026-12-06 — PR #41 Review Fixes & Issue #39 P1 Block (Deep IC-R15 Ghidra RE + ID52 Studio Live Read-Only CI-V)

- **PR #41 Codex review fixes ([virtual_lab.py](../src/id52mod/virtual_lab.py), [test_virtual_lab.py](../tests/test_virtual_lab.py)):**
  1. Launching Instant Replay from Quick Menu (`voice_player`) now passes `return_screen=self.previous_screen` so `BACK` returns cleanly to the underlying operating screen instead of a closed `QuickMenuNavigator`.
  2. SD removal (`present=False`) and `recording_active=True` events now immediately abort an active `InstantReplayController` and prevent subsequent `replay_advance` ticks from advancing playback.
  3. Expanded `state_sha256()` canonical fingerprint to include Quick Menu cursor/visible actions, Smart Scan state, S-meter history, full `radio_state`, active replay status/file, and last key dispatch result.
- **P1 Comparative RE deep pass ([InspectR15ComparativeRe.py](../tools/ghidra/InspectR15ComparativeRe.py), [sc01-donor-comparison.md](reverse-engineering/sc01-donor-comparison.md)):**
  - Imported decoded `IC-R15 1.02E` `component1.bin` into private Ghidra project `work/projects/ic-r15-102` (`RX:BE:32:RXv2`). Disassembly of startup `0x430` (`MOV.L #0xffe08030, R14; MVTC R14, INTB`) proved the exact load base is **`0xFFE08000`** (`0xFFE08000 + 0x1F8000 = 0x100000000` — lower 32 KiB omitted).
  - Confirmed identical table record strides (`0x44` Settings: `Pause Timer 0xffe30210`, `Resume Timer 0xffe30254`, `Auto MW SCAN 0xffe30324`; `0x3C` Quick Menu: `Set Temp SKIP 0xffe29fa8`, `Cancel Temp SKIP 0xffe29fe4`, `Favorite Mode 0xffe29abc`), 3-pointer `Group Link 1/2/3` table (`0xffe536e8..0xffe536f0`), `5,281` `BSR.A` call targets, and shared FATFS logger idioms (`0xfff350d3`). Official `ID-50` / `ID-52 PLUS` / `IC-R30` DATs remain pending owner input.
- **P1 ID52 Studio Live ([civ_telemetry.py](../src/id52mod/civ_telemetry.py), [studio_live.py](../src/id52mod/studio_live.py), [tools/id52_studio_live.py](../tools/id52_studio_live.py), [studio-live.md](studio-live.md)):**
  - Added `SerialCivTransport` (strict defense-in-depth read-only allowlist checked before opening/writing serial port, CI-V echo-back discarding, read timeouts, automatic reconnect after USB `OSError`, optional `pyserial`), `LiveTelemetrySession`, loopback (`127.0.0.1`) live telemetry dashboard, CSV export, and owner-run stock-radio benchmark CLI. Real stock-radio latency & Dual-Watch SUB attribution measurements remain pending owner execution on physical hardware.
