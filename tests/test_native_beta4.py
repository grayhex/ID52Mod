"""Exhaustive RXv2 instruction-level verification of the Beta 4 native overlay."""

from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PIL import Image, ImageDraw

from id52mod.beta5_assets import (
    RGB565_FM_DAY_BAR_OFF,
    RGB565_FM_DAY_BAR_ON,
    RGB565_FM_DAY_CONSOLE,
    RGB565_FM_NEEDLE_HI,
    RGB565_FM_NEEDLE_RED,
    RGB565_FM_NIGHT_BAR_OFF,
    RGB565_FM_NIGHT_BAR_ON,
    RGB565_FM_NIGHT_CONSOLE,
    RGB565_HUB_SEL_NIGHT,
    RGB565_SM_PEAK_DAY,
    RGB565_SM_PEAK_NIGHT,
)
from id52mod.native_rx import (
    BETA4_HOOK_SITES,
    KEY_CODE_SQL,
    MOD_ICON_ID,
    MOD_LEAF_ID,
    MOD_OFF_BATT_DRAWN,
    MOD_OFF_BATT_DV,
    MOD_OFF_BATT_MAX,
    MOD_OFF_BATT_MIN,
    MOD_OFF_BATT_TICK,
    MOD_OFF_BOOT_KEY,
    MOD_OFF_BOOT_WIN,
    MOD_OFF_CFG_BATT_BAR,
    MOD_OFF_CFG_BATT_RATE,
    MOD_OFF_CFG_FM_BAND,
    MOD_OFF_CFG_FM_UI,
    MOD_OFF_CFG_SCOPE_DAY,
    MOD_OFF_CFG_SCOPE_PILL,
    MOD_OFF_CFG_SMETER_DEC,
    MOD_OFF_CFG_SMETER_EN,
    MOD_OFF_FLAGS,
    MOD_OFF_HUB_BATT_SIG,
    MOD_OFF_HUB_SEL,
    MOD_OFF_MAGIC,
    MOD_OFF_OPT_SEL,
    MOD_OFF_REDRAW_MM,
    MOD_OFF_SAFE_MODE,
    MOD_OFF_SM_A_CURR,
    MOD_OFF_SM_A_PEAK,
    MOD_OFF_SM_B_CURR,
    MOD_OFF_SM_B_PEAK,
    MOD_OFF_STUB_OPEN,
    MOD_OFF_SUB_PAGE,
    MOD_RAM_BASE,
    MOD_RAM_MAGIC,
    NATIVE_FLASH_OFFSET,
    NATIVE_FLASH_VA,
    NAV_TABLE_11,
    RX_FLASH_BASE,
    VA_ADC_TO_DV,
    VA_BLIT_RGB565,
    VA_DIRTY_RECT_MARK,
    VA_DRAW_FREQ_DIGITS,
    VA_DRAW_MM_EPILOGUE,
    VA_DRAW_MM_STOCK_CONT,
    VA_DRAW_MM_TILE_CONT,
    VA_DRAW_MM_TILE_NEXT,
    VA_DRAW_TEXT,
    VA_FILL_RECT_THEME,
    VA_FM_ALT_BAR,
    VA_FM_DRAW_EPILOGUE,
    VA_FM_DRAW_STOCK_CONT,
    VA_FM_VOL_BAR,
    VA_FMT_FREQ_HZ,
    VA_FRAMEBUFFER,
    VA_GET_BATT_ADC,
    VA_GET_POWER_SRC,
    VA_IS_CHARGING,
    VA_LEAF_TABLE,
    VA_MENU_LIST_TABLE,
    VA_MM_CHK_ENABLED,
    VA_MM_CHK_STOCK_CONT,
    VA_MM_CURSOR_RAM,
    VA_MM_ENT_EPILOGUE,
    VA_MM_ENT_STOCK_CONT,
    VA_MM_NAV_SOUND,
    VA_MM_NAV_STOCK_CONT,
    VA_MM_SAVE_SEL,
    VA_MM_TOP_RAM,
    VA_POS_TABLE,
    VA_RAM_FM_FLAGS,
    VA_RAM_KEY_CODE,
    VA_RAM_KEY_MATRIX_ROW0,
    VA_RAM_KEY_MATRIX_VALID,
    VA_RAM_LANG,
    VA_RAM_SNAP_CURR,
    VA_RAM_SNAP_PREV,
    VA_RAM_SNAP_PREV_B1,
    VA_RAM_THEME_BANK,
    VA_REQ_REDRAW,
    VA_SCOPE_EDGE_LEFT_HOOK,
    VA_SCOPE_EDGE_RIGHT_HOOK,
    VA_SCREEN_POP_CONT,
    VA_SETTINGS_BASE,
    VA_SMETER_CLEAR_HOOK,
    VA_SMETER_DRAW_HOOK,
    VA_SMETER_DRAW_STOCK,
    VA_STATUS_BAR_HOOK,
    VA_STATUS_CLOCK_FN,
    VA_STOCK_PRE_RTOS_INIT,
    VA_STR_MHZ,
    build_beta4_native_overlay,
    rle4_decode_rgb565,
    rle4_encode_rgb565,
    rle_decode_rgb565,
    rle_encode_rgb565,
    rgb565_bytes,
)
from id52mod.rx_toolkit import RxCpu, RxMemory, extract_logical_code_slice, word_swap_rx_be, word_unswap_rx_be


def _find_test_font() -> Path:
    candidates = [
        Path("work/assets/Inter-SemiBold.otf"),
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    for p in candidates:
        if p.exists():
            return p
    raise unittest.SkipTest("No TrueType/OpenType font found for Beta 4 native overlay test")


def _make_synthetic_comp1_127() -> bytes:
    """Create a 2 MiB component1.bin stub with all 15 verified 1.27 hook sites & stock MM table."""
    logical = bytearray(b"\xff" * 0x200000)
    # Place exact stock logical bytes at each of the 15 hook sites
    for site in BETA4_HOOK_SITES:
        off = site.va - RX_FLASH_BASE
        logical[off:off + len(site.expected_logical)] = site.expected_logical
    raw = bytearray(word_swap_rx_be(bytes(logical)))
    # Place stock 10-item Main Menu children array at 0x2076 (raw big-endian data!)
    stock_10 = bytes([0x01, 0x00, 0x03]) + bytes(range(3, 30))
    raw[0x2076:0x2076 + 30] = stock_10
    # Place non-FF sentinel in boot block 0x1FE000 to verify immutability
    raw[0x1FE000:0x1FE010] = b"BOOTBLOCK_KEEP!!"
    return bytes(raw)


def _has_cairo() -> bool:
    try:
        import cairosvg  # noqa: F401
        return True
    except Exception:
        return False


class TestNativeBeta4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not _has_cairo():
            raise unittest.SkipTest("CairoSVG not available in this environment")
        cls.font_path = _find_test_font()
        cls.orig_c1 = _make_synthetic_comp1_127()
        cls.patched_c1, cls.audit, cls.previews = build_beta4_native_overlay(
            cls.orig_c1,
            cls.orig_c1,
            cls.font_path,
            release="1.27",
            beta_label="beta 5",
        )
        cls.syms = {k: int(v, 16) for k, v in cls.audit["symbols"].items()}
        cls.text_logical = extract_logical_code_slice(
            cls.patched_c1,
            NATIVE_FLASH_VA,
            cls.audit["flash_text_size"],
        )
        cls.ro_va = int(cls.audit["flash_rodata_va"], 16)
        ro_off = cls.ro_va - RX_FLASH_BASE
        cls.ro_raw = cls.patched_c1[ro_off:ro_off + cls.audit["flash_rodata_size"]]

    def _new_cpu(self, hooks=None) -> tuple[RxCpu, RxMemory]:
        mem = RxMemory()
        mem.map_code(NATIVE_FLASH_VA, self.text_logical)
        # Also map the 15 patched hook sites so calling site.va executes the real BSR.A/BRA.A!
        for site in BETA4_HOOK_SITES:
            site_code = extract_logical_code_slice(self.patched_c1, site.va, len(site.expected_logical))
            mem.map_code(site.va, site_code)
        mem.map_data(self.ro_va, self.ro_raw)
        return RxCpu(mem, hooks=hooks, initial_sp=0x00008000), mem

    def test_rle_roundtrip_and_rx_cpu_exact_framebuffer_decode(self):
        im = Image.new("RGB", (320, 280), "#f4f7f5")
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 319, 34), fill="#0c6d76")
        d.rounded_rectangle((12, 46, 307, 140), radius=8, fill="#ffffff", outline="#0d7a7a", width=2)
        d.line((20, 60, 290, 120), fill="#b8281c", width=3)
        expected = rgb565_bytes(im)
        blob = rle_encode_rgb565(im)
        self.assertLess(len(blob), len(expected) // 4)
        self.assertEqual(rle_decode_rgb565(blob), expected)

        # Execute the real assembled RXv2 fn_rle_blit_fb (16-color Nibble-RLE4) on a 32x16 test pattern
        small = im.crop((0, 0, 32, 16))
        small_blob4 = rle4_encode_rgb565(small)
        small_expected4 = rle4_decode_rgb565(small_blob4, expected_pixels=32 * 16)
        cpu, mem = self._new_cpu()
        mem.map_data(0x00040000, small_blob4)
        res = cpu.call(self.syms["fn_rle_blit_fb"], args=(0x00040000,), max_steps=20000)
        self.assertTrue(res.halted_by_rts)
        self.assertEqual(mem.read_bytes(VA_FRAMEBUFFER, len(small_expected4)), small_expected4)

    def test_boot_init_and_safe_mode_sql_key_killswitch(self):
        cpu, mem = self._new_cpu()
        res = cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})
        self.assertEqual(res.pc, VA_STOCK_PRE_RTOS_INIT)
        self.assertEqual(mem.read_u32_be(MOD_RAM_BASE + MOD_OFF_MAGIC), MOD_RAM_MAGIC)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_BOOT_WIN), 1)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_FLAGS), 1)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_REDRAW_MM), 0)

        # Idle tick (key_code == 0): keeps boot_window armed and preserves R1
        mem.write_u8(VA_RAM_KEY_CODE, 0x00)
        cpu.regs[1] = 0x12345678
        res = cpu.call(self.syms["fn_key_safemode"])
        self.assertTrue(res.halted_by_rts)
        self.assertEqual(cpu.regs[1], 0x12345678)
        self.assertEqual(cpu.regs[6], VA_RAM_KEY_CODE)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_BOOT_WIN), 1)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE), 0)

        # First real key == SQL (0x01) -> latches Safe Mode permanently
        mem.write_u8(VA_RAM_KEY_CODE, KEY_CODE_SQL)
        res = cpu.call(self.syms["fn_key_safemode"])
        self.assertTrue(res.halted_by_rts)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE), 1)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_BOOT_WIN), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_BOOT_KEY), KEY_CODE_SQL)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_FLAGS), 0)

        # Subsequent non-SQL key NEVER clears Safe Mode
        mem.write_u8(VA_RAM_KEY_CODE, 0x05)
        cpu.call(self.syms["fn_key_safemode"])
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE), 1)

        # Boot-held [SQL] via hardware key matrix (0x0004BE28 bit7 & 0x0004BE1E bit0) -> Safe Mode!
        cpu_m, mem_m = self._new_cpu()
        cpu_m.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})
        mem_m.write_u8(VA_RAM_KEY_MATRIX_VALID, 0x00)  # matrix not ready yet -> stays armed
        mem_m.write_u8(VA_RAM_KEY_MATRIX_ROW0, 0x01)
        res = cpu_m.call(self.syms["fn_key_boot_sql"])
        self.assertTrue(res.halted_by_rts)
        self.assertEqual(cpu_m.regs[14], VA_RAM_KEY_MATRIX_VALID)
        self.assertEqual(mem_m.read_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE), 0)
        mem_m.write_u8(VA_RAM_KEY_MATRIX_VALID, 0x80)  # matrix valid & [SQL] held!
        res = cpu_m.call(self.syms["fn_key_boot_sql"])
        self.assertTrue(res.halted_by_rts)
        self.assertEqual(cpu_m.regs[14], VA_RAM_KEY_MATRIX_VALID)
        self.assertEqual(mem_m.read_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE), 1)
        self.assertEqual(mem_m.read_u8(MOD_RAM_BASE + MOD_OFF_BOOT_WIN), 0)
        self.assertEqual(mem_m.read_u8(MOD_RAM_BASE + MOD_OFF_FLAGS), 0)

        # Fresh boot with non-SQL first key -> Normal Mode, later SQL stays Normal Mode
        cpu2, mem2 = self._new_cpu()
        cpu2.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})
        mem2.write_u8(VA_RAM_KEY_CODE, 0x05)
        cpu2.call(self.syms["fn_key_safemode"])
        self.assertEqual(mem2.read_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE), 0)
        self.assertEqual(mem2.read_u8(MOD_RAM_BASE + MOD_OFF_BOOT_WIN), 0)
        mem2.write_u8(VA_RAM_KEY_CODE, KEY_CODE_SQL)
        cpu2.call(self.syms["fn_key_safemode"])
        self.assertEqual(mem2.read_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE), 0)

    def test_scope_edge_bg_mode_aware_waterfall_vs_dualwatch_and_safemode(self):
        # R7 == 0x21 -> Single-Band Waterfall (transparent 1); R7 == 0x00 -> Dual-Watch / No-Waterfall (opaque 0)
        for hook_va in (VA_SCOPE_EDGE_LEFT_HOOK, VA_SCOPE_EDGE_RIGHT_HOOK):
            for safe_mode in (0, 1):
                for cfg_pill in (1, 0):
                    for r7_mode in (0x00, 0x21):
                        cpu, mem = self._new_cpu()
                        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, safe_mode)
                        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_SCOPE_PILL, cfg_pill)
                        sp0 = cpu.regs[0]
                        mem.write_u8(sp0 + 4, 0xAA)
                        mem.write_u16_be(sp0 + 0xC, 0xBBBB)
                        cpu.regs[7] = r7_mode
                        cpu.regs[10] = 1  # stock transparent flag in R10
                        cpu.regs[1] = 0x11111111
                        cpu.regs[9] = 0x99999999
                        cpu.pc = hook_va
                        for _ in range(64):
                            if cpu.pc == hook_va + 4:
                                break
                            cpu._step()
                        self.assertEqual(cpu.pc, hook_va + 4)
                        self.assertEqual(cpu.regs[0], sp0)
                        self.assertEqual(cpu.regs[1], 0x11111111)
                        self.assertEqual(cpu.regs[7], r7_mode)
                        self.assertEqual(cpu.regs[9], 0x99999999)
                        self.assertEqual(mem.read_u16_be(sp0 + 0xC), 0)
                        expected = 1 if (safe_mode or cfg_pill == 0 or r7_mode == 0x21) else 0
                        self.assertEqual(mem.read_u8(sp0 + 4), expected)

    def test_battery_pro_fmt_dv_and_status_bar_hook(self):
        # 1. Verify fn_fmt_dv formatting for 0, 82 (8.2V), 138 (13.8V), and 255 (HI V)
        cpu, mem = self._new_cpu()
        buf = 0x0005F100
        for dv, expected in ((0, b"--.-V"), (82, b"8.2V "), (138, b"13.8V"), (255, b"HI V ")):
            res = cpu.call(self.syms["fn_fmt_dv"], args=(dv, buf))
            self.assertTrue(res.halted_by_rts)
            self.assertEqual(mem.read_bytes(buf, 5), expected)

        # 2. Verify fn_battery_pro_status: Normal Mode draws "8.2V " in Ramp 3 Font 2, updates min/max,
        # skips unchanged redraws, yields when USB-COM bit0 == 1, and bypasses in Safe Mode!
        events = []
        live_dv = [82]

        def _hook_draw_text(c):
            s_ptr, ln, fid = c.regs[1], c.regs[2], c.regs[3]
            # Note: BSR.A pushed 4-byte return PC at [SP], so caller's [SP] is [SP+4] and 0x8[SP] is [SP+12]
            ramp = c.mem.read_u32_be(c.regs[0] + 4)
            rect_ptr = c.mem.read_u32_be(c.regs[0] + 12)
            rect = struct.unpack(">4H", c.mem.read_bytes(rect_ptr, 8))
            events.append(("draw_text", c.mem.read_bytes(s_ptr, ln), fid, ramp, rect))

        hooks = {
            VA_STATUS_CLOCK_FN: lambda c: events.append(("clock", c.regs[1], c.regs[2], c.regs[3])),
            VA_GET_BATT_ADC: lambda c: setattr(c, "regs", [c.regs[0], 0x1234] + c.regs[2:]),
            VA_ADC_TO_DV: lambda c: setattr(c, "regs", [c.regs[0], live_dv[0]] + c.regs[2:]),
            VA_DRAW_TEXT: _hook_draw_text,
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})

        def _run_status(force_full, curr_usb=0, prev_usb=0):
            curr_p, prev_p = 0x00FF8000, 0x00FF8A38
            mem.write_u8(curr_p + 1, curr_usb)
            mem.write_u8(prev_p + 1, prev_usb)
            sp_entry = cpu.regs[0]
            cpu._push32(cpu._sentinel_lr)
            # Simulate 0xFFF1684C PUSHM R6-R8
            for r in (8, 7, 6):
                cpu._push32(0xA0 + r)
            cpu.regs[8], cpu.regs[7], cpu.regs[6] = force_full, curr_p, prev_p
            cpu.regs[1], cpu.regs[2], cpu.regs[3] = force_full, curr_p, prev_p
            cpu.pc = VA_STATUS_BAR_HOOK
            for _ in range(512):
                if cpu.pc == cpu._sentinel_lr:
                    break
                if cpu.pc in cpu.hooks:
                    cpu.hooks[cpu.pc](cpu)
                    cpu.pc = cpu._pop32()
                else:
                    cpu._step()
            self.assertEqual(cpu.pc, cpu._sentinel_lr)
            self.assertEqual(cpu.regs[0], sp_entry)
            self.assertEqual(cpu.regs[6:9], [0xA6, 0xA7, 0xA8])

        _run_status(force_full=1)
        self.assertEqual(events[0][0], "clock")
        self.assertEqual(events[1], ("draw_text", b"8.2V ", 2, 3, (40, 3, 86, 20)))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_BATT_DV), 82)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_BATT_MIN), 82)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_BATT_MAX), 82)

        # Unchanged voltage + force_full=0 -> clock only, ZERO draw_text!
        events.clear()
        _run_status(force_full=0)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0][0], "clock")

        # Voltage drops to 7.9V -> repaints "7.9V ", updates min=79, keeps max=82
        live_dv[0] = 79
        events.clear()
        _run_status(force_full=0)
        self.assertEqual(events[1], ("draw_text", b"7.9V ", 2, 3, (40, 3, 86, 20)))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_BATT_MIN), 79)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_BATT_MAX), 82)

        # Cadence 10 SEC (CFG_BATT_RATE=1): throttles 39 ticks, repaints on 40th tick when voltage changed!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_BATT_RATE, 1)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_BATT_TICK, 0)
        live_dv[0] = 81
        for _ in range(39):
            events.clear()
            _run_status(force_full=0)
            self.assertEqual(len(events), 1)  # clock only, throttled!
        events.clear()
        _run_status(force_full=0)  # 40th tick -> due!
        self.assertEqual(events[1], ("draw_text", b"8.1V ", 2, 3, (40, 3, 86, 20)))

        # Status Bar Voltage OFF (CFG_BATT_BAR=0) -> suppresses voltage even on force_full=1!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_BATT_BAR, 0)
        events.clear()
        _run_status(force_full=1)
        self.assertEqual(len(events), 1)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_BATT_DRAWN), 0xFE)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_BATT_BAR, 1)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_BATT_RATE, 0)

        # USB-COM active (bit 0 == 1) -> yields slot, invalidates drawn sentinel
        events.clear()
        _run_status(force_full=1, curr_usb=1)
        self.assertEqual(len(events), 1)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_BATT_DRAWN), 0xFE)

        # Safe Mode -> pops R6-R8 & tail-jumps straight to VA_STATUS_CLOCK_FN (zero ADC/draw!)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        events.clear()
        _run_status(force_full=1)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0][0], "clock")

    def test_waterfall_hook_daylight_night_and_safemode_zflag(self):
        for safe_mode in (0, 1):
            for cfg_day in (1, 0):
                for theme_bank in (0, 1):
                    for is_41bin in (0, 1):
                        cpu, mem = self._new_cpu()
                        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, safe_mode)
                        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_SCOPE_DAY, cfg_day)
                        mem.write_u8(VA_RAM_THEME_BANK, theme_bank)
                        res = cpu.call(self.syms["fn_waterfall_hook"], args=(is_41bin, 0x0, 0x22, 0x33334444))
                        self.assertTrue(res.halted_by_rts)
                        self.assertEqual(cpu.regs[6], 0x33334444)
                        self.assertEqual(cpu.regs[7], 0x22)
                        self.assertEqual(cpu.regs[2], VA_POS_TABLE)
                        self.assertEqual(cpu.flag_z, is_41bin == 0)
                        if safe_mode or cfg_day == 0:
                            self.assertEqual(cpu.regs[1], 0x30)
                            self.assertEqual(cpu.regs[8], 0x0)
                        else:
                            self.assertEqual(cpu.regs[1], 0x02)
                            self.assertEqual(cpu.regs[8], 1 - theme_bank)

    def test_main_menu_count_ptr_save_slot_and_leaf_icon(self):
        cpu, mem = self._new_cpu()
        # Fake stock menu descriptor table at VA_MENU_LIST_TABLE (entry 0 count=10, entry 1 count=6)
        mem.write_u8(VA_MENU_LIST_TABLE + 0, 10)
        mem.write_u32_be(VA_MENU_LIST_TABLE + 4, 0xFFE02076)
        mem.write_u8(VA_MENU_LIST_TABLE + 12, 6)
        mem.write_u32_be(VA_MENU_LIST_TABLE + 16, 0xFFE02100)

        # Normal Mode: Main Menu (R1=0) -> 11 items
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 0)
        cpu.call(self.syms["fn_mm_count"], args=(0,))
        self.assertEqual(cpu.regs[12], 11)
        # Other menu (R1=12) -> stock count 6
        cpu.call(self.syms["fn_mm_count"], args=(12,))
        self.assertEqual(cpu.regs[12], 6)
        # Safe Mode: Main Menu (R1=0) -> stock count 10
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        cpu.call(self.syms["fn_mm_count"], args=(0,))
        self.assertEqual(cpu.regs[12], 10)

        # fn_mm_ptr & fn_mm_save_ptr (specifically check R15 preservation in fn_mm_save_ptr!)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 0)
        cpu.call(self.syms["fn_mm_ptr"], args=(0, VA_MENU_LIST_TABLE))
        mm_arr = cpu.regs[1]
        self.assertEqual(mem.read_bytes(mm_arr + 30, 3), bytes([0x03, 0x01, 0xFF]))

        cpu.regs[15] = 0xCAFEBABE  # LIVE menu_idx * 3 in stock 0xFFE766AB!
        cpu.call(self.syms["fn_mm_save_ptr"], args=(0, VA_MENU_LIST_TABLE))
        self.assertEqual(cpu.regs[1], mm_arr)
        self.assertEqual(cpu.regs[15], 0xCAFEBABE)

        # Safe Mode fn_mm_save_ptr -> stock pointer & R15 preserved
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        cpu.call(self.syms["fn_mm_save_ptr"], args=(0, VA_MENU_LIST_TABLE))
        self.assertEqual(cpu.regs[1], 0xFFE02076)
        self.assertEqual(cpu.regs[15], 0xCAFEBABE)

        # fn_mm_slot_count: Normal=11, Safe=10, always decrements R1 by 1
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 0)
        cpu.call(self.syms["fn_mm_slot_count"], args=(5,))
        self.assertEqual(cpu.regs[15], 11)
        self.assertEqual(cpu.regs[1], 4)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        cpu.call(self.syms["fn_mm_slot_count"], args=(5,))
        self.assertEqual(cpu.regs[15], 10)
        self.assertEqual(cpu.regs[1], 4)

        # fn_mm_leaf_icon: leaf 0x01FF -> pointer to pointer to byte 0x0B
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 0)
        cpu.regs[7] = MOD_LEAF_ID
        cpu.regs[3] = VA_LEAF_TABLE
        cpu.call(self.syms["fn_mm_leaf_icon"])
        icon_byte_ptr = mem.read_u32_be(cpu.regs[7])
        self.assertEqual(mem.read_u8(icon_byte_ptr), MOD_ICON_ID)

    def test_main_menu_nav_all_44_transitions_and_stub_freeze(self):
        calls = []
        hooks = {
            VA_MM_NAV_SOUND: lambda c: calls.append(("sound", c.regs[1])),
            VA_MM_SAVE_SEL: lambda c: calls.append(("save",)),
            VA_REQ_REDRAW: lambda c: calls.append(("redraw",)),
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 0)

        for d in range(4):
            for cur in range(11):
                calls.clear()
                mem.write_u16_be(VA_MM_CURSOR_RAM, cur)
                mem.write_u16_be(VA_MM_TOP_RAM, 9)
                cpu.regs[6] = 0xAABBCCDD
                sp_before = cpu.regs[0]
                res = cpu.call(self.syms["fn_mm_nav"], args=(d,))
                self.assertTrue(res.halted_by_rts)
                self.assertEqual(res.returned_r1, 5)
                self.assertEqual(cpu.regs[6], 0xAABBCCDD)
                self.assertEqual(cpu.regs[0], sp_before)
                self.assertEqual(mem.read_u16_be(VA_MM_CURSOR_RAM), NAV_TABLE_11[d * 11 + cur])
                self.assertEqual(mem.read_u16_be(VA_MM_TOP_RAM), 0)
                self.assertEqual(calls, [("sound", 1), ("save",), ("redraw",)])

        # Essentials 2x2 Icon Hub open (sub_page==0): arrows navigate 2x2 grid (0..3) & keep MM cursor at 10!
        calls.clear()
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 1)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_HUB_SEL, 0)
        mem.write_u16_be(VA_MM_CURSOR_RAM, 10)
        # RIGHT (dir 3): 0 -> 1
        res = cpu.call(self.syms["fn_mm_nav"], args=(3,))
        self.assertTrue(res.halted_by_rts)
        self.assertEqual(res.returned_r1, 5)
        self.assertEqual(mem.read_u16_be(VA_MM_CURSOR_RAM), 10)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_HUB_SEL), 1)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 2)
        # DOWN (dir 0): 1 -> 3
        res = cpu.call(self.syms["fn_mm_nav"], args=(0,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_HUB_SEL), 3)
        # LEFT (dir 2): 3 -> 2
        res = cpu.call(self.syms["fn_mm_nav"], args=(2,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_HUB_SEL), 2)
        # UP (dir 1): 2 -> 0
        res = cpu.call(self.syms["fn_mm_nav"], args=(1,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_HUB_SEL), 0)

        # Module Page 1 (Battery Pro): DOWN moves opt_sel 0->1, RIGHT cycles CFG_BATT_RATE 0->1->2->0!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 1)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_OPT_SEL, 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_BATT_RATE, 0)
        cpu.call(self.syms["fn_mm_nav"], args=(0,))  # DOWN -> opt 1
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_OPT_SEL), 1)
        cpu.call(self.syms["fn_mm_nav"], args=(3,))  # RIGHT -> rate 1 (10 SEC)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_CFG_BATT_RATE), 1)
        cpu.call(self.syms["fn_mm_nav"], args=(3,))  # RIGHT -> rate 2 (1 MIN)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_CFG_BATT_RATE), 2)
        cpu.call(self.syms["fn_mm_nav"], args=(3,))  # RIGHT -> wraps to 0 (LIVE)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_CFG_BATT_RATE), 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 0)

        # Safe Mode -> branches straight to VA_MM_NAV_STOCK_CONT with R6=dir & R6 pushed
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        sp_before = cpu.regs[0]
        res = cpu.call(self.syms["fn_mm_nav"], args=(2,), stop_at={VA_MM_NAV_STOCK_CONT})
        self.assertEqual(res.pc, VA_MM_NAV_STOCK_CONT)
        self.assertEqual(cpu.regs[6], 2)
        self.assertEqual(cpu.regs[0], sp_before - 8)  # LR + pushed R6

    def test_ent_back_close_and_stub_draw_lifecycle(self):
        events = []

        def _hook_draw_text(c):
            s_ptr, ln, fid = c.regs[1], c.regs[2], c.regs[3]
            events.append(("draw_text", c.mem.read_bytes(s_ptr, ln), fid))

        hooks = {
            VA_REQ_REDRAW: lambda c: events.append(("req_redraw",)),
            VA_FILL_RECT_THEME: lambda c: events.append(("fill_rect", c.regs[1], c.regs[2])),
            VA_DIRTY_RECT_MARK: lambda c: events.append(("dirty",)),
            VA_GET_BATT_ADC: lambda c: setattr(c, "regs", [c.regs[0], 0x1000] + c.regs[2:]),
            VA_ADC_TO_DV: lambda c: setattr(c, "regs", [c.regs[0], 82] + c.regs[2:]),
            VA_IS_CHARGING: lambda c: setattr(c, "regs", [c.regs[0], 0] + c.regs[2:]),
            VA_GET_POWER_SRC: lambda c: setattr(c, "regs", [c.regs[0], 0] + c.regs[2:]),
            VA_DRAW_TEXT: _hook_draw_text,
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})
        mem.write_u8(VA_RAM_SNAP_PREV_B1, 0x10)

        # fn_mm_chk: leaf 0x01FF -> VA_MM_CHK_ENABLED
        cpu.regs[7] = MOD_LEAF_ID
        res = cpu.call(self.syms["fn_mm_chk"], args=(0,), stop_at={VA_MM_CHK_ENABLED, VA_MM_CHK_STOCK_CONT})
        self.assertEqual(res.pc, VA_MM_CHK_ENABLED)

        # fn_mm_ent: press ENT on leaf 0x01FF -> stub_open = 2 (needs initial draw)
        cpu.regs[14] = MOD_LEAF_ID
        res = cpu.call(self.syms["fn_mm_ent"], stop_at={VA_MM_ENT_EPILOGUE, VA_MM_ENT_STOCK_CONT})
        self.assertEqual(res.pc, VA_MM_ENT_EPILOGUE)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 2)
        self.assertEqual(mem.read_u8(VA_RAM_SNAP_PREV_B1), 0x11)
        self.assertEqual(events, [("req_redraw",)])

        # fn_draw_stub_check with stub_open==2, sub_page==0 (2x2 Icon Hub), Night (1) + Russian (1)
        events.clear()
        mem.write_u8(VA_RAM_THEME_BANK, 1)
        mem.write_u8(VA_RAM_LANG, 1)
        res = cpu.call(
            self.syms["fn_draw_stub_check"],
            args=(0,),
            max_steps=900000,
            stop_at={VA_DRAW_MM_EPILOGUE, VA_DRAW_MM_STOCK_CONT},
        )
        self.assertEqual(res.pc, VA_DRAW_MM_EPILOGUE)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 1)
        self.assertEqual(events[0][0], "fill_rect")
        # Tile 0 (12,46) Night selection border RGB565_HUB_SEL_NIGHT drawn cleanly!
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (46 * 320 + 20) * 2), RGB565_HUB_SEL_NIGHT)

        # Press ENT on Hub Tile 0 -> opens Page 1 (Battery Pro) & sets stub_open=2!
        events.clear()
        cpu.regs[14] = MOD_LEAF_ID
        res = cpu.call(self.syms["fn_mm_ent"], stop_at={VA_MM_ENT_EPILOGUE, VA_MM_ENT_STOCK_CONT})
        self.assertEqual(res.pc, VA_MM_ENT_EPILOGUE)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), 1)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 2)

        # Draw Page 1 (Battery Pro): draws live voltage 8.2V, Min/Max + source, 10-seg bar, and ON/LIVE/[ENT] rows!
        events.clear()
        res = cpu.call(
            self.syms["fn_draw_stub_check"],
            args=(0,),
            max_steps=900000,
            stop_at={VA_DRAW_MM_EPILOGUE, VA_DRAW_MM_STOCK_CONT},
        )
        self.assertEqual(res.pc, VA_DRAW_MM_EPILOGUE)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 1)
        self.assertIn(("draw_text", b"8.2V ", 4), events)
        self.assertIn(("draw_text", b"ON    ", 3), events)
        self.assertIn(("draw_text", b"LIVE  ", 3), events)
        self.assertIn(("draw_text", b"[ENT] ", 3), events)
        # Verify 10-segment live voltage bar in framebuffer (seg 0 active #F524 Night amber!)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (106 * 320 + 30) * 2), 0xF524)

        # Second tick with unchanged telemetry and full_redraw==0 -> skips redundant draw (zero flicker!)
        events.clear()
        res = cpu.call(
            self.syms["fn_draw_stub_check"],
            args=(0,),
            max_steps=512,
            stop_at={VA_DRAW_MM_EPILOGUE, VA_DRAW_MM_STOCK_CONT},
        )
        self.assertEqual(res.pc, VA_DRAW_MM_EPILOGUE)
        self.assertEqual(events, [])

        # Page 2 (S-Meter Pro) lossless 16-bit signature regression (Codex P2):
        # (5, 10, 5, 10) -> (6, 10, 4, 10) MUST NOT collide and MUST redraw live text!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 2)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SM_A_CURR, 5)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SM_A_PEAK, 10)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SM_B_CURR, 5)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SM_B_PEAK, 10)
        events.clear()
        res = cpu.call(
            self.syms["fn_draw_stub_check"],
            args=(0,),
            max_steps=900000,
            stop_at={VA_DRAW_MM_EPILOGUE, VA_DRAW_MM_STOCK_CONT},
        )
        self.assertEqual(res.pc, VA_DRAW_MM_EPILOGUE)
        self.assertTrue(any(e[0] == "draw_text" and b"A:05/10" in e[1] and b"B:05/10" in e[1] for e in events))

        # Now change A=6, B=4 (same additive sum!) -> MUST trigger a fresh live text draw!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SM_A_CURR, 6)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SM_B_CURR, 4)
        events.clear()
        res = cpu.call(
            self.syms["fn_draw_stub_check"],
            args=(0,),
            max_steps=20000,
            stop_at={VA_DRAW_MM_EPILOGUE, VA_DRAW_MM_STOCK_CONT},
        )
        self.assertEqual(res.pc, VA_DRAW_MM_EPILOGUE)
        self.assertTrue(any(e[0] == "draw_text" and b"A:06/10" in e[1] and b"B:04/10" in e[1] for e in events))

        # Press BACK from Page 1 -> returns to 2x2 Icon Hub (sub_page=0, stub_open stays 2)!
        events.clear()
        cpu2, mem2 = self._new_cpu(hooks=hooks)
        mem2.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 1)
        mem2.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 1)
        cpu2.regs[6:10] = [0x66, 0x77, 0x88, 0x99]
        sp_entry = cpu2.regs[0]
        cpu2._push32(cpu2._sentinel_lr)
        for r in (9, 8, 7, 6):
            cpu2._push32(cpu2.regs[r])
        cpu2.pc = self.syms["fn_mm_back"]
        for _ in range(128):
            if cpu2.pc == cpu2._sentinel_lr:
                break
            if cpu2.pc in cpu2.hooks:
                cpu2.hooks[cpu2.pc](cpu2)
                cpu2.pc = cpu2._pop32()
            else:
                cpu2._step()
        self.assertEqual(cpu2.pc, cpu2._sentinel_lr)
        self.assertEqual(mem2.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), 0)
        self.assertEqual(mem2.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 2)

        # Press BACK from 2x2 Icon Hub -> closes stub & sets need_mm_redraw=1 without popping Main Menu!
        events.clear()
        cpu2.regs[6:10] = [0x66, 0x77, 0x88, 0x99]
        cpu2._push32(cpu2._sentinel_lr)
        for r in (9, 8, 7, 6):
            cpu2._push32(cpu2.regs[r])
        cpu2.pc = self.syms["fn_mm_back"]
        for _ in range(128):
            if cpu2.pc == cpu2._sentinel_lr:
                break
            if cpu2.pc in cpu2.hooks:
                cpu2.hooks[cpu2.pc](cpu2)
                cpu2.pc = cpu2._pop32()
            else:
                cpu2._step()
        self.assertEqual(cpu2.pc, cpu2._sentinel_lr)
        self.assertEqual(cpu2.regs[0], sp_entry)
        self.assertEqual(cpu2.regs[6:10], [0x66, 0x77, 0x88, 0x99])
        self.assertEqual(mem2.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 0)
        self.assertEqual(mem2.read_u8(MOD_RAM_BASE + MOD_OFF_REDRAW_MM), 1)
        self.assertEqual(events, [("req_redraw",)])

        # Next draw_main_menu tick with stub_open==0 & need_mm_redraw==1 -> forces R1=1 & 0x4[SP]=1!
        cpu3, mem3 = self._new_cpu()
        mem3.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 0)
        mem3.write_u8(MOD_RAM_BASE + MOD_OFF_REDRAW_MM, 1)
        # Note: call() pushes sentinel LR (4 bytes), so set [SP+4] after pushing or run direct
        cpu3.regs[1] = 0
        mem3.write_u32_be(cpu3.regs[0] + 4, 0)
        cpu3.pc = self.syms["fn_draw_stub_check"]
        for _ in range(64):
            if cpu3.pc == VA_DRAW_MM_STOCK_CONT:
                break
            cpu3._step()
        self.assertEqual(cpu3.pc, VA_DRAW_MM_STOCK_CONT)
        self.assertEqual(cpu3.regs[1], 1)
        self.assertEqual(mem3.read_u32_be(cpu3.regs[0] + 4), 1)
        self.assertEqual(mem3.read_u8(MOD_RAM_BASE + MOD_OFF_REDRAW_MM), 0)

        # fn_mm_close_clear clears both flags & restores R6 = VA_SETTINGS_BASE
        mem3.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
        mem3.write_u8(MOD_RAM_BASE + MOD_OFF_REDRAW_MM, 1)
        res = cpu3.call(self.syms["fn_mm_close_clear"])
        self.assertTrue(res.halted_by_rts)
        self.assertEqual(cpu3.regs[6], VA_SETTINGS_BASE)
        self.assertEqual(mem3.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 0)
        self.assertEqual(mem3.read_u8(MOD_RAM_BASE + MOD_OFF_REDRAW_MM), 0)

    def test_draw_tile11_blits_icon_and_label_and_preserves_live_regs(self):
        blits = []
        dirty = []
        hooks = {
            VA_DIRTY_RECT_MARK: lambda c: dirty.append(c.regs[1]),
            VA_BLIT_RGB565: lambda c: blits.append((c.regs[1], c.regs[2], c.regs[3], c.regs[4])),
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 0)
        mem.write_u8(VA_RAM_THEME_BANK, 1)  # Night
        mem.write_u8(VA_RAM_LANG, 1)        # Russian

        # Set up draw_main_menu live loop state:
        # [R6]=0x10 (icon pos idx), 4[R6]=0x11 (label pos idx), [SP]=1 (selected slot == R10)
        r6_table = 0x00048000
        mem.write_u32_be(r6_table, 0x10)
        mem.write_u32_be(r6_table + 4, 0x11)
        sp_val = cpu.regs[0]
        mem.write_u32_be(sp_val, 1)  # [SP] = selected slot 1

        cpu.regs[6] = r6_table
        cpu.regs[10] = 1  # current slot == 1 (selected!)
        cpu.regs[11] = 0x11111111
        cpu.regs[12] = 0x22222222
        cpu.regs[13] = VA_POS_TABLE
        cpu.regs[14] = MOD_ICON_ID
        cpu.pc = self.syms["fn_draw_tile11"]
        for _ in range(256):
            if cpu.pc in (VA_DRAW_MM_TILE_NEXT, VA_DRAW_MM_TILE_CONT):
                break
            if cpu.pc in cpu.hooks:
                cpu.hooks[cpu.pc](cpu)
                cpu.pc = cpu._pop32()
            else:
                cpu._step()

        self.assertEqual(cpu.pc, VA_DRAW_MM_TILE_NEXT)
        # All live loop registers & SP MUST be untouched!
        self.assertEqual(cpu.regs[0], sp_val)
        self.assertEqual(cpu.regs[6], r6_table)
        self.assertEqual(cpu.regs[10], 1)
        self.assertEqual(cpu.regs[11], 0x11111111)
        self.assertEqual(cpu.regs[12], 0x22222222)
        self.assertEqual(cpu.regs[13], VA_POS_TABLE)

        icon_rect = VA_POS_TABLE + (0x10 << 3)
        label_rect = VA_POS_TABLE + (0x11 << 3)
        self.assertEqual(dirty, [icon_rect, label_rect])
        self.assertEqual(len(blits), 2)
        self.assertEqual(blits[0][:3], (55, 106, icon_rect))
        self.assertEqual(blits[1][:3], (24, 106, label_rect))
        # Verify the exact RGB565 bytes at blitted addresses match our Night+Russian Selected preview!
        expected_tile = self.previews["tile11"][3]
        self.assertEqual(
            mem.read_bytes(blits[0][3], 106 * 55 * 2),
            rgb565_bytes(expected_tile.crop((0, 0, 106, 55))),
        )
        self.assertEqual(
            mem.read_bytes(blits[1][3], 106 * 24 * 2),
            rgb565_bytes(expected_tile.crop((0, 55, 106, 79))),
        )

    def test_fm_radio_redesign_full_incremental_volume_and_safemode(self):
        events = []

        def _hook_fill(c):
            w_idx, rect_ptr = c.regs[1], c.regs[2]
            x1, y1, x2, y2 = struct.unpack(">4H", c.mem.read_bytes(rect_ptr, 8))
            events.append(("fill", w_idx, (x1, y1, x2, y2)))
            bg = 0xFFFF if (c.mem.read_u8(VA_RAM_THEME_BANK) & 1) == 0 else 0x0000
            if x1 <= 160 <= x2 and y1 <= 26 <= y2:
                c.mem.write_u16_be(VA_FRAMEBUFFER + (26 * 320 + 160) * 2, bg)

        def _hook_fmt_freq(c):
            # Verified stock unit: 1 Hz! (102,500,000 = 102.5 MHz, 88,000,000 = 88.0 MHz)
            freq_hz, buf = c.regs[1], c.regs[2]
            if freq_hz == 102500000:
                raw = bytes([1, 0, 2, 0x2E, 5, 0, 0, 0x20, 0x20])
            else:
                raw = bytes([0x20, 8, 8, 0x2E, 0, 0, 0, 0x20, 0x20])
            c.mem.map_data(buf, raw)
            events.append(("fmt_freq", freq_hz))

        def _hook_draw_freq(c):
            # Verified stock ABI: R1=ptr, R2=cnt, R3=blink_dot, R4=freq_font_id (3 = 24x31)!
            buf_ptr, cnt, blink, font_id = c.regs[1], c.regs[2], c.regs[3], c.regs[4]
            ramp = c.mem.read_u32_be(c.regs[0] + 4)
            rect_ptr = c.mem.read_u32_be(c.regs[0] + 0xC)
            rect = struct.unpack(">4H", c.mem.read_bytes(rect_ptr, 8))
            events.append(("draw_freq", list(c.mem.read_bytes(buf_ptr, cnt)), cnt, blink, font_id, ramp, rect))

        def _hook_draw_text(c):
            s_ptr, ln, fid = c.regs[1], c.regs[2], c.regs[3]
            ramp = c.mem.read_u32_be(c.regs[0])
            rect_ptr = c.mem.read_u32_be(c.regs[0] + 8)
            rect = struct.unpack(">4H", c.mem.read_bytes(rect_ptr, 8))
            events.append(("draw_text", s_ptr, ln, fid, ramp, rect))

        hooks = {
            VA_FILL_RECT_THEME: _hook_fill,
            VA_FMT_FREQ_HZ: _hook_fmt_freq,
            VA_DRAW_FREQ_DIGITS: _hook_draw_freq,
            VA_DRAW_TEXT: _hook_draw_text,
            VA_DIRTY_RECT_MARK: lambda c: events.append(("dirty", struct.unpack(">4H", c.mem.read_bytes(c.regs[1], 8)))),
            VA_FM_VOL_BAR: lambda c: events.append(("vol_bar",)),
            VA_FM_ALT_BAR: lambda c: events.append(("alt_bar",)),
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})
        mem.write_u8(VA_RAM_THEME_BANK, 0)  # Daylight
        mem.write_u8(VA_RAM_LANG, 1)        # Russian
        mem.write_u8(VA_RAM_SNAP_CURR + 0x08, 0x00)   # Single-Band (bit6 == 0)
        mem.write_u8(VA_RAM_SNAP_CURR + 0x10, 0x03)   # mode 3 = FM Radio Mode!
        mem.write_u8(VA_RAM_SNAP_CURR + 0x274, 0x00)  # Scope overlay off
        mem.write_u32_be(VA_RAM_SNAP_CURR + 0x14, 102500000)  # 102.5 MHz in exact 1 Hz!
        mem.write_u8(VA_RAM_SNAP_CURR + 0x2E, 0x00)   # blink=0
        mem.write_u8(VA_RAM_SNAP_CURR + 0x73, (7 << 4) | 0x02)  # S = 7/10 active

        def _run_fm_hook(force_full):
            """Execute fn_draw_fm_radio with exact 0xFFF1CC79 stack frame (0x14[SP]=force_full)."""
            sp0 = cpu.regs[0]
            mem.write_u32_be(sp0 + 0x14, force_full)
            cpu.regs[6] = VA_RAM_SNAP_PREV
            cpu.pc = self.syms["fn_draw_fm_radio"]
            for _ in range(900000):
                if cpu.pc in (VA_FM_DRAW_STOCK_CONT, VA_FM_DRAW_EPILOGUE):
                    return cpu.pc, sp0
                if cpu.pc in cpu.hooks:
                    cpu.hooks[cpu.pc](cpu)
                    cpu.pc = cpu._pop32()
                else:
                    cpu._step()
            self.fail(f"fn_draw_fm_radio did not reach exit (pc=0x{cpu.pc:08x})")

        # 1. Normal VFO mode (0x10 == 0) MUST fall back to stock 0xFFF1CD29 with R6/SP untouched & Z=0!
        mem.write_u8(VA_RAM_SNAP_CURR + 0x10, 0x00)
        end_pc, sp0 = _run_fm_hook(force_full=1)
        self.assertEqual(end_pc, VA_FM_DRAW_STOCK_CONT)
        self.assertEqual(cpu.regs[0], sp0)
        self.assertEqual(cpu.regs[6], VA_RAM_SNAP_PREV)
        self.assertEqual(cpu.regs[2], 1)
        self.assertEqual(cpu.regs[14], 1)
        self.assertFalse(cpu.flag_z)

        # 1b. FM Radio Mode with Scope overlay active (0x274 != 0) falls back to stock!
        mem.write_u8(VA_RAM_SNAP_CURR + 0x10, 0x03)
        mem.write_u8(VA_RAM_SNAP_CURR + 0x274, 0x01)
        end_pc, sp0 = _run_fm_hook(force_full=1)
        self.assertEqual(end_pc, VA_FM_DRAW_STOCK_CONT)
        self.assertEqual(cpu.regs[0], sp0)
        mem.write_u8(VA_RAM_SNAP_CURR + 0x274, 0x00)

        # 2. FM Radio Mode (0x10 == 3, 0x274 == 0) opens Beta 5 LIGHT Daylight Retro UI + RED needle!
        events.clear()
        end_pc, sp0 = _run_fm_hook(force_full=1)
        self.assertEqual(end_pc, VA_FM_DRAW_EPILOGUE)
        self.assertEqual(cpu.regs[0], sp0)
        self.assertIn(("fill", 2, (0, 24, 319, 185)), events)
        self.assertTrue(any(e[0] == "draw_freq" and e[1] == [1, 0, 2, 0x2E, 5] and e[2] == 5 and e[4] == 3 for e in events))
        self.assertTrue(any(e[0] == "draw_text" and e[1] == VA_STR_MHZ and e[3] == 4 for e in events))
        self.assertIn(("dirty", (0, 188, 319, 233)), events)
        self.assertIn(("dirty", (0, 186, 319, 279)), events)
        # Verify exact-Hz interactive RED needle for 102.5 MHz at nx = 35 + ((145*5)>>2) = 216!
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (200 * 320 + 216) * 2), RGB565_FM_NEEDLE_HI)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (200 * 320 + 215) * 2), RGB565_FM_NEEDLE_RED)
        # Verify LIGHT Daylight console (0xEF9E) + teal 10-block meter (block 0 active, block 9 inactive)!
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (275 * 320 + 160) * 2), RGB565_FM_DAY_CONSOLE)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (254 * 320 + 60) * 2), RGB565_FM_DAY_BAR_ON)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (254 * 320 + 210) * 2), RGB565_FM_DAY_BAR_OFF)

        # 3. 76-108 MHz Japanese band mode (CFG_FM_BAND=1): 88.0 MHz -> nx = 32 + ((120*4)/5) = 128!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_FM_BAND, 1)
        mem.write_u32_be(VA_RAM_SNAP_CURR + 0x14, 88000000)
        end_pc, _ = _run_fm_hook(force_full=1)
        self.assertEqual(end_pc, VA_FM_DRAW_EPILOGUE)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (200 * 320 + 128) * 2), RGB565_FM_NEEDLE_HI)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_FM_BAND, 0)
        mem.write_u32_be(VA_RAM_SNAP_CURR + 0x14, 102500000)
        end_pc, _ = _run_fm_hook(force_full=1)
        self.assertEqual(end_pc, VA_FM_DRAW_EPILOGUE)

        # 4. Copy curr -> prev snapshot; incremental tick with zero changes MUST emit ZERO draw calls!
        for off in (0x03, 0x08, 0x10, 0x2E, 0x73, 0x274):
            mem.write_u8(VA_RAM_SNAP_PREV + off, mem.read_u8(VA_RAM_SNAP_CURR + off))
        mem.write_u32_be(VA_RAM_SNAP_PREV + 0x14, mem.read_u32_be(VA_RAM_SNAP_CURR + 0x14))
        events.clear()
        end_pc, _ = _run_fm_hook(force_full=0)
        self.assertEqual(end_pc, VA_FM_DRAW_EPILOGUE)
        self.assertEqual(events, [])

        # 5. Self-healing sentinel: if stock volume popup (0xFFF30486) overwrites lower console, next tick restores it!
        mem.write_u16_be(VA_FRAMEBUFFER + (275 * 320 + 160) * 2, 0x1234)
        events.clear()
        end_pc, _ = _run_fm_hook(force_full=0)
        self.assertEqual(end_pc, VA_FM_DRAW_EPILOGUE)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (275 * 320 + 160) * 2), RGB565_FM_DAY_CONSOLE)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (200 * 320 + 216) * 2), RGB565_FM_NEEDLE_HI)

        # 6. Night theme -> DARK console (0x18A2) + warm amber blocks!
        mem.write_u8(VA_RAM_THEME_BANK, 1)
        end_pc, _ = _run_fm_hook(force_full=1)
        self.assertEqual(end_pc, VA_FM_DRAW_EPILOGUE)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (275 * 320 + 160) * 2), RGB565_FM_NIGHT_CONSOLE)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (254 * 320 + 60) * 2), RGB565_FM_NIGHT_BAR_ON)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (254 * 320 + 210) * 2), RGB565_FM_NIGHT_BAR_OFF)

        # 7. CFG_FM_UI == 0 -> falls back to stock FM Radio Mode (0xFFF1CD29)!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_FM_UI, 0)
        end_pc, sp0 = _run_fm_hook(force_full=0)
        self.assertEqual(end_pc, VA_FM_DRAW_STOCK_CONT)
        self.assertEqual(cpu.regs[0], sp0)
        self.assertTrue(cpu.flag_z)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_FM_UI, 1)

        # 8. Safe Mode -> falls back to stock FM Radio Mode (0xFFF1CD29)!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        end_pc, sp0 = _run_fm_hook(force_full=1)
        self.assertEqual(end_pc, VA_FM_DRAW_STOCK_CONT)
        self.assertEqual(cpu.regs[0], sp0)
        self.assertFalse(cpu.flag_z)

    def test_smeter_pro_peak_hold_dual_vfo_decay_and_clear_hook(self):
        events = []
        hooks = {
            VA_FILL_RECT_THEME: lambda c: events.append(("fill", c.regs[1], c.regs[2])),
            VA_SMETER_DRAW_STOCK: lambda c: events.append(("stock_smeter", c.regs[1], c.mem.read_u32_be(c.regs[0] + 4), c.mem.read_u32_be(c.regs[0] + 8))),
            VA_DIRTY_RECT_MARK: lambda c: events.append(("dirty", c.regs[1])),
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})
        mem.write_u8(VA_RAM_THEME_BANK, 0)  # Daylight (peak marker = RGB565_SM_PEAK_DAY)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_SMETER_DEC, 0)  # 1s fast decay (8 ticks)

        rect_a = 0x00048100  # VFO A: y0=100 (<140), x0=40
        rect_b = 0x00048110  # VFO B: y0=190 (>=140), x0=40
        meter_a = 0x00048120
        mem.map_data(rect_a, struct.pack(">4H", 40, 100, 180, 112))
        mem.map_data(rect_b, struct.pack(">4H", 40, 190, 180, 202))

        # 1. VFO A spikes to 12 segments -> peak_a = 12, curr_a = 12 (no separate marker yet)
        cpu.regs[7] = rect_a
        res = cpu.call(self.syms["fn_smeter_pro_draw"], args=(12,), max_steps=4096)
        self.assertTrue(res.halted_by_rts)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SM_A_CURR), 12)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SM_A_PEAK), 12)
        self.assertEqual(events[0], ("stock_smeter", 12, 6, rect_a))

        # 2. VFO A drops to 5 segments -> peak marker drawn at idx=11 (x = 40 + 110 = 150, y = 100, h = 12)
        res = cpu.call(self.syms["fn_smeter_pro_draw"], args=(5,), max_steps=4096)
        self.assertTrue(res.halted_by_rts)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SM_A_PEAK), 12)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (105 * 320 + 153) * 2), RGB565_SM_PEAK_DAY)

        # 3. VFO B independently spikes to 8 -> drops to 2 (idx=7, x = 40 + 70 = 110, y = 193, h = 9)
        mem.write_u8(VA_RAM_THEME_BANK, 1)  # Night (peak marker = RGB565_SM_PEAK_NIGHT)
        cpu.regs[7] = rect_b
        cpu.call(self.syms["fn_smeter_pro_draw"], args=(8,), max_steps=4096)
        cpu.call(self.syms["fn_smeter_pro_draw"], args=(2,), max_steps=4096)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SM_B_PEAK), 8)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SM_A_PEAK), 12)  # VFO A untouched!
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (196 * 320 + 114) * 2), RGB565_SM_PEAK_NIGHT)

        # 4. Carrier drop (fn_smeter_pro_clear with [R6]&0x06 == 0) decays VFO A peak after 8 ticks!
        mem.write_u8(meter_a, 0x00)
        cpu.regs[6] = meter_a
        cpu.regs[7] = rect_a
        for _ in range(9):
            res = cpu.call(self.syms["fn_smeter_pro_clear"], args=(2, rect_a), max_steps=4096)
            self.assertTrue(res.halted_by_rts)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SM_A_CURR), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SM_A_PEAK), 11)  # stepped down 12 -> 11!

        # 5. Hold mode (CFG_SMETER_DEC == 2): never decays!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_SMETER_DEC, 2)
        for _ in range(20):
            res = cpu.call(self.syms["fn_smeter_pro_clear"], args=(2, rect_a), max_steps=4096)
            self.assertTrue(res.halted_by_rts)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SM_A_PEAK), 11)

        # 6. Safe Mode bypasses peak-hold cleanly
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        cpu.regs[7] = rect_a
        res = cpu.call(self.syms["fn_smeter_pro_draw"], args=(14,), max_steps=4096)
        self.assertTrue(res.halted_by_rts)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SM_A_PEAK), 11)  # untouched in Safe Mode!

    def test_safety_gates_refuse_126_and_preserve_boot_block(self):
        with self.assertRaises(ValueError):
            build_beta4_native_overlay(self.orig_c1, self.orig_c1, self.font_path, release="1.26")
        self.assertEqual(self.patched_c1[0x1FE000:], self.orig_c1[0x1FE000:])


if __name__ == "__main__":
    unittest.main()
