# UI-06 — UI Regression Audit & Native-Resolution Release Review

> **Status:** Complete (offline-only release review). All outputs remain **OFFLINE ONLY — NOT FLASHABLE**; hardware validation is tracked separately under **UI-07**.

## Scope and verified inputs

| Release | Official input | Input SHA-256 | Combined `current` patch SHA-256 (`1,095` edits) |
|---|---|---|---|
| **1.26** | `52E126.dat` (original ID-52A/E) | `34be0c4eeb755e3c42dc4822c1b94e566327359fe30a4704f353075ee19dc8f2` | `eada9776046d1e309dbb983768f38eec4d8cef6609ac2a87968e73adb770e5e9` |
| **1.27** | `52E127.dat` (original ID-52A/E) | `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce` | `778c938b8b07bdac6ca1b3ddbb01e751ba8dfa9982b09bbceac7d69de3bc08f5` |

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
| `descriptor_bounds` | Every selector resolves inside verified component extents, preserves declared color-key masks (`0xf81f`, `0xffff`, `0x0000`), and passes exact before-byte validation | **PASS** (`1,095` spans) |
| `byte_exact_reverse` | Applying and reversing `patch.json` restores `component1.bin` and `component4.bin` byte-for-byte | **PASS** |
| `unchanged_non_ui_bytes` | Every byte outside the `1,095` approved UI spans (and all of `component2.bin` / `component3.bin`) is untouched | **PASS** |
| `rgb565_contrast` | Post-RGB565 quantization WCAG 2.1 contrast: text ramps `>= 4.5:1`, foreground palette words `>= 3.0:1`, subdued grid/idle words `>= 1.3:1`, plus distinctness (`scope.signal != scope.sweep`, `scope.signal != scope.center`, `operator.meter-active != operator.meter-idle`) | **PASS** (`7` ramps, `14` words) |
| `clipping_and_labels` | All patched labels decode as valid Shift-JIS within their original byte slots, have `0` missing glyphs in Fonts 3 & 4, and fit within the `240 px` Font 3 icon-row budget; non-space glyph bitmaps are non-blank | **PASS** (`95` labels, max `119 px`, `491` glyphs) |
| `icon_legibility` | Every `>= 8 × 8` patched raster contains non-key foreground pixels and achieves `>= 2.5:1` internal / matte-keyed RGB565 contrast (preventing washed-out or collapsed flat icons) | **PASS** (`486` rasters, min `2.58:1`) |
| `zero_partial_duplicates` | Exact-pixel duplicate inventory check confirms zero mixed stock/patched identical-pixel groups | **PASS** (`0` partial duplicates) |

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

Adding dedicated status-strip contrast tokens (`status_accent`: `#085757` Day / `#f5a623` Night; `status_muted`: `#36464a` Day / `#9b8e7e` Night) in [examples/night-amber/operator_ui.py](../../examples/night-amber/operator_ui.py) lifted all five status-strip icons above `>= 3.0:1` on the factory status bar matte (verified by `test_ui06_status_icons_meet_contrast_on_factory_strip_matte_and_gallery_has_8_states`). Across all 486 patched rasters, minimum internal contrast is now **2.58:1** (`PASS`).

---

## 1× Native-Resolution 8-State Gallery

`examples/night-amber/operator_preview.py` exports four exact 1× (`320 × 280` per state, zero scaling) 2×4 state galleries into the private local build directory (`artwork/operator/comparison/state-gallery-bank-{0,1}-{english,japanese-to-russian}.png`) plus a local HTML review page (`state-gallery.html`):

| Slot | State | Covered runtime surfaces & traced geometry |
|---|---|---|
| 1 | `single-vfo` | Main active chip, `FM`, large Inter frequency (`145.500`), 14-segment S-meter, `VFO`, bottom clock (`2026/05/12 12:34` / `12 МАЯ 2026 12:34`) |
| 2 | `dual-watch` | Band A (`A`, `FM`, `145.500`, active S-meter), traced divider `(0, 184, 319, 185)`, Band B (`B`, `DV`, `433.500`, `+162 px` shift, compact `VFO`) |
| 3 | `memory` | `MAIN`, `FM`, `D-`, `145.625`, channel name (`LOCAL RPT 2M` / `РЕПИТЕР 2М`, Ramp 1), `MR`, channel number `012` |
| 4 | `dr` | D-STAR / DR frame `(1, 54, 318, 174)`, `TO` & `FROM` widgets (roles `181`/`179`), localized callsign/repeater rows, `DR` |
| 5 | `scope` | Band Scope Layout 2 with 31-bin spectrum, 40-row waterfall, `[F]`/`[S]` badges, color-keyed tuning arrows, sweep cursor, focus border, Ramp 33 edge labels |
| 6 | `scope-nowf` | Bottom-panel No-Waterfall Band Scope (`0x1778..0x1ab0`) with full-height spectrum bars, sweep cursor, focus border, and Ramp 0 edge labels |
| 7 | `scan` | Active Scan with `A⚡` (role `231`), `ATT`, blanked-decimal frequency (`145 625`), `SKIP` (Ramp 2), and S-meter `MUTE` badge (role `390`) |
| 8 | `alert-rec` | **Low battery** (`battery_low`, role `125` at `(3, 1)`), **no GPS fix** (`gps_search`, role `236` at `(176, 1)`), and **active recording** (`rec_small`, role `406` at traced `+0x1b8 = (302, 26, 317, 41)`) |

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
