# Beta 4 Native RX Foundation — Memory Map, Safe Mode Kill-Switch, Daylight Scope & 11th Main Menu Item

**Target:** Original **Icom ID-52A / ID-52E** (not PLUS), official release **`1.27`** ONLY (`52E127.dat`, SHA-256 `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce`).  
**Scope:** Strictly non-RF, non-TX, non-calibration, non-boot-block native Renesas RXv2 Big-Endian UI/system hooks (`src/id52mod/native_rx.py`). Official `1.26` remains supported for UI-only builds (`tools/id52_pack_beta.py` without `--native-beta4`).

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
- `0x1A0000..0x1A0FFF` (`0xFFFA0000..0xFFFA0FFF`): Beta 4 native RXv2 `.text` (`900 bytes` used, stored **32-bit word-swapped** to match RXv2 Big-Endian instruction fetch).
- `0x1A1000..0x1DCC23` (`0xFFFA1000..0xFFFDCC23`): Beta 4 `.rodata` + 11-entry Main Menu child table + 44-byte `NAV_TABLE_11` + Tile 11 RGB565BE (`106×55` × 4 + `106×24` × 8) + 4 PackBits-16 RLE-RGB565 full-screen `320×280` Native Stub Screens (`244,772 bytes`, stored **raw big-endian** — data fetch is NOT word-swapped).
- `0x1FE000..0x1FFFFF` (`0xFFFFE000..0xFFFFFFFF`): Resident 8 KiB boot block — **strictly untouched** (enforced by hard invariant in `native_rx.py` and `beta_firmware.py`).

---

## 2. Boot Safe Mode Kill-Switch (`[BACK]` = `key_code 0x0E`)

Why `[BACK]` instead of `[PWR]`:
- Disassembly of `0xFFEB7BF5` shows normal boot already requires holding `[PWR]` (`0x0008C043` bit 1) for ~1 s, and holding it longer triggers power-off (`0xFFEAD53A`).
- Disassembly of key dispatch table `0xFFE034F2 -> index 24 -> 0xFFE75732` proves `[BACK]` delivers key code `0x0E` into `0x0004BD69` (`VA_RAM_KEY_CODE`) and is completely inert on the operating screen.

Mechanism:
1. On cold boot (`0xFFE00457`), `fn_boot_init` initializes `0x0005F000` with `safe_mode = 0`, `boot_window = 1` and jumps to stock pre-RTOS init `0xFFEB73B0`.
2. In the master key dispatcher (`0xFFEB0051`), `fn_key_safemode` observes the first non-zero key code written to `0x0004BD69`:
   - If `key_code == 0x0E` (`[BACK]`): latches `safe_mode = 1`, `flags = 0`, closes `boot_window = 0`.
   - If any other key is pressed first: keeps `safe_mode = 0`, closes `boot_window = 0` so normal `[BACK]` usage later never triggers Safe Mode.
3. Every native hook checks `*(uint8_t*)0x0005F004` (`safe_mode`) before altering any stock behavior. In Safe Mode, the radio runs 100% pure stock logic (10-item Main Menu, stock Band Scope draw, stock key/navigation paths), ensuring `MENU -> SET -> SD Card -> Firmware Update` is always reachable.

---

## 3. Daylight Light Band Scope Backdrop Fix (`0xFFF0B8CB`)

Three independent root causes made the Beta 3 Daylight (`White`) Band Scope appear dark:
1. **`draw_waterfall` (`0xFFF0B8D9`):** Stock code unconditionally loaded `MOV.L #0x30, R1` (palette word 48 = pure black `#000000`) to clear the waterfall background and bar gaps. `fn_waterfall_hook` replaces `#0x30` with `#0x02` (Theme Canvas: `#FFFFFF` Daylight / `#000000` Night) and synchronizes `wf_bank R8 = 1 - (*(uint8_t*)0x00FFA7C3 & 1)` (Daylight -> light Bank 1, Night -> dark Bank 0), restoring the exact `CMP #0, R15` Z-flag before `0xFFF0B8DC: BNE.B`.
2. **Edge frequency labels (`0xFFF0C22E`):** The sole text caller of Theme 0 Ramp 33 (`0x21`) rendered `145.350` / `145.650` as white-on-black; updated in `examples/night-amber/recipe.json` to dark slate on light ivory (`#142024` on `#f4f7f5`).
3. **Daylight signal contrast (`examples/night-amber/operator.json`):** Deepened Daylight `scope.signal` (`#0a3e46`) and Daylight waterfall signal stops (light `#f4f7f5` noise floor -> dark teal/navy/crimson peaks `#18565d` / `#0c353d` / `#0d1f29` / `#b8281c`).

---

## 4. All 15 Verified 1.27 Hook Sites

| # | Hook Name | Virtual Address | Stock Logical Bytes | Mode | Target Handler (`0xFFFA0000+`) | Purpose |
|---|---|---|---|---|---|---|
| 1 | `boot_init` | `0xFFE00457` | `05 59 6f 0b` | `BSR.A` | `fn_boot_init` (`0xFFFA0000`) | Initialize `0x0005F000` RAM control block before RTOS start |
| 2 | `key_safemode` | `0xFFEB0051` | `fb 62 69 bd 04 00` | `BSR.A` | `fn_key_safemode` (`0xFFFA0028`) | Latch `safe_mode = 1` if first boot key is `[BACK]` (`0x0E`) |
| 3 | `waterfall_daylight` | `0xFFF0B8CB` | `61 01 ef 46 ... 75 41 30` (17 B) | `BSR.A` | `fn_waterfall_hook` (`0xFFFA005C`) | Use Theme Canvas word `2` + theme-synced waterfall bank (`Z` preserved) |
| 4 | `mm_list_count` | `0xFFE767B6` | `fb 22 38 fd e1 ff fe c2 1c` | `BSR.A` | `fn_mm_count` (`0xFFFA0090`) | Return `11` Main Menu entries when `menu_idx == 0` |
| 5 | `mm_list_ptr` | `0xFFE76A46` | `63 c1 4b 21 a8 19` | `BSR.A` | `fn_mm_ptr` (`0xFFFA00B0`) | Return 11-entry Main Menu child array (`0x03 0x01 0xFF` at index 10) |
| 6 | `mm_save_ptr` | `0xFFE766A7` | `4b 12 a8 29` | `BSR.A` | `fn_mm_save_ptr` (`0xFFFA00D8`) | Mirror 11-entry child array in selection-save helper (`R15` preserved) |
| 7 | `mm_slot_count` | `0xFFE7898F` | `66 af 60 11` | `BSR.A` | `fn_mm_slot_count` (`0xFFFA00F8`) | Set slot cap `R15 = 11` in `populate_main_menu_slots` |
| 8 | `mm_leaf_icon` | `0xFFE789F4` | `75 17 14 4b 37 62 c7` | `BSR.A` | `fn_mm_leaf_icon` (`0xFFFA010C`) | Map leaf `0x01FF` -> icon ID `11` (`0x0B`) |
| 9 | `mm_dir_nav` | `0xFFE9F713` | `7e a6 ef 16` | `BRA.A` | `fn_mm_nav` (`0xFFFA0130`) | 4×11 table-driven Main Menu navigation + freeze arrows while stub open |
| 10 | `mm_chk_enabled` | `0xFFE778A5` | `5b 1e 61 0e` | `BRA.A` | `fn_mm_chk` (`0xFFFA018C`) | Mark leaf `0x01FF` always enabled (`0xFFE778E4`) |
| 11 | `mm_ent_dispatch` | `0xFFE77992` | `fb f2 30 09 e2 ff` | `BRA.A` | `fn_mm_ent` (`0xFFFA01B0`) | `[ENT]` on leaf `0x01FF` toggles `stub_open` (`0 <-> 2`) + redraw |
| 12 | `screen_pop_back` | `0xFFEC6A87` | `fb 62 d4 bb 03 00` | `BRA.A` | `fn_mm_back` (`0xFFEC6A87 -> 0xFFFA01FC`) | `[BACK]` closes stub & forces Main Menu redraw without popping menu |
| 13 | `close_menus_clear` | `0xFFEC6C30` | `fb 62 d4 bb 03 00` | `BSR.A` | `fn_mm_close_clear` (`0xFFFA0230`) | Clear `stub_open` & `need_mm_redraw` on `[MENU]` close-all |
| 14 | `draw_mm_stub` | `0xFFF2E0A0` | `fb d2 a8 59 e1 ff` | `BRA.A` | `fn_draw_stub_check` (`0xFFFA0248`) | Decode PackBits-16 RLE-RGB565 stub screen to `0x0000B8DC` + force repaint on exit |
| 15 | `draw_mm_tile11` | `0xFFF2E162` | `ec 6f cf e7 ec 02` | `BRA.A` | `fn_draw_tile11` (`0xFFFA02F4`) | Blit glossy 3D Tile 11 (`106×55` icon + `106×24` EN/RU label) via `0xFFF1023D` |

---

## 5. Offline Verification Evidence

1. **Isolated RXv2 Instruction Execution (`tests/test_native_beta4.py`):**
   - Executes every assembled handler in `RxCpu`: `fn_boot_init`, `fn_key_safemode` (`[BACK]` latch vs normal key), `fn_waterfall_hook` (Day/Night/Safe Mode + Z-flag), `fn_mm_count`/`fn_mm_ptr`/`fn_mm_save_ptr` (`R15` preserved)/`fn_mm_slot_count`/`fn_mm_leaf_icon`, `fn_mm_nav` across all 44 `(dir, cur)` pairs + stub freeze + Safe Mode bypass, `fn_mm_chk`/`fn_mm_ent`/`fn_mm_back`/`fn_mm_close_clear`, `fn_draw_stub_check` + `fn_rle_blit_fb` (pixel-for-pixel exact 179,200-byte match at `0x0000B8DC`), and `fn_draw_tile11` (`R6, R10, R11, R12, R13, SP` preservation).
2. **Independent Headless Ghidra 11.3.2 Disassembly (`RX:BE:32:RXv2`):**
   - Imported unpacked `work/beta/unpacked_b4/component1.bin` into Ghidra 11.3.2 + `rx-proc-ghidra` and disassembled all 15 hook sites and all 16 handlers (`0xFFFA0000..0xFFFA0382`): **0 invalid opcodes, 0 misaligned branches, 0 wrong targets**.
3. **Radio-Exact Firmware Update & Rollback Simulation (`tools/id52_pack_beta.py` + `tools/id52_unpack.py`):**
   - Built `work/beta/52E127B4.dat` (Bank 0 `1.84` / Bank 1 `3.35`, SHA-256 `6b071d260f8c93399cac43b7fd1ab1997704d2110ded41bb8ebd12d7fbd6f4bf`).
   - Verified `Stock 1.27 -> Beta 4`, `Beta 3 -> Beta 4`, and `Beta 4 -> Stock 1.27` bit-for-bit rollback with `boot_block_untouched: true`, `components_2_3_stored_blocks_verbatim: true`, and `post_boot_version_audit.passed: true`.
4. **Hardware status:** Offline/emulator/Ghidra verified; **physical hardware acceptance on real ID-52A/E is pending owner test**.
