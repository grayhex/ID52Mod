# ID-52 vs. ID-52 PLUS Firmware Comparison & Feature Portability Assessment (Issue #58)

> **Status:** Complete standalone offline comparative reverse-engineering study on verified official Icom firmware packages. **Zero** proprietary firmware bytes, extracted binaries, or decompiler dumps are included in this repository. No changes to production firmware, patch builders, or release milestones are made by this study; cross-model flashing between ID-52 and ID-52 PLUS is strictly impossible and prohibited.

---

## 1. Executive Summary

A byte-level container audit, 4-component comparison, and headless Ghidra 11.3.2 (`RX:BE:32:RXv2`) disassembly across official **ID-52E (`1.25`, `1.26`, `1.27`)** and **ID-52E PLUS (`1.00`, `1.11`, `1.13`)** establish that both models share the same core **Renesas RX Big-Endian main CPU firmware lineage**, **Smalight OS**, **Okumura 4 KiB LZSS + `0xBD` Autokey codec**, **40 × 123-byte (`4,920 B`) extended-RAM waterfall ring buffer**, and **settings/menu table schemas** (`0x44` Settings stride, `0x3C` Quick Menu stride). However, they diverge sharply in bootloader/signature format (`0xFFE08000` load base + 256-byte trailing RSA-PSS signature on PLUS), Sub CPU power/USB-C firmware (`component2`), DSP audio/vocoder bank (`component3` `0x10000..0x3A68B`), Bluetooth 5.3 hardware, and ExtROM packing (`component4`).

Key findings for original **ID-52A/E (`1.27`)** software-only portability:

1. **Immediate high-value, low-effort ports (`Feasible`):**
   - **Scan / Sub Band Mute fix (PLUS `1.12`):** Confirmed bug in stock ID-52 `1.27` (`0xFFEFAC60` checks `0xFFE70D7B(SUB)` instead of `MAIN` and omits the `0x3D[MAIN] & 0x04` hold check). Exact PLUS `1.12/1.13` fix is ~30–48 B of native RX code with zero RAM/RF risk.
   - **Digital Repeater Set `ON (GW)` (PLUS `1.10`):** Confirmed 12-instruction (~35 B) D-STAR RX callsign-auto-set extension (`0xFFEDD54A` in `1.27` vs `0xFFEF1ACC` in PLUS `1.11`) forcing `RPT2[7] = 'G'` (`0x47`) on local repeater reception. Zero RF/TX/DSP impact.
   - **Faster received-image display (`Share Picture`, PLUS `1.10`):** Confirmed **100% Main CPU FATFS software** (DSP `component3` only changed the 2-word `0x0BB8 -> 0x0320` DV TX bit-sync constant identical to ID-52 `1.26`). Upgrading `RxHistNNN.dat` zero-fill writes in `1.27` (`0xFFF36E23` / `0xFFF36F54`) from `512 B` (`0x200`) to `8,192 B` (`0x2000`) 8 KiB sector-aligned chunks yields up to 16× fewer FATFS write calls.
   - **Additional PLUS-only software UI/UX features discovered:** **Screen Saver** (`OFF / 1..60 min`), **`<<Select from All Repeaters>>`** Quick Menu shortcut, and **`MAIN (B)`** programmable/mic key option.
2. **High-value medium/large ports (`Feasible with constraints`):**
   - **Memory Scope + Waterfall (PLUS `1.10`):** **Zero ExtROM (`component4`) graphics changes** and **zero DSP/Sub-CPU changes** were needed on PLUS. Original ID-52 `1.27` already contains the 31/41-bin Band Scope engine (`0xFFEB5000..0xFFEB6900`), `40 × 123 B` waterfall ring buffer (`0x1338`), `0x4BDA3` RSSI bars, and background sub-receiver sweep (`0x4BDFC`). Memory Scope can be independently reimplemented on `1.27` using our verified `63.9 KiB` free static SRAM (`+344 B` for `2 × 41 × 4 B` channel slots) and `162.4 KiB` free Flash (`~2.5–3.5 KiB` `.text`), subject to the **same silicon limitations as PLUS** (no AM/Airband on Band B; Dual Watch / Airband forces main-receiver sweep with brief audio mute).
   - **Repeater-list import preserving entry order (PLUS `1.10/1.11`):** Storage layout (`2,500 × 50 B` records, `5,000 B` order index, `313 B` SKIP bitmap) is 100% compatible with `1.27`, but native implementation requires `~3.4 KiB` of complex CSV matching + `~200 KiB` external-RAM staging (`0x0701FED4`) and already suffered a gateway-callsign overwrite regression in PLUS `1.10`. **Recommended approach:** host-side order-preserving merge/export in `ChannelBook` / `ID52 Studio` first; native port optional later.
3. **Already present in ID-52 `1.27` (`Already present`):**
   - **microSDXC up to 256 GB** (shipped in `1.26`), **DV TX bit-sync DSP fix** (`3.61-000` in `1.26`), **Slow speech fix** (shipped in `1.27`), and **Save Form (`Now Ver` / `Old Ver`)** (present in `1.27` at `0xFFE2EF44`).
4. **Hardware / DSP-dependent exclusions (`Not feasible`):**
   - **Simultaneous Terminal Mode + RF operation:** Couples Main CPU dual-path audio routing to a `+64 B` / `152,355 B` diverged TI TMS320C55x DSP bank (`component3` `0x10000..0x3A68B`); modifying DSP firmware is out of scope for ID52Mod.
   - **Bluetooth D-STAR Gateway (Android `RS-MS3A` / iOS `RS-MS3I`):** Requires PLUS's revised Bluetooth 5.3 module and wireless gateway transport (`DV Gateway Connection = USB | Bluetooth`). Original ID-52 hardware revisions cannot be assumed compatible.
   - **USB-C / Power Delivery / Charging (`component2` Sub CPU `2.20-E00`), PLUS `1.13` LCD panel gamma calibration (`0xFFF1F178..0xFFF1F31C`), and PLUS `mbedtls` RSA-PSS firmware signing (`0xFFE08000` base).**

---

## 2. Firmware Inventory & Input Gaps

All inputs were inspected locally in the ignored `work/input/` directory and unpacked into `work/decoded/` using the verified `0xBD` Autokey + Okumura 4 KiB LZSS codec ([tools/compare_plus_firmware.py](../../tools/compare_plus_firmware.py)).

### 2.1 Verified DAT Packages

| Model & Release | Filename | Size (bytes) | DAT SHA-256 | Magic / Trailer | Trailing Sig | Header Versions `[0..6]` |
|---|---|---:|---|---|---|---|
| ID-52E **1.25** | `52E125.dat` | `8,875,371` | `279a326de2b301ee66a7ebc4b20e30c90e0ee457bca76efd57e373ebae766567` | `33886677` / `3867` | None (`0 B`) | `3.81`, `3.02-E00`, `3.51-000`, `1.80`, `3.31`, `1.00`, `1.00` |
| ID-52E **1.26** | `52E126.dat` | `8,875,900` | `34be0c4eeb755e3c42dc4822c1b94e566327359fe30a4704f353075ee19dc8f2` | `33886677` / `3867` | None (`0 B`) | `3.91`, `3.02-E00`, `3.61-000`, `1.80`, `3.31`, `1.00`, `1.00` |
| ID-52E **1.27** *(baseline)* | `52E127.dat` | `8,875,891` | `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce` | `33886677` / `3867` | None (`0 B`) | `4.01`, `3.02-E00`, `3.61-000`, `1.80`, `3.31`, `1.00`, `1.00` |
| ID-52E PLUS **1.00** | `52PLUSE100.dat` | `8,914,218` | `ed108f4595d3bf8e011b2e967e7c05e692efb32357115250cd2893df7ebadaae` | `33886677` / `3867` | **256 B** | `2.60`, `2.20-E00`, `1.00-000`, `0.101`, `0.101`, `1.00`, `1.00` |
| ID-52E PLUS **1.11** | `52PLUSE111.dat` | `8,925,303` | `5c735030041e5f007bb72472a4042f50528ef81ddacafd9f6b03b9e8e12d1d70` | `33886677` / `3867` | **256 B** | `3.12`, `2.20-E00`, `3.01-000`, `0.101`, `0.101`, `1.00`, `1.00` |
| ID-52E PLUS **1.13** | `52PLUSE113.dat` | `8,925,323` | `6003a147bdc8fc95c595b34febfe57e8b36a5ea663e89ef9429e242f375060bc` | `33886677` / `3867` | **256 B** | `3.31`, `2.20-E00`, `3.01-000`, `0.101`, `0.101`, `1.00`, `1.00` |

> **Documented Input Gap:** Official `52PLUSE110.dat` (`1.10`) and `52PLUSE112.dat` (`1.12`) were not present in `work/input/`. Per Issue #58, we proceeded with the nearest available versions (`1.00`, `1.11`, `1.13`). Because `1.11` is a pure bug-fix release on top of `1.10` and `1.13` modifies only **two functions** relative to `1.11` (the `1.12` Sub Band Mute fix at `0xFFF138A5` and the `1.13` LCD panel gamma calibration at `0xFFF1F178`), **every `1.10`, `1.11`, `1.12`, and `1.13` change was isolated cleanly with zero ambiguity**. Regional variant for all six inputs is **Europe (`E`)**; USA (`A`) Weather Channel audio differences from `1.11` were not directly tested on an `A`-variant DAT.

### 2.2 Decoded Component Comparison Matrix (Exact Byte Observations)

All 12 PLUS components (`1.00`, `1.11`, `1.13`) pass their 16-byte per-component MD5 checks and decode cleanly with the exact ID-52 `0xBD` Autokey + Okumura LZSS codec.

| Component | Role / Architecture | ID-52E `1.27` | PLUS `1.00` | PLUS `1.11` | PLUS `1.13` | Cross-Release Observation |
|---|---|---|---|---|---|---|
| **1** | Main CPU — Renesas RX Big-Endian (`DX3867`) | `0x200000` (2,048 KiB), base **`0xFFE00000`**, reset `0xFFFFE281`, SHA-256 `75bee0f8…` | `0x1F8000` (2,016 KiB), base **`0xFFE08000`**, reset `0xFFFFE7CE`, SHA-256 `b89a5c04…` | `0x1F8000`, base **`0xFFE08000`**, SHA-256 `1407327a…` | `0x1F8000`, base **`0xFFE08000`**, SHA-256 `e782061e…` | PLUS omits lower 32 KiB (`0xFFE00000..0xFFE07FFF`) and includes `mbedtls` (`rsa.c`, `RSASSA-PSS`, `SHA256`). `1.11 -> 1.13` changes only 2 code regions. |
| **2** | Sub CPU — ARM Cortex-M LE (`0x08000000`, `MSP=0x20002000`, `Reset=0x08001019`) | `32,768 B` (`3.02-E00`), SHA-256 `c405174d…` | `32,768 B` (`2.20-E00`), SHA-256 `51d598be…` | **Byte-identical** to PLUS `1.00` | **Byte-identical** to PLUS `1.00` | First **`0x21CC` (`8,652 B`)** identical between `1.27` and PLUS; `16,084 B` differ in `0x21CC..0x7FCF` (USB-C / power / board HAL). |
| **3** | D-STAR DSP — TI TMS320C55x (`0x09AA` boot) | `262,144 B` (`3.61-000`, `1.05`), SHA-256 `f0828836…` | `262,144 B` (`1.00-000`, `1.00`), SHA-256 `2d9b633e…` | `262,144 B` (`3.01-000`, `1.01`), SHA-256 `a3ee5c95…` | **Byte-identical** to PLUS `1.11` | First **`0x10015` (`65,557 B`)** identical across all models. PLUS `1.00 -> 1.11` changes **only 9 bytes** (5 version bytes + 2 words `0x0BB8 -> 0x0320` at `0x158AA` & `0x158EE` = exact same DV TX bit-sync fix as ID-52 `1.25 -> 1.26` at `0x15866` & `0x158AA`!). |
| **4** | External 16 MiB NOR Flash (RGB565BE UI/assets) | `16,777,216 B` (`V1.80`/`V3.31`), SHA-256 `ab2e0c15…` | `16,777,216 B` (`V0.101`), SHA-256 `858db86e…` | **Byte-identical** to PLUS `1.00` | **Byte-identical** to PLUS `1.00` | `3,434/4,096` 4 KiB pages differ vs `1.27` (`0x000000..0xD68FFF`, `0xEFF000..0xEFFFFF`); `0xF9FFF0`/`0xFBFFF0` (`V1.00`) identical. **Zero ExtROM edits across PLUS `1.00..1.13`.** |

---

## 3. Verified Feature-Difference Matrix & Portability Verdicts

Official release-note references:
- **ID-52 PLUS 1.10** (2024-11-22, Icom `ID-52PLUS_ENG_FirmUpInfo_0.pdf` / `icomjapan.com`): iOS DV Gateway (`RS-MS3I`), Repeater-list import preserving order, Memory Scope (MR/DR), Digital Repeater Set `ON (GW)`, microSDXC up to 256 GB, faster Share Picture received-image display, DV blank TX callsign & DV TX bit-sync fixes.
- **ID-52 PLUS 1.11** (2024-12-23, `icomjapan.com`): USA Weather CH audio fix, ordered repeater-list gateway-callsign overwrite fix, slow speech speed fix.
- **ID-52 PLUS 1.12** (2025, `icomamerica.com`): Sub Band Mute fix while scanning and after scan stops on MAIN band.
- **ID-52 PLUS 1.13** (2025-12-25, `icomamerica.com` / `icomuk.co.uk`): Production process improvement (confirmed: LCD panel gamma/VCOM calibration tables).
- **ID-52 1.26** (2024-11-22) & **1.27** (2024-12-23): microSDXC up to 256 GB, DV TX bit-sync fix (`1.26`), slow speech speed fix (`1.27`).

| Priority | Feature / Change | Origin Release | Verified Verdict | Relative Effort | Primary Approach | Key Evidence / Constraints |
|---|---|---|---|---|---|---|
| **P0** | **Scan / Sub Band Mute fix** | PLUS `1.12` | **Feasible** | **Low** (~35–48 B `.text`, 0 B RAM) | Adapt stock ID-52 `0xFFEFAC60` | Exact bug proven in `1.27` (`0xFFEFACAD` passes SUB instead of MAIN to `0xFFE70D7B`). Safe, isolated, zero RF/TX impact. |
| **P0** | **Memory Scope (MR / DR) + Waterfall** | PLUS `1.10` | **Feasible with constraints** | **High** (~2.5–3.5 KiB `.text`, `~344 B` SRAM) | Independently reimplement over `1.27` Band Scope + Waterfall primitives | Zero ExtROM/DSP changes needed; reuses `1.27` `0x1338` waterfall ring & `0x4BDA3` bars. Same silicon limits as PLUS (no Band-B AM/Airband; Dual Watch forces main-RX sweep). |
| **P1** | **Digital Repeater Set `ON (GW)`** | PLUS `1.10` | **Feasible** | **Low** (~35 B `.text`, 0 B RAM) | Adapt stock ID-52 `0xFFEDD54A` | Exact 12-instruction RX RPT2-`'G'` auto-set diff proven (`0xFFEF1BD4..0xFFEF1BED`). Zero TX/RF/DSP changes. |
| **P1** | **Faster received-image display (`Share Picture`)** | PLUS `1.10` | **Feasible** | **Low–Medium** (~200 B `.text`, 8 KiB ROM zero slab) | Adapt stock ID-52 `0xFFF36E23` / `0xFFF36F54` | Proven 100% Main CPU FATFS (`512 B -> 8,192 B` aligned writes); zero DSP/transport change. Verify `0x8202` vs `0x202` open flag on `1.27` FATFS. |
| **P1** | **Repeater-list import preserving entry order** | PLUS `1.10/1.11` | **Feasible with constraints** | **Medium–High** (native ~3.4 KiB `.text`) / **Low** (host tool) | Host-side merge in `ChannelBook` first; optional native hook later | Storage layout (`2,500 × 50 B`, `5,000 B` index, `313 B` SKIP) is 100% compatible, but native PLUS code is ~3.4 KiB + `200 KiB` ExtRAM (`0x0701FED4`) and had a `1.10` regression. |
| **P1** | **Screen Saver (`OFF / 1..60 min`)** *(hidden PLUS diff)* | PLUS `1.00` | **Feasible** | **Low–Medium** | Independently reimplement via idle timer + LCD backlight/screen hook | Pure Main CPU UI setting (`0xFFE36440`, `+0x1AB2`). |
| **P1** | **`<<Select from All Repeaters>>` Quick Menu** *(hidden PLUS diff)* | PLUS `1.00` | **Feasible** | **Low** | Extend DR Quick Menu (`0xFFE2B1DC` in P100) | Pure Quick Menu UI shortcut; pairs naturally with `UX-03`. |
| **P1** | **`MAIN (B)` custom/mic key assignment** *(hidden PLUS diff)* | PLUS `1.00` | **Feasible** | **Low** | Add to Custom Keys / mic key dispatch (`0xFFE32208` in P111) | Pure key-dispatch addition alongside `MAIN (A)`. |
| **P1** | **microSDXC 256 GB, DV TX bit-sync, Slow speech, Save Form** | PLUS `1.10/1.11` | **Already present** | N/A | None | Verified already shipped in stock ID-52 `1.26` / `1.27` (`component3` `3.61-000`, `0xFFE2EF44`). |
| **P2** | **Simultaneous Terminal Mode + RF** | PLUS `1.00` | **Not feasible** *(software-only RX port)* | N/A | Reject (DSP-coupled) | Requires PLUS's diverged TI C55x DSP bank (`component3` `0x10000..0x3A68B`, `+64 B` / `152,355 B` diff) + dual audio path; modifying DSP is out of scope. |
| **P2** | **Bluetooth D-STAR Gateway (`RS-MS3A` / `RS-MS3I`)** | PLUS `1.00/1.10` | **Not feasible** | N/A | Reject (hardware-dependent) | Requires PLUS's revised Bluetooth 5.3 chipset & wireless DV Gateway transport (`+0x1AC3`). Original ID-52 BT hardware lacks gateway transport. |
| **P2** | **USB-C / PD Charging, PLUS `1.13` LCD Gamma, RSA-PSS Boot** | PLUS `1.00/1.13` | **Not feasible** | N/A | Exclude (hardware/platform-specific) | Sub CPU `component2` (`16,084 B` diff), panel-specific ST7789/ILI9341 gamma (`0xFFF1F178`), `0xFFE08000` RSA-PSS boot. |

---

## 4. Deep Technical Analysis

### 4.1 P0 — Memory Scope & Waterfall Architecture

#### Verified Structure & Function Mapping (`ID-52 1.27` vs. `PLUS 1.11`)

Config base pointer: `0x0003BBD4` (`1.27`), `0x0003BC25` (`PLUS 1.00`), `0x0003BC4D` (`PLUS 1.11/1.13`).

| Subsystem / Role | ID-52 `1.27` VA / RAM | PLUS `1.11` VA / RAM | Exact Behavior & Evidence |
|---|---|---|---|
| **Active Band / Dual Watch / OpMode / Freq / Mode** | `0xFFEAF503`, `0xFFEAF4DA`, `0xFFE98693`, `0xFFE98A2B`, `0xFFE98BF1` | `0xFFE814E5`, `0xFFE814BC`, `0xFFE96B73`, `0xFFE96F0B`, `0xFFE970D1` | Identical signatures (`opmode`: `0=DR`, `1=VFO`, `2=MR`, `3=CALL`). |
| **Scope Mode / Active Flags (per-band)** | `0x0003BBD4 + band + 0x1B64` (`0x0003D738/39`) | `0x0003BC4D + band + 0x1B65` (`0x0003D7B2/B3`) | Bits `0..1` = scope mode (`0=OFF, 1=Single, 3=Continuous`); Bit `2` (`0x04`) = active/sweeping. |
| **Memory Scope Discriminator** | *(absent)* | `0xFFEC57E4(band)` (20 callers) | Returns `1` iff `get_band_opmode(band) in {0 (DR), 2 (MR)}`; returns `0` for `VFO`/`CALL`. |
| **Per-Band Scope State Struct** | `0x00040118 + band * 0x4C` (`76 B/band`, `152 B` total) | `0x0003FA38 + band * 0xF8` (`248 B/band`, `496 B` total) | PLUS inserts `+0x12` (`u32 center_ch_id`) and **`+0x16..+0xB9` (`41 × 4 B = 164 B` bin-to-`{u8 group, u8 pad, u16 ch_idx}` table, `0xFFFF` = empty)**. All fields after `+0xBA` (41-byte bin RSSI array + flags) match `1.27` verbatim. |
| **Active Scope RSSI Buffer** | `0x0004BDA3` (`+0x00`: 41 B, `+0x29`: 41 B, `+0x52..+0x58`: wf idx & flags) | `0x0004BD15` (identical layout) | Shared by both VFO Band Scope and Memory Scope. |
| **Waterfall Ring Buffer (Extended RAM)** | **`0x1338 = 4,920 B`** (referenced at `0xFFEB5A1C`, `40 × 123 B`) | **`0x00FF94A9`, `0x1338 = 4,920 B`** (`40 rows × 123 B/row`) | **Confirmed identical geometry:** each row is `3 × 41 = 123 B` (`0x7B`): `41 B` left overflow + `41 B` visible window (`+0x29..+0x51`) + `41 B` right overflow. `0xFFEC3D94` pushes 1 row (`speed == 0`) or 2 rows (`speed >= 1`) per sweep wrap (`0..39`). |
| **Horizontal Pan / Waterfall Shift** | `0xFFEB5A94` / `0xFFEB5B0F` | `0xFFEC463A` -> `0xFFEC3E42` | When tuning by `delta` channels (`0xFFEC45B6`), shifts both the 41-byte RSSI bar array and all 40 waterfall rows horizontally by `delta` bins — identical for VFO and Memory Scope! |
| **Memory/DR Bin Table Builder** | *(absent — VFO arithmetic only)* | `0xFFEC4866` -> `0xFFEC46E0` (MR) / `0xFFEF0307` (DR) | Centers active channel at bin `N >> 1` (`15` for 31-bin, `20` for 41-bin); steps forward (`R3=1`) and backward (`R3=0`) via stock channel-stepper `0xFFED6435` (mode `0x65`, group/skip flags `0x1AA1`), filling unused edge bins with `{0xFF, 0xFFFF}`. |
| **Sweep Freq / Mode Resolvers** | VFO center + `(bin - half) * step` (`0xFFEB6164` / `0xFFEB6688`) | `0xFFEC58AE(band)` (freq) & `0xFFEC596F(band)` (mode) | If `is_memory_scope == 1`: reads `{group, ch_idx}` at `+0x16[bin*4]`; skips `0xFFFF`; for DR calls `0xFFEFC8E0(idx)` / `0xFFEFCA4D(idx)`; for MR validates `0xFFE9D2E2(group, idx)` and reads `0xFFE9984B(group, idx)` (freq) & `0xFFE99854(group, idx)` (mode). |
| **RF Tuner / Sub-Receiver Sweep Hook** | `0x00041B18[band * 0x34]`, bg-sweep flag `0x0004BDFC`, `0xFFEB5847` | `0xFFF19887` (`0x00042068[band * 0x34]`), bg-sweep flag `0x0004BD6E`, `0xFFEC42EF` / `0xFFEC582C` | When Dual Watch is OFF and main band is eligible, flips `BNOT #0, band` (`0xFFF199BA`) to tune the **idle Sub Receiver** to `get_sweep_freq` / `get_sweep_mode`, sweeping silently without interrupting Main audio! |
| **Band / Mode Hardware Gate** | `0xFFEB1D8E` -> `0xFFEB1D0E(band, mode, freq)` | `0xFFEAD2EF(band, mode, freq)` (called from `0xFFEC4137`, `0xFFEC50C8`) | **Hardware silicon rule proven:** `if (band == 1 && (mode == 3 /* AM */ || mode == 4 /* AM-N */)) return 1 /* BLOCKED */`. WFM (`mode == 2`) is also blocked from Scope. |
| **UI Display Packer & Renderer** | `0xFFF0B4C0..0xFFF0C320` (Band Scope widget `0x35E`, 31/41 bins) | `0xFFE8AF8C..0xFFE8B158` (display model packer) | In Memory Scope mode (`0xFFEC57E4 == 1`), checks `0xFFEC3CDB` (`!= 0xFFFF`) for cursor validity and suppresses VFO edge-frequency MHz labels (`0x38[R6] = 0` when `0xFFEC4C9B == 0`). **Zero new ExtROM rasters required.** |

#### Original ID-52 `1.27` Feasibility, Primitives & Hardware Limitations
- **Primitives confirmed present in `1.27`:** Stock Band Scope engine (`0xFFEB5000..0xFFEB6900`), `40 × 123 B` extended-RAM waterfall ring (`0x1338`), `0x4BDA3` RSSI bars, background sub-receiver sweep flag (`0x4BDFC`), and all Memory/DR channel frequency/mode/step getters (`0xFFE98693`, `0xFFE98A2B`, `0xFFE98BF1`).
- **Resource fit against Beta 6 budget ([resource-budget.md](../reverse-engineering/resource-budget.md)):**
  - Static SRAM needed: `2 × 41 × 4 B = 328 B` (+ ~64 B control = `~392 B`, i.e., **0.6%** of our `65,408 B` free SRAM in `0x00060100..0x0006FFFF`).
  - Flash `.text` needed: `~2.5–3.5 KiB` (fits inside our `166,336 B` free Flash window; requires expanding `MOD_FLASH_TEXT_SLOT` from `16 KiB` to `20–24 KiB` in Beta 7/8, leaving `> 150 KiB` free).
  - ExtROM (`component4`) needed: **`0 B`**.
- **Confirmed Hardware / Architectural Limitations (identical on both ID-52 and ID-52 PLUS):**
  1. **AM / Airband (`mode == 3/4`) on Band B (`band == 1`) is blocked by hardware** (`0xFFEB1D0E` lines `0xFFEB1D74..0xFFEB1D89`): only the A-band receiver has the AM/airband demodulator path. Therefore, Airband/AM Memory Scope channels **cannot** be swept silently on the Sub Receiver (`0x4BDFC = 0`); sweeping them must use the Main A-band receiver (with brief audio muting during sweeps), and mixed-band Memory groups containing AM channels must skip or fall back to main-receiver sweep.
  2. **Dual Watch (`is_dual_watch() == 1`):** Both receivers are busy, so continuous background sweep is unavailable — sweep runs on the active receiver with brief audio interruption (exact stock VFO Band Scope behavior).
  3. **WFM broadcast (`mode == 2`):** Blocked from scope sweep by `0xFFEB1D1A`.

---

### 4.2 P0 — Scan / Sub Band Mute Bug Verification (PLUS `1.12` Fix)

Diffing PLUS `1.11` against PLUS `1.13` across the entire 2 MiB main CPU ROM revealed **only two size-changing code edits** in the entire firmware:
1. **`0xFFF138A5` (`-19 B`):** The **PLUS `1.12` Sub Band Mute fix**.
2. **`0xFFF1F18B -> 0xFFF1F178` (`+13 B`) & `0xFFF1F306 -> 0xFFF1F300` (`+6 B`):** The **PLUS `1.13` ST7789/ILI9341 LCD panel gamma/VCOM calibration update** (`0x29`, `0x2B`, `0x2D..0x48` registers).

#### Exact Bug Comparison (`ID-52 1.27` vs. `PLUS 1.11` vs. `PLUS 1.13`)

In all three releases, the helper **`is_actively_scanning_unpaused(band)`** (`1.27 = 0xFFE70D7B`, `PLUS 1.11/1.13 = 0xFFEC0D3F`) is **instruction-for-instruction identical**: it returns `1` while `band` is actively stepping a scan/priority watch (`0x1B64[band] & 0x80 && 0x3E[band] & 0x80`, or priority watch active, or `0x3D[band] & 0x04`), and clears to `0` when paused on a received signal (`0x31[band] != 0`).

However, the **Sub Band Mute evaluator** (`Sub Band Mute` setting at `+0x1AE3`, mute bit `0x02` in `0x4F0B8 + 1 + band` / `0x4F566 + 1 + band`) diverges critically:

| Release & VA | Exact Code Logic | Bug / Behavior |
|---|---|---|
| **ID-52 `1.27`** (`0xFFEFAC60`) | After verifying `target (R6) != MAIN (R7)`, `0xFFEFACAD` executes `MOVU.B R6, R7; MOV.L R7, R1; BSR.A 0xFFE70D7B` — **overwriting `R7` (MAIN) with `R6` (SUB)** and calling `is_actively_scanning_unpaused(SUB)` instead of `MAIN`! Also never checks `BTST #0x2, 0x3D[MAIN]` to preserve mute state across transient hold/TX transitions. | **CONFIRMED AFFECTED.** While MAIN is scanning (or right after a MAIN scan pauses/stops on an active signal), Sub Band Mute evaluates the **wrong band's** scan state (`SUB` instead of `MAIN`). |
| **PLUS `1.11`** (`0xFFF138A5`) | Checked raw bits `BTST #0x7, 0x1B65[MAIN]` and `BTST #0x7, 0x3E[MAIN]` directly instead of calling `0xFFEC0D3F(MAIN)`, and checked `BTST #0x2, 0x3D[R6]` on `SUB` instead of `MAIN`. | **CONFIRMED AFFECTED** (raw scan bits stay set when scan pauses on MAIN, preventing Sub Band Mute from engaging after scan stops on MAIN). |
| **PLUS `1.13`** (`0xFFF138A5`) | 1) If `target == MAIN` -> `mute = 0`. 2) Save `MAIN` in `R6`; if `BTST #0x2, 0x3D[MAIN]` -> **preserve current mute state**. 3) Verify `Dual Watch == 1`, `Sub Band Mute in {1, 3}`, `MAIN squelch open (bit 4)`, `(MAIN scanning OR Scope OFF)`. 4) Call **`0xFFEC0D3F(MAIN)`**; if `0` (not actively stepping, e.g. stopped/paused on MAIN signal) -> `mute = 1`, else `mute = 0`. | **FIXED** (exact `1.12` changelog behavior). |

- **Verdict:** **Feasible (High priority, Low effort).** A single ~35–48 B native RX hook replacing `0xFFEFAC60` (gated by `[SQL]` Safe Mode) cleanly fixes Sub Band Mute on original ID-52 `1.27` using existing stock helpers (`0xFFEAF503`, `0xFFEAF4DA`, `0xFFE70B53`, `0xFFEB5983`, `0xFFE70D7B`, `0xFFE89B03`, `0xFFF01427`).

---

### 4.3 P1 — Repeater-List Import Preserving Entry Order

- **PLUS `1.11` Entry Points:** Three menu records at `0xFFE2B514..0xFFE2B54C`:
  - `Keep RPT order/SKIP settings` (`0xFFECD2DF`): sets `0x4BEA8 = 0`, **`0x477E7 = 1`**, dialog `0x89`, callback `0xFFECC1E2`.
  - `Keep SKIP settings` (`0xFFECD302`): sets `0x4BEA8 = 0`, **`0x477E7 = 0`**, dialog `0x88`, callback `0xFFECC1E2`.
  - `Rewrite all` (`0xFFECD325`).
- **Mechanism (`0xFFE821F9`, `0xFFE82311`, `0xFFE8242F`, `0xFFEF77CC`):**
  - `0xFFE82311` copies the entire existing Repeater List (`2,500 = 0x9C4` records × `50 B`, `5,000 B` order index at `0x3BC4D`, `100 B` group index at `0x3BC4D + 0x1388`, `313 B` SKIP bitmap at `0x3BC4D + 0x1931`, plus secondary maps `0xFFEFD841/54/48`) into an **External RAM scratch buffer at `0x0701FED4`** (`~200 KiB`).
  - `0xFFE8242F` walks the old order table (`+0x230FE`), matching incoming CSV repeaters by callsign (`0xFFEFAED3`/`0xFFEFAF1E`), RX frequency (`0xFFE9812D`), and DV/FM mode bits (`[R7+7] & 0xC0/0x30`), keeping each matched repeater's original slot index and SKIP bit.
- **Storage compatibility with `1.27`:** 100% compatible (`C:\ID-52\Csv\RptList` at `0xFFE5430F`, `2,500` records, identical `50 B` record & `313 B` SKIP layout).
- **Verdict:** **Feasible with constraints.** Native code growth in PLUS `1.00 -> 1.11` was **`+3,400 B`** (`0xFFE815C7..0xFFE848E4`) and required a follow-up `1.11` bugfix for gateway-callsign corruption. For ID52Mod, implementing an **offline/host order-preserving CSV merger in `ChannelBook` / `ID52 Studio`** delivers the user benefit immediately with zero on-radio flash/RAM risk; a native port remains feasible later if demand justifies `~3.4 KiB` of `.text` + verifying `0x0701FED4` external-RAM staging safety on `1.27`.

---

### 4.4 P1 — Digital Repeater Set `ON (GW)`

- **Menu Record:** `Digital Repeater Set` at `0xFFE2DB00` (`1.27`, options `['OFF', 'ON']`) vs `0xFFE35E10` (`PLUS 1.11`, options `['OFF', 'ON', 'ON (GW)']` at `0xFFE32B98`). Setting byte resides at **`cfg_base + 0x1A88`** (`0x0003D65C` in `1.27`, `0x0003D6D5` in `PLUS 1.11`).
- **Exact Code Diff (`1.27 0xFFEDD54A` vs. `PLUS 1.11 0xFFEF1ACC`):**
  - Both routines are **100% identical** D-STAR RX auto-repeater-set handlers (only active in non-DR mode when receiving a DV frame).
  - `1.27` (`0xFFEDD56D`) aborts unless `setting == 1` (`CMP #0x1, R14; BNE`), and at `0xFFEDD621` only updates `RPT2` (`0x31F[R8]`) if the received `RPT2[7] == 'G'` (`0x47`).
  - `PLUS 1.11` (`0xFFEF1AF1`) accepts any non-zero value (`1` or `2`), and at `0xFFEF1BD4..0xFFEF1BED` adds **12 instructions**: when `rx_RPT2[7] != 'G'` and `setting == 2` (`ON (GW)`), it copies `rx_RPT2` into an 8-byte stack buffer, overwrites byte 7 with `'G'` (`MOV.B #0x47, 0x7[SP]`), and writes it to `RPT2` (`0x31F[R8]`).
- **Verdict:** **Feasible (Low effort, Zero RF/TX/DSP risk).** Pure D-STAR RX metadata handling; requires ~35 B of native RX code hooking `0xFFEDD569` / `0xFFEDD621` plus either extending the stock option table or exposing an `ON (GW)` toggle in `ID52Mod` (with Safe Mode fallback to stock `ON`/`OFF`).

---

### 4.5 P1 — Faster Received-Image Display (`Share Picture`)

- **Root Cause Isolation (DSP vs. Transport vs. Main CPU):**
  - `component2` (Sub CPU) and `component4` (ExtROM) are **byte-identical** between PLUS `1.00` and PLUS `1.11`.
  - `component3` (TI C55x DSP) differs by **only 9 bytes** between PLUS `1.00` and `1.11` — 5 ASCII/UTF-16 version bytes + the exact 2-word DV TX bit-sync constant (`0x0BB8 -> 0x0320` at `0x158AA` & `0x158EE`), matching ID-52 `1.25 -> 1.26` (`0x15866` & `0x158AA`).
  - **Conclusion:** **0% DSP, 0% RF transport, 100% Main CPU SD-card FATFS I/O.**
- **Exact Code Diff (`PLUS 1.00 0xFFF69546..0xFFF697C0` vs. `PLUS 1.11 0xFFF6E690..0xFFF6E990` vs. `ID-52 1.27 0xFFF36E23..0xFFF37100`):**
  - Inside the entire 8 KiB RX Picture module, **only three functions changed** (`+37 B`, `+48 B`, `+48 B` = `+133 B` total): `RxHistNNN.dat` file creation (`1.27 = 0xFFF36E23`), `THUM` (`0x25808 B`) clear (`1.27 = 0xFFF36F54`), and `LINR` (`0xDF008 B`) clear.
  - Both **ID-52 `1.27`** and **PLUS `1.00`** open `RxHistNNN.dat` with flags `0x0202` and zero-fill ~1.07 MiB using **2,101 + 300 + 1,800 individual `512 B` (`0x200`) FATFS `f_write` calls** (`0xFFF353C8` in `1.27`, reading zeroes from ROM `0xFFE07B4F`).
  - **PLUS `1.10/1.11`** switches the zero-fill chunk size from **`0x200` (`512 B`) to `0x2000` (`8,192 B` = 16× larger)** (`0x83` = 131 writes + `0x92C` tail), aligns `THUM`/`LINR` writes to `0x2000` cluster/sector boundaries (`AND #0x1FFF`), and uses open flag `0x8202` on initial pre-allocation before re-opening with `0x0202`.
- **Verdict:** **Feasible (Low–Medium effort).** Directly portable to ID-52 `1.27` by hooking `0xFFF36E23`, `0xFFF36F54`, and its adjacent `LINR` clearer (~200 B `.text` + an 8 KiB zero-filled buffer in unused Flash `.rodata`, or `0x1000` 4 KiB chunks for half the Flash cost). **Prerequisite check:** verify whether `1.27`'s FATFS `f_open` dispatcher (`0xFFF77933 -> 0xFFF7764C`) handles bit 15 (`0x8000` in `0x8202`) identically to PLUS `0xFFF7E76B`, or stay with standard `0x0202` + `0x2000` buffered writes (which alone eliminates 93.75% of single-sector FATFS write overhead!).

---

### 4.6 P1 — Additional Verified PLUS Software / UI / UX Differences

Exhaustive diffing of all 203/205 Settings records (`0x44` stride), all 199/200 Quick Menu records (`0x3C` stride), and all rodata UI strings (`0x0..0x90000`) across `1.27`, `PLUS 1.00`, `PLUS 1.11`, and `PLUS 1.13` identified three additional software-only PLUS features absent from `1.27`:

1. **`Screen Saver`** (`PLUS 1.00`: `0xFFE3423C`, `PLUS 1.11`: `0xFFE36440`, RAM `+0x1AB2` = `0x0003D6FF`, options `['OFF', '1min', '2min', '5min', '15min', '30min', '60min']` at `0xFFE32C48`): Pure Main CPU idle timer / display-blanking hook. **Verdict: Feasible** (Low–Medium effort).
2. **`<<Select from All Repeaters>>`** (`PLUS 1.00`: `0xFFE2B1DC`, `PLUS 1.11`: `0xFFE2D35C`): Additional DR Quick Menu item allowing selection across all repeater groups without navigating group-by-group. **Verdict: Feasible** (Low effort; integrates cleanly with `UX-03`).
3. **`MAIN (B)` programmable/microphone key option** (`PLUS 1.00`: `0xFFE3002C`, `PLUS 1.11`: `0xFFE32208`, right after `MAIN (A)`): Adds dedicated switch-to-Band-B shortcut. **Verdict: Feasible** (Low effort; integrates with Beta 5/7 Custom Keys).

*Verified already present in ID-52 `1.27` (excluded from follow-up work):* microSDXC up to 256 GB (`1.26`), DV TX bit-sync DSP fix (`1.26`, `3.61-000`), Slow speech speed fix (`1.27`), and `Save Form` (`Now Ver` / `Old Ver`, `1.27 0xFFE2EF44`).

---

### 4.7 P2 — Hardware-Dependent & Excluded Features

1. **Simultaneous Terminal Mode + RF Operation — `Not feasible` (DSP-coupled):**
   - PLUS `1.00` adds `MY CALL SIGN (TM)` (`0xFFE30E10`), `DV Gateway Connection` (`0xFFE38310`), and dual-context Terminal Mode state handling (`0xFFE8D432`, `0xFFEF295B`, `0xFFEE4961`, `+0x1AC4`).
   - Crucially, **Component 3 (TI TMS320C55x DSP)** diverges across `0x10015..0x3A68B` (`152,355` differing bytes, `+64 B` larger code image in PLUS `1.00/1.11` vs `1.27` `3.61-000`), whereas its `0x00000..0x0FFFF` base bootloader/vocoder bank is identical. Because AMBE+2 framing and Terminal/RF audio routing live in the DSP and modifying `component3` is strictly out of scope for ID52Mod (`AGENTS.md`), simultaneous Terminal Mode + RF is **rejected for a software-only RX port**.
2. **Bluetooth D-STAR Gateway / Smartphone Connectivity (`RS-MS3A` / `RS-MS3I`) — `Not feasible` (Hardware-dependent):**
   - PLUS integrates a revised **Bluetooth 5.3** module supporting wireless Android (`1.00`) and iOS (`1.10`, `RS-MS3I`) DV Gateway transport, exposed via `DV Gateway Connection = USB | Bluetooth` (`+0x1AC3`, referenced at 11 Main CPU sites including `0xFFE86215`, `0xFFE8BDAD`, `0xFFEA4C8A`, `0xFFEF298C`) and updated BT descriptors (`|ICOM BT(ID-52)`, `ICOM BT-`).
   - Original ID-52 hardware only exposes HFP/HSP headset + basic serial/CI-V Bluetooth profiles; wireless Terminal/AP gateway transport is not present in original ID-52 BT hardware and must **not** be assumed compatible across original ID-52 hardware revisions.
3. **Other Hardware / Platform-Specific Exclusions (`Not feasible`):**
   - **USB Type-C / PD / Charging controller:** Component 2 (ARM Cortex-M Sub CPU) differs by `16,084` bytes in `0x21CC..0x7FCF` (`3.02-E00` vs `2.20-E00`); original ID-52 uses USB Micro-B power/charging silicon.
   - **PLUS `1.13` LCD panel gamma/VCOM revision (`0xFFF1F178..0xFFF1F31C`):** Hardware-panel batch calibration (`0x29`, `0x2B`, `0x2D..0x48` ST7789/ILI9341 registers) — incompatible with original ID-52 panel tuning.
   - **PLUS `0xFFE08000` Bootloader & `mbedtls` RSA-PSS Signature (`RSASSA-PSS` / `SHA256`, 256-byte trailer after `38 67`):** Platform-specific update authenticity mechanism; strictly out of scope (`AGENTS.md`).
   - **Component 4 (ExtROM) asset layout (`V0.101`, `3,434/4,096` differing 4 KiB pages):** Not interchangeable with ID-52 `1.27` (`V1.80`/`V3.31`).

---

## 5. Recommended Implementation Approach & Validation Plan

All native ports below target original **ID-52A/E (`1.27`)**, must be 100% gated by the Boot **`[SQL]` Safe Mode** kill-switch, must leave RF/TX/calibration/boot-block (`0xFFFFE000..0xFFFFFFFF`) and Components 2/3 untouched, and must pass `RxCpu` unit tests, headless Ghidra disassembly (`0 bad bytes`), and radio-exact upgrade/rollback simulation.

| Rank | Deliverable | Recommended Implementation | Proposed Offline & Hardware Test Cases |
|---:|---|---|---|
| **1** | **Sub Band Mute scan fix** *(P0)* | Native RX hook on `0xFFEFAC60` (~40 B `.text`), checking `0x3D[MAIN] & 0x04` hold + `0xFFE70D7B(MAIN)` instead of `SUB`. | **Offline (`RxCpu`):** assert mute stays `0` while MAIN actively steps (`0xFFE70D7B(MAIN)==1`), engages `1` immediately when MAIN scan pauses/stops on signal (`0xFFE70D7B(MAIN)==0`, squelch open), preserves state on `0x3D[MAIN]&4`, and reverts to stock in `[SQL]` Safe Mode. **Hardware:** Dual Watch ON, `Sub Band Mute = Mute`, scan MAIN -> verify SUB audio plays while scanning and mutes cleanly when MAIN stops on a signal. |
| **2** | **Digital Repeater Set `ON (GW)`** *(P1)* | Native RX hook on `0xFFEDD54A` (~35 B `.text`) + `ID52Mod` or Settings option (`0=OFF, 1=ON, 2=ON(GW)`) forcing `RPT2[7] = 'G'` (`0x47`) when local `rx_RPT2[7] != 'G'`. | **Offline (`RxCpu`):** feed mock DV RX frame with `rx_RPT2 = "JA1YUA B"` under mode `1` (unchanged) vs mode `2` (`RPT2` becomes `"JA1YUA G"`); verify `'G'`-ending `rx_RPT2` unchanged and Safe Mode bypasses hook. **Hardware:** receive local D-STAR repeater transmission in VFO/MR mode with `ON (GW)` enabled and verify `RPT2` updates to `…G`. |
| **3** | **Faster Share Picture RX Display** *(P1)* | Native RX hook on `0xFFF36E23` / `0xFFF36F54` / `LINR` clearer (~200 B `.text` + `4 KiB` or `8 KiB` zero-slab in `.rodata`) replacing `512 B` loops with `4 KiB`/`8 KiB` aligned writes. First confirm `0x8202` open flag in `1.27 0xFFF7764C` or keep `0x0202`. | **Offline (`RxCpu`):** mock `0xFFF353C8` (`f_write`) and verify exact total byte counts (`0x835 * 0x200 = 1,075,712 B`, `THUM`, `LINR`), exact chunk alignment, and error-path file close/cleanup. **Hardware:** receive DV Share Picture (320×240) on microSD and measure stopwatch latency from end-of-RX to on-screen render vs stock `[SQL]` Safe Mode. |
| **4** | **Memory Scope + Waterfall (MR / DR)** *(P0)* | Independent clean-room reimplementation over `1.27` Band Scope (`0xFFEB5000..0xFFEB6900`) & Waterfall (`0x1338` ring, `0x4BDA3`), storing `2 × 41 × 4 B` `{group, ch_idx}` slots in `0x00060100..0x000602FF` SRAM and hooking tuner sweep + scope UI edge labels (aligns with Beta 7 `SC-06 Spectrum Pro`). | **Offline (`RxCpu`):** verify 31-bin & 41-bin channel-table centering around current MR/DR channel, empty-slot (`0xFFFF`) skipping, horizontal waterfall shift on dial step, and Band-B AM fallback (`0xFFEB1D0E`). **Hardware:** run single & continuous Memory Scope in MR and DR groups (Single Band vs Dual Watch, FM vs AM airband), verify cursor tuning, waterfall scrolling, and zero audio corruption. |
| **5** | **Order-preserving Repeater CSV import** *(P1)* | **Phase 1 (Host):** add order-preserving Repeater CSV merger/exporter in `ChannelBook` / `ID52 Studio` preserving user slot order & SKIP flags. **Phase 2 (Optional native):** evaluate `~3.4 KiB` hook only if on-radio import is requested. | **Unit tests:** merge updated Icom repeater CSV against existing ordered list; assert existing entries keep exact indices & SKIP flags, gateway callsigns are never overwritten (PLUS `1.10` regression check), and new repeaters append cleanly. |
| **6** | **PLUS UX extras (`Screen Saver`, `All Repeaters`, `MAIN (B)` key)** *(P1)* | Fold `<<Select from All Repeaters>>` into `UX-03`, `MAIN (B)` into Beta 7 Custom Keys, and `Screen Saver` into Beta 9 Everyday UX. | Per-feature `RxCpu` state tests + Safe Mode bypass + physical hardware acceptance. |

---

## 6. Prioritized Follow-Up Tasks & Open Questions

### Prioritized Actionable Backlog
1. **P0 — Fix Scan / Sub Band Mute bug on ID-52 `1.27`** (quick win, fits Beta 6.x / Beta 7; ~40 B `.text`).
2. **P0 — Implement Memory Scope + Waterfall for MR/DR on ID-52 `1.27`** (integrates with Beta 7 `SC-06 Spectrum Pro`; ~3 KiB `.text`, `~392 B` SRAM, `0 B` ExtROM).
3. **P1 — Add Digital Repeater Set `ON (GW)`** (quick win; ~35 B `.text`).
4. **P1 — Speed up DV Share Picture RX display via 8 KiB aligned FATFS writes** (~200 B `.text`; verify `0x8202` vs `0x0202` in `1.27` FATFS first).
5. **P1 — Add order-preserving Repeater CSV merge/export to `ChannelBook` / `ID52 Studio`** (host-side first; native optional).
6. **P1/P2 — Port PLUS UX quality-of-life extras (`Screen Saver`, `<<Select from All Repeaters>>`, `MAIN (B)` key)** in Beta 7–9.

### Open Questions & Missing Inputs
- **USA (`A`) regional variant:** `52PLUSA111.dat` and `52A127.dat` were not present; USA Weather Channel audio interrupt fix (`1.11`) remains unverified on `A`-variant binaries.
- **`0x8202` FATFS open flag in `1.27`:** Confirm whether `1.27`'s internal FATFS task (`0xFFF7764C`) implements bit 15 (`0x8000`) before enabling `0x8202` in the Share Picture speedup (falling back to `0x0202` + `0x2000` chunked writes is unconditionally safe).
- **Exact `1.27` Memory Scope channel-stepper VA:** The PLUS `1.11` MR channel-step routine (`0xFFED6435`, mode `0x65`) and DR repeater-list range builder (`0xFFEF0307`) have direct structural counterparts in `1.27` that should be pinned with a dedicated Ghidra probe at Memory Scope implementation time.

---

## 7. Reproducible Analysis Commands & Tooling

All proprietary inputs stay outside Git (e.g., `work/input/`). To reproduce the full container inventory, component hashes, DSP byte diff, and UI/Settings/Quick Menu diffs locally:

```sh
python tools/compare_plus_firmware.py work/input work/decoded/plus-study
```

To reproduce the headless Ghidra RXv2 imports (pinned Ghidra 11.3.2 + `rx-proc-ghidra` v0.2.1; see [ghidra.md](../reverse-engineering/ghidra.md)):

```sh
for ver in 100 111 113; do
  "$GHIDRA_DIR/support/analyzeHeadless" "$WORK/projects" "id52-plus-$ver" \
    -import "$WORK/decoded/plus-study/plus-$ver/component1.bin" \
    -loader BinaryLoader -loader-baseAddr 0xffe08000 \
    -processor RX:BE:32:RXv2 -noanalysis
done
```

Key verified inspection addresses for independent re-verification:
- **Sub Band Mute:** `1.27` `0xFFEFAC60` (`0xFFE70D7B`), `PLUS 1.11` `0xFFF138A5`, `PLUS 1.13` `0xFFF138A5` (`0xFFEC0D3F`).
- **Memory Scope & Waterfall:** `1.27` `0xFFEB5000..0xFFEB6900` (`0xFFEB5CA5`, `0xFFEB1D0E`), `PLUS 1.11` `0xFFEC3C40..0xFFEC5A40` (`0xFFEC46E0`, `0xFFEC57E4`, `0xFFEC58AE`, `0xFFEC596F`, `0xFFF19887`).
- **Digital Repeater Set `ON (GW)`:** `1.27` `0xFFEDD54A`, `PLUS 1.11` `0xFFEF1ACC`.
- **Share Picture RX Display:** `1.27` `0xFFF36E23` / `0xFFF36F54`, `PLUS 1.00` `0xFFF69546` / `0xFFF69651` / `0xFFF69736`, `PLUS 1.11` `0xFFF6E690` / `0xFFF6E7CA` / `0xFFF6E8DF`.
- **Repeater-list Ordered Import:** `PLUS 1.11` `0xFFECD2DF`, `0xFFECC1E2`, `0xFFE84C73`, `0xFFE821F9`, `0xFFE82311`, `0xFFE8242F`, `0xFFEF77CC`.
- **PLUS `1.13` LCD Gamma Revision:** `PLUS 1.11` `0xFFF1F18B` vs `PLUS 1.13` `0xFFF1F178`.
