# UI-03: Settings, list chrome, recording, audio and operating badges

This trace qualifies 75 additional dual-bank native image roles (150 rasters) across original ID-52A/E releases **1.26** and **1.27** for settings lists, checkboxes, list-selection chrome, voice recording/playback, audio mute/on indicators, FM Radio headers, `144`/`430` band badges, and softkey caps. The [release manifests](../../manifests) record the official DAT and decoded component SHA-256 hashes. Mapped component 1 addresses begin with `0xffe` or `0xfff` (`file_offset = va - 0xffe00000`). All 16-bit and 32-bit table words and RGB565 pixels are big-endian. Every traced data table is byte-identical between 1.26 and 1.27; every traced code address in 1.26 shifts by `+8` bytes relative to 1.27.

## Traced callers and render modes

Every qualified role below passes through either the opaque direct wrapper `0xfff117b4 -> 0xfff11810 -> 0xfff1023d` or the opaque widget dispatcher `0xfff11a61` (no color-keyed path is used for these 75 roles).

| Surface | Roles (75 total = 150 rasters) | Size | 1.27 caller / table (`+8` in 1.26) | Render path & matte handling |
|---|---|---|---:|---|
| Settings (`SET`) list icons | `257–280` (normal), `283–306` (selected) | `36 × 34` | `0xfff1e257..0xfff1e272`: `role = icon_idx + 0x100` (normal) or `+ 0x11a` (selected) | Opaque `0xfff117b4`; normal uses canvas matte (`0xffff` / `0x0000`); selected copies stock row vertical gradient (`x = 0`) for seamless blend |
| Settings checkboxes | `281` (unchecked normal), `282` (checked normal), `307` (unchecked selected), `308` (checked selected) | `36 × 34` | `0xfff1ea1d..0xfff1ea40` | Opaque `0xfff117b4`; normal canvas matte, selected stock row gradient |
| List header folder | `369` (`0x171`) | `36 × 34` | `0xfff1de29..0xfff1de37` | Opaque `0xfff117b4`; exact stock corner matte (`0x4228` / `0x7bcf`) |
| Selected list-style-2 chevron | `176` (`0xb0`) | `12 × 34` | `0xfff091c3..0xfff091de` | Opaque `0xfff117b4`; stock selected row gradient |
| Recording status (`REC` / `PAUSE`) | `406`, `407` | `16 × 16` | Table `0x40c58` (`[(445,0,0), (406,0,0), (407,0,0)]`), ref `0xfff1ae2b` | Opaque `0xfff11a61`; canvas matte |
| Voice recorder transport | `408` (`REC`), `409` (`PLAY`), `410` (`MIC`), `411` (`CANCEL`) | `25×34`, `20×34`, `15×34` | `0xfff297db..0xfff29990`, `0xfff2af9a..0xfff2b149`, `0xfff13929` | Opaque `0xfff117b4`; canvas matte |
| Speaker ON / MUTE | `426`, `427` (`34×34`); `428`, `429` (`21×21`) | `34×34`, `21×21` | Table `0x433f8` (`[427, 426, 429, 428]`), caller `0xfff2f79c..0xfff2f7bd` | Opaque `0xfff11a61`; canvas matte |
| FM Radio header badge | `421` (`FM RADIO`), `422` (`FMラジオ` -> Russian `FM РАДИО`) | `84×16`, `71×16` | `0xfff1aa42..0xfff1aa56` (`0x159a8 + 0x1c0`) | Opaque `0xfff117b4`; canvas matte |
| Operating `144` / `430` badges | `131`, `133` (`31×20`); `132`, `134` (`27×18`) | `31×20`, `27×18` | Table `0x40db0` (`[445, 131, 133, 445, 132, 134]`) | Opaque `0xfff11a61`; canvas matte |
| Channel-detail `144` / `430` badges | `149`, `150` (`27×18`, duplicate pairs of `132`/`134`) | `27 × 18` | `0xfff2f089..0xfff2f0a3` (`0x159a8 + 0x2498`) | Opaque `0xfff117b4`; canvas matte; resolves 4 additional identical-pixel groups (`[150, 167]`, `[538, 555]`, `[152, 168]`, `[540, 556]`) so `partially_patched_duplicates == []` |
| Softkey caps (`QUICK`, `PTT`, `ENT`) | `244` (`61×28`), `245` (`39×28`), `246` (`39×28`) | `61×28`, `39×28` | `0xfff0b000`, `0xfff299b9`, `0xfff2b172`, `0xfff1397c`, `0xfff29a27` | Opaque `0xfff117b4`; exact stock corner softkey-bar matte (`0xce79` / `0x18c3`) |

## Explicit exclusions and negative observations

- **Single-ID dark-overlay indicators (`r401` ID `419`, `r403` ID `421`):** Both theme banks map to the same single component 4 image ID (`419` / `421`) on a black background. They are intentionally excluded from dual-bank theme patching to avoid duplicate selectors and preserve neutral dark-overlay rendering.
- **Color-keyed magenta sprites (`r240–r242`, `r412–r414`):** Stock pixels contain explicit `#ff00ff` key areas; they remain untouched until their exact color-key draw callers are verified.
- **Remaining stock roles (`370` rasters):** Primarily 55×55 / 26×26 GPS waypoint motifs, 16-direction compass roses (`r370–r386`), model splash banners (`r397–r400`), and secondary DR/scan layouts (`r191–r200`, `r211–r220`).

## Reproduce

Follow the [pinned Ghidra setup](ghidra.md). Verify and unpack official ID-52A/E 1.26 and 1.27 into private `v126` and `v127` directories under `$lab`, then run:

```sh
mkdir -p "$lab/projects"
for version in 126 127; do
  "$GHIDRA_DIR/support/analyzeHeadless" "$lab/projects" "id52-ui03-$version" \
    -import "$lab/v$version/component1.bin" \
    -loader BinaryLoader -loader-baseAddr 0xffe00000 \
    -processor RX:BE:32:RXv2 -noanalysis \
    -scriptPath "$PWD/tools/ghidra" -postScript InspectId52Ui03Chrome.py "$version"
done
```

Generate the 1× before/after sheets `operator/comparison/ui03-settings-bank-{0,1}.png` and `operator/comparison/ui03-chrome-bank-{0,1}.png` with the [Night Amber workflow](../night-amber.md).
