# Band Scope and Scan presentation (UI-05)

This trace completes the presentation analysis for the native Band Scope and operating-screen Scan/Skip/Mute indicators on original **ID-52A/E 1.26** and **1.27**. All data tables and image descriptors below are byte-identical across both official releases; component 1 code addresses in 1.26 shift by `+8` bytes relative to 1.27. All multi-byte table entries and RGB565 words are big-endian.

- Official 1.27 `component1.bin` SHA-256: see [manifests/52E127.json](../../manifests/52E127.json)
- Official 1.26 `component1.bin` SHA-256: see [manifests/52E126.json](../../manifests/52E126.json)
- Reproducible headless Ghidra probe: [InspectId52ScopeScan.py](../../tools/ghidra/InspectId52ScopeScan.py)

## 1. Band Scope theme words (exclusivity & contrast audit)

Scanning all 461 `BSR.A 0xfff11cb9` (themed rectangle fill) call sites across `0xffe80000..0xffff0000` confirms two additional Band-Scope-exclusive theme words alongside the previously traced `scope.grid` (`8`), `scope.center` (`9`), and `scope.signal` (`10`):

| Selector ID | Word index | Theme 0 offset / stock | Theme 1 offset / stock | 1.27 code evidence (`+8` in 1.26) | Role |
|---|---:|---|---|---|---|
| `scope.grid` | `8` | `0x417a0` / `0x528a` (`#525052`) | `0x4235c` / `0x94b2` (`#949594`) | `0xfff0bb48`, `0xfff0b6aa`, `0xfff0ba2c` | Baseline, 7/9 scale ticks, waterfall side time-ticks (every 8 rows) |
| `scope.center` | `9` | `0x417a2` / `0xa514` (`#a4a1a4`) | `0x4235e` / `0x4228` (`#414441`) | `0xfff0b517`, `0xfff0b569` | Vertical center frequency reference line |
| `scope.signal` | `10` | `0x417a4` / `0x3b72` (`#396d94`) | `0x42360` / `0xadf7` (`#acbebd`) | `0xfff0b54b`, `0xfff0b57f` | 31-bin / 41-bin signal level columns |
| `scope.sweep` | `11` | `0x417a6` / `0x0700` (`#00e200`) | `0x42362` / `0x07e0` (`#00ff00`) | `0xfff0b9a2 -> 0xfff0b9ca` | Live vertical sweep cursor bar (exclusive to Band Scope) |
| `scope.border` | `46` | `0x417ec` / `0xfca1` (`#ff9508`) | `0x423a8` / `0xfca1` (`#ff9508`) | `0xfff0b788 -> 0xfff0b798`, called from `0xfff0c28b` | 4-edge active/focus scope border (exclusive to Band Scope) |

### Refined Daylight / Teal & Night / Amber values

- **Daylight / Teal (Theme 0, white `#ffffff` canvas):** `scope.grid` strengthened from `#c8d5d4` (`1.48:1`) to `#8fa6a8` (`2.5:1`) for crisp 2-px scale ticks and waterfall side time-markers; `scope.center` `#142024` (`16.3:1`); `scope.signal` `#0d7a7a` (`5.2:1`); `scope.sweep` `#d96b1f` warm copper-amber (immediately distinct from teal signal bars and matching waterfall peak tones); `scope.border` `#0d7a7a`.
- **Night / Amber (Theme 1, obsidian `#000000` canvas):** `scope.grid` lifted from `#38342e` (`1.7:1`) to `#595045` (`2.65:1`); `scope.center` `#d6ab62` (`9.3:1`); `scope.signal` `#f5a623` (`10.5:1`); `scope.sweep` `#ffe394` warm ivory-gold (zero blue-light glare, unmistakable against amber bars and dark waterfall); `scope.border` `#f5a623`.

## 2. Newly qualified Band Scope & operating scan/meter roles (7 roles / 14 rasters)

| Role | Table offset (`c1`) | Bank 0 / 1 IDs | Size | Render mode | 1.27 caller (`+8` in 1.26) | Function |
|---:|---:|---|---|---|---|---|
| `412` | `0x59f3c` | `430` / `810` | `14 × 8` | Color-keyed (`0xf81f`, word `52`) | `0xfff0b7a5` (via `0xfff0bb23`) | Moving tuning / center UP pointer arrow |
| `413` | `0x59f4c` | `431` / `811` | `8 × 14` | Color-keyed (`0xf81f`, word `52`) | `0xfff0b7a5` (via `0xfff0b854` & `0xfff0bb23`) | Left off-scale / edge arrow |
| `414` | `0x59f5c` | `432` / `812` | `8 × 14` | Color-keyed (`0xf81f`, word `52`) | `0xfff0b7a5` (via `0xfff0bbf8` & `0xfff0bb23`) | Right off-scale / edge arrow |
| `415` | `0x3aa30` | `433` / `813` | `14 × 17` | Opaque | `0xfff0b836` (`0xfff0bdea`, `0xfff0c14c`) | `[F]` FIX mode badge |
| `416` | `0x3aa40` | `434` / `814` | `14 × 19` | Opaque | `0xfff0b854` (`0xfff0be2e`, `0xfff0c18f`) | `[S]` Scroll mode badge |
| `390` | `0x40d14` | `408` / `796` | `52 × 20` | Opaque | `0xfff1b607 -> 0xfff1b6a9` | S-meter left-side `MUTE` indicator (`+0x240`) |
| `231` | `0x40c08` | `249` / `637` | `26 × 20` | Opaque | `0xfff1ad0e -> 0xfff1ad87` | Top-row `A⚡` indicator (`+0x1a8`) |

All three color-keyed arrow rasters (`412..414`) preserve every stock `0xf81f` (`63519`) magenta transparent pixel verbatim (`preserve: [63519]`) and keep their 1-px white/black outer halo for separation over the scale baseline.

### Negative result logged: roles `417` (`278 × 6`) and `418` (`304 × 6`)

A static 32-bit search initially flagged `0x3af34` (`0x1a1 = 417`) and `0x3af64` (`0x1a2 = 418`) as candidate role tables. Disassembling their callers at `0xfff0d55b..0xfff0d653` proved those words are **geometry rectangle slot indices** inside the D-STAR / DR layout (`slot 417 = (2, 55, 54, 92)`, `slot 418 = (2, 65, 54, 102)`), **not** image role IDs. The native Band Scope at `0xfff0bc33` draws its scale baseline and ticks directly with themed rectangle fills (`0x1780..0x17c0`, `0x1820..0x1870`, `0x18d0..0x1910`, `0x1970..0x19c0`). Roles `417` and `418` therefore remain unresolved/stock until an actual call site is proven.

## 3. Traced Band Scope & Scan geometry (`0x159a8 + offset`)

- **31-bin Band Scope with Waterfall (`0x35[R7] == 1`, `0x0[R7] == 0`):**
  - 4-edge focus border: `+0x1938..+0x1950` (`(0,159,319,161)`, `(0,277,319,279)`, `(0,162,2,276)`, `(317,162,319,276)`)
  - Center line: `+0x18c8` `(162,164,163,188)`; bin 0 bar: `+0x1918` `(24,164,31,187)` (`8 px` × `24 px`, stride `9 px`)
  - Sweep cursor: `+0x1a48` `(27,164,28,196)` or full-height `+0x1a50` `(27,164,28,276)`
  - Arrows: UP `+0x1920` `(21,188,34,195)` (`+9*bin`), LEFT `+0x1928` `(16,183,23,196)`, RIGHT `+0x1930` `(302,183,309,196)`
  - `[F]` / `[S]` badges: `+0x1ac8` `(4,164,17,180)` and `+0x1ad0` `(4,182,17,200)`
  - Waterfall box: `+0x1a18` `(24,197,301,276)`; side time-ticks every 8 rows: `+0x1a70` `(18,197,21,198)` & `+0x1a80` `(304,197,307,198)`
  - Edge frequency labels (`0xfff0b6b8`, Font 3, Ramp 33 white-on-black): `+0x1958` `(27,199,91,219)` & `+0x1960` `(234,199,298,219)`
- **31-bin Band Scope without Waterfall (`0x35[R7] == 0`, bottom panel `y = 208..279`):**
  - Focus border `+0x17e8..+0x1800`, center `+0x1778` `(162,214,163,270)`, bin 0 `+0x17c8` `(24,214,31,269)` (`8 px` × `56 px`), sweep `+0x1a38` `(27,214,28,269)`, arrows `+0x17d0/+0x17d8/+0x17e0`, `[F]`/`[S]` `+0x1aa8/+0x1ab0`, edge freqs `+0x1808/+0x1810` (Font 3, Ramp 0).
- **Operating Scan / Skip indicators (`0xfff1b077`, `0xfff1b2ea`, `0xfff1b607`):**
  - Active Scan blanks the frequency decimal point (`0xc[R6]` bits 5–6 -> `MOV.B #0x20, 0xd[SP]` at `0xfff1b080`).
  - `SKIP` / `PSKIP` (`0xffe40ce8`) renders via `0xfff1b2ea` using table `0xffe3ffe0` at `(268,162,317,182)` (Single) / `(268,42,317,59)` (Dual) with **Font 3** and **Ramp 2** (harmonized in both themes: `#526569` on `#ffffff` in Daylight, `#b3a18b` on `#000000` in Night).

## 4. Boundary between native proofs and the separate SC-06 concept study

- **Verified native 1× proofs (`scope-bank-*`, `scope-nowf-bank-*`, `scan-bank-*`):** Every element uses traced `component1` geometry and compiled `component1`/`component4` bytes with zero new runtime data bindings.
- **Separate offline concept study (`concept-scope-pro-bank-{0,1}.png`, bottom-right of `docs/media/scope-scan-showcase.svg`):** Mocked channel-name annotations, peak-hold marker triangles, and frequency-hit summaries are explicitly labeled **"OFFLINE CONCEPT STUDY (SC-06) · No native data bindings"** and belong to the gated `P3 · SC-06` research track.

## Reproduce

```sh
for version in 126 127; do
  "$GHIDRA_DIR/support/analyzeHeadless" "$lab/projects" "id52-v$version" \
    -process "component1.bin" -noanalysis \
    -scriptPath "$PWD/tools/ghidra" -postScript InspectId52ScopeScan.py "$version"
done
```
