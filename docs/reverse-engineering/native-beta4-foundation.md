# Beta 4 / 4.5 Native RX Foundation — Safe Mode `[SQL]`, Band Scope Fix, FM Radio UI & Menu-11

**Target:** Original **Icom ID-52A / ID-52E** (not PLUS), official release **`1.27`** ONLY (`52E127.dat`, SHA-256 `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce`).  
**Scope:** Strictly non-RF, non-TX, non-calibration, non-boot-block native Renesas RXv2 Big-Endian UI/system hooks (`src/id52mod/native_rx.py`). Official `1.26` remains supported for UI-only builds (`tools/id52_pack_beta.py` without `--native-beta4`).
**Hardware milestone (2026-12-07):** Beta 4 (`52E127B4.dat`) booted cleanly on physical original ID-52A/E hardware and executed native RXv2 code (`ID52Mod` / `Мод` 11th Main Menu tile & Native Apps Hub stub screen). Beta 4.5 (`52E12745.dat`) incorporates all owner hardware feedback from Beta 4.

---

## 1. Linker-Proven Free SRAM & Erased Flash Allocation (1.27)

### Internal SRAM control block (`0x0005F000..0x0005F01F`, 32 bytes)

Full `_INITSCT` (`0xffe51f00..0xffe51f4c`) and BSS/data descriptor table verification (`0xfff7e75b`, `0xfff7e77c`) on official `52E127.dat` (`component1.bin`, SHA-256 `...`) proves:

- `0xfff7e75b` clears BSS ranges `0x0000b8d0..0x000514e7` (internal SRAM, including 320×280 RGB565BE framebuffer at `0x0000b8dc..0x000374dc`) and external PSRAM `0x07000000..0x071fffff`.
- `0xfff7e77c` copies initialized `.data` from flash into `0x000514e8..0x0005e7e8`.
- Flash update staging / RAM flasher buffers begin at `0x00070000`.
- Exhaustive literal-operand scan across the entire 2 MiB `component1.bin` confirms **0 references** to `0x0005F000..0x0005F0FF`.

| Offset | Address | Size | Field | Semantics |
|---|---|---|---|---|
| `+0x00` | `0x0005F000` | 4 B | `magic` | `0x49443532` (`"ID52"`), written by `fn_boot_init` |
| `+0x04` | `0x0005F004` | 1 B | `safe_mode` | `0` = Normal Mode; `1` = Safe Mode (latched for entire power session; every hook bypasses to 100% stock code) |
| `+0x05` | `0x0005F005` | 1 B | `stub_open` | `0` = Main Menu; `2` = Native Stub open & needs initial draw; `1` = Native Stub open & drawn |
| `+0x06` | `0x0005F006` | 1 B | `boot_window` | `1` = armed during boot until first non-zero key event; `0` = closed |
| `+0x07` | `0x0005F007` | 1 B | `boot_key` | First non-zero key code observed at `0x0004BD69` (diagnostic) |
| `+0x08` | `0x0005F008` | 1 B | `flags` | `1` = native hooks active; `0` = bypassed in Safe Mode |
| `+0x09` | `0x0005F009` | 1 B | `need_mm_redraw` | `1` = force `full_redraw = 1` (`R1 = 1` & `0x4[SP] = 1`) on next `draw_main_menu` after closing stub |

### Main Flash (`component1.bin`, base `0xFFE00000`)

- `0x18FE00..0x18FE2F`: Existing isolated `English / Russian` Display & System Language option table.
- `0x190000..0x19FFFF`: Existing relocated Russian UI string pool (`34.2 KiB`).
- `0x1A0000..0x1A0FFF` (`0xFFFA0000..0xFFFA0FFF`): Beta 4.5 native RXv2 `.text` (`1,892 bytes` used, stored **32-bit word-swapped** to match RXv2 Big-Endian instruction fetch).
- `0x1A1000..0x1E6777` (`0xFFFA1000..0xFFFE6777`, limit `0x1F0000`): Beta 4.5 `.rodata` + 11-entry Main Menu child table + 44-byte `NAV_TABLE_11` + Tile 11 RGB565BE (`106×55` × 4 + `106×24` × 8) + 4 PackBits-16 RLE-RGB565 `320×280` Native Stub Screens + 2 PackBits-16 RLE-RGB565 `216×116` Vintage FM Radio illustrations + 4 PackBits-16 RLE `104×22` `FM RADIO`/`FM РАДИО` pill badges (`284,536 bytes`, stored **raw big-endian** — data fetch is NOT word-swapped; `38 KiB` free below `0x1F0000`, `96 KiB` below boot block `0x1FE000`).
- `0x1FE000..0x1FFFFF` (`0xFFFFE000..0xFFFFFFFF`): Resident 8 KiB boot block — **strictly untouched** (enforced by hard invariant in `native_rx.py` and `beta_firmware.py`).

---

## 2. Boot Safe Mode Kill-Switch (`[SQL]` = `key_code 0x01`, `0x0004BE1E` bit 0)

Why `[SQL]` (Beta 4.5 correction after hardware key-matrix audit):
- Full 7×8 key-matrix trace (`0xFFE034BA` & `0xFFEAF95D`) proved `0x01..0x0D` (`0x0..0x4[0x0004BE1E]`) are the 13 physical on-radio keys, while `0x0E..0x11` (`0x5[0x0004BE1E]`) belong to the external HM-75LS speaker-microphone (`[A]`, `[B]`, `[△]`, `[▽]`). Beta 4 checked `0x0E` by mistake.
- Owner selected the dedicated physical side **`[SQL]`** key (`0x0004BE1E` bit 0, `key_code = 0x01`) for Safe Mode, with dual trigger support:
  1. **Held during power-on (`fn_key_boot_sql` at `0xFFEAFD96`):** once the key matrix finishes init (`*(uint8_t*)0x0004BE28 & 0x80`), if `*(uint8_t*)0x0004BE1E & 0x01` (`[SQL]` currently held), latches `safe_mode = 1`, `flags = 0`, `boot_window = 0` immediately.
  2. **Pressed as first key after boot (`fn_key_safemode` at `0xFFEB0051`):** if `boot_window == 1` and first non-zero key in `0x0004BD69` is `0x01` (`[SQL]`), latches `safe_mode = 1`, `flags = 0`, `boot_window = 0`.
  3. Any other first key closes `boot_window = 0` while leaving `safe_mode = 0`, so normal `[SQL]` usage afterward never triggers Safe Mode.
- Every native hook checks `*(uint8_t*)0x0005F004` (`safe_mode`) first; in Safe Mode, the radio runs 100% pure stock logic (10-item Main Menu, stock Band Scope, stock FM Radio UI), ensuring `MENU -> SET -> SD Card -> Firmware Update` is always reachable.

---

## 3. Daylight Band Scope Backdrop, Edge-Freq Overlap Fix & Redesigned FM Radio UI

1. **Daylight light waterfall backdrop (`0xFFF0B8CB`):** `fn_waterfall_hook` replaces stock hardcoded black `#0x30` with Theme Canvas word `2` (`#FFFFFF` Daylight / `#000000` Night) and syncs `wf_bank R8 = 1 - (*(uint8_t*)0x00FFA7C3 & 1)` while preserving the `CMP #0, R15` Z-flag.
2. **Band Scope edge-frequency overlap fix (`0xFFF0B718` & `0xFFF0B770`):** On real Beta 4 hardware in Dual Watch + No-Waterfall Scope, spectrum bars bled through `434.093` and `434.281` because stock `0xFFF0B6B8` passed `0x4[SP] = R10 = 1` (`transparent_bg = 1`) to `0xFFF121D7`. `fn_scope_edge_bg` sets `0x4[SP] = 0` (opaque paper pill matching Ramp 0 / Ramp 33) in Normal Mode and restores `R10 = 1` in Safe Mode.
3. **Redesigned full-canvas FM Radio UI (`0xFFF14B34`, `fn_draw_fm_radio`):**
   - Preserves the stock top status bar (`Y = 0..23`) untouched and clears `(0, 24, 319, 279)` with Theme Canvas word `2` (`#FFFFFF` Day / `#000000` Night), removing bottom date/clock clutter.
   - Blits a rounded `104×22` `FM РАДИО` / `FM RADIO` pill at `(14, 27)`, draws top-right `ATT` (`Font 3`, Ramp 0) when `0x95A & 0x10`, and blits the centered `216×116` vintage tabletop radio illustration at `(52, 52)` via `fn_rle_blit_rect`.
   - Renders compact centered frequency (`size=3` `24×31` Inter numerals via `0xFFF2DB76` + `0xFFF127B8`, trimming trailing `.X0` zero & leading space, plus `Font 4` `"MHz"`).
   - Renders a live 12-bar ascending stepped signal-level meter (`Y = 224..249`, heights `4..26 px`, Daylight `#0c4a52`/`#d6e6e4`, Night `#f5a623`/`#2e2517`) driven from `*(uint8_t*)(0x00FF8000 + 0x95C)`.
   - Automatically yields `(14, 202, 305, 255)` to stock `0xFFF14A2F` volume overlay whenever `0x95D & 0x80 != 0` and repaints the stepped meter when volume closes; self-heals if the underlying operating screen overwrites canvas sentinel pixels `(160, 270)` or `(160, 26)`.
4. **Font 0 (`34 px` gray2) Inter Cyrillic & 145 `{ptr, u8_len}` Russian Descriptor Length Fix:**
   - Added 160 baseline-locked Inter-SemiBold ASCII + Russian glyphs to Font 0 (`34 px` gray2) in `examples/night-amber/typography.py`, eliminating the jagged stock Cyrillic `ч` in Power OFF, Charging, and large dialog headings.
   - Extended `StringPointerTarget` (`src/id52mod/ui_labels.py`) and `examples/night-amber/ru_localization.py` to update the adjacent `u8` byte-length field on all 145 verified `{ptr, jp_len, 0, 0, 0}` descriptors (`0x3a2f8` `'Выключение...'` `13->23`, `0x3a598` `'Зарядка'` `6->14`, `0x3d158` `'FM радио'` `8->13`, etc.), eliminating silent mid-word truncation across Power OFF, Charging, FM Radio, GPS, Lock, Clone, Bluetooth, and Voice screens.

---

## 4. All 19 Verified 1.27 Hook Sites

| # | Hook Name | Virtual Address | Stock Logical Bytes | Mode | Target Handler (`0xFFFA0000+`) | Purpose |
|---|---|---|---|---|---|---|
| 1 | `boot_init` | `0xFFE00457` | `05 59 6f 0b` | `BSR.A` | `fn_boot_init` | Initialize `0x0005F000` RAM control block before RTOS start |
| 2 | `key_boot_sql` | `0xFFEAFD96` | `fb e2 28 be 04 00` | `BSR.A` | `fn_key_boot_sql` | Latch `safe_mode = 1` if physical `[SQL]` (`0x0004BE1E` bit 0) is held at boot |
| 3 | `key_safemode` | `0xFFEB0051` | `fb 62 69 bd 04 00` | `BSR.A` | `fn_key_safemode` | Latch `safe_mode = 1` if first boot key is `[SQL]` (`key_code 0x01`) |
| 4 | `scope_edge_left` | `0xFFF0B718` | `c7 0a 04 3d 06 00` | `BSR.A` | `fn_scope_edge_bg` | Draw Band Scope left edge freq with opaque paper pill (`0x4[SP]=0`) |
| 5 | `scope_edge_right` | `0xFFF0B770` | `c7 0a 04 3d 06 00` | `BSR.A` | `fn_scope_edge_bg` | Draw Band Scope right edge freq with opaque paper pill (`0x4[SP]=0`) |
| 6 | `draw_fm_radio` | `0xFFF14B34` | `6e 6c 71 16 00` | `BRA.A` | `fn_draw_fm_radio` | Redesigned full-canvas vintage FM Radio UI (Safe Mode jumps to stock `0xFFF14B39`) |
| 7 | `waterfall_daylight` | `0xFFF0B8CB` | `61 01 ef 46 ... 75 41 30` (17 B) | `BSR.A` | `fn_waterfall_hook` | Use Theme Canvas word `2` + theme-synced waterfall bank (`Z` preserved) |
| 8 | `mm_list_count` | `0xFFE767B6` | `fb 22 38 fd e1 ff fe c2 1c` | `BSR.A` | `fn_mm_count` | Return `11` Main Menu entries when `menu_idx == 0` |
| 9 | `mm_list_ptr` | `0xFFE76A46` | `63 c1 4b 21 a8 19` | `BSR.A` | `fn_mm_ptr` | Return 11-entry Main Menu child array (`0x03 0x01 0xFF` at index 10) |
| 10 | `mm_save_ptr` | `0xFFE766A7` | `4b 12 a8 29` | `BSR.A` | `fn_mm_save_ptr` | Mirror 11-entry child array in selection-save helper (`R15` preserved) |
| 11 | `mm_slot_count` | `0xFFE7898F` | `66 af 60 11` | `BSR.A` | `fn_mm_slot_count` | Set slot cap `R15 = 11` in `populate_main_menu_slots` |
| 12 | `mm_leaf_icon` | `0xFFE789F4` | `75 17 14 4b 37 62 c7` | `BSR.A` | `fn_mm_leaf_icon` | Map leaf `0x01FF` -> icon ID `11` (`0x0B`) |
| 13 | `mm_dir_nav` | `0xFFE9F713` | `7e a6 ef 16` | `BRA.A` | `fn_mm_nav` | 4×11 table-driven Main Menu navigation + freeze arrows while stub open |
| 14 | `mm_chk_enabled` | `0xFFE778A5` | `5b 1e 61 0e` | `BRA.A` | `fn_mm_chk` | Mark leaf `0x01FF` always enabled (`0xFFE778E4`) |
| 15 | `mm_ent_dispatch` | `0xFFE77992` | `fb f2 30 09 e2 ff` | `BRA.A` | `fn_mm_ent` | `[ENT]` on leaf `0x01FF` toggles `stub_open` (`0 <-> 2`) + redraw |
| 16 | `screen_pop_back` | `0xFFEC6A87` | `fb 62 d4 bb 03 00` | `BRA.A` | `fn_mm_back` | `[CLR]` closes stub & forces Main Menu redraw without popping menu |
| 17 | `close_menus_clear` | `0xFFEC6C30` | `fb 62 d4 bb 03 00` | `BSR.A` | `fn_mm_close_clear` | Clear `stub_open` & `need_mm_redraw` on `[MENU]` close-all |
| 18 | `draw_mm_stub` | `0xFFF2E0A0` | `fb d2 a8 59 e1 ff` | `BRA.A` | `fn_draw_stub_check` | Decode PackBits-16 RLE-RGB565 stub screen to `0x0000B8DC` + force repaint on exit |
| 19 | `draw_mm_tile11` | `0xFFF2E162` | `ec 6f cf e7 ec 02` | `BRA.A` | `fn_draw_tile11` | Blit glossy 3D Tile 11 (`106×55` icon + `106×24` EN/RU label) via `0xFFF1023D` |

---

## 5. Verification Evidence (Beta 4.5)

1. **Isolated RXv2 Instruction Execution (`tests/test_native_beta4.py` — 10/10 PASS):**
   - Executes every assembled handler in `RxCpu`: `fn_boot_init`, `fn_key_boot_sql` (`0x0004BE1E` bit 0) & `fn_key_safemode` (`KEY_CODE_SQL = 0x01`), `fn_scope_edge_bg` (both hook VAs, Normal opaque vs Safe Mode transparent), `fn_waterfall_hook`, `fn_mm_*`, `fn_draw_stub_check`, `fn_draw_tile11`, and `fn_draw_fm_radio` (full Daylight/Night draw, trimmed `101.2 MHz`, `ATT`, 12-bar stepped meter pixel values, zero-draw idle tick, volume overlay yield, and Safe Mode stock jump).
2. **Independent Headless Ghidra 11.3.2 Disassembly (`RX:BE:32:RXv2`):**
   - Imported unpacked `work/beta/unpacked_b45/component1.bin` into Ghidra 11.3.2 + `rx-proc-ghidra` and disassembled all 19 hook sites and all 664 instructions in `0xFFFA0000..0xFFFA0764`: **0 invalid opcodes, 0 misaligned branches, 0 wrong targets** (only unreachable post-`BRA.A` / inter-function `align(4)` `0x03` NOP padding).
3. **Radio-Exact Firmware Update & Rollback Simulation (`tools/id52_pack_beta.py` + `tools/id52_unpack.py`):**
   - Built `work/beta/52E12745.dat` (Bank 0 `1.85` / Bank 1 `3.36`, SHA-256 `3c7935258432536c879062b6e8eac12dd51c134cf84812c29dbeb9897662d078`, 3,838 UI edits + 19 native hooks).
   - Verified `Stock 1.27 -> Beta 4.5`, direct `Beta 4 -> Beta 4.5` (identical resulting flash bit-for-bit; only 6 ExtROM sectors delta-programmed), and `Beta 4.5 -> Stock 1.27` bit-for-bit rollback with `boot_block_untouched: true`, `components_2_3_stored_blocks_verbatim: true`, and `post_boot_version_audit.passed: true`.
   - Verified official `1.26` UI-only build (`52E12645_uionly.dat`) still passes 100% with all 3,838 UI edits.
4. **Hardware status:** Beta 4 native RX execution & Menu-11 stub **confirmed on physical ID-52A/E hardware (2026-12-07)**; **Beta 4.5 `[SQL]` Safe Mode & 145 unclipped Russian strings confirmed on physical ID-52A/E hardware (2026-12-07)**.

## Beta 4.9 Native Upgrades (20 Hooks · `0xFFFA0000..0xFFFD7853` · 3,172 B `.text`)

1. **Working Native Battery Pro (Hook #20 `battery_pro_status` at `0xFFF168C7` + Live Hub in `fn_draw_stub_check`):**
   - Calls verified stock factory-calibrated Sub-CPU SPI telemetry (`0xFFEC793B` `get_live_battery_adc()` -> `0xFFEC8865` `adc_to_decivolts()`, `0xFFEC89E5` `is_charging()`, `0xFFEC8894` `get_power_source()`).
   - Tracks live voltage, session Min/Max, and last-drawn sentinels in verified unused SRAM (`0x0005F010..0x0005F014`).
   - Draws live `"8.2V "` / `"13.8V"` in the top status bar (`(40, 3, 86, 20)`, Font 2, Ramp 3, opaque) whenever USB-COM (`0x1[R7] & 1`) is inactive, and powers the live **Battery Pro Dashboard** inside the 11th Main Menu (`ID52Mod` / `Мод`) with live voltage (`Font 4`), 10-segment voltage bar, session `Min / Max`, and power source (`LI-ION` / `EXT DC` / `CHARGING`).
2. **Target Retro Analog FM Radio UI (`0xFFF14B34` -> `fn_draw_fm_radio`):**
   - Fixed Beta 4.5 `R2`/`R4` argument swap in `VA_DRAW_FREQ_DIGITS` (`0xFFF127B8`: `R2 = cnt (4..6)`, `R4 = freq_font_id = 3`).
   - Renders `FM РАДИО` / `FM RADIO` pill, golden-ebony vintage radio (`196×92`), `◄ 101.2 MHz ►`, and dark obsidian lower console (`Y = 186..279`, `#191611`) with an `88–108 MHz` analog scale + live moving amber needle (`nx = 35 + (((clamp(freq_khz / 100, 880, 1080) - 880) * 5) >> 2)`), 4-bar signal icon, 10 warm-amber signal blocks, and `FM`/`ATT` pill (yielding cleanly to stock volume bar).
3. **Mode-Aware Band Scope Edge Frequencies (`fn_scope_edge_bg` at `0xFFF0B718` & `0xFFF0B770`):**
   - Checks `R7 == 0x21` (Single-Band Waterfall caller `0xFFF0C22E`) to restore stock transparent edge-frequency background over the waterfall, while preserving opaque paper pills strictly in No-Waterfall / Dual-Watch mode (`R7 == 0x00`).
4. **Independent Headless Ghidra 11.3.2 (`RX:BE:32:RXv2`) Verification:**
   - All **20 hook sites** and **1,094 assembled instructions** decoded cleanly with **0 bad opcodes** (all 54 unreached bytes verified as `0x03` NOP alignment padding).
   - **Beta 4.9 (`52E12749.dat`, Bank `1.86`/`3.37`, SHA-256 `fffb1ee615716c93461c5e7f350e2e2f50d704b27f2a18768a7a525ebc887c40`)** passed physical owner hardware testing (live `8.0V` Battery Pro and unclipped `102.5 MHz` FM Radio confirmed).
   - **Beta 5 Final (`52E12750.dat`, Bank `1.89`/`3.40`, SHA-256 `353fbbc4223006ddafc6a697f14f6f75e6581b4d72f1656f3952c758eb4d005e`)** expanded the overlay to **29 hook sites + 17 verified MR/MW Russian `MOV.L` patches** (`6,956 B` `.text` at `0x1A0000`, `316,152 B` `.rodata` at `0x1A2400..0x1EF6F8` inside `0x1A0000..0x1F0000`, SRAM control block `0x0005F000..0x0005F03F` — zero EEPROM footprint):
     - Added procedural **Scrollable 11-item Main Menu List** (`fn_draw_mm_list`, 6 visible rows × 39 px + `28×28` icons + scrollbar, toggleable List/Grid via `MOD_OFF_CFG_MM_LIST`) and scalable **9-item ID52Mod Essentials List** (`fn_draw_ess_list`, 6 visible rows × 36 px + `24×24` icons + inline 1-tap toggles for Theme, Main Menu Style, and Quick Theme) + **Radio Profiles** (`sub_page == 5`, 4 non-TX presets) + **About & Safe Mode** (`sub_page == 6`) + **S-Meter Pro** dual-VFO peak-hold (`0xFFF1B718`/`0xFFF1B738`), lossless 16-bit live key (`MOD_OFF_SM_LIVE_SIG = 0x28`), and session RX Hit Counter (`MOD_OFF_SM_RX_HITS = 0x2C`).
     - Added 1-tap **`[QUICK]` Menu Daylight/Night Theme Switch** (`MOD_QM_THEME_ID = 0x01FE` prepended to `QM[1]` VFO/MR & `QM[2]` DR via hooks `0xFFE945E5`, `0xFFE947A8`, `0xFFE92BD3`, `0xFFF2A0D3`), flipping `VA_RAM_BG_COLOR` (`0x0003D686 ^= 1`) + `VA_QM_CLOSE` + `VA_REQ_REDRAW` (hidden in `[SQL]` Safe Mode or when `CFG_QM_THEME == 0`).
     - Added **Unified Language** hooks (`0xFFE7606D` `fn_lang_hide_disp` hiding redundant `Display Language` `0xd1`, `0xFFE7738A` `fn_lang_eff_sync` returning & syncing `0x0003D684` -> `0x0003D683`), **Clean English ABC Channel Name Editor** hook (`0xFFEA36CA` `fn_editor_force_en` returning `0` so the editor opens in `ABC/abc/123/!"#` with zero Kanji/Kana), and **17 MR/MW Russian `MOV.L` code-string redirects**.
     - Hardware-verified **FM Radio Mode** retro UI at **`0xFFF1CD23`** inside `0xFFF1CC79` (`0x10[0x00FF8000] == 3`, `0x274 == 0`, `0xFFF14B34` `FM Radio ON` 100% stock) with light Daylight console (`0xEF9E`), dark Night console (`0x18A2`), and exact-1 Hz interactive red moving needle (`DIVU #100000`).
     - Verified via `RxCpu` (13/13 tests in `tests/test_native_beta4.py`), independent headless **Ghidra 11.3.2 (`RX:BE:32:RXv2`)** (**29/29 hooks**, **2,549 instructions**, **0 bad bytes**), **Node.js JS BYOF bit-exact parity** (`530,464 B` `.id52patch`), direct `1.88/3.39 -> 1.89/3.40` upgrade & stock `1.27` bit-exact rollback simulation, and full **180/180** `unittest` suite.
