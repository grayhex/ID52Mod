# ID52Mod Resource Budget — Flash, SRAM, Stack & Redraw Cost (Official 1.27)

> **Scope:** Dedicated hardware resource accounting for original **Icom ID-52A / ID-52E (`1.27`)** native RXv2 builds (Beta 8.1, Bank `1.95`/`3.46`). Every figure below is computed deterministically during `build_beta4_native_overlay()` and enforced by automated ceiling checks in `src/id52mod/native_rx.py` and `tests/test_native_beta4.py`.

---

## 1. Internal Main CPU Flash (`component1.bin`, `0xFFE00000`–`0xFFFFFFFF`, 2 MiB)

| Region | Address Range | Capacity | Beta 5 Final (`1.89`/`3.40`) | Beta 8.0 (`1.94`/`3.45`) | Beta 8.1 (`1.95`/`3.46`) | Delta / Free Slack |
|---|---|---:|---:|---:|---:|---:|
| Stock firmware code & data | `0xFFE00000`–`0xFFF8FFFF` | 1,638,400 B | 30 hook sites / data ptrs | 46 hooks + 21 `MOV.L` | **46 hooks + 22 `MOV.L`** | 0 new hooks |
| Relocated Russian string pool | `0xFFF90000`–`0xFFF9FFFF` | 65,536 B | ~31 KiB | ~31 KiB | ~31 KiB | ~34 KiB free |
| **Native `.text` (RXv2 BE code)** | `0xFFFA0000`–`0xFFFA8FFF` | **36,864 B** (36 KiB slot) | 6,956 B (16 KiB slot) | 29,448 B (32 KiB) | **30,420 B** | **6,444 B free** inside `.text` slot |
| **Native `.rodata` (RLE4 assets + UI tables + I52F)** | `0xFFFA9000`–`0xFFFC897B` | shares 320 KiB window | 316,152 B | 153,752 B | **129,404 B** | **-186,748 B vs Beta 5** |
| — Static full-screen module `page_rles` | *(eliminated in Beta 6)* | — | ~117,000 B | 0 B | **0 B** | Procedural Font 3 |
| — Custom Main Menu Grid tiles (11..18) | `.rodata` | — | 87,344 B (1 raw tile) | 24,034 B (3 Nibble-RLE4) | **66,890 B** (8 Nibble-RLE4) | 8 top-level apps (2 full 3×3 pages) |
| — Scrollable List icons (18 MM + 8 ID52Mod) | `.rodata` | — | 38,262 B | 41,432 B (PackBits-16) | **19,920 B** (Nibble-RLE4) | **-21.5 KiB** saved despite +5 icons |
| — FM Radio retro artwork (Day + Night) | `.rodata` | — | ~66,000 B | 66,286 B (PackBits-16) | **19,886 B** (Nibble-RLE4) | **-46.4 KiB** saved |
| — Share Picture RX zero-fill buffer (`#63b`) | `.rodata` | — | 0 B | 8,192 B | **8,192 B** | 16× fewer FATFS `f_write` calls |
| — Frequency Packs `I52F v1` RU+MOW+MOS (`0xFFFC7548`) | `.rodata` | — | 0 B | 2,855 B | **2,855 B** (154 records) | Live RX + Native MR preload/import |
| **Total Native Window (`0x1A0000`–`0x1EFFFF`)** | `0xFFFA0000`–`0xFFFEFFFF` | **327,680 B (320 KiB)** | 325,368 B (99.3%) | 186,520 B (56.9%) | **166,268 B (50.7%)** | **161,412 B (157.6 KiB) FREE** |
| **Flash Reclaimed vs Beta 5 Final** | — | — | — | +138,848 B (+135.6 KiB) | **+159,100 B (+155.4 KiB)** | **+20.3 KiB vs Beta 8.0** |
| Untouched safety buffer above native limit | `0xFFFF0000`–`0xFFFFDFFF` | 57,344 B (56 KiB) | 100% `0xFF` | 100% `0xFF` | **100% `0xFF`** | Never written |
| **Resident Boot Block (FORBIDDEN)** | `0xFFFFE000`–`0xFFFFFFFF` | 8,192 B (8 KiB) | 100% stock | 100% stock | **100% stock** | Hard byte-exact safety abort |

**Automated Flash Guard:** `build_beta4_native_overlay()` raises `ValueError` if:
- `len(.text)` exceeds `MOD_FLASH_TEXT_SLOT` (`36,864 B`), OR
- `free_bytes` inside `0x1A0000..0x1EFFFF` drops below **`131,072 B` (`128 KiB`)**.

---

## 2. Internal Static SRAM (`0x0005F000`–`0x0006FFFF`, 68 KiB Verified Free Window)

Proven strictly above all `_INITSCT` (`0xfff7e75b` / `0xfff7e77c`) stock BSS sections (end `0x0005E7E9`) and strictly below the flasher / staging RAM region (`0x00070000`–`0x0007F000`). **Zero heap / dynamic allocation is used anywhere.**

| Allocation | Address Range | Size (bytes) | % of Window | Ownership & Purpose |
|---|---|---:|---:|---|
| Control & UI State Block | `0x0005F000`–`0x0005F07F` | **128 B** | 0.18% | Magic (`"ID52"`), Safe Mode flag, menu/list state, Battery Pro, S-Meter Pro per-VFO active/peak state, Scan Hold, `MOD_OFF_SWEEP_LOCK` (`+0x43`), `MOD_OFF_CFG_MEMSCOPE` (`+0x4E`), `MOD_OFF_MEMSCOPE_ACT` (`+0x4F`), RF Log cursors & 2-step Clear arm |
| **Unified Scan/Sweep Coordinator (Beta 7)** | `0x0005F080`–`0x0005F0FF` | **128 B** | 0.18% | Real MR Group Link preset (`All`/`Link 1..3`) + saved original 13 B masks (`A`/`B`), Temp Avoid count & tick, Scanner Pro scroll top, Volume overlay poll (`LAST_VOL`, `VOL_TMR`), Channel Browser cursor/group/filter, Frequency Editor 7-digit buffer & cursor, Tone panel state, Voice Player status, Memory Scope pan tracking |
| **SC-02 RF Event Log Ring** (`128 × 32 B`) | `0x0005F100`–`0x000600FF` | **4,096 B** | 5.88% | Circular bounded RF discovery log (`u32 freq_hz`, `u16 first_tick`, `u16 duration_ticks`, `u16 hit_count`, `u8 peak_smeter`, `u8 flags`, 20 B reserved) |
| **SC-06 + #62 Memory Scope Table (Beta 7)** | `0x00060100`–`0x000603FF` | **768 B** | 1.10% | `2 × (41 × 4 B)` MR/DR channel-slot tables (`328 B`) + `2 × (41 × 4 B)` DR cached frequencies (`328 B`) + `80 B` static `VA_DR_READ_REC` scratch (`0x00060390`, 0 extra stack!) + `32 B` pad |
| **Total Static SRAM Used** | `0x0005F000`–`0x000603FF` | **5,120 B** | **7.35%** | **0 B heap** |
| **Free Static SRAM Remaining** | `0x00060400`–`0x0006FFFF` | **64,512 B (63.0 KiB)** | **92.65%** | Available for Beta 8–9 (GPS groups, Monitor history, Favorites) |

**Automated SRAM Guard:** `build_beta4_native_overlay()` raises `ValueError` if free static SRAM drops below **`61,440 B` (`60 KiB`)**.

---

## 3. Worst-Case Stack Frame Depth per Hook

Every native hook uses strictly bounded static stack frames (no recursion, no variable-length stack arrays). Worst-case ceiling is **`128 B`** per hook call chain.

| Hook / Entry Point | Saved Regs + Local Frame | Max Stack Depth (bytes) | Notes |
|---|---:|---:|---|
| `fn_boot_init` | 0 | **0 B** | Tail-branches (`BRA.A`) to stock pre-RTOS init |
| `fn_mm_right_key` | 0 | **0 B** | Tail-branches to `0xFFE9F661` (`[ENT]`) or `0xFFE9F713` |
| `fn_qm_exec` | LR + 1 call | **8 B** | Calls `VA_PUSH_SCREEN` / `VA_QM_CLOSE` / `VA_REQ_REDRAW` |
| `fn_smeter_pro_draw` | `R6` + 8 B args + `fn_smeter_update_peak` (`R6..R9`) | **32 B** | Called during active RX S-meter draw |
| `fn_smeter_pro_clear` + `fn_rflog_on_rx` | LR + `R6..R11` (24 B) + leaf getter calls | **40 B** | Unconditional S-meter cycle hook; 0 SD I/O |
| `fn_battery_pro_status` | `0x18` B local + `fn_fmt_dv` / `VA_DRAW_TEXT` | **40 B** | Runs inside stock status-bar task |
| `fn_draw_mod_page` | `R6..R10` (20 B) + `fn_draw_str_entry` (`0x14` B) | **48 B** | Procedural Font 3 pages 1..4 & 9 (`D-STAR & SD`) |
| `fn_draw_scan_live` | `R6..R12` (28 B) + `0x28` B local + `0x14` B digits args | **88 B** | **Worst-case native frame** (`88 B <= 128 B` ceiling); live freq (`VA_DRAW_FREQ_DIGITS`) + live hardware S-meter (`0x0004BD81`) |
| `fn_draw_scan_rows` | `R6..R13` (32 B) + `0x1C` B local | **64 B** | Scrollable 10-action state-aware list (`Start/Stop`, `Range`, `Hold/Resume`, `Temp Skip`, `Save Ch`, `RF Log`, `Channels`, `Freq Edit`, `Tone/SQL`, `Replay`) |
| `fn_draw_rflog_page` | `0x34` B row buffer + `fn_rflog_get_idx` (`R6..R10`) + `fn_fmt_freq_ascii` | **80 B** | ASCII-converted freq + exact opmode tags |
| `fn_quick_save_channel` | `R6..R9` (16 B) | **16 B** | Stock `0xFFEA19C7` -> `0xFFEA11E8` -> `0xFFEA0FAA` -> `0xD3` |
| `fn_sub_mute_fix` (`#61`) | `R6..R8` (12 B) | **12 B** | Reuses stock `0xFFEFACB9`/`0xFFEFACCE` commit tails |
| `fn_dstar_ongw` (`#63a`) | `8 B` stack copy + `VA_MEMCMP` | **12 B** | D-STAR RX `RPT2[7]='G'` auto-set |
| `fn_rxpic_zerofill` (`#63b`) | `R6..R9` (16 B) | **16 B** | `8 KiB` FATFS zero-fill loop (`132` / `19` / `113` calls) |
| `fn_scan_resume_timer_hook` / `fn_scan_pause_timer_hook` | 0 | **0 B** | Zero-mutation virtual HOLD (`6`/`10`) on `0xFFE9BA3E`/`0xFFE9BA4B` |
| `fn_scope_sweep_lock` (`0xFFEB59A0`) | 0 | **0 B** | Tracks real `MOD_OFF_SWEEP_LOCK` bit0/bit1 across Band/Memory Scope sweeps |
| `fn_memscope_on_tune` (`0xFFEB6164`) | `R6..R13` (32 B) + `0x10` B local + `fn_b7_shift_bars_wf` | **64 B** | Builds 31/41-bin centered MR/DR window, pans RSSI bars + shared waterfall (`0xFFEB5A8C`) |
| `fn_memscope_get_freq` / `fn_memscope_bin_valid` | 0 | **0 B** | O(1) MR/DR table lookup (`0xFFEB5BFF`, `0xFFEB5FAB`); Band-B AM/WFM gated via `0xFFEB1D0E` |
| `fn_memscope_get_mod` (`0xFFEFC84C`) | `R6` (4 B) | **4 B** | Returns per-bin MR modulation (`0xFFE98DD3`) for Band Scope demodulation |
| `fn_draw_channel_browser` (`UX-05`) | `R6..R12` + `0x34` B row buffer | **80 B** | 7-row scrollable MR browser + `[ENT]` stock MR tune (`0xFFE98D28`/`0xFFE98CD2`/`0xFFEB1E2C`) |
| `fn_draw_freq_editor` (`UX-06`) | `R6..R11` + `0x28` B local | **64 B** | 7-digit cursor editor, `0xFFE6D673` range check, `[ENT]` Apply / zero-mutation `[CLR]` Cancel |
| `fn_draw_tone_panel` (`UX-07`) | `R6..R12` + `0x2C` B local | **72 B** | Read-only RX Tone/CTCSS/DTCS/SQL inspection (`0xFFE988D0`/`0xFFE98F14`/`0xFFE70B65`; TX 100% stock) |
| `fn_mm_dial` (`0xFFEB281A`, Hook #43) | `R6..R12` + `0x18` B local | **52 B** | Ready VFO/MR start tuning (Band B A-only MR filtered), active scan direction flip (`0xFFE9B141`), Hold lock, Freq Packs browse |
| `fn_scope_edge_force` (`0xFFF0B6B8`, Hook #44) | 0 (tail `BRA.A`) | **0 B** | Forces Center-mode edge labels (`MGG-CC`/`DR XXX`/`---`) when Memory Scope active; 100% stock in VFO/Safe Mode |
| `fn_phys_vol_hook` (`0xFFEB33AC`, Hook #45) | `R6..R7` + leaf call | **16 B** | Arms transient VOL overlay via live `0xFFE8BBA2` & repaints Screen `0x001` on physical VOL knob turns; 100% Safe Mode bypass |
| `fn_ui_pump_tick` (`0xFFE8A510`, Hook #46) | `R6..R7` + leaf call | **16 B** | Unified ~4 Hz timebase from `[0x0004BA19]` (sole `MOD_OFF_SCAN_TICK` writer, VOL expiry, `SWP` cue, live refresh); 100% Safe Mode bypass |
| `fn_b7_pack_validate` / `tune_cur` / `tick` | `R6..R13` + CRC / VFO tune | **36 B** | Runtime `I52F v1` CRC-32 validator, stock VFO live RX tune, 4 Hz Pack Group Scan pump |
| `fn_draw_freq_packs` (Subpage 13) | `R6..R12` + `0x34` B local | **80 B** | Frequency Packs Stage 0 (Region/Group) & Stage 1 (Live RX listener + 14-seg S-meter + Pack Scan) |
| `fn_b8_live_tick` | `R6..R7` | **16 B** | 4 Hz live signature check for UX-10 Monitor & UX-11 RX Diagnostics (`0 px` idle redraw) |
| `fn_draw_monitor` (Subpage 14) | `R6..R13` + `0x34` B local | **80 B** | UX-10 Dual-VFO Monitor (Band A & B cards, 14-seg S-meter + Peak Hold, RF Log summary) |
| `fn_draw_rx_diag` (Subpage 15) | `R6..R12` + `0x30` B local | **72 B** | UX-11 Read-Only RX Diagnostics (MAIN/SQL/Scan/Scope/GPS fix/SD/REC/Battery) |

---

## 4. Per-Frame Redraw Cost & RX Timing Isolation

All live background hooks use lossless change signatures so **idle ticks incur zero LCD framebuffer writes and zero `VA_DRAW_TEXT` calls**.

| Screen / Hook | Idle Tick Cost | Active Delta Cost | Full Paint Cost | RX / Scan Blocking Risk |
|---|---:|---:|---:|---|
| Status Bar (`fn_battery_pro_status`) | **0 px** (0 draws) | `46 × 17` (`782 px`, 1 `VA_DRAW_TEXT`) | `782 px` | None (cadence Live / 10s / 1m) |
| S-Meter Peak + SC-02 Log (`fn_smeter_pro_clear`/`draw`) | **0 px** (when idle) | `<= 8 × 12` (`96 px`) peak bar + `<= 128`-slot RAM scan (`< 25 µs` @ 96 MHz) | `96 px` | **Zero blocking SD I/O** (`blocking_sd_io_during_rx = false`) |
| Main Menu List (`fn_draw_mm_list`) | **0 px** (`MM_DRAWN` sig) | Full list on cursor move | `320 × 280` (`89,600 px`, 6 RLE 28×28 icons) | Menu screen only |
| UX-01 Dedicated Scan Screen (`fn_draw_scan_live`) | **0 px** (`SCAN_SIG` sig) | 4 `VA_DRAW_TEXT` + 14-seg bar (`2,856 px`) | `320 × 280` (`89,600 px`) | Strictly read-only getters (`0xFFE98A2B`, `0xFFE70B53`) |
| UX-04 RF Discovery (`fn_draw_rflog_page`) | **0 px** (on-demand redraw) | Event-driven on key press | `320 × 280` (up to 8 `VA_DRAW_TEXT` calls) | Zero mutation of RX state |
| Retro FM Radio Mode (`fn_draw_fm_radio`) | **0 px** (snapshot diff) | Dial (`320 × 46` RLE) + 5×24 needle + freq on tune | `320 × 280` | FM Radio Mode only (`0xFFF1CD23`) |
