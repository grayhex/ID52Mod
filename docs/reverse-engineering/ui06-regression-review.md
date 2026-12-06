# UI-06 — UI Regression Audit & Native-Resolution Release Review

> **Status:** Complete (offline-only release review). All outputs remain **OFFLINE ONLY — NOT FLASHABLE**; hardware validation is tracked separately under **UI-07**.

## Scope and verified inputs

| Release | Official input | Input SHA-256 | Combined `current` `patch.json` SHA-256 (`1,117` edits) | Edited `component1.bin` SHA-256 | Edited `component4.bin` SHA-256 |
|---|---|---|---|---|---|
| **1.26** | `52E126.dat` (original ID-52A/E) | `34be0c4eeb755e3c42dc4822c1b94e566327359fe30a4704f353075ee19dc8f2` | `b81a3e2cf9fe5021fbda4f68913fa8d47e326498180280d93c97468e19a8c681` | `71d127a2c02234c7eb99f02d74caddee9e3987fedbd18509879ef06351b8ab3d` | `9cdb84b68223f1fd538e3ca13c8e4a4c70f7d02f6e253aca56e16380d816f9c7` |
| **1.27** | `52E127.dat` (original ID-52A/E) | `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce` | `4fe6801eb70caecc548ec4cadc4783c2c8282cee2743028bff89164c40a673e7` | `8e393b3e11fc392aa8624e46885e7dc834cff5d2c0a492951fee3f2daf0ec096` | `9cdb84b68223f1fd538e3ca13c8e4a4c70f7d02f6e253aca56e16380d816f9c7` |

- **Reference build environment:** Windows 11, Python `3.15.2`, Pillow `12.3.0`, CairoSVG `2.8.2`, cairocffi `1.7.1`, Cairo `1.18.6`, pinned `Inter-SemiBold.otf` (`0a4d30778fa2dc239368d90fd854b88b27e7ede737450da72686a90eca66f02c`), JSON serialized with `indent=2, ensure_ascii=False` and trailing `\n`. Note: cross-OS builds using a different native Cairo minor version (e.g., Linux Cairo `1.18.4` vs Windows Cairo `1.18.6`) can differ slightly in sub-pixel SVG anti-aliasing for the 10 Phosphor main-menu icons, changing `edited/component4.bin` and `patch.json` SHA-256 while `edited/component1.bin` and local repeatability remain byte-exact.

All checks operate on decoded big-endian (`RGB565BE`, 2-bit/4-bit packed grayscale, Shift-JIS) spans in `component1.bin` and `component4.bin` only. Components 2 and 3 and all bytes outside approved UI spans are verified byte-identical before and after patching.

---

## Automated UI-06 regression gate (`src/id52mod/ui_regression.py`)

Every Local Builder run (`src/id52mod/builder.py`) now executes `audit_patch(..., strict=True)` automatically, writes `regression-report.json` alongside `build-report.json`, and fails the build if any gate regresses. The same auditor is also exposed standalone via CLI:

```sh
python3 tools/id52_ui.py audit original/component1.bin original/component4.bin patch.json \
  --out regression-report.json
```

### Enforced gates

| Gate | Requirement | 1.26 / 1.27 `current` result |
|---|---|---|
| `descriptor_bounds` | Every selector resolves inside verified component extents, preserves declared color-key masks (`0xf81f`, `0xffff`, `0x0000`), and passes exact before-byte validation | **PASS** (`1,117` spans) |
| `byte_exact_reverse` | Applying and reversing `patch.json` restores `component1.bin` and `component4.bin` byte-for-byte | **PASS** |
| `unchanged_non_ui_bytes` | Every byte outside the `1,117` approved UI spans (and all of `component2.bin` / `component3.bin`) is untouched | **PASS** |
| `rgb565_contrast` | Post-RGB565 quantization WCAG 2.1 contrast: text ramps `>= 4.5:1`, foreground palette words `>= 3.0:1`, subdued grid/idle words `>= 1.3:1`, plus distinctness (`scope.signal != scope.sweep`, `scope.signal != scope.center`, `operator.meter-active != operator.meter-idle`) | **PASS** (`7` ramps, `14` words) |
| `clipping_and_labels` | All patched labels decode as valid Shift-JIS within their original byte slots, have `0` missing glyphs in Fonts 3 & 4, and fit within the `240 px` Font 3 icon-row budget; non-space glyph bitmaps are non-blank | **PASS** (`97` labels, max `119 px`, `491` glyphs) |
| `icon_legibility` | Every `>= 8 × 8` patched raster is anchored to its dominant surface luminance and achieves `>= 2.5:1` foreground contrast (`98th` percentile, min 4 px); strips `< 8 × 8` and single-color `0xf81f` icons are reported in separate summary buckets instead of fabricating `3.0` | **PASS** (`480` checked, `26` `< 8 × 8`, `0` single-color `0xf81f`, min `2.58:1`) |
| `zero_partial_duplicates` | Exact-pixel duplicate inventory check confirms zero mixed stock/patched identical-pixel groups | **PASS** (`0` partial duplicates) |
| `zero_half_patched_theme_pairs` | Confirms no dual-bank theme role has only Bank 0 or only Bank 1 patched | **PASS** (`0` half-patched pairs) |
| `zero_collapsed_distinct_pairs` | Confirms no pair of distinct stock rasters of the same size collapses to identical pixels after patching (unless explicitly allowlisted) | **PASS** (`0` collapsed pairs) |

---

## Measured RGB565 contrast audit (post-quantization)

### 1. Text ramps (`MIN_TEXT_CONTRAST = 4.5:1`)

| Theme | Ramp | Role | RGB565 Ink | RGB565 Paper | WCAG 2.1 Contrast | Status |
|---|---|---|---|---|---|---|
| Bank 0 (Daylight / Teal) | Ramp 0 | Primary text & frequencies | `#102020` | `#ffffff` | **16.81:1** (AAA) | PASS |
| Bank 0 (Daylight / Teal) | Ramp 1 | Secondary labels & metadata | `#4a595a` | `#ffffff` | **7.32:1** (AAA) | PASS |
| Bank 0 (Daylight / Teal) | Ramp 2 | Tertiary (`SKIP` / `PSKIP`) | `#52656a` | `#ffffff` | **6.13:1** (AA+) | PASS |
| Bank 1 (Night / Amber) | Ramp 0 | Primary text & frequencies | `#eec26a` | `#000000` | **12.56:1** (AAA) | PASS |
| Bank 1 (Night / Amber) | Ramp 1 | Secondary labels & metadata | `#d5cebd` | `#000000` | **13.39:1** (AAA) | PASS |
| Bank 1 (Night / Amber) | Ramp 2 | Tertiary (`SKIP` / `PSKIP`) | `#b4a18b` | `#000000` | **8.41:1** (AAA) | PASS |
| Bank 1 (Night / Amber) | Ramp 4 | Obsidian accent banner | `#f6a520` | `#181820` | **8.67:1** (AAA) | PASS |

### 2. Band Scope & S-Meter palette words

| Palette word | Bank 0 (Daylight / Teal on `#ffffff`) | Bank 1 (Night / Amber on `#000000`) | Threshold | Status |
|---|---|---|---|---|
| `scope.center` | `#102020` — **16.81:1** | `#d5aa62` — **9.76:1** | `>= 3.0:1` | PASS |
| `scope.signal` | `#10797b` — **5.19:1** | `#f6a520` — **10.32:1** | `>= 3.0:1` | PASS |
| `scope.sweep` | `#d56920` — **3.58:1** | `#ffe294` — **16.56:1** | `>= 3.0:1` | PASS |
| `scope.border` | `#10797b` — **5.19:1** | `#f6a520` — **10.32:1** | `>= 3.0:1` | PASS |
| `operator.meter-active` | `#10857b` — **4.50:1** | `#f6a520` — **10.32:1** | `>= 3.0:1` | PASS |
| `scope.grid` (subdued) | `#8ba5a4` — **2.62:1** | `#5a5041` — **2.66:1** | `>= 1.3:1` | PASS |
| `operator.meter-idle` (subdued) | `#cddad5` — **1.44:1** | `#312820` — **1.45:1** | `>= 1.3:1` | PASS |

### 3. Regression caught & fixed during UI-06 audit

Running the initial `>= 2.5:1` icon legibility audit on all 486 patched rasters caught **5 status-strip icons** rendered onto the unpatched stock status-strip matte (`#a4a5a4` in Bank 0, `#393c39` in Bank 1) that fell below `2.5:1`:
- Bank 0 `bt` (`ID 146`): `2.10:1`
- Bank 0 `gps-search` (`ID 254`) and `sd-idle` (`ID 438`): `2.20:1`
- Bank 1 `gps-search` (`ID 642`) and `sd-idle` (`ID 818`): `2.24:1`

Adding dedicated status-strip contrast tokens (`status_accent`: `#085757` Day / `#f5a623` Night; `status_muted`: `#36464a` Day / `#9b8e7e` Night; `status_low`: `#9e1f19` Day) in [examples/night-amber/operator_ui.py](../../examples/night-amber/operator_ui.py) lifted all status-strip icons and battery indicators (including Daylight low-battery `ID 143` caught by the surface-anchored legibility audit) above `>= 3.0:1` on the factory status bar matte. Across all `480` checked `>= 8 × 8` rasters, minimum foreground contrast is **2.58:1** (`PASS`).

---

## 1× Native-Resolution 10-State Gallery

`examples/night-amber/operator_preview.py` exports four exact 1× (`320 × 280` per state, zero scaling) 5×2 state galleries into the private local build directory (`artwork/operator/comparison/state-gallery-bank-{0,1}-{english,japanese-to-russian}.png`) plus a link-verified local HTML review page (`state-gallery.html`, checked by `verify_gallery_links()`):

| Slot | State | Covered runtime surfaces & traced geometry |
|---|---|---|
| 1 | `single-vfo` | Main active chip, `FM`, large Inter frequency (`145.500`), 14-segment S-meter, `VFO`, bottom clock (`2026/05/12 12:34` / `12 МАЯ 2026 12:34`) |
| 2 | `dual-watch` | Band A MAIN (`A`, `FM`, `145.500`, active S-meter), traced divider `(0, 184, 319, 185)`, Band B SUB (`B`, `DV`, `433.500`, `+162 px` shift, compact `VFO`) |
| 3 | `dual-watch-b` | Band A SUB (`A`, `FM`, `145.500`, compact `VFO`), traced divider `(0, 119, 319, 120)`, Band B MAIN (`B`, `FM`, `D-`, **`TSQL`**, `433.500`, `+97 px` shift, full `VFO`) |
| 4 | `memory` | `MAIN`, `FM`, `D-`, **`TSQL`**, `145.625`, channel name rendered with exact table **Font 0** (`LOCAL RPT 2M` / `РЕПИТЕР 2М`, Ramp 1), `MR`, channel number `012` |
| 5 | `dr` | D-STAR / DR frame `(1, 54, 318, 174)`, `TO` & `FROM` widgets (roles `181`/`179`), exact firmware table fonts (**Font 0** names, **Font 4** `CQCQCQ`, **Font 1** `439.200`, **Font 3** `JP1YIU B`), `DR` |
| 6 | `scope` | Band Scope Layout 2 with 31-bin spectrum, 40-row waterfall, `[F]`/`[S]` badges, color-keyed tuning arrows, sweep cursor, focus border, Ramp 33 edge labels |
| 7 | `scope-41` | Band Scope Layout 2 in **41-bin** mode (`145.300`–`145.700`) with 41-column spectrum & waterfall in both Daylight / Teal and Night / Amber |
| 8 | `scope-nowf` | Bottom-panel No-Waterfall Band Scope (`0x1778..0x1ab0`) with full-height spectrum bars, sweep cursor, focus border, and Ramp 0 edge labels |
| 9 | `scan` | Active Scan with `A⚡` (role `231`), `ATT`, blanked-decimal frequency (`145 625`), Font 0 scan title, `SKIP` (Ramp 2), and S-meter `MUTE` badge (role `390`) |
| 10 | `alert-rec` | **Low battery** (`battery_low`, role `125` at `(3, 1)`), **no GPS fix** (`gps_search`, role `236` at `(176, 1)`), and **active recording** (`rec_small`, role `406` at traced `+0x1b8 = (302, 26, 317, 41)`) |

---

## Verification matrix (1.26 & 1.27)

- **Official Builder builds:** `v127-current-a`, `v127-current-b`, `v127-chrome`, `v127-main-menu`, `v127-operator`, `v126-current-a`, `v126-current-b` — all `7 / 7` passed with `ui_regression_audit: true` and `0` failures.
- **Determinism:** Repeated `current` builds on both 1.26 and 1.27 produced byte-identical `patch.json`, `edited/component1.bin`, `edited/component4.bin`, all 4 `state-gallery-bank-*.png`, all 4 `alert-rec-bank-*.png`, and both `status-strip-bank-*.png` sheets.
- **Standalone CLI audit:** `tools/id52_ui.py audit` exited `0` on both 1.26 and 1.27 patches.
- **Legacy CLI & portable package:** `tools/id52_unpack.py` manifest verified unchanged; `tools/package_builder.py` built a clean source ZIP excluding all vendor binaries and generated previews.
- **Automated test suite:** `python -m unittest discover -s tests -v` and `python -m pytest tests -q` — **86 passed, 43 subtests passed**.

## Remaining boundary

- **Inferred / unverified on hardware:** Actual LCD viewing angles, backlight gamma, live animation cadence, and menu/language switching on physical original ID-52A/E hardware remain unverified until **UI-07 (Hardware acceptance gate)** is approved.
- **No flashable output:** All generated previews, decoded binaries, and galleries remain private in ignored local directories; only open-source tools, tests, and documentation are published.
