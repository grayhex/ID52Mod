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
    RGB565_LIST_HDR_DAY,
    RGB565_LIST_HDR_NIGHT,
    RGB565_LIST_SEL_DAY,
    RGB565_LIST_SEL_NIGHT,
    RGB565_SM_PEAK_DAY,
    RGB565_SM_PEAK_NIGHT,
)
from id52mod.beta7_scanner import (
    COORD_OFF_CB_GRP,
    COORD_OFF_CB_SEL,
    COORD_OFF_FE_CUR,
    COORD_OFF_FE_EDIT_HZ,
    COORD_OFF_FE_ERR,
    COORD_OFF_GL_ORIG_A,
    COORD_OFF_GL_SAVED,
    COORD_OFF_LAST_VOL,
    COORD_OFF_MR_IMP_IDX,
    COORD_OFF_MR_IMP_ST,
    COORD_OFF_MR_IMP_TICKS,
    COORD_OFF_PK_CNT,
    COORD_OFF_PK_GRP,
    COORD_OFF_PK_IDX,
    COORD_OFF_PK_LEN,
    COORD_OFF_PK_LIVE,
    COORD_OFF_PK_PTR,
    COORD_OFF_PK_REG,
    COORD_OFF_PK_SAVED,
    COORD_OFF_PK_SCAN_HOLD,
    COORD_OFF_PK_SEL,
    COORD_OFF_PK_STAGE,
    COORD_OFF_PK_VALID,
    COORD_OFF_REPLAY_ST,
    COORD_OFF_SCAN_TOP,
    COORD_OFF_SMART_GRP,
    COORD_OFF_SWEEP_PH,
    COORD_OFF_TEMP_AVOID,
    COORD_OFF_VOL_TMR,
    MOD_COORD_BASE,
    MOD_MEMSCOPE_BAND_STRIDE,
    MOD_MEMSCOPE_BASE,
    MOD_MEMSCOPE_DR_FREQ_BASE,
    MOD_MEMSCOPE_DR_SCRATCH,
    MOD_OFF_CFG_MEMSCOPE,
    MOD_OFF_MEMSCOPE_ACT,
    SCOPE_STRUCT_STRIDE,
    SUB_PAGE_CHANNEL_BROWSER,
    SUB_PAGE_FREQ_EDITOR,
    SUB_PAGE_FREQ_PACKS,
    SUB_PAGE_MONITOR,
    SUB_PAGE_RX_DIAG,
    SUB_PAGE_TONE_SQL,
    VA_APPLY_MR_TUNE,
    VA_APPLY_RF_TUNE,
    VA_COMMIT_VFO_FREQ,
    VA_DR_READ_REC,
    VA_FREQ_IN_BAND_CHK,
    VA_GET_ACTIVE_DR_IDX,
    VA_GET_BAND_FREQ_STEP,
    VA_GET_DR_COUNT,
    VA_GET_FREQ_BAND,
    VA_GET_LIVE_VOL,
    VA_GET_MR_FREQ,
    VA_GET_MR_MODE,
    VA_GET_MR_SKIP,
    VA_GET_TONE_IDX,
    VA_GET_TONE_MODE,
    VA_IS_QSO_RECORDING,
    VA_IS_TONE_SCAN,
    VA_MR_SET_FREQ_CACHE,
    VA_MR_SET_GRP_NAME,
    VA_MR_SET_MODE_CACHE,
    VA_MR_SYNC_COUNTS,
    VA_MR_WRITE_NEW,
    VA_PHYS_VOL_CONT,
    VA_PHYS_VOL_HOOK,
    VA_RAM_GPS_FIX_BYTE,
    VA_RAM_GROUP_LINK_BASE,
    VA_RAM_HW_TICK_BYTE,
    VA_RAM_MR_DISP_CACHE,
    VA_RAM_MR_FREE_HEAD,
    VA_RAM_MR_GRP_NAME_BASE,
    VA_RAM_MR_GRP_ORDER,
    VA_RAM_MR_IDX_TABLE,
    VA_RAM_SCOPE_DISP,
    VA_RAM_SCOPE_LOCK_UI,
    VA_RAM_SCOPE_STRUCT,
    VA_RAM_VOL_LEVEL,
    VA_READ_PROG_EDGE,
    VA_SCOPE_BIN_VALID_CONT,
    VA_SCOPE_EDGE_FORCE_CONT,
    VA_SCOPE_GET_FREQ_CONT,
    VA_SCOPE_GET_MOD_CONT,
    VA_SCOPE_HW_GATE,
    VA_SCOPE_IS_41,
    VA_SCOPE_IS_CENTER_OPT,
    VA_SCOPE_ON_TUNE_CONT,
    VA_SCOPE_SET_SWEEP_CONT,
    VA_SCOPE_WF_CLEAR,
    VA_SCOPE_WF_SHIFT,
    VA_SET_MOD_MODE,
    VA_SET_MR_CH,
    VA_SET_MR_GRP,
    VA_SET_SCAN_DIR,
    VA_SET_VFO_FREQ,
    VA_STEP_IDX_TO_HZ,
    VA_TEMP_SKIP_CANCEL,
    VA_UI_PUMP_HOOK,
    VA_UI_PUMP_ORIG,
    VA_VOICE_PLAY_CHECK,
    VA_VOICE_PLAY_ENTER,
)
from id52mod.native_rx import (
    BETA4_HOOK_SITES,
    KEY_CODE_SQL,
    MAIN_MENU_COUNT,
    MOD_CH_ICON_ID,
    MOD_CH_LEAF_ID,
    MOD_DIAG_ICON_ID,
    MOD_DIAG_LEAF_ID,
    MOD_FREQ_ICON_ID,
    MOD_FREQ_LEAF_ID,
    MOD_ICON_ID,
    MOD_LEAF_ID,
    MOD_MON_ICON_ID,
    MOD_MON_LEAF_ID,
    MOD_PACKS_ICON_ID,
    MOD_PACKS_LEAF_ID,
    MOD_RFLOG_ICON_ID,
    MOD_RFLOG_LEAF_ID,
    MOD_SCAN_ICON_ID,
    MOD_SCAN_LEAF_ID,
    MOD_OFF_ACT_A_IDX,
    MOD_OFF_ACT_B_IDX,
    MOD_OFF_BATT_DRAWN,
    MOD_OFF_BATT_DV,
    MOD_OFF_BATT_MAX,
    MOD_OFF_BATT_MIN,
    MOD_OFF_BATT_TICK,
    MOD_OFF_BOOT_KEY,
    MOD_OFF_BOOT_WIN,
    MOD_OFF_CFG_BATT_BAR,
    MOD_OFF_CFG_BATT_RATE,
    MOD_OFF_CFG_DSTAR_GW,
    MOD_OFF_CFG_FAST_PIC,
    MOD_OFF_CFG_FM_BAND,
    MOD_OFF_CFG_FM_UI,
    MOD_OFF_CFG_MM_LIST,
    MOD_OFF_CFG_QM_THEME,
    MOD_OFF_CFG_SCOPE_DAY,
    MOD_OFF_CFG_SCOPE_PILL,
    MOD_OFF_CFG_SMETER_DEC,
    MOD_OFF_CFG_SMETER_EN,
    MOD_OFF_DIRECT_APP,
    MOD_OFF_FLAGS,
    MOD_OFF_HUB_BATT_SIG,
    MOD_OFF_HUB_SEL,
    MOD_OFF_HUB_TOP,
    MOD_OFF_LOG_CLR_ARM,
    MOD_OFF_LOG_COUNT,
    MOD_OFF_LOG_HEAD,
    MOD_OFF_LOG_SEL,
    MOD_OFF_LOG_SORT,
    MOD_OFF_LOG_TOP,
    MOD_OFF_MAGIC,
    MOD_OFF_MM_DRAWN,
    MOD_OFF_MM_TOP,
    MOD_OFF_OPT_SEL,
    MOD_OFF_PROFILE_IDX,
    MOD_OFF_QM_LAUNCH,
    MOD_OFF_REDRAW_MM,
    MOD_OFF_RETURN_TO_SCAN,
    MOD_OFF_SAFE_MODE,
    MOD_OFF_SCAN_ACT_SIG,
    MOD_OFF_SCAN_HOLD,
    MOD_OFF_SCAN_PROG_IDX,
    MOD_OFF_SCAN_SAVED_PAUSE,
    MOD_OFF_SCAN_SIG,
    MOD_OFF_SCAN_SIG2,
    MOD_OFF_SCAN_TICK,
    MOD_OFF_SM_A_ACT,
    MOD_OFF_SM_A_CURR,
    MOD_OFF_SM_A_TMR,
    MOD_OFF_SM_A_PEAK,
    MOD_OFF_SM_B_ACT,
    MOD_OFF_SM_B_CURR,
    MOD_OFF_SM_B_PEAK,
    MOD_OFF_SM_RX_HITS,
    MOD_OFF_STUB_OPEN,
    MOD_OFF_SUB_PAGE,
    MOD_OFF_SWEEP_LOCK,
    MOD_QM_LOG_ID,
    MOD_QM_SAVE_ID,
    MOD_QM_SCAN_ID,
    MOD_QM_THEME_ID,
    MOD_RAM_BASE,
    MOD_RAM_MAGIC,
    MOD_RFLOG_BASE,
    MOD_RFLOG_STRIDE,
    MR_MW_CODE_JP_SITES,
    NATIVE_FLASH_OFFSET,
    NATIVE_FLASH_VA,
    NAV_TABLE_18,
    RX_FLASH_BASE,
    SCREEN_WRITE_NEW_CH,
    VA_ADC_TO_DV,
    VA_BLIT_RGB565,
    VA_DIRTY_RECT_MARK,
    VA_DRAW_FREQ_DIGITS,
    VA_DRAW_MM_EPILOGUE,
    VA_DRAW_MM_STOCK_CONT,
    VA_DRAW_MM_TILE_CONT,
    VA_DRAW_MM_TILE_NEXT,
    VA_DRAW_TEXT,
    VA_DSTAR_ONGW_COMMIT,
    VA_DSTAR_ONGW_IS_G,
    VA_DSTAR_ONGW_SKIP,
    VA_EDITOR_LANG_HOOK,
    VA_FATFS_WRITE,
    VA_FILL_RECT_THEME,
    VA_FM_ALT_BAR,
    VA_FM_DRAW_EPILOGUE,
    VA_FM_DRAW_STOCK_CONT,
    VA_FM_VOL_BAR,
    VA_FMT_FREQ_HZ,
    VA_FRAMEBUFFER,
    VA_GET_ACTIVE_BAND,
    VA_GET_BAND_FREQ,
    VA_GET_BAND_MEM_CH,
    VA_GET_BAND_MEM_GRP,
    VA_GET_BAND_MODE,
    VA_GET_BAND_OPMODE,
    VA_GET_BATT_ADC,
    VA_GET_MR_SCAN_TYPE,
    VA_GET_PAUSE_TIMER_CONT,
    VA_GET_POWER_SRC,
    VA_GET_RESUME_TIMER_CONT,
    VA_GET_SYS_LANG,
    VA_GET_VFO_SCAN_TYPE,
    VA_IS_CHARGING,
    VA_IS_DUALWATCH,
    VA_IS_SCANNING,
    VA_IS_SCAN_ACTIVE_RUN,
    VA_IS_SQUELCH_OPEN,
    VA_LANG_EFF_CONT,
    VA_LANG_HIDE_CONT,
    VA_LANG_HIDE_NOT_D1,
    VA_LANG_HIDE_RET,
    VA_LEAF_TABLE,
    VA_MEMCMP,
    VA_MENU_LIST_TABLE,
    VA_MM_CHK_ENABLED,
    VA_MM_CHK_STOCK_CONT,
    VA_MM_CURSOR_RAM,
    VA_MM_ENT_EPILOGUE,
    VA_MM_ENT_HANDLER,
    VA_MM_ENT_STOCK_CONT,
    VA_MM_NAV_HOOK,
    VA_MM_DIAL_HOOK,
    VA_MM_NAV_SOUND,
    VA_MM_NAV_STOCK_CONT,
    VA_MM_RIGHT_HOOK,
    VA_MW_INIT_STAGING,
    VA_MW_NORM_BAND,
    VA_MW_SYNC_DISPLAY,
    VA_PUSH_SCREEN,
    VA_RAM_BAND_CTRL,
    VA_RAM_LIVE_SMETER_BASE,
    VA_RAM_MW_STAGING,
    VA_RAM_PAUSE_TIMER,
    VA_RAM_SUBMUTE_CFG,
    VA_RAM_SUBMUTE_STAT,
    VA_RAM_TOP_SCREEN_ID,
    VA_RXPIC_ZERO1_DONE,
    VA_RXPIC_ZERO1_STOCK,
    VA_RXPIC_ZERO2_DONE,
    VA_RXPIC_ZERO2_STOCK,
    VA_RXPIC_ZERO3_DONE,
    VA_RXPIC_ZERO3_STOCK,
    VA_SCAN_CHECK_PEDGE,
    VA_SCAN_RESUME,
    VA_SCAN_START_UI,
    VA_SCAN_STOP,
    VA_SET_MR_SCAN_TYPE,
    VA_SET_VFO_SCAN_TYPE,
    VA_STOCK_ZERO_512,
    VA_SUBMUTE_HELPER1,
    VA_SUBMUTE_HELPER2,
    VA_SUB_MUTE_MUTE_TAIL,
    VA_SUB_MUTE_STOCK_CONT,
    VA_SUB_MUTE_UNMUTE_TAIL,
    VA_SWITCH_OPMODE,
    VA_TEMP_SKIP_CAN,
    VA_TEMP_SKIP_EXEC,
    VA_MM_SAVE_SEL,
    VA_MM_TOP_RAM,
    VA_POS_TABLE,
    VA_QM1_VIS_CONT,
    VA_QM2_VIS_CONT,
    VA_QM_CLOSE,
    VA_QM_DRAW_CONT,
    VA_QM_DRAW_DEREF,
    VA_QM_EXEC_CONT,
    VA_QM_EXEC_DONE,
    VA_RAM_ACTIVE_MR_NAME,
    VA_RAM_BG_COLOR,
    VA_RAM_DISP_LANG,
    VA_RAM_FM_FLAGS,
    VA_RAM_GPS_SELECT,
    VA_RAM_KEY_CODE,
    VA_RAM_KEY_MATRIX_ROW0,
    VA_RAM_KEY_MATRIX_VALID,
    VA_RAM_LANG,
    VA_RAM_SNAP_CURR,
    VA_RAM_SNAP_PREV,
    VA_RAM_SNAP_PREV_B1,
    VA_RAM_SYS_LANG,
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


def _stock_fmt_freq_hz(c) -> None:
    """Hardware-exact mock of stock 1.27 VA_FMT_FREQ_HZ (0xFFF2DB76 -> 0xFFF2DB2E).

    Writes 9 bytes using RAW DIGIT INDICES 0x00..0x09 (NOT ASCII '0'..'9'!),
    0x20 for leading space, and 0x2E for '.'. Designed strictly for VA_DRAW_FREQ_DIGITS
    (0xFFF127B8); any code passing these raw bytes directly to VA_DRAW_TEXT is a bug!
    """
    hz, dst = c.regs[1], c.regs[2]
    mhz = hz // 1_000_000
    rem = (hz % 1_000_000) // 10
    txt = f"{mhz:3d}.{rem:05d}"
    for idx_b, ch in enumerate(txt):
        val = (ord(ch) - 0x30) if ("0" <= ch <= "9") else ord(ch)
        c.mem.write_u8(dst + idx_b, val)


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
    """Create a 2 MiB component1.bin stub with all 29 verified 1.27 hook sites, MR/MW strings & QM/MM tables."""
    logical = bytearray(b"\xff" * 0x200000)
    # Place exact stock logical bytes at each of the 29 hook sites
    for site in BETA4_HOOK_SITES:
        off = site.va - RX_FLASH_BASE
        logical[off:off + len(site.expected_logical)] = site.expected_logical
    # Place exact stock MOV.L #stock_va, R<reg> instructions for all 17 MR/MW code string sites
    for instr_va, reg_num, stock_target_va, _ in MR_MW_CODE_JP_SITES:
        off = instr_va - RX_FLASH_BASE
        logical[off:off + 6] = bytes([0xFB, ((reg_num & 0xF) << 4) | 0x02]) + struct.pack("<I", stock_target_va)
    raw = bytearray(word_swap_rx_be(bytes(logical)))
    # Place stock 10-item Main Menu children array at 0x2076 (raw big-endian data!)
    stock_10 = bytes([0x01, 0x00, 0x03]) + bytes(range(3, 30))
    raw[0x2076:0x2076 + 30] = stock_10
    # Place stock QM[1] (32 items @ 0x9532) & QM[2] (25 items @ 0x9572) headers & ID arrays
    # Include the real stock GPS-requiring item IDs (0x002B, 0x002C, 0x0051) in both tables!
    raw[0x1B931] = 0x1F
    struct.pack_into(">I", raw, 0x1B968, 0xFFE09532)
    raw[0x1B96D] = 0x18
    struct.pack_into(">I", raw, 0x1B9A4, 0xFFE09572)
    qm1_synth = [30 + i for i in range(32)]
    qm1_synth[10], qm1_synth[11], qm1_synth[12] = 0x002B, 0x002C, 0x0051
    qm2_synth = [50 + i for i in range(25)]
    qm2_synth[8], qm2_synth[9], qm2_synth[10] = 0x002B, 0x002C, 0x0051
    raw[0x9532:0x9532 + 64] = b"".join(struct.pack(">H", v) for v in qm1_synth)
    raw[0x9572:0x9572 + 50] = b"".join(struct.pack(">H", v) for v in qm2_synth)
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
        # Also map all patched hook sites so calling site.va executes the real BSR.A/BRA.A!
        for site in BETA4_HOOK_SITES:
            site_code = extract_logical_code_slice(self.patched_c1, site.va, len(site.expected_logical))
            mem.map_code(site.va, site_code)
        mem.map_data(self.ro_va, self.ro_raw)
        # Map stock QM1/QM2 ID tables (0xFFE09532..0xFFE095A3) so GPS-OFF filter reads exact IDs!
        mem.map_data(0xFFE09532, self.patched_c1[0x9532:0x9532 + 64])
        mem.map_data(0xFFE09572, self.patched_c1[0x9572:0x9572 + 50])
        eff_hooks = {
            VA_GET_ACTIVE_BAND: lambda c: c.regs.__setitem__(1, 0),
            # Exact stock 0xFFE8BBA2 -> 0xFFE9987A live speaker volume RAM (0x0003BBD4 + 0x1B53 + band)!
            VA_GET_LIVE_VOL: lambda c: c.regs.__setitem__(
                1, c.mem.read_u8(VA_SETTINGS_BASE + 0x1B53 + (c.regs[1] & 1))
            ),
            VA_UI_PUMP_ORIG: lambda c: None,
            VA_GET_MR_MODE: lambda c: c.regs.__setitem__(1, 0),
            VA_SCOPE_HW_GATE: lambda c: c.regs.__setitem__(1, 0),
        }
        if hooks:
            eff_hooks.update(hooks)
        return RxCpu(mem, hooks=eff_hooks, initial_sp=0x00008000), mem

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

        # Normal Mode: Main Menu (R1=0) -> 18 items (10 stock + 8 dedicated ID52Mod apps, ID52Mod last!)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 0)
        cpu.call(self.syms["fn_mm_count"], args=(0,))
        self.assertEqual(cpu.regs[12], MAIN_MENU_COUNT)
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
        for idx, leaf_id in enumerate((
            MOD_SCAN_LEAF_ID, MOD_PACKS_LEAF_ID, MOD_RFLOG_LEAF_ID, MOD_MON_LEAF_ID,
            MOD_CH_LEAF_ID, MOD_FREQ_LEAF_ID, MOD_DIAG_LEAF_ID, MOD_LEAF_ID,
        )):
            self.assertEqual(
                mem.read_bytes(mm_arr + (10 + idx) * 3, 3),
                bytes([0x03, (leaf_id >> 8) & 0xFF, leaf_id & 0xFF]),
            )

        cpu.regs[15] = 0xCAFEBABE  # LIVE menu_idx * 3 in stock 0xFFE766AB!
        cpu.call(self.syms["fn_mm_save_ptr"], args=(0, VA_MENU_LIST_TABLE))
        self.assertEqual(cpu.regs[1], mm_arr)
        self.assertEqual(cpu.regs[15], 0xCAFEBABE)

        # Safe Mode fn_mm_save_ptr -> stock pointer & R15 preserved
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        cpu.call(self.syms["fn_mm_save_ptr"], args=(0, VA_MENU_LIST_TABLE))
        self.assertEqual(cpu.regs[1], 0xFFE02076)
        self.assertEqual(cpu.regs[15], 0xCAFEBABE)

        # fn_mm_slot_count: Normal=18, Safe=10, always decrements R1 by 1
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 0)
        cpu.call(self.syms["fn_mm_slot_count"], args=(5,))
        self.assertEqual(cpu.regs[15], MAIN_MENU_COUNT)
        self.assertEqual(cpu.regs[1], 4)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        cpu.call(self.syms["fn_mm_slot_count"], args=(5,))
        self.assertEqual(cpu.regs[15], 10)
        self.assertEqual(cpu.regs[1], 4)

        # fn_mm_leaf_icon: leaves 0x01F8..0x01FF -> pointers to bytes 0x0B..0x12
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 0)
        for leaf_id, expected_icon in (
            (MOD_SCAN_LEAF_ID, MOD_SCAN_ICON_ID),
            (MOD_PACKS_LEAF_ID, MOD_PACKS_ICON_ID),
            (MOD_RFLOG_LEAF_ID, MOD_RFLOG_ICON_ID),
            (MOD_MON_LEAF_ID, MOD_MON_ICON_ID),
            (MOD_CH_LEAF_ID, MOD_CH_ICON_ID),
            (MOD_FREQ_LEAF_ID, MOD_FREQ_ICON_ID),
            (MOD_DIAG_LEAF_ID, MOD_DIAG_ICON_ID),
            (MOD_LEAF_ID, MOD_ICON_ID),
        ):
            cpu.regs[7] = leaf_id
            cpu.regs[3] = VA_LEAF_TABLE
            cpu.call(self.syms["fn_mm_leaf_icon"])
            icon_byte_ptr = mem.read_u32_be(cpu.regs[7])
            self.assertEqual(mem.read_u8(icon_byte_ptr), expected_icon)

    def test_main_menu_nav_all_52_transitions_and_stub_freeze(self):
        calls = []
        hooks = {
            VA_MM_NAV_SOUND: lambda c: calls.append(("sound", c.regs[1])),
            VA_MM_SAVE_SEL: lambda c: calls.append(("save",)),
            VA_REQ_REDRAW: lambda c: calls.append(("redraw",)),
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 0)
        # Test 1: Classic 3x3 Grid mode (CFG_MM_LIST == 0) — all 72 NAV_TABLE_18 transitions (2 full 3x3 pages)!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_MM_LIST, 0)

        for d in range(4):
            for cur in range(MAIN_MENU_COUNT):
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
                self.assertEqual(mem.read_u16_be(VA_MM_CURSOR_RAM), NAV_TABLE_18[d * MAIN_MENU_COUNT + cur])
                self.assertEqual(mem.read_u16_be(VA_MM_TOP_RAM), 0)
                self.assertEqual(calls, [("sound", 1), ("save",), ("redraw",)])

        # Test 2: Scrollable Main Menu List mode (CFG_MM_LIST == 1) — 0..17 wrap & viewport mm_top (0..12)!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_MM_LIST, 1)
        mem.write_u16_be(VA_MM_CURSOR_RAM, 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_MM_TOP, 0)
        # UP (dir 1) wraps 0 -> 17 & scrolls viewport mm_top -> 12!
        cpu.call(self.syms["fn_mm_nav"], args=(1,))
        self.assertEqual(mem.read_u16_be(VA_MM_CURSOR_RAM), 17)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_MM_TOP), 12)
        # DOWN (dir 0) wraps 17 -> 0 & scrolls viewport mm_top -> 0!
        cpu.call(self.syms["fn_mm_nav"], args=(0,))
        self.assertEqual(mem.read_u16_be(VA_MM_CURSOR_RAM), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_MM_TOP), 0)
        # Scroll down 7 times (0 -> 7): mm_top adjusts to 2 so rows 2..7 are visible!
        for _ in range(7):
            cpu.call(self.syms["fn_mm_nav"], args=(0,))
        self.assertEqual(mem.read_u16_be(VA_MM_CURSOR_RAM), 7)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_MM_TOP), 2)

        # Test 3: 8-item Settings-only ID52Mod List open (sub_page==0):
        # Row 0=Main Menu List/Grid inline toggle, 1..4=Battery/S-Meter/FM/Scope, 5=D-STAR & SD (9), 6=Profiles (5), 7=About (6)!
        calls.clear()
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 1)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_HUB_SEL, 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_HUB_TOP, 0)
        mem.write_u16_be(VA_MM_CURSOR_RAM, 12)
        # RIGHT (dir 3) on row 0 (Main Menu) toggles List(1) -> Grid(0) inline!
        res = cpu.call(self.syms["fn_mm_nav"], args=(3,))
        self.assertTrue(res.halted_by_rts)
        self.assertEqual(res.returned_r1, 5)
        self.assertEqual(mem.read_u16_be(VA_MM_CURSOR_RAM), 12)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_CFG_MM_LIST), 0)
        # UP (dir 1) wraps 0 -> 7 & scrolls hub_top -> 2 (rows 2..7 visible)!
        cpu.call(self.syms["fn_mm_nav"], args=(1,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_HUB_SEL), 7)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_HUB_TOP), 2)
        # DOWN (dir 0) wraps 7 -> 0 & scrolls hub_top -> 0!
        cpu.call(self.syms["fn_mm_nav"], args=(0,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_HUB_SEL), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_HUB_TOP), 0)
        # Move DOWN to row 5 (D-STAR & SD) -> RIGHT enters sub_page=9!
        for _ in range(5):
            cpu.call(self.syms["fn_mm_nav"], args=(0,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_HUB_SEL), 5)
        cpu.call(self.syms["fn_mm_nav"], args=(3,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), 9)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 0)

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

        # fn_draw_stub_check with stub_open==2, sub_page==0 (9-item Essentials List), Night (1) + Russian (1)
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
        # Header (0,0) & selected row 0 (0,36) filled in Night Amber RGB565_LIST_HDR_NIGHT / RGB565_LIST_SEL_NIGHT!
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (10 * 320 + 20) * 2), RGB565_LIST_HDR_NIGHT)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (42 * 320 + 200) * 2), RGB565_LIST_SEL_NIGHT)
        self.assertTrue(any(e[0] == "draw_text" and e[1] == b"ID52Mod" for e in events))

        # Press ENT on Essentials List row 1 (Battery Pro) -> opens Page 1 (Battery Pro) & sets stub_open=2!
        events.clear()
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_HUB_SEL, 1)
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

        # Next draw_main_menu tick with stub_open==0, CFG_MM_LIST==0 (Grid) & need_mm_redraw==1 -> forces R1=1 & 0x4[SP]=1!
        cpu3, mem3 = self._new_cpu()
        mem3.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 0)
        mem3.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_MM_LIST, 0)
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

        # Set up draw_main_menu live loop state with two non-overlapping VA_POS_TABLE rects!
        # Write two distinct test rects in RAM above VA_FRAMEBUFFER (0xB8DC..0x377DC) so icon & label don't overlap!
        pos_base = 0x00049000
        mem.write_u16_be(pos_base + (0x10 << 3) + 0, 0)
        mem.write_u16_be(pos_base + (0x10 << 3) + 2, 24)
        mem.write_u16_be(pos_base + (0x10 << 3) + 4, 105)
        mem.write_u16_be(pos_base + (0x10 << 3) + 6, 78)
        mem.write_u16_be(pos_base + (0x11 << 3) + 0, 0)
        mem.write_u16_be(pos_base + (0x11 << 3) + 2, 79)
        mem.write_u16_be(pos_base + (0x11 << 3) + 4, 105)
        mem.write_u16_be(pos_base + (0x11 << 3) + 6, 102)
        r6_table = 0x00048000
        mem.write_u32_be(r6_table, 0x10)
        mem.write_u32_be(r6_table + 4, 0x11)
        sp_val = cpu.regs[0]
        mem.write_u32_be(sp_val, 1)  # [SP] = selected slot 1

        cpu.regs[6] = r6_table
        cpu.regs[10] = 1  # current slot == 1 (selected!)
        cpu.regs[11] = 0x11111111
        cpu.regs[12] = 0x22222222
        cpu.regs[13] = pos_base
        cpu.regs[14] = MOD_ICON_ID
        cpu.pc = self.syms["fn_draw_tile11"]
        # Tile 11 now decodes PackBits-16 RLE directly into VA_FRAMEBUFFER (reclaiming ~53 KiB Flash!)
        for _ in range(200000):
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
        self.assertEqual(cpu.regs[13], pos_base)

        icon_rect = pos_base + (0x10 << 3)
        label_rect = pos_base + (0x11 << 3)
        self.assertEqual(dirty, [icon_rect, label_rect])
        # Verify decoded framebuffer pixels match our Night+Russian Selected Tile 18 (ID52Mod = previews[31]) bit-for-bit!
        ix0, iy0, _, _ = struct.unpack(">4H", mem.read_bytes(icon_rect, 8))
        lx0, ly0, _, _ = struct.unpack(">4H", mem.read_bytes(label_rect, 8))
        expected_tile = self.previews["tile11"][-1]
        exp_icon = rgb565_bytes(expected_tile.crop((0, 0, 106, 55)))
        exp_lbl = rgb565_bytes(expected_tile.crop((0, 55, 106, 79)))
        for row in (0, 27, 54):
            got = mem.read_bytes(VA_FRAMEBUFFER + ((iy0 + row) * 320 + ix0) * 2, 106 * 2)
            self.assertEqual(got, exp_icon[row * 106 * 2:(row + 1) * 106 * 2])
        for row in (0, 12, 23):
            got = mem.read_bytes(VA_FRAMEBUFFER + ((ly0 + row) * 320 + lx0) * 2, 106 * 2)
            self.assertEqual(got, exp_lbl[row * 106 * 2:(row + 1) * 106 * 2])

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

    def test_beta5_final_language_editor_quick_theme_profiles_and_mm_list(self):
        events = []

        def _hook_draw_text(c):
            s_ptr, ln, fid = c.regs[1], c.regs[2], c.regs[3]
            events.append(("draw_text", c.mem.read_bytes(s_ptr, ln), fid))

        hooks = {
            VA_QM_CLOSE: lambda c: events.append(("qm_close",)),
            VA_REQ_REDRAW: lambda c: events.append(("req_redraw",)),
            VA_DIRTY_RECT_MARK: lambda c: events.append(("dirty",)),
            VA_DRAW_TEXT: _hook_draw_text,
            VA_GET_SYS_LANG: lambda c: setattr(c, "regs", [c.regs[0], 1] + c.regs[2:]),
            VA_SMETER_DRAW_STOCK: lambda c: events.append(("sm_stock", c.regs[1])),
            VA_FILL_RECT_THEME: lambda c: events.append(("fill_rect",)),
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})

        # 1. Unified Language: fn_lang_hide_disp hides 0xd1 in Normal Mode, bypasses in Safe Mode!
        cpu.regs[14] = 0xD1
        res = cpu.call(self.syms["fn_lang_hide_disp"], stop_at={VA_LANG_HIDE_RET, VA_LANG_HIDE_CONT, VA_LANG_HIDE_NOT_D1})
        self.assertEqual(res.pc, VA_LANG_HIDE_RET)
        self.assertEqual(cpu.regs[1], 1)
        cpu.regs[14] = 0xD2
        res = cpu.call(self.syms["fn_lang_hide_disp"], stop_at={VA_LANG_HIDE_RET, VA_LANG_HIDE_CONT, VA_LANG_HIDE_NOT_D1})
        self.assertEqual(res.pc, VA_LANG_HIDE_NOT_D1)
        # fn_lang_eff_sync returns System Language (0x3D684) directly & syncs Display Language (0x3D683)!
        mem.write_u8(VA_RAM_SYS_LANG, 1)
        mem.write_u8(VA_RAM_DISP_LANG, 0)
        res = cpu.call(self.syms["fn_lang_eff_sync"], stop_at={VA_LANG_EFF_CONT})
        self.assertTrue(res.halted_by_rts)
        self.assertEqual(res.returned_r1, 1)
        self.assertEqual(mem.read_u8(VA_RAM_DISP_LANG), 1)
        # Safe Mode bypasses both language hooks to stock
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        cpu.regs[14] = 0xD1
        res = cpu.call(self.syms["fn_lang_hide_disp"], stop_at={VA_LANG_HIDE_RET, VA_LANG_HIDE_CONT})
        self.assertEqual(res.pc, VA_LANG_HIDE_CONT)
        res = cpu.call(self.syms["fn_lang_eff_sync"], stop_at={VA_LANG_EFF_CONT})
        self.assertEqual(res.pc, VA_LANG_EFF_CONT)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 0)

        # 2. Channel Name Editor: fn_editor_force_en forces 0 (English ABC) in Normal, calls stock in Safe Mode!
        res = cpu.call(self.syms["fn_editor_force_en"])
        self.assertTrue(res.halted_by_rts)
        self.assertEqual(res.returned_r1, 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        res = cpu.call(self.syms["fn_editor_force_en"])
        self.assertTrue(res.halted_by_rts)
        self.assertEqual(res.returned_r1, 1)  # hooked VA_GET_SYS_LANG returned 1
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 0)

        # 3. Smart Quick Menu (UX-03) for QM[1] & QM[2] (Beta 7.1: no duplicate Scanner/RF Log):
        # Top: Quick Save (0); Stock: 1..32 / 1..25 (-1 shift); Bottom: Theme (33 / 26)
        mem.write_u8(VA_RAM_GPS_SELECT, 1)  # GPS ON so stock GPS rows remain visible
        for qidx in (0, 33):
            res = cpu.call(self.syms["fn_qm1_vis"], args=(qidx,), stop_at={VA_QM1_VIS_CONT})
            self.assertTrue(res.halted_by_rts)
            self.assertEqual(res.returned_r1, 0)  # 0 = VISIBLE in Normal Mode
        res = cpu.call(self.syms["fn_qm1_vis"], args=(3,), stop_at={VA_QM1_VIS_CONT})
        self.assertEqual(res.pc, VA_QM1_VIS_CONT)
        self.assertEqual(cpu.regs[6], 2)          # shifted ext index 3 -> stock index 2!
        # Safe Mode hides BOTH custom items in QM[1] and QM[2]!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        for qidx in (0, 26):
            res = cpu.call(self.syms["fn_qm2_vis"], args=(qidx,), stop_at={VA_QM2_VIS_CONT})
            self.assertEqual(res.returned_r1, 1)  # 1 = HIDDEN in Safe Mode
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 0)
        # Dynamic Quick Menu draw label for MOD_QM_THEME_ID (0x01FE): Daylight -> shows "<<Theme: Night>>"
        snap_r8 = 0x00018000
        mem.write_u8(snap_r8 + 3, 0)          # English
        mem.write_u8(VA_RAM_BG_COLOR, 1)      # Currently Daylight -> offer Night
        cpu.regs[8] = snap_r8
        cpu.regs[14] = MOD_QM_THEME_ID
        res = cpu.call(self.syms["fn_qm_draw"], stop_at={VA_QM_DRAW_DEREF, VA_QM_DRAW_CONT})
        self.assertEqual(res.pc, VA_QM_DRAW_DEREF)
        str_va = mem.read_u32_be(cpu.regs[14])
        self.assertEqual(mem.read_bytes(str_va, 16), b"<<Theme: Night>>")
        # Execute MOD_QM_THEME_ID: flips VA_RAM_BG_COLOR 1 -> 0 (Night), calls VA_QM_CLOSE & VA_REQ_REDRAW!
        events.clear()
        cpu.regs[7] = MOD_QM_THEME_ID
        res = cpu.call(self.syms["fn_qm_exec"], stop_at={VA_QM_EXEC_DONE, VA_QM_EXEC_CONT})
        self.assertEqual(res.pc, VA_QM_EXEC_DONE)
        self.assertEqual(mem.read_u8(VA_RAM_BG_COLOR), 0)
        self.assertEqual(events, [("qm_close",), ("req_redraw",)])

        # 4. Radio Profiles (0..3) & Procedural Renderers (Main Menu List, Profiles, About)!
        res = cpu.call(self.syms["fn_apply_profile"], args=(2,))  # Bench Monitor -> Daylight, S-Meter HOLD
        self.assertTrue(res.halted_by_rts)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_PROFILE_IDX), 2)
        self.assertEqual(mem.read_u8(VA_RAM_BG_COLOR), 1)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_CFG_SMETER_DEC), 2)
        res = cpu.call(self.syms["fn_apply_profile"], args=(1,))  # Night Stealth -> Night, Batt 10s
        self.assertEqual(mem.read_u8(VA_RAM_BG_COLOR), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_CFG_BATT_RATE), 1)

        # Render Scrollable Main Menu List (Daylight + English) -> header teal & 6 visible rows + idle skip!
        events.clear()
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_MM_LIST, 1)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_MM_DRAWN, 0xFF)
        mem.write_u8(VA_RAM_THEME_BANK, 0)
        mem.write_u8(VA_RAM_LANG, 0)
        mem.write_u16_be(VA_MM_CURSOR_RAM, 0)
        res = cpu.call(self.syms["fn_draw_stub_check"], args=(1,), max_steps=900000, stop_at={VA_DRAW_MM_EPILOGUE, VA_DRAW_MM_STOCK_CONT})
        self.assertEqual(res.pc, VA_DRAW_MM_EPILOGUE)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (10 * 320 + 10) * 2), RGB565_LIST_HDR_DAY)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (45 * 320 + 200) * 2), RGB565_LIST_SEL_DAY)
        self.assertTrue(any(e[0] == "draw_text" and e[1] == b"Main Menu" for e in events))
        self.assertTrue(any(e[0] == "draw_text" and e[1] == b"01/18" for e in events))
        # Idle tick (full_redraw=0, unchanged cursor/theme/lang) -> 0 draws!
        events.clear()
        res = cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=512, stop_at={VA_DRAW_MM_EPILOGUE, VA_DRAW_MM_STOCK_CONT})
        self.assertEqual(res.pc, VA_DRAW_MM_EPILOGUE)
        self.assertEqual(events, [])

        # Render Radio Profiles (sub_page==5) & About (sub_page==6) cleanly!
        for sub_p, expected_txt in ((5, b"Radio Profiles"), (6, b"RX Hits: 000")):
            events.clear()
            mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
            mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, sub_p)
            res = cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900000, stop_at={VA_DRAW_MM_EPILOGUE, VA_DRAW_MM_STOCK_CONT})
            self.assertEqual(res.pc, VA_DRAW_MM_EPILOGUE)
            self.assertTrue(any(e[0] == "draw_text" and e[1] == expected_txt for e in events))

        # 5. S-Meter Pro RX Hit Counter driven by true [R6] & 0x06 squelch-active transitions (Codex PR #56 P2!)
        rect_a = 0x00018100
        mem.write_u16_be(rect_a, 58)
        mem.write_u16_be(rect_a + 2, 100)
        cpu.hooks[VA_GET_BAND_FREQ] = lambda c: setattr(c, "regs", [145500000 if i == 1 else v for i, v in enumerate(c.regs)])
        cpu.hooks[VA_GET_BAND_MODE] = lambda c: setattr(c, "regs", [0 if i == 1 else v for i, v in enumerate(c.regs)])
        cpu.hooks[VA_GET_BAND_OPMODE] = lambda c: setattr(c, "regs", [1 if i == 1 else v for i, v in enumerate(c.regs)])
        cpu.hooks[VA_IS_SCANNING] = lambda c: setattr(c, "regs", [0 if i == 1 else v for i, v in enumerate(c.regs)])
        cpu.hooks[VA_IS_SCAN_ACTIVE_RUN] = lambda c: setattr(c, "regs", [0 if i == 1 else v for i, v in enumerate(c.regs)])
        cpu.regs[6] = 0x00018120
        cpu.regs[7] = rect_a
        mem.write_u8(0x00018120, 0x82)  # seg=8, active=1 ([R6]&0x06 != 0)
        cpu.call(self.syms["fn_smeter_pro_clear"], args=(2, rect_a), max_steps=8192)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_SM_RX_HITS), 1)
        # Steady active carrier stays at 1
        cpu.call(self.syms["fn_smeter_pro_clear"], args=(2, rect_a), max_steps=8192)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_SM_RX_HITS), 1)
        # Carrier drop ([R6]=0x00) -> re-open ([R6]=0x62) increments cleanly to 2!
        mem.write_u8(0x00018120, 0x00)
        cpu.call(self.syms["fn_smeter_pro_clear"], args=(2, rect_a), max_steps=8192)
        mem.write_u8(0x00018120, 0x62)
        cpu.call(self.syms["fn_smeter_pro_clear"], args=(2, rect_a), max_steps=8192)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_SM_RX_HITS), 2)

        # 6. Verify all 17 MR/MW Russian code string MOV.L immediates point into .rodata Shift-JIS strings!
        logical_patched = word_unswap_rx_be(self.patched_c1)
        for instr_va, reg_num, _, _ in MR_MW_CODE_JP_SITES:
            off = instr_va - RX_FLASH_BASE
            self.assertEqual(logical_patched[off], 0xFB)
            self.assertEqual(logical_patched[off + 1], ((reg_num & 0xF) << 4) | 0x02)
            new_va = struct.unpack_from("<I", logical_patched, off + 2)[0]
            self.assertGreaterEqual(new_va, self.ro_va)
            self.assertLess(new_va, self.ro_va + len(self.ro_raw))

    def test_beta6_codex_p2_smeter_rx_hits_and_rflog_ring(self):
        """Codex PR #56 P2 regression + SC-02 RF Event Log 128x32B ring verification."""
        state = {"freq_a": 145500000, "freq_b": 433500000, "mode": 0, "opmode": 1}
        hooks = {
            VA_FILL_RECT_THEME: lambda c: None,
            VA_DIRTY_RECT_MARK: lambda c: None,
            VA_GET_BAND_FREQ: lambda c: c.regs.__setitem__(1, state["freq_a"] if c.regs[1] == 0 else state["freq_b"]),
            VA_GET_BAND_MODE: lambda c: c.regs.__setitem__(1, state["mode"]),
            VA_GET_BAND_OPMODE: lambda c: c.regs.__setitem__(1, state["opmode"]),
            VA_IS_SCANNING: lambda c: c.regs.__setitem__(1, 0),
            VA_IS_SCAN_ACTIVE_RUN: lambda c: c.regs.__setitem__(1, 0),
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})

        rect_a, rect_b = 0x00018100, 0x00018110
        mem.write_u16_be(rect_a, 58)
        mem.write_u16_be(rect_a + 2, 100)   # VFO A (y0 < 140)
        mem.write_u16_be(rect_b, 58)
        mem.write_u16_be(rect_b + 2, 200)   # VFO B (y0 >= 140)
        st_ptr = 0x00018120
        cpu.regs[6] = st_ptr
        cpu.regs[7] = rect_a

        # 1) Weak fluttering carrier (segs 1, 0, 1, 0, 1 while [R6] & 0x06 != 0) MUST count EXACTLY 1 hit!
        for raw_st in (0x12, 0x02, 0x12, 0x02, 0x12):
            mem.write_u8(st_ptr, raw_st)
            cpu.call(self.syms["fn_smeter_pro_clear"], args=(2, rect_a), max_steps=8192)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_SM_RX_HITS), 1)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SM_A_ACT), 1)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_COUNT), 1)
        self.assertEqual(mem.read_u32_be(MOD_RFLOG_BASE + 0x00), 145500000)
        self.assertEqual(mem.read_u16_be(MOD_RFLOG_BASE + 0x06), 5)  # 5 active ticks duration!
        self.assertEqual(mem.read_u16_be(MOD_RFLOG_BASE + 0x08), 1)  # 1 hit!
        self.assertEqual(mem.read_u8(MOD_RFLOG_BASE + 0x0A), 1)      # peak seg = 1

        # 2) Drop carrier ([R6]=0x00) -> open-squelch 0-segment carrier ([R6]=0x02) MUST count hit #2 & merge!
        mem.write_u8(st_ptr, 0x00)
        cpu.call(self.syms["fn_smeter_pro_clear"], args=(2, rect_a), max_steps=8192)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SM_A_ACT), 0)
        mem.write_u8(st_ptr, 0x02)  # 0 segments, squelch open!
        cpu.call(self.syms["fn_smeter_pro_clear"], args=(2, rect_a), max_steps=8192)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_SM_RX_HITS), 2)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_COUNT), 1)  # merged into same freq slot!
        self.assertEqual(mem.read_u16_be(MOD_RFLOG_BASE + 0x08), 2)             # hit_count = 2

        # 3) Independent VFO B hit on 433.500 MHz MR (verified opmode=2, DV mode=5, seg=9) -> allocates slot 1!
        state["mode"] = 5
        state["opmode"] = 2
        cpu.regs[7] = rect_b
        mem.write_u8(st_ptr, 0x94)  # seg=9, bit2 active!
        cpu.call(self.syms["fn_smeter_pro_clear"], args=(2, rect_b), max_steps=8192)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_SM_RX_HITS), 3)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_COUNT), 2)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_HEAD), 2)
        rec1 = MOD_RFLOG_BASE + MOD_RFLOG_STRIDE
        self.assertEqual(mem.read_u32_be(rec1 + 0x00), 433500000)
        self.assertEqual(mem.read_u8(rec1 + 0x0A), 9)
        self.assertEqual(mem.read_u8(rec1 + 0x0B), (5 << 4) | (2 << 1) | 1)

    def test_beta6_mm_right_key_list_vs_grid_and_dial_unchanged(self):
        """Main Menu List RIGHT enters item via stock 0xFFE9F661(1); Grid/Sub/Safe Mode call fn_mm_nav(3); Dial untouched."""
        cpu, mem = self._new_cpu()
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})

        # List mode (CFG_MM_LIST=1, STUB_OPEN=0, SAFE_MODE=0) -> branches to VA_MM_ENT_HANDLER with R1=1!
        res = cpu.call(self.syms["fn_mm_right_key"], args=(3,), stop_at={VA_MM_ENT_HANDLER, VA_MM_NAV_HOOK})
        self.assertEqual(res.pc, VA_MM_ENT_HANDLER)
        self.assertEqual(cpu.regs[1], 1)

        # Grid mode (CFG_MM_LIST=0) -> branches to VA_MM_NAV_HOOK with R1=3!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_MM_LIST, 0)
        res = cpu.call(self.syms["fn_mm_right_key"], args=(3,), stop_at={VA_MM_ENT_HANDLER, VA_MM_NAV_HOOK})
        self.assertEqual(res.pc, VA_MM_NAV_HOOK)
        self.assertEqual(cpu.regs[1], 3)

        # Inside ID52Mod (STUB_OPEN=1) -> branches to VA_MM_NAV_HOOK!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_MM_LIST, 1)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 1)
        res = cpu.call(self.syms["fn_mm_right_key"], args=(3,), stop_at={VA_MM_ENT_HANDLER, VA_MM_NAV_HOOK})
        self.assertEqual(res.pc, VA_MM_NAV_HOOK)

        # Safe Mode -> branches to VA_MM_NAV_HOOK!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        res = cpu.call(self.syms["fn_mm_right_key"], args=(3,), stop_at={VA_MM_ENT_HANDLER, VA_MM_NAV_HOOK})
        self.assertEqual(res.pc, VA_MM_NAV_HOOK)

        # Verify Main Dial handler at 0xFFEB281A delegates transparently to stock 0xFFE9F713
        # when Main Menu is active (STUB_OPEN==0) and in Safe Mode!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 0)
        res_dial_mm = cpu.call(self.syms["fn_mm_dial"], args=(3,), stop_at={VA_MM_NAV_HOOK})
        self.assertEqual(res_dial_mm.pc, VA_MM_NAV_HOOK)
        self.assertEqual(cpu.regs[1], 3)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 7)
        res_dial_sm = cpu.call(self.syms["fn_mm_dial"], args=(2,), stop_at={VA_MM_NAV_HOOK})
        self.assertEqual(res_dial_sm.pc, VA_MM_NAV_HOOK)
        self.assertEqual(cpu.regs[1], 2)

    def test_beta6_scanner_ux01_ux02_ux03_ux04_and_resource_budget(self):
        """Verify UX-01 Scan Screen, UX-02 Quick Save, UX-03 Smart Quick Menu, UX-04 RF Discovery & Resource Budget."""
        events = []

        def _hook_draw_text(c):
            s = c.mem.read_bytes(c.regs[1], c.regs[2])
            # Guard against the Beta 6 raw-digit bug: VA_DRAW_TEXT must NEVER receive raw 0x00..0x09 bytes!
            if c.regs[1] != VA_STR_MHZ:
                self.assertFalse(any(b < 0x20 for b in s), f"Raw control/digit bytes passed to VA_DRAW_TEXT: {s!r}")
            events.append(("draw_text", s, c.regs[3]))

        def _hook_draw_freq(c):
            raw = c.mem.read_bytes(c.regs[1], c.regs[2])
            decoded = "".join(chr(b + 0x30) if b <= 9 else chr(b) for b in raw)
            events.append(("draw_freq", decoded, c.regs[4]))

        radio = {
            "band": 0, "freq": 145500000, "mode": 0, "opmode": 1,
            "scan": 1, "run": 1, "vfo_type": 0, "mr_type": 0, "sql": 0, "skip_can": 1,
        }
        hooks = {
            VA_DRAW_TEXT: _hook_draw_text,
            VA_DRAW_FREQ_DIGITS: _hook_draw_freq,
            VA_FMT_FREQ_HZ: _stock_fmt_freq_hz,
            VA_DIRTY_RECT_MARK: lambda c: events.append(("dirty",)),
            VA_QM_CLOSE: lambda c: events.append(("qm_close",)),
            VA_REQ_REDRAW: lambda c: events.append(("req_redraw",)),
            VA_PUSH_SCREEN: lambda c: events.append(("push_screen", c.regs[1])),
            VA_SCAN_START_UI: lambda c: (radio.__setitem__("scan", 1), radio.__setitem__("run", 1), events.append(("scan_start", c.regs[1]))),
            VA_SCAN_STOP: lambda c: (radio.__setitem__("scan", 0), radio.__setitem__("run", 0), events.append(("scan_stop", c.regs[1]))),
            VA_SCAN_RESUME: lambda c: (radio.__setitem__("run", 1), events.append(("scan_resume", c.regs[1]))),
            VA_TEMP_SKIP_CAN: lambda c: c.regs.__setitem__(1, radio["skip_can"]),
            VA_TEMP_SKIP_EXEC: lambda c: events.append(("temp_skip_exec", c.regs[1])),
            VA_GET_VFO_SCAN_TYPE: lambda c: c.regs.__setitem__(1, radio["vfo_type"]),
            VA_SET_VFO_SCAN_TYPE: lambda c: radio.__setitem__("vfo_type", c.regs[1]),
            VA_GET_MR_SCAN_TYPE: lambda c: c.regs.__setitem__(1, radio["mr_type"]),
            VA_SET_MR_SCAN_TYPE: lambda c: radio.__setitem__("mr_type", c.regs[1]),
            VA_IS_SQUELCH_OPEN: lambda c: c.regs.__setitem__(1, radio["sql"]),
            VA_GET_ACTIVE_BAND: lambda c: c.regs.__setitem__(1, radio["band"]),
            VA_GET_BAND_FREQ: lambda c: c.regs.__setitem__(1, radio["freq"]),
            VA_GET_BAND_FREQ_STEP: lambda c: (c.mem.write_u32_be(c.regs[1], radio["freq"]), c.mem.write_u8(c.regs[2], 5)),
            VA_STEP_IDX_TO_HZ: lambda c: c.regs.__setitem__(1, 25000),
            VA_GET_BAND_MODE: lambda c: c.regs.__setitem__(1, radio["mode"]),
            VA_GET_BAND_OPMODE: lambda c: c.regs.__setitem__(1, radio["opmode"]),
            VA_GET_BAND_MEM_GRP: lambda c: c.regs.__setitem__(1, 0),
            VA_GET_BAND_MEM_CH: lambda c: c.regs.__setitem__(1, 5),
            VA_MW_INIT_STAGING: lambda c: events.append(("mw_init", c.regs[1], c.regs[2], c.regs[3], c.regs[4])),
            VA_MW_NORM_BAND: lambda c: events.append(("mw_norm", c.regs[1])),
            VA_MW_SYNC_DISPLAY: lambda c: events.append(("mw_sync",)),
            VA_IS_SCANNING: lambda c: c.regs.__setitem__(1, radio["scan"]),
            VA_IS_SCAN_ACTIVE_RUN: lambda c: c.regs.__setitem__(1, radio["run"]),
            VA_GET_BATT_ADC: lambda c: c.regs.__setitem__(1, 800),
            VA_ADC_TO_DV: lambda c: c.regs.__setitem__(1, 80),
            VA_IS_CHARGING: lambda c: c.regs.__setitem__(1, 0),
            VA_GET_POWER_SRC: lambda c: c.regs.__setitem__(1, 0),
            VA_MM_NAV_SOUND: lambda c: None,
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})

        # 1) UX-03 Smart Quick Menu draw & exec for 0x01FB (Scan), 0x01FC (RF Log), 0x01FD (Quick Save)
        snap_r8 = 0x00018000
        mem.write_u8(snap_r8 + 3, 0)  # EN
        for qid, expected_prefix in (
            (MOD_QM_SCAN_ID, b"<<Scan Screen>>"),
            (MOD_QM_LOG_ID, b"<<RF Discovery>>"),
            (MOD_QM_SAVE_ID, b"<<Quick Save Ch>>"),
        ):
            cpu.regs[8] = snap_r8
            cpu.regs[14] = qid
            res = cpu.call(self.syms["fn_qm_draw"], stop_at={VA_QM_DRAW_DEREF, VA_QM_DRAW_CONT})
            self.assertEqual(res.pc, VA_QM_DRAW_DEREF)
            str_va = mem.read_u32_be(cpu.regs[14])
            self.assertEqual(mem.read_bytes(str_va, len(expected_prefix)), expected_prefix)

        # UX-02 Quick Save exec -> initializes staging (0xFFEA19C7), syncs display & pushes real Write-to-New-CH (0xD3)!
        events.clear()
        cpu.regs[7] = MOD_QM_SAVE_ID
        res = cpu.call(self.syms["fn_qm_exec"], stop_at={VA_QM_EXEC_DONE, VA_QM_EXEC_CONT})
        self.assertEqual(res.pc, VA_QM_EXEC_DONE)
        self.assertEqual(
            events,
            [("mw_init", 0, 5, 1, 0), ("mw_sync",), ("push_screen", SCREEN_WRITE_NEW_CH), ("qm_close",)],
        )

        # UX-01 Launch Scan Screen directly from [QUICK] (0x01FB) -> sets sub_page=7, qm_launch=1, cursor=12, pushes screen 1!
        events.clear()
        cpu.regs[7] = MOD_QM_SCAN_ID
        res = cpu.call(self.syms["fn_qm_exec"], stop_at={VA_QM_EXEC_DONE, VA_QM_EXEC_CONT})
        self.assertEqual(res.pc, VA_QM_EXEC_DONE)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), 7)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_QM_LAUNCH), 1)
        self.assertEqual(mem.read_u16_be(VA_MM_CURSOR_RAM), 17)
        self.assertIn(("push_screen", 1), events)

        # 2) Paint UX-01 Dedicated Scan Screen + verify big stock 24x31 freq digits "145.5000", short "SCAN" pill, & idle-tick skip!
        events.clear()
        mem.write_u8(VA_RAM_THEME_BANK, 0)
        mem.write_u8(VA_RAM_LANG, 0)
        res = cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900000, stop_at={VA_DRAW_MM_EPILOGUE})
        self.assertEqual(res.pc, VA_DRAW_MM_EPILOGUE)
        self.assertTrue(any(e[0] == "draw_text" and e[1] == b"Scanner Pro" for e in events))
        self.assertTrue(any(e[0] == "draw_text" and e[1] == b"SCAN +" for e in events))
        self.assertTrue(any(e == ("draw_freq", "145.5000", 3) for e in events))
        # Idle tick -> 0 draw_text / draw_freq calls!
        events.clear()
        res = cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=4096, stop_at={VA_DRAW_MM_EPILOGUE})
        self.assertEqual(res.pc, VA_DRAW_MM_EPILOGUE)
        self.assertEqual(events, [])

        # Action 2 (Hold / Resume) uses virtual HOLD WITHOUT EVER mutating user's 0x3D66B/0x3D669 settings!
        mem.write_u8(VA_RAM_PAUSE_TIMER, 4)
        events.clear()
        cpu.call(self.syms["fn_scan_exec_action"], args=(2,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SCAN_HOLD), 1)
        self.assertEqual(mem.read_u8(VA_RAM_PAUSE_TIMER), 4)  # ZERO mutation of user setting!
        cpu.call(self.syms["fn_scan_exec_action"], args=(2,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SCAN_HOLD), 0)
        self.assertEqual(mem.read_u8(VA_RAM_PAUSE_TIMER), 4)
        self.assertEqual(events, [("scan_resume", 0)])
        # Action 3 (Temp Skip) calls real stock VA_TEMP_SKIP_EXEC (0xFFE722FE) when VA_TEMP_SKIP_CAN != 0!
        events.clear()
        cpu.call(self.syms["fn_scan_exec_action"], args=(3,))
        self.assertEqual(events, [("temp_skip_exec", 0)])
        # [CLR] when QM_LAUNCH==1 pops straight back to operating screen & clears virtual HOLD!
        res = cpu.call(self.syms["fn_mm_back"], stop_at={VA_SCREEN_POP_CONT})
        self.assertEqual(res.pc, VA_SCREEN_POP_CONT)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_QM_LAUNCH), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SCAN_HOLD), 0)

        # 3) UX-04 RF Discovery Viewer: empty state + populated 3-entry Recent vs Top Hits sort + 2-step Clear!
        events.clear()
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 8)
        res = cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900000, stop_at={VA_DRAW_MM_EPILOGUE})
        self.assertEqual(res.pc, VA_DRAW_MM_EPILOGUE)
        self.assertTrue(any(e[0] == "draw_text" and e[1] == b"No RX signals yet" for e in events))

        # Populate 3 ring entries: idx 0 (hits=2, 145.500), idx 1 (hits=9, 433.500), idx 2 (hits=5, 144.800)
        # Verified 0xFFE98693 opmode enum: 0=DR, 1=VFO, 2=MR, 3=CALL, 4=WX!
        mem.write_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_COUNT, 3)
        mem.write_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_HEAD, 3)
        for idx, (fhz, dur, hits, pk, flg) in enumerate((
            (145500000, 16, 2, 7, (0 << 4) | (1 << 1) | 0),   # FM, VFO, A
            (433500000, 48, 9, 12, (5 << 4) | (2 << 1) | 1),  # DV, MR, B
            (144800000, 24, 5, 10, (2 << 4) | (1 << 1) | 0),  # AM, VFO, A
        )):
            base = MOD_RFLOG_BASE + idx * MOD_RFLOG_STRIDE
            mem.write_u32_be(base + 0x00, fhz)
            mem.write_u16_be(base + 0x06, dur)
            mem.write_u16_be(base + 0x08, hits)
            mem.write_u8(base + 0x0A, pk)
            mem.write_u8(base + 0x0B, flg)
        # Verify Recent order (2, 1, 0) vs Top Hits order (1, 2, 0)!
        self.assertEqual(cpu.call(self.syms["fn_rflog_get_idx"], args=(0, 0, 3, 3)).returned_r1, 2)
        self.assertEqual(cpu.call(self.syms["fn_rflog_get_idx"], args=(0, 1, 3, 3)).returned_r1, 1)
        self.assertEqual(cpu.call(self.syms["fn_rflog_get_idx"], args=(1, 1, 3, 3)).returned_r1, 2)
        self.assertEqual(cpu.call(self.syms["fn_rflog_get_idx"], args=(2, 1, 3, 3)).returned_r1, 0)
        # Render Top Hits page and check formatted row for 433.500 B DV MR S12 x009 012s!
        events.clear()
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_LOG_SORT, 1)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
        res = cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900000, stop_at={VA_DRAW_MM_EPILOGUE})
        self.assertEqual(res.pc, VA_DRAW_MM_EPILOGUE)
        self.assertTrue(any(e[0] == "draw_text" and e[1] == b"433.500 B DV MR S12 x009 012s" for e in events))
        # 2-step Clear confirmation on LEFT (first press arms, second clears!)
        cpu.call(self.syms["fn_mm_nav"], args=(2,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_LOG_CLR_ARM), 1)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_COUNT), 3)
        cpu.call(self.syms["fn_mm_nav"], args=(2,))
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_COUNT), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_LOG_CLR_ARM), 0)

        # 4) Procedural Module Pages 1..4 (native Font 3, zero static full-screen RLE!)
        for sp, title in ((1, b"Battery Pro"), (2, b"S-Meter Pro"), (3, b"FM Radio Pro"), (4, b"Scope & UI")):
            events.clear()
            mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
            mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, sp)
            res = cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900000, stop_at={VA_DRAW_MM_EPILOGUE})
            self.assertEqual(res.pc, VA_DRAW_MM_EPILOGUE)
            self.assertTrue(any(e[0] == "draw_text" and e[1] == title for e in events))

        # 5) Resource Budget hard ceilings verified!
        rb = self.audit["resource_budget"]
        self.assertGreaterEqual(rb["flash"]["free_bytes"], 128 * 1024)
        self.assertGreater(rb["flash"]["reclaimed_vs_beta5_bytes"], 128 * 1024)
        self.assertEqual(rb["flash"]["static_page_rle_bytes"], 0)
        self.assertGreaterEqual(rb["sram"]["free_bytes"], 60 * 1024)
        self.assertEqual(rb["sram"]["heap_bytes"], 0)
        self.assertLessEqual(rb["stack_max_bytes_by_hook"]["worst_case_native_frame_bytes"], 128)
        self.assertFalse(rb["redraw_cost"]["blocking_sd_io_during_rx"])

    def test_beta65_codex1_rflog_ent_quicksave_selected_entry_and_d3(self):
        """Codex PR #59 #1: UX-04 RF Discovery [ENT] saves SELECTED record's freq_hz & mod_mode via real 0xD3."""
        events = []
        hooks = {
            VA_GET_ACTIVE_BAND: lambda c: c.regs.__setitem__(1, 0),
            VA_GET_BAND_MEM_GRP: lambda c: c.regs.__setitem__(1, 2),
            VA_GET_BAND_MEM_CH: lambda c: c.regs.__setitem__(1, 14),
            VA_MW_INIT_STAGING: lambda c: (
                c.mem.write_u32_be(VA_RAM_MW_STAGING + 0x00, 146520000),  # stock VFO freq (different!)
                c.mem.write_u8(VA_RAM_MW_STAGING + 0x09, 0),              # stock FM
                events.append(("mw_init", c.regs[1], c.regs[2], c.regs[3], c.regs[4])),
            ),
            VA_MW_NORM_BAND: lambda c: events.append(("mw_norm", c.regs[1])),
            VA_MW_SYNC_DISPLAY: lambda c: events.append(("mw_sync",)),
            VA_PUSH_SCREEN: lambda c: events.append(("push_screen", c.regs[1])),
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})

        # Populate 3 RF Log records; Top Hits order is idx 1 (hits=9, 433.500 DV), idx 2 (hits=5, 144.800 AM), idx 0 (hits=2)
        mem.write_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_COUNT, 3)
        mem.write_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_HEAD, 3)
        for idx, (fhz, hits, flg) in enumerate((
            (145500000, 2, 0x00),
            (433500000, 9, 0x53),
            (144800000, 5, 0x20),  # mod_mode = 2 (AM)!
        )):
            base = MOD_RFLOG_BASE + idx * MOD_RFLOG_STRIDE
            mem.write_u32_be(base + 0x00, fhz)
            mem.write_u16_be(base + 0x08, hits)
            mem.write_u8(base + 0x0B, flg)

        # Open RF Discovery in Top Hits mode, highlight row 1 -> idx 2 (144.800 MHz AM)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 1)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 8)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_LOG_SORT, 1)
        mem.write_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_SEL, 1)
        res = cpu.call(self.syms["fn_mm_ent"], stop_at={VA_MM_ENT_EPILOGUE, VA_MM_ENT_STOCK_CONT})
        self.assertEqual(res.pc, VA_MM_ENT_EPILOGUE)
        self.assertEqual(mem.read_u32_be(VA_RAM_MW_STAGING + 0x00), 144800000)
        self.assertEqual(mem.read_u8(VA_RAM_MW_STAGING + 0x09), 2)
        self.assertEqual(
            events,
            [
                ("mw_init", 2, 14, 1, 0),
                ("mw_norm", VA_RAM_MW_STAGING),
                ("mw_sync",),
                ("push_screen", SCREEN_WRITE_NEW_CH),
            ],
        )

    def test_beta65_codex2_rflog_eviction_and_sweep_exclusion_guard(self):
        """Codex PR #59 #2 + SC-02 Sweep Lock: ring wrap invalidates evicted VFO slot; sweep lock drops probe hits."""
        state = {"freq_a": 145500000, "freq_b": 439100000}
        hooks = {
            VA_GET_BAND_FREQ: lambda c: c.regs.__setitem__(1, state["freq_a"] if c.regs[1] == 0 else state["freq_b"]),
            VA_GET_BAND_MODE: lambda c: c.regs.__setitem__(1, 0),
            VA_GET_BAND_OPMODE: lambda c: c.regs.__setitem__(1, 1),
            VA_IS_SCANNING: lambda c: c.regs.__setitem__(1, 0),
            VA_IS_SCAN_ACTIVE_RUN: lambda c: c.regs.__setitem__(1, 0),
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})

        # 1) SC-02 Sweep-Exclusion Guard: bit0 blocks Band A (allows B), bit2 blocks both!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SWEEP_LOCK, 0x01)
        cpu.call(self.syms["fn_rflog_on_rx"], args=(0, 1, 9))
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_COUNT), 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SWEEP_LOCK, 0x04)
        cpu.call(self.syms["fn_rflog_on_rx"], args=(1, 1, 9))
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_COUNT), 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SWEEP_LOCK, 0x00)

        # 2) Active-slot eviction: VFO A holds active slot 0; fill ring to 128 with log_head=0, then VFO B evicts slot 0!
        cpu.call(self.syms["fn_rflog_on_rx"], args=(0, 1, 5))  # VFO A allocates slot 0
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_ACT_A_IDX), 0)
        # Pre-populate slots 1..127 with distinct freqs so VFO B must allocate at log_head == 0!
        for i in range(1, 128):
            mem.write_u32_be(MOD_RFLOG_BASE + i * MOD_RFLOG_STRIDE, 146000000 + i * 5000)
        mem.write_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_COUNT, 128)
        mem.write_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_HEAD, 0)
        cpu.call(self.syms["fn_rflog_on_rx"], args=(1, 1, 4), max_steps=4096)  # VFO B evicts slot 0!
        self.assertEqual(mem.read_u32_be(MOD_RFLOG_BASE + 0x00), 439100000)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_ACT_B_IDX), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_ACT_A_IDX), 0xFF)  # invalidated!
        # Subsequent VFO A active tick (seg=14) MUST NOT overwrite VFO B's slot 0 peak_smeter or duration!
        cpu.call(self.syms["fn_rflog_on_rx"], args=(0, 1, 14), max_steps=4096)
        self.assertEqual(mem.read_u8(MOD_RFLOG_BASE + 0x0A), 4)
        self.assertEqual(mem.read_u16_be(MOD_RFLOG_BASE + 0x06), 1)

    def test_beta65_codex3_scan_live_signature_carrier_drop_mode_and_opmode(self):
        """Codex PR #59 #3: Scan Screen redraws on 0-seg RX LIVE->IDLE, mod_mode change, and verified opmode change."""
        events = []
        radio = {
            "band": 0, "freq": 145500000, "mode": 0, "opmode": 1,
            "scan": 0, "run": 0, "sql": 1, "vfo_type": 0, "mr_type": 0,
        }
        hooks = {
            VA_DRAW_TEXT: lambda c: events.append(c.mem.read_bytes(c.regs[1], c.regs[2])),
            VA_DRAW_FREQ_DIGITS: lambda c: None,
            VA_FMT_FREQ_HZ: _stock_fmt_freq_hz,
            VA_DIRTY_RECT_MARK: lambda c: None,
            VA_GET_ACTIVE_BAND: lambda c: c.regs.__setitem__(1, radio["band"]),
            VA_GET_BAND_FREQ: lambda c: c.regs.__setitem__(1, radio["freq"]),
            VA_GET_BAND_FREQ_STEP: lambda c: (c.mem.write_u32_be(c.regs[1], radio["freq"]), c.mem.write_u8(c.regs[2], 5)),
            VA_STEP_IDX_TO_HZ: lambda c: c.regs.__setitem__(1, 25000),
            VA_GET_BAND_MODE: lambda c: c.regs.__setitem__(1, radio["mode"]),
            VA_GET_BAND_OPMODE: lambda c: c.regs.__setitem__(1, radio["opmode"]),
            VA_GET_VFO_SCAN_TYPE: lambda c: c.regs.__setitem__(1, radio["vfo_type"]),
            VA_GET_MR_SCAN_TYPE: lambda c: c.regs.__setitem__(1, radio["mr_type"]),
            VA_GET_BAND_MEM_GRP: lambda c: c.regs.__setitem__(1, 0),
            VA_GET_BAND_MEM_CH: lambda c: c.regs.__setitem__(1, 1),
            VA_TEMP_SKIP_CAN: lambda c: c.regs.__setitem__(1, 0),
            VA_IS_SQUELCH_OPEN: lambda c: c.regs.__setitem__(1, radio["sql"]),
            VA_IS_SCANNING: lambda c: c.regs.__setitem__(1, radio["scan"]),
            VA_IS_SCAN_ACTIVE_RUN: lambda c: c.regs.__setitem__(1, radio["run"]),
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})
        mem.write_u8(VA_RAM_THEME_BANK, 0)
        mem.write_u8(VA_RAM_LANG, 0)
        # Initial 0-segment live squelch open -> draws short "RX" pill
        mem.write_u8(VA_RAM_LIVE_SMETER_BASE + 0, 0)
        cpu.call(self.syms["fn_draw_scan_live"], max_steps=300000)
        self.assertIn(b"RX", events)
        # Unchanged idle tick -> 0 draws!
        events.clear()
        cpu.call(self.syms["fn_draw_scan_live"], max_steps=8192)
        self.assertEqual(events, [])
        # 1) 0-seg carrier drop (sql 1 -> 0 with seg still 0) MUST redraw Ready state showing active source (NO "IDLE"!)
        radio["sql"] = 0
        cpu.call(self.syms["fn_draw_scan_live"], max_steps=300000)
        self.assertEqual(events[0], b"VFO ALL")  # top-right pill shows active source, NOT "IDLE" or "RX"!
        self.assertNotIn(b"IDLE", events)
        # 2) Modulation mode change (FM 0 -> AM 2) on same freq MUST redraw!
        events.clear()
        radio["mode"] = 2
        cpu.call(self.syms["fn_draw_scan_live"], max_steps=300000)
        self.assertTrue(any(b"AM " in s for s in events))
        # 3) Verified OpMode change (1 VFO -> 2 MR) on same freq MUST redraw!
        events.clear()
        radio["opmode"] = 2
        cpu.call(self.syms["fn_draw_scan_live"], max_steps=300000)
        self.assertTrue(any(b"MR " in s for s in events))

    def test_beta65_direct_main_menu_scanner_rflog_and_dstar_page9(self):
        """13-item Main Menu direct Scanner/RF Log [CLR] navigation + ID52Mod Settings Page 9 (D-STAR & SD)."""
        events = []
        hooks = {
            VA_REQ_REDRAW: lambda c: events.append(("req_redraw",)),
            VA_DIRTY_RECT_MARK: lambda c: None,
            VA_DRAW_TEXT: lambda c: events.append(("draw_text", c.mem.read_bytes(c.regs[1], c.regs[2]))),
            VA_GET_ACTIVE_BAND: lambda c: c.regs.__setitem__(1, 0),
            VA_IS_SCANNING: lambda c: c.regs.__setitem__(1, 0),
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})

        # 1) Open Scanner directly from Main Menu (0x01FD) -> sub_page=7, direct_app=1
        cpu.regs[14] = MOD_SCAN_LEAF_ID
        res = cpu.call(self.syms["fn_mm_ent"], stop_at={VA_MM_ENT_EPILOGUE})
        self.assertEqual(res.pc, VA_MM_ENT_EPILOGUE)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), 7)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_DIRECT_APP), 1)
        # Action 5 (Open RF Discovery) from direct Scanner -> sub_page=8, direct_app=2!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_OPT_SEL, 5)
        mem.write_u8(MOD_COORD_BASE + COORD_OFF_SCAN_TOP, 1)
        cpu.call(self.syms["fn_scan_exec_action"], args=(5,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), 8)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_DIRECT_APP), 2)
        # [CLR] from RF Log returns to Scanner (sub_page=7, direct_app=1), NOT Main Menu!
        sp0 = cpu.regs[0]
        cpu._push32(cpu._sentinel_lr)
        for r in (9, 8, 7, 6):
            cpu._push32(cpu.regs[r])
        cpu.pc = self.syms["fn_mm_back"]
        for _ in range(128):
            if cpu.pc == cpu._sentinel_lr:
                break
            if cpu.pc in cpu.hooks:
                cpu.hooks[cpu.pc](cpu)
                cpu.pc = cpu._pop32()
            else:
                cpu._step()
        self.assertEqual(cpu.regs[0], sp0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), 7)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_DIRECT_APP), 1)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_OPT_SEL), 5)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_SCAN_TOP), 1)
        # Second [CLR] returns straight to Main Menu (stub_open=0, direct_app=0)!
        cpu._push32(cpu._sentinel_lr)
        for r in (9, 8, 7, 6):
            cpu._push32(cpu.regs[r])
        cpu.pc = self.syms["fn_mm_back"]
        for _ in range(128):
            if cpu.pc == cpu._sentinel_lr:
                break
            if cpu.pc in cpu.hooks:
                cpu.hooks[cpu.pc](cpu)
                cpu.pc = cpu._pop32()
            else:
                cpu._step()
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_DIRECT_APP), 0)

        # 2) Page 9 (D-STAR & SD): renders & toggles MOD_OFF_CFG_DSTAR_GW (0->1) and MOD_OFF_CFG_FAST_PIC (1->0)!
        events.clear()
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 9)
        res = cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900000, stop_at={VA_DRAW_MM_EPILOGUE})
        self.assertEqual(res.pc, VA_DRAW_MM_EPILOGUE)
        self.assertTrue(any(e[0] == "draw_text" and e[1] == b"D-STAR & SD" for e in events))
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_OPT_SEL, 0)
        cpu.call(self.syms["fn_essentials_toggle_opt"])
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_CFG_DSTAR_GW), 1)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_OPT_SEL, 1)
        cpu.call(self.syms["fn_essentials_toggle_opt"])
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_CFG_FAST_PIC), 0)

    def test_beta65_issue61_sub_band_mute_fix_and_safemode(self):
        """Issue #61 (PLUS 1.12/1.13 fix): evaluates MAIN (not SUB) on 0xFFE70D7B + preserves 0x3D[MAIN]&4."""
        st = {"main": 0, "dw": 1, "scan": {0: 1, 1: 1}, "scope": {0: 0, 1: 0}, "step": {0: 0, 1: 1}}
        helper2_args = []
        hooks = {
            VA_GET_ACTIVE_BAND: lambda c: c.regs.__setitem__(1, st["main"]),
            VA_IS_DUALWATCH: lambda c: c.regs.__setitem__(1, st["dw"]),
            VA_IS_SCANNING: lambda c: c.regs.__setitem__(1, st["scan"][c.regs[1] & 1]),
            VA_SUBMUTE_HELPER1: lambda c: c.regs.__setitem__(1, st["scope"][c.regs[1] & 1]),
            VA_SUBMUTE_HELPER2: lambda c: (helper2_args.append(c.regs[1] & 1), c.regs.__setitem__(1, st["step"][c.regs[1] & 1])),
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})
        mem.write_u8(VA_RAM_SUBMUTE_CFG, 1)               # Sub Band Mute = ON
        mem.write_u8(VA_RAM_SUBMUTE_STAT + 1 + 0, 0x10)   # MAIN (band 0) squelch open (bit 4)!
        mem.write_u8(VA_RAM_BAND_CTRL + 0x3D, 0x00)       # hold/TX bit2 clear

        # 1) MAIN paused on signal (step[0]==0) while SUB actively stepping (step[1]==1) -> MUST MUTE SUB (1)!
        res = cpu.call(
            self.syms["fn_sub_mute_fix"],
            args=(1,),
            stop_at={VA_SUB_MUTE_MUTE_TAIL, VA_SUB_MUTE_UNMUTE_TAIL, VA_SUB_MUTE_STOCK_CONT},
        )
        self.assertEqual(helper2_args, [0])  # checked MAIN (0), NOT SUB (1)!
        self.assertEqual(res.pc, VA_SUB_MUTE_MUTE_TAIL)
        self.assertEqual(cpu.regs[7], 1)     # R7 = target SUB for stock MUTE tail!

        # 2) MAIN actively stepping (step[0]==1) -> UNMUTES SUB!
        st["step"][0] = 1
        cpu2, mem2 = self._new_cpu(hooks=hooks)
        cpu2.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})
        mem2.write_u8(VA_RAM_SUBMUTE_CFG, 1)
        mem2.write_u8(VA_RAM_SUBMUTE_STAT + 1, 0x10)
        res = cpu2.call(
            self.syms["fn_sub_mute_fix"],
            args=(1,),
            stop_at={VA_SUB_MUTE_MUTE_TAIL, VA_SUB_MUTE_UNMUTE_TAIL, VA_SUB_MUTE_STOCK_CONT},
        )
        self.assertEqual(res.pc, VA_SUB_MUTE_UNMUTE_TAIL)

        # 3) Hold/TX preserve (0x3D[MAIN] & 0x04 != 0) -> returns via RTSD preserving mute state!
        st["step"][0] = 0
        mem2.write_u8(VA_RAM_BAND_CTRL + 0x3D, 0x04)
        res = cpu2.call(
            self.syms["fn_sub_mute_fix"],
            args=(1,),
            stop_at={VA_SUB_MUTE_MUTE_TAIL, VA_SUB_MUTE_UNMUTE_TAIL, VA_SUB_MUTE_STOCK_CONT},
        )
        self.assertTrue(res.halted_by_rts)

        # 4) Safe Mode -> jumps to stock 0xFFEFAC64!
        mem2.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        res = cpu2.call(
            self.syms["fn_sub_mute_fix"],
            args=(1,),
            stop_at={VA_SUB_MUTE_MUTE_TAIL, VA_SUB_MUTE_UNMUTE_TAIL, VA_SUB_MUTE_STOCK_CONT},
        )
        self.assertEqual(res.pc, VA_SUB_MUTE_STOCK_CONT)

    def test_beta65_issue63a_dstar_ongw_and_safemode(self):
        """Issue #63a (PLUS 1.10 ON (GW)): forces RPT2[7]='G' when enabled, preserves stock OFF/Safe Mode."""
        hooks = {
            VA_MEMCMP: lambda c: c.regs.__setitem__(
                1, 0 if c.mem.read_bytes(c.regs[1], c.regs[3]) == c.mem.read_bytes(c.regs[2], c.regs[3]) else 1
            ),
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})

        r8_base = 0x00018000
        r10_src = 0x00018800
        mem.map_data(r8_base + 0x31F, b"OLD     ")
        mem.map_data(r10_src, b"JA1YVT B")

        # 1) Default OFF (CFG_DSTAR_GW==0) with RPT2[7]=='B' -> stock skip!
        cpu.regs[1] = ord("B")
        cpu.regs[8] = r8_base
        cpu.regs[10] = r10_src
        res = cpu.call(self.syms["fn_dstar_ongw"], stop_at={VA_DSTAR_ONGW_IS_G, VA_DSTAR_ONGW_SKIP, VA_DSTAR_ONGW_COMMIT})
        self.assertEqual(res.pc, VA_DSTAR_ONGW_SKIP)

        # 2) ON (GW) enabled (CFG_DSTAR_GW==1) -> writes "JA1YVT G" to 0x31F[R8] & commits!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_CFG_DSTAR_GW, 1)
        cpu.regs[1] = ord("B")
        cpu.regs[8] = r8_base
        cpu.regs[10] = r10_src
        res = cpu.call(self.syms["fn_dstar_ongw"], stop_at={VA_DSTAR_ONGW_IS_G, VA_DSTAR_ONGW_SKIP, VA_DSTAR_ONGW_COMMIT})
        self.assertEqual(res.pc, VA_DSTAR_ONGW_COMMIT)
        self.assertEqual(mem.read_bytes(r8_base + 0x31F, 8), b"JA1YVT G")

        # 3) Blank RPT2 -> never turns spaces into "       G"
        mem.map_data(r10_src, b"        ")
        cpu.regs[1] = ord(" ")
        cpu.regs[8] = r8_base
        cpu.regs[10] = r10_src
        res = cpu.call(self.syms["fn_dstar_ongw"], stop_at={VA_DSTAR_ONGW_IS_G, VA_DSTAR_ONGW_SKIP, VA_DSTAR_ONGW_COMMIT})
        self.assertEqual(res.pc, VA_DSTAR_ONGW_SKIP)

        # 4) Safe Mode bypasses to stock skip even when CFG_DSTAR_GW==1
        mem.map_data(r10_src, b"JA1YVT B")
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        cpu.regs[1] = ord("B")
        cpu.regs[8] = r8_base
        cpu.regs[10] = r10_src
        res = cpu.call(self.syms["fn_dstar_ongw"], stop_at={VA_DSTAR_ONGW_IS_G, VA_DSTAR_ONGW_SKIP, VA_DSTAR_ONGW_COMMIT})
        self.assertEqual(res.pc, VA_DSTAR_ONGW_SKIP)

    def test_beta65_issue63b_fast_share_pic_rx_8k_chunks_and_safemode(self):
        """Issue #63b (PLUS 1.10 Share Pic RX): 8 KiB zero-fill writes exact byte totals in 16x fewer FATFS calls."""
        writes = []

        def _hook_fwrite(c):
            fh, buf, ln, wr_ptr = c.regs[1], c.regs[2], c.regs[3], c.regs[4]
            data = c.mem.read_bytes(buf, ln)
            self.assertEqual(data, bytes(ln))  # strictly all zeroes!
            writes.append((fh, ln, wr_ptr))
            c.mem.write_u32_be(wr_ptr, ln)
            c.regs[1] = 0

        cpu, mem = self._new_cpu(hooks={VA_FATFS_WRITE: _hook_fwrite})
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})

        for sym, done_va, stock_va, expected_total, expected_calls, exp_r8, check_r11 in (
            ("fn_rxpic_zero1", VA_RXPIC_ZERO1_DONE, VA_RXPIC_ZERO1_STOCK, 0x106A00, 132, 0x835, True),
            ("fn_rxpic_zero2", VA_RXPIC_ZERO2_DONE, VA_RXPIC_ZERO2_STOCK, 0x25800, 19, 0x12C, False),
            ("fn_rxpic_zero3", VA_RXPIC_ZERO3_DONE, VA_RXPIC_ZERO3_STOCK, 0xE1000, 113, 0x708, False),
        ):
            writes.clear()
            sp0 = cpu.regs[0]
            mem.write_u32_be(sp0 + 0x2C, 0xDEADBEEF)
            cpu.pc = self.syms[sym]
            for _ in range(50000):
                if cpu.pc in (done_va, stock_va):
                    break
                if cpu.pc in cpu.hooks:
                    cpu.hooks[cpu.pc](cpu)
                    cpu.pc = cpu._pop32()
                else:
                    cpu._step()
            self.assertEqual(cpu.pc, done_va)
            self.assertEqual(cpu.regs[0], sp0)
            self.assertEqual(len(writes), expected_calls)
            self.assertEqual(sum(ln for _, ln, _ in writes), expected_total)
            self.assertTrue(all(fh == 0xDEADBEEF and wp == sp0 + 0x30 for fh, _, wp in writes))
            if check_r11:
                self.assertEqual(cpu.regs[11], 0)
            else:
                self.assertEqual(cpu.regs[1], 0)
                self.assertEqual(cpu.regs[10], VA_STOCK_ZERO_512)

            # Safe Mode fallback restores exact stock R8/R9 and jumps to stock loop!
            mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
            cpu.pc = self.syms[sym]
            for _ in range(64):
                if cpu.pc in (done_va, stock_va):
                    break
                cpu._step()
            self.assertEqual(cpu.pc, stock_va)
            self.assertEqual(cpu.regs[8], exp_r8)
            self.assertEqual(cpu.regs[9], 0x200)
            mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 0)

    def test_beta61_p0_scanner_pro_real_scan_e2e(self):
        """P0 Beta 6.1 E2E: real Start/Stop, Range (VFO/BND/PROG/MR/GRP), Zero-Mutation Hold, Save->Return->Resume, live freq & anti-false-hit."""
        events = []
        radio = {
            "band": 0, "freq": 145500000, "mode": 0, "opmode": 1,  # VFO
            "scan": 0, "run": 0, "vfo_type": 0, "mr_type": 0, "grp": 3,
            "sql": 0, "skip_can": 0, "valid_pedges": {2},  # only P02 programmed!
        }

        def _draw_text(c):
            s = c.mem.read_bytes(c.regs[1], c.regs[2])
            if c.regs[1] != VA_STR_MHZ:
                self.assertFalse(any(b < 0x20 for b in s), f"Raw control byte in VA_DRAW_TEXT: {s!r}")
            events.append(("text", s))

        def _draw_freq(c):
            raw = c.mem.read_bytes(c.regs[1], c.regs[2])
            dec = "".join(chr(b + 0x30) if b <= 9 else chr(b) for b in raw)
            events.append(("freq", dec, c.regs[4]))

        def _switch_opmode(c):
            cmd = c.regs[1]
            radio["scan"] = 0
            radio["run"] = 0
            radio["opmode"] = {0: 1, 1: 2, 6: 0}[cmd]
            events.append(("switch_opmode", cmd))

        def _check_pedge(c):
            p = c.regs[1] - 0x0C
            c.regs[1] = 0 if p in radio["valid_pedges"] else 1

        hooks = {
            VA_DRAW_TEXT: _draw_text,
            VA_DRAW_FREQ_DIGITS: _draw_freq,
            VA_FMT_FREQ_HZ: _stock_fmt_freq_hz,
            VA_DIRTY_RECT_MARK: lambda c: None,
            VA_REQ_REDRAW: lambda c: events.append(("req_redraw",)),
            VA_PUSH_SCREEN: lambda c: events.append(("push_screen", c.regs[1])),
            VA_MM_NAV_SOUND: lambda c: None,
            VA_GET_ACTIVE_BAND: lambda c: c.regs.__setitem__(1, radio["band"]),
            VA_GET_BAND_FREQ: lambda c: c.regs.__setitem__(1, radio["freq"]),
            VA_GET_BAND_FREQ_STEP: lambda c: (c.mem.write_u32_be(c.regs[1], radio["freq"]), c.mem.write_u8(c.regs[2], 5)),
            VA_STEP_IDX_TO_HZ: lambda c: c.regs.__setitem__(1, 25000),
            VA_GET_BAND_MODE: lambda c: c.regs.__setitem__(1, radio["mode"]),
            VA_GET_BAND_OPMODE: lambda c: c.regs.__setitem__(1, radio["opmode"]),
            VA_GET_BAND_MEM_GRP: lambda c: c.regs.__setitem__(1, radio["grp"]),
            VA_GET_BAND_MEM_CH: lambda c: c.regs.__setitem__(1, 7),
            VA_IS_SCANNING: lambda c: c.regs.__setitem__(1, radio["scan"]),
            VA_IS_SCAN_ACTIVE_RUN: lambda c: c.regs.__setitem__(1, radio["run"]),
            VA_IS_SQUELCH_OPEN: lambda c: c.regs.__setitem__(1, radio["sql"]),
            VA_GET_VFO_SCAN_TYPE: lambda c: c.regs.__setitem__(1, radio["vfo_type"]),
            VA_SET_VFO_SCAN_TYPE: lambda c: (radio.__setitem__("vfo_type", c.regs[1]), events.append(("set_vfo_scan", c.regs[1]))),
            VA_GET_MR_SCAN_TYPE: lambda c: c.regs.__setitem__(1, radio["mr_type"]),
            VA_SET_MR_SCAN_TYPE: lambda c: (radio.__setitem__("mr_type", c.regs[1]), events.append(("set_mr_scan", c.regs[1]))),
            VA_SWITCH_OPMODE: _switch_opmode,
            VA_SCAN_CHECK_PEDGE: _check_pedge,
            VA_SCAN_START_UI: lambda c: (radio.__setitem__("scan", 1), radio.__setitem__("run", 1), events.append(("scan_start", c.regs[1]))),
            VA_SCAN_STOP: lambda c: (radio.__setitem__("scan", 0), radio.__setitem__("run", 0), events.append(("scan_stop", c.regs[1]))),
            VA_SCAN_RESUME: lambda c: (radio.__setitem__("run", 1), events.append(("scan_resume", c.regs[1]))),
            VA_TEMP_SKIP_CAN: lambda c: c.regs.__setitem__(1, radio["skip_can"]),
            VA_TEMP_SKIP_EXEC: lambda c: events.append(("temp_skip_exec", c.regs[1])),
            VA_MW_INIT_STAGING: lambda c: events.append(("mw_init", c.regs[1], c.regs[2], c.regs[3], c.regs[4])),
            VA_MW_SYNC_DISPLAY: lambda c: events.append(("mw_sync",)),
        }
        cpu, mem = self._new_cpu(hooks=hooks)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})
        mem.write_u8(VA_RAM_THEME_BANK, 0)
        mem.write_u8(VA_RAM_LANG, 0)
        # Seed user's stock Pause Timer (0x3D669) & Resume Timer (0x3D66B) -> MUST NEVER BE MODIFIED!
        mem.write_u8(0x0003D669, 4)   # 10s Pause Timer
        mem.write_u8(0x0003D66B, 2)   # 2s Resume Timer

        # 1) Open Scanner Pro while IDLE -> Start Scan visible, Hold/Temp Skip disabled ("--"), Hold click blocked!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 7)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_DIRECT_APP, 1)
        events.clear()
        res = cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900000, stop_at={VA_DRAW_MM_EPILOGUE})
        self.assertEqual(res.pc, VA_DRAW_MM_EPILOGUE)
        self.assertIn(("text", b"Start Scan"), events)
        self.assertIn(("text", b"VFO ALL"), events)
        self.assertIn(("text", b"--"), events)
        self.assertIn(("freq", "145.5000", 3), events)
        # Blocked when idle: Row 2 (Hold) & Row 3 (Temp Skip) do nothing!
        events.clear()
        cpu.call(self.syms["fn_scan_exec_action"], args=(2,))
        cpu.call(self.syms["fn_scan_exec_action"], args=(3,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SCAN_HOLD), 0)
        self.assertEqual(events, [])

        # 2) Cycle Scan Range (Row 1): VFO ALL -> VFO BND -> PRG P02 (skips P00/P01!) -> MR ALL -> MR GRP (4+3=7) -> VFO ALL!
        cpu.call(self.syms["fn_scan_exec_action"], args=(1,))
        self.assertEqual((radio["opmode"], radio["vfo_type"]), (1, 1))
        cpu.call(self.syms["fn_scan_exec_action"], args=(1,))
        self.assertEqual((radio["opmode"], radio["vfo_type"]), (1, 0x0C + 2))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SCAN_PROG_IDX), 2)
        cpu.call(self.syms["fn_scan_exec_action"], args=(1,))
        self.assertEqual((radio["opmode"], radio["mr_type"]), (2, 0))
        cpu.call(self.syms["fn_scan_exec_action"], args=(1,))
        self.assertEqual((radio["opmode"], radio["mr_type"]), (2, 4 + 3))
        cpu.call(self.syms["fn_scan_exec_action"], args=(1,))
        self.assertEqual((radio["opmode"], radio["vfo_type"]), (1, 0))

        # 3) Start Scan directly from Scanner Pro (Row 0 -> VA_SCAN_START_UI)!
        events.clear()
        cpu.call(self.syms["fn_scan_exec_action"], args=(0,))
        self.assertEqual(events, [("scan_start", 0)])
        self.assertEqual((radio["scan"], radio["run"]), (1, 1))

        # 4) Active stepping transient suppression: freq steps to 145.5125 MHz with transient sql=1 -> ZERO false RF Log hits!
        radio["freq"] = 145512500
        radio["sql"] = 1
        mem.write_u8(VA_RAM_LIVE_SMETER_BASE + 0, 3)
        events.clear()
        cpu.call(self.syms["fn_draw_scan_live"], max_steps=300000)
        self.assertIn(("freq", "145.5125", 3), events)
        self.assertIn(("text", b"Stop Scan"), events)  # Row 0 dynamically flipped to Stop Scan!
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_COUNT), 0)  # NO false trigger while stepping!
        # Save Ch (Row 4) MUST be blocked while actively stepping!
        events.clear()
        cpu.call(self.syms["fn_scan_exec_action"], args=(4,))
        self.assertEqual(events, [])

        # 5) Signal Found (scanner pauses: run=0, sql=1, live S-meter=9, skip_can=1) -> REAL RX logged while Scanner Pro is open!
        radio["run"] = 0
        radio["skip_can"] = 1
        mem.write_u8(VA_RAM_LIVE_SMETER_BASE + 0, 9)
        events.clear()
        cpu.call(self.syms["fn_draw_scan_live"], max_steps=300000)
        self.assertIn(("text", b"RX"), events)
        skip = events.index(("text", b"Temp Skip"))
        self.assertEqual(events[skip + 1], ("text", b"ENT"))
        self.assertIn(("text", b"MW >"), events)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_COUNT), 1)
        self.assertEqual(mem.read_u32_be(MOD_RFLOG_BASE + 0x00), 145512500)
        self.assertEqual(mem.read_u8(MOD_RFLOG_BASE + 0x0A), 9)

        # 6) True Zero-Mutation Hold (Row 2) -> Timer getters return HOLD (6 / 10) WITHOUT writing 0x3D669/0x3D66B!
        cpu.call(self.syms["fn_scan_exec_action"], args=(2,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SCAN_HOLD), 1)
        self.assertEqual(mem.read_u8(0x0003D669), 4)
        self.assertEqual(mem.read_u8(0x0003D66B), 2)
        res_res = cpu.call(self.syms["fn_scan_resume_timer_hook"], args=(0,), stop_at={VA_GET_RESUME_TIMER_CONT})
        self.assertTrue(res_res.halted_by_rts)
        self.assertEqual(res_res.returned_r1, 6)   # 0xFFE09778[6] == 0xFFFF (HOLD!)
        res_pau = cpu.call(self.syms["fn_scan_pause_timer_hook"], args=(0,), stop_at={VA_GET_PAUSE_TIMER_CONT})
        self.assertTrue(res_pau.halted_by_rts)
        self.assertEqual(res_pau.returned_r1, 10)  # 0xFFE09786[10] == 0xFFFF (HOLD!)
        # Safe Mode bypasses BOTH timer hooks straight back to stock!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        self.assertEqual(cpu.call(self.syms["fn_scan_resume_timer_hook"], args=(0,), stop_at={VA_GET_RESUME_TIMER_CONT}).pc, VA_GET_RESUME_TIMER_CONT)
        self.assertEqual(cpu.call(self.syms["fn_scan_pause_timer_hook"], args=(0,), stop_at={VA_GET_PAUSE_TIMER_CONT}).pc, VA_GET_PAUSE_TIMER_CONT)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 0)

        # 7) Save Ch (Row 4) -> pushes Write-to-New-CH (0xD3), sets RETURN_TO_SCAN=1, keeps HOLD=1!
        events.clear()
        cpu.call(self.syms["fn_scan_exec_action"], args=(4,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_RETURN_TO_SCAN), 1)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SCAN_HOLD), 1)
        self.assertIn(("push_screen", SCREEN_WRITE_NEW_CH), events)
        # Popping nested Name Editor (0xD4) keeps RETURN_TO_SCAN armed!
        mem.write_u16_be(VA_RAM_TOP_SCREEN_ID, 0x00D4)
        res = cpu.call(self.syms["fn_mm_back"], stop_at={VA_SCREEN_POP_CONT})
        self.assertEqual(res.pc, VA_SCREEN_POP_CONT)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_RETURN_TO_SCAN), 1)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 0)
        # Popping Write-to-New-CH (0xD3) restores Scanner Pro with cursor on Row 2 (Resume Scan)!
        mem.write_u16_be(VA_RAM_TOP_SCREEN_ID, SCREEN_WRITE_NEW_CH)
        res = cpu.call(self.syms["fn_mm_back"], stop_at={VA_SCREEN_POP_CONT})
        self.assertEqual(res.pc, VA_SCREEN_POP_CONT)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_RETURN_TO_SCAN), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 2)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), 7)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_OPT_SEL), 2)

        # 8) Resume (Row 2) -> clears HOLD & calls VA_SCAN_RESUME (0xFFE6FDE6); Stop (Row 0) -> calls VA_SCAN_STOP!
        events.clear()
        cpu.call(self.syms["fn_scan_exec_action"], args=(2,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SCAN_HOLD), 0)
        self.assertEqual(events, [("scan_resume", 0)])
        events.clear()
        cpu.call(self.syms["fn_scan_exec_action"], args=(0,))
        self.assertEqual(events, [("scan_stop", 0)])
        self.assertEqual(radio["scan"], 0)
        # Confirm stock user settings NEVER modified throughout entire E2E flow!
        self.assertEqual(mem.read_u8(0x0003D669), 4)
        self.assertEqual(mem.read_u8(0x0003D66B), 2)

    def test_beta7_real_sweep_lock_coordinator_and_rflog_suppression(self):
        """Beta 7 (#62) P0: Hook #38 binds real MOD_OFF_SWEEP_LOCK + stock 0x3D738 guard stops false RF Log hits."""
        stubs = {
            VA_IS_SCANNING: lambda c: c.regs.__setitem__(1, 0),
            VA_IS_SCAN_ACTIVE_RUN: lambda c: c.regs.__setitem__(1, 0),
            VA_GET_BAND_FREQ: lambda c: c.regs.__setitem__(1, 145_500_000),
            VA_GET_BAND_MODE: lambda c: c.regs.__setitem__(1, 0),
            VA_GET_BAND_OPMODE: lambda c: c.regs.__setitem__(1, 2),
        }
        cpu, mem = self._new_cpu(hooks=stubs)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})

        # 1) Hook #38 (0xFFEB59A0): start Continuous sweep (mode=2) on Band A -> sets bit 0 & Z=1!
        res = cpu.call(self.syms["fn_scope_sweep_lock"], args=(2, 0), stop_at={VA_SCOPE_SET_SWEEP_CONT})
        self.assertEqual(res.pc, VA_SCOPE_SET_SWEEP_CONT)
        self.assertEqual(cpu.regs[14], VA_SETTINGS_BASE)
        self.assertTrue(cpu.flag_z)  # CMP #2, R1 => Z=1 preserved for stock BEQ.B!
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SWEEP_LOCK), 0x01)

        # Start Single sweep (mode=1) on Band B -> sets bit 1 & Z=0!
        res = cpu.call(self.syms["fn_scope_sweep_lock"], args=(1, 1), stop_at={VA_SCOPE_SET_SWEEP_CONT})
        self.assertEqual(res.pc, VA_SCOPE_SET_SWEEP_CONT)
        self.assertFalse(cpu.flag_z)  # CMP #2, 1 => Z=0!
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SWEEP_LOCK), 0x03)

        # 2) While Band A sweep lock is active, fn_rflog_on_rx MUST drop probe hits (0 entries, 0 RX hits)!
        cpu.call(self.syms["fn_rflog_on_rx"], args=(0, 1, 9))
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_COUNT), 0)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_SM_RX_HITS), 0)

        # Stop Band A sweep (mode=0) -> clears bit 0 (bit 1 still active!)
        cpu.call(self.syms["fn_scope_sweep_lock"], args=(0, 0), stop_at={VA_SCOPE_SET_SWEEP_CONT})
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SWEEP_LOCK), 0x02)

        # Active sweep bits in stock 0x0003D738 (0x3BBD4+0x1B64): bit0==1 (1=single, 3=continuous active) blocks false hits!
        for active_val in (0x01, 0x03):
            mem.write_u8(VA_SETTINGS_BASE + 0x1B64, active_val)
            cpu.call(self.syms["fn_rflog_on_rx"], args=(0, 1, 9))
            self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_COUNT), 0)
        # Beta 7.1 fix: STOPPED Continuous Scope leaves 0x0003D738 == 0x02 (bit0==0) -> MUST allow real RX logging!
        mem.write_u8(VA_SETTINGS_BASE + 0x1B64, 0x02)
        cpu.call(self.syms["fn_rflog_on_rx"], args=(0, 1, 11))
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_COUNT), 1)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_SM_RX_HITS), 1)
        mem.write_u8(VA_SETTINGS_BASE + 0x1B64, 0x00)

        # 3) Safe Mode bypasses MOD_OFF_SWEEP_LOCK writes completely!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        cpu.call(self.syms["fn_scope_sweep_lock"], args=(2, 0), stop_at={VA_SCOPE_SET_SWEEP_CONT})
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SWEEP_LOCK), 0x02)

    def test_beta7_memscope_mr_dr_31_41_bins_pan_hw_gate_and_edge_labels(self):
        """Beta 7 (#62) P0: MR/DR Memory Scope 31/41-bin centering, hw gate, waterfall pan & edge labels."""
        # Mock MR bank G02: ch 0..35 populated, EXCEPT ch 14 empty (0 Hz), ch 17 WFM (mode 2), ch 18 AM (mode 3)
        mr_bank = {}
        for ch in range(36):
            if ch == 14:
                continue
            mode = 2 if ch == 17 else (3 if ch == 18 else (1 if ch % 2 else 0))
            mr_bank[(2, ch)] = (144_000_000 + ch * 25_000, mode)

        state = {
            "active_band": 0, "opmode": 2, "grp": 2, "ch": 15,
            "is_41": 0, "sweeping": 1, "dr_idx": 7, "dr_cnt": 50,
            "dr_freq": 439_100_000,
        }
        wf_events: list[tuple] = []

        def hw_gate(c):
            b, m, _f = c.regs[1], c.regs[2], c.regs[3]
            blocked = 1 if (m == 2 or (b == 1 and m in (3, 4))) else 0
            c.regs[1] = blocked

        stubs = {
            VA_GET_ACTIVE_BAND: lambda c: c.regs.__setitem__(1, state["active_band"]),
            VA_GET_BAND_OPMODE: lambda c: c.regs.__setitem__(1, state["opmode"]),
            VA_GET_BAND_MEM_GRP: lambda c: c.regs.__setitem__(1, state["grp"]),
            VA_GET_BAND_MEM_CH: lambda c: c.regs.__setitem__(1, state["ch"]),
            VA_GET_BAND_FREQ: lambda c: c.regs.__setitem__(
                1,
                state["dr_freq"] if state["opmode"] == 0 else mr_bank.get((state["grp"], state["ch"]), (0, 0))[0],
            ),
            VA_SCOPE_IS_41: lambda c: c.regs.__setitem__(1, state["is_41"]),
            VA_SCOPE_IS_CENTER_OPT: lambda c: c.regs.__setitem__(1, 1),
            VA_SCOPE_BIN_VALID_CONT: lambda c: (c.regs.__setitem__(6, c._pop32()), c.regs.__setitem__(1, 1)),
            VA_REQ_REDRAW: lambda c: wf_events.append(("req_redraw",)),
            VA_FREQ_IN_BAND_CHK: lambda c: c.regs.__setitem__(1, 0),
            VA_GET_MR_FREQ: lambda c: c.regs.__setitem__(1, mr_bank.get((c.regs[1], c.regs[2]), (0, 0))[0]),
            VA_GET_MR_MODE: lambda c: c.regs.__setitem__(1, mr_bank.get((c.regs[1], c.regs[2]), (0, 0))[1]),
            VA_SCOPE_HW_GATE: hw_gate,
            VA_SCOPE_WF_CLEAR: lambda c: wf_events.append(("wf_clear",)),
            VA_SCOPE_WF_SHIFT: lambda c: wf_events.append(("wf_shift", c.regs[1], c.regs[2], c.regs[3], c.regs[4])),
            VA_SUBMUTE_HELPER1: lambda c: c.regs.__setitem__(1, state["sweeping"]),
            VA_GET_ACTIVE_DR_IDX: lambda c: c.regs.__setitem__(1, state["dr_idx"]),
            VA_GET_DR_COUNT: lambda c: c.regs.__setitem__(1, state["dr_cnt"]),
            VA_DR_READ_REC: lambda c: c.mem.write_u32_be(c.regs[1], 438_000_000 + c.regs[2] * 25_000),
        }
        cpu, mem = self._new_cpu(hooks=stubs)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})
        res_mr = cpu.call(self.syms["fn_memscope_on_tune"], args=(0,), max_steps=16000)
        self.assertTrue(res_mr.halted_by_rts)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_MEMSCOPE_ACT), 0x01)
        self.assertEqual(mem.read_u8(VA_RAM_SCOPE_STRUCT + 0x01), 15)  # cursor bin == 15
        self.assertEqual(mem.read_u16_be(MOD_MEMSCOPE_BASE + 15 * 4 + 2), 15)  # center == ch 15
        self.assertEqual(mem.read_u16_be(MOD_MEMSCOPE_BASE + 14 * 4 + 2), 13)  # ch 14 empty skipped!
        self.assertEqual(mem.read_u16_be(MOD_MEMSCOPE_BASE + 16 * 4 + 2), 16)
        self.assertEqual(mem.read_u16_be(MOD_MEMSCOPE_BASE + 17 * 4 + 2), 18)  # ch 17 WFM skipped, ch 18 AM allowed on Band A!
        self.assertEqual(mem.read_u16_be(MOD_MEMSCOPE_BASE + 0 * 4 + 2), 0xFFFF)  # outer empty slot!

        # 2) Verify fn_memscope_get_freq, fn_memscope_bin_valid & fn_memscope_get_mod across bins!
        mem.write_u8(VA_RAM_SCOPE_STRUCT + 0x02, 15)  # cur_bin = 15 (ch 15)
        self.assertEqual(cpu.call(self.syms["fn_memscope_get_freq"], args=(0,)).returned_r1, 144_000_000 + 15 * 25_000)
        self.assertEqual(cpu.call(self.syms["fn_memscope_get_mod"], args=(0,)).returned_r1, 1)
        # Valid bin falls through to stock freq_in_band check at VA_SCOPE_BIN_VALID_CONT!
        self.assertEqual(
            cpu.call(self.syms["fn_memscope_bin_valid"], args=(0,), stop_at={VA_SCOPE_BIN_VALID_CONT}).pc,
            VA_SCOPE_BIN_VALID_CONT,
        )
        # Empty outer bin 0 returns 0 immediately from BOTH get_freq and bin_valid!
        mem.write_u8(VA_RAM_SCOPE_STRUCT + 0x02, 0)
        self.assertEqual(cpu.call(self.syms["fn_memscope_get_freq"], args=(0,)).returned_r1, 0)
        res_inv = cpu.call(self.syms["fn_memscope_bin_valid"], args=(0,), stop_at={VA_SCOPE_BIN_VALID_CONT})
        self.assertTrue(res_inv.halted_by_rts)
        self.assertEqual(res_inv.returned_r1, 0)

        # 3) Dial pan +2 valid channels (ch 15 -> ch 18, which was at old bin 17 => delta = +2!)
        for b in range(31):
            mem.write_u8(VA_RAM_SCOPE_STRUCT + 0x12 + b, b + 10)
        wf_events.clear()
        state["ch"] = 18
        res_pan = cpu.call(self.syms["fn_memscope_on_tune"], args=(0,), max_steps=16000)
        self.assertTrue(res_pan.halted_by_rts)
        # Stock 1.27 0xFFEB5A8C contract: dir=1 (LEFT), shift=2, 31-bin start=10 (0x0A), end=102 (0x66) inclusive!
        self.assertEqual(wf_events, [("wf_shift", 1, 2, 10, 102), ("req_redraw",)])
        self.assertEqual(mem.read_u8(VA_RAM_SCOPE_STRUCT + 0x12 + 13), 15 + 10)  # bar moved left by 2!
        self.assertEqual(mem.read_u8(VA_RAM_SCOPE_STRUCT + 0x12 + 30), 0)        # vacated right edge zeroed!
        self.assertEqual(mem.read_u8(VA_RAM_SCOPE_DISP + 0x56), 2)               # stock wf_shift_flag committed!
        self.assertEqual(mem.read_u8(VA_RAM_SCOPE_DISP + 0x55), 1)               # scope display dirty!

        # 4) Band B Hardware Gate: on Band B, AM ch 18 MUST be excluded by 0xFFEB1D0E!
        state["is_41"] = 1  # test 41-bin mode on Band B!
        state["ch"] = 16
        res_b = cpu.call(self.syms["fn_memscope_on_tune"], args=(1,), max_steps=16000)
        self.assertTrue(res_b.halted_by_rts)
        b_base = MOD_MEMSCOPE_BASE + MOD_MEMSCOPE_BAND_STRIDE
        self.assertEqual(mem.read_u16_be(b_base + 20 * 4 + 2), 16)  # 41-bin center == 20!
        self.assertEqual(mem.read_u16_be(b_base + 21 * 4 + 2), 19)  # skipped BOTH ch 17 (WFM) AND ch 18 (Band-B AM)!

        # 5) Edge labels (fn_scope_edge_left / fn_scope_edge_right) replace MHz with "M02-XX " / "  ---  " and keep R1..R5!
        state["active_band"] = 0
        state["is_41"] = 0
        buf_va = 0x0005F800
        for bi, bv in enumerate(b"144.000"):
            mem.write_u8(buf_va + bi, bv)
        cpu.regs[1] = buf_va
        cpu.regs[2] = 7
        cpu.regs[3] = 3
        cpu.regs[4] = 0
        cpu.regs[7] = 0x21
        cpu.regs[9] = buf_va
        cpu.regs[10] = 1
        cpu.call(self.syms["fn_scope_edge_left"])
        self.assertEqual(cpu.regs[1], buf_va)  # live caller regs R1..R4 untouched!
        self.assertEqual(cpu.regs[2], 7)
        self.assertEqual(mem.read_bytes(buf_va, 7), b"M02-01 ")  # bin 0 after +2 pan is ch 1!
        cpu.call(self.syms["fn_scope_edge_right"])
        self.assertEqual(mem.read_bytes(buf_va, 7), b"M02-33 ")  # bin 30 is ch 33!

        # 6) DR mode (opmode == 0): centered DR repeater + cached freq + "DR 007 "!
        state["opmode"] = 0
        res_dr = cpu.call(self.syms["fn_memscope_on_tune"], args=(0,), max_steps=16000)
        self.assertTrue(res_dr.halted_by_rts)
        self.assertEqual(mem.read_u16_be(MOD_MEMSCOPE_BASE + 15 * 4 + 2), 7)
        self.assertEqual(mem.read_u32_be(MOD_MEMSCOPE_DR_FREQ_BASE + 15 * 4), 439_100_000)
        mem.write_u8(VA_RAM_SCOPE_STRUCT + 0x02, 15)
        self.assertEqual(cpu.call(self.syms["fn_memscope_get_freq"], args=(0,)).returned_r1, 439_100_000)

        # 7) VFO mode (opmode == 1) & Safe Mode cleanly revert to stock VFO Band Scope!
        state["opmode"] = 1
        res_vfo = cpu.call(self.syms["fn_memscope_on_tune"], args=(0,), stop_at={VA_SCOPE_ON_TUNE_CONT})
        self.assertEqual(res_vfo.pc, VA_SCOPE_ON_TUNE_CONT)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_MEMSCOPE_ACT) & 1, 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        state["opmode"] = 2
        self.assertEqual(
            cpu.call(self.syms["fn_memscope_on_tune"], args=(0,), stop_at={VA_SCOPE_ON_TUNE_CONT}).pc,
            VA_SCOPE_ON_TUNE_CONT,
        )
        self.assertEqual(
            cpu.call(self.syms["fn_memscope_get_freq"], args=(1,), stop_at={VA_SCOPE_GET_FREQ_CONT}).pc,
            VA_SCOPE_GET_FREQ_CONT,
        )
        self.assertEqual(
            cpu.call(self.syms["fn_memscope_get_mod"], args=(1,), stop_at={VA_SCOPE_GET_MOD_CONT}).pc,
            VA_SCOPE_GET_MOD_CONT,
        )

    def test_beta7_smart_scan_channel_browser_freq_editor_tone_and_instant_replay(self):
        """Beta 7 (#62) P1: Smart Groups, Temp Avoid Cancel, UX-05 Browser, UX-06 Freq Editor, UX-07 Tone, SC-05 Replay & Budget."""
        events: list[tuple] = []
        radio = {
            "band": 0, "opmode": 1, "freq": 145_500_000, "grp": 0, "ch": 2,
            "in_band_err": 0, "sq_open": 1, "tone_mode": 2, "tone_idx": 8, "tone_scan": 1,
            "rec_active": 0, "voice_chk_err": 0,
        }
        mr_bank = {(0, 2): (145_500_000, 0, 0), (0, 3): (433_500_000, 1, 1)}
        drawn_texts: list[str] = []

        def fake_draw_text(c):
            ptr, n = c.regs[1], c.regs[2]
            raw = c.mem.read_bytes(ptr, min(n, 40))
            drawn_texts.append(raw.decode("latin1", errors="replace"))

        stubs = {
            self.syms["fn_fill_fb_rect"]: lambda c: None,
            VA_MM_NAV_SOUND: lambda c: None,
            VA_REQ_REDRAW: lambda c: events.append(("redraw",)),
            VA_DIRTY_RECT_MARK: lambda c: None,
            VA_DRAW_TEXT: fake_draw_text,
            VA_FMT_FREQ_HZ: _stock_fmt_freq_hz,
            VA_GET_ACTIVE_BAND: lambda c: c.regs.__setitem__(1, radio["band"]),
            VA_GET_BAND_FREQ: lambda c: c.regs.__setitem__(1, radio["freq"]),
            VA_GET_BAND_OPMODE: lambda c: c.regs.__setitem__(1, radio["opmode"]),
            VA_GET_BAND_MEM_GRP: lambda c: c.regs.__setitem__(1, radio["grp"]),
            VA_GET_BAND_MEM_CH: lambda c: c.regs.__setitem__(1, radio["ch"]),
            VA_IS_SCANNING: lambda c: c.regs.__setitem__(1, 0),
            VA_IS_SCAN_ACTIVE_RUN: lambda c: c.regs.__setitem__(1, 0),
            VA_IS_SQUELCH_OPEN: lambda c: c.regs.__setitem__(1, radio["sq_open"]),
            VA_SET_MR_SCAN_TYPE: lambda c: events.append(("mr_scan_type", c.regs[1], c.regs[2])),
            VA_TEMP_SKIP_CAN: lambda c: c.regs.__setitem__(1, 1),
            VA_TEMP_SKIP_EXEC: lambda c: events.append(("temp_skip", c.regs[1])),
            VA_TEMP_SKIP_CANCEL: lambda c: events.append(("temp_skip_cancel", c.regs[1])),
            VA_GET_MR_FREQ: lambda c: c.regs.__setitem__(1, mr_bank.get((c.regs[1], c.regs[2]), (0, 0, 0))[0]),
            VA_GET_MR_MODE: lambda c: c.regs.__setitem__(1, mr_bank.get((c.regs[1], c.regs[2]), (0, 0, 0))[1]),
            VA_GET_MR_SKIP: lambda c: c.regs.__setitem__(1, mr_bank.get((c.regs[1], c.regs[2]), (0, 0, 0))[2]),
            VA_SWITCH_OPMODE: lambda c: (radio.__setitem__("opmode", 1 if c.regs[1] == 0 else 2), events.append(("switch_op", c.regs[1]))),
            VA_SET_MR_GRP: lambda c: (radio.__setitem__("grp", c.regs[1]), events.append(("set_mr_grp", c.regs[1], c.regs[2]))),
            VA_SET_MR_CH: lambda c: (radio.__setitem__("ch", c.regs[1]), events.append(("set_mr_ch", c.regs[1], c.regs[2]))),
            VA_APPLY_MR_TUNE: lambda c: events.append(("apply_mr_tune", c.regs[1])),
            VA_FREQ_IN_BAND_CHK: lambda c: c.regs.__setitem__(1, radio["in_band_err"]),
            VA_SET_VFO_FREQ: lambda c: (radio.__setitem__("freq", c.regs[1]), events.append(("set_vfo_freq", c.regs[1], c.regs[3]))),
            VA_COMMIT_VFO_FREQ: lambda c: events.append(("commit_vfo", c.regs[1], c.regs[2])),
            VA_APPLY_RF_TUNE: lambda c: events.append(("apply_rf", c.regs[1])),
            VA_GET_TONE_MODE: lambda c: c.regs.__setitem__(1, radio["tone_mode"]),
            VA_GET_TONE_IDX: lambda c: c.regs.__setitem__(1, radio["tone_idx"]),
            VA_IS_TONE_SCAN: lambda c: c.regs.__setitem__(1, radio["tone_scan"]),
            VA_IS_QSO_RECORDING: lambda c: c.regs.__setitem__(1, radio["rec_active"]),
            VA_VOICE_PLAY_CHECK: lambda c: c.regs.__setitem__(1, radio["voice_chk_err"]),
            VA_VOICE_PLAY_ENTER: lambda c: events.append(("voice_play_enter",)),
        }
        cpu, mem = self._new_cpu(hooks=stubs)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})

        # 1) SC-03 Smart Quick Groups (real stock 13-byte MR Group Link bitmask @ 0x0004B9A8, MR Scan Type=3; 0->1->2->3->0)!
        orig_mask = bytes([0xA5, 0x5A, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B])
        for mi, mv in enumerate(orig_mask):
            mem.write_u8(VA_RAM_GROUP_LINK_BASE + mi, mv)
        for expected_preset, expected_mr_type, expected_b0, expected_b1 in (
            (1, 3, 0x0F, 0x00),  # Groups 0..3
            (2, 3, 0xF0, 0x00),  # Groups 4..7
            (3, 3, 0x00, 0x0F),  # Groups 8..11
            (0, 0, 0xA5, 0x5A),  # All -> restores owner's original 13-byte mask!
        ):
            events.clear()
            cpu.call(self.syms["fn_b7_smart_grp_cycle"], args=(0,))
            self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_SMART_GRP), expected_preset)
            expected_ev = [("switch_op", 1), ("mr_scan_type", 3, 0)] if expected_preset == 1 else [("mr_scan_type", expected_mr_type, 0)]
            self.assertEqual(events, expected_ev)
            self.assertEqual(mem.read_u8(VA_RAM_GROUP_LINK_BASE + 0), expected_b0)
            self.assertEqual(mem.read_u8(VA_RAM_GROUP_LINK_BASE + 1), expected_b1)
        self.assertEqual(mem.read_bytes(VA_RAM_GROUP_LINK_BASE, 13), orig_mask)
        events.clear()
        cpu.call(self.syms["fn_scan_exec_action"], args=(3,))
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_TEMP_AVOID), 1)
        self.assertIn(("temp_skip", 0), events)
        events.clear()
        cpu.call(self.syms["fn_b7_temp_avoid_cancel"], args=(0,))
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_TEMP_AVOID), 0)
        self.assertEqual(events, [("temp_skip_cancel", 0)])

        # 2) UX-05 Channel Browser Pro (sub_page 10): opened directly (Main Menu slot 14 / fn_b7_cb_open)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 7)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_DIRECT_APP, 0)
        cpu.call(self.syms["fn_b7_cb_open"])
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), SUB_PAGE_CHANNEL_BROWSER)
        self.assertEqual(mem.read_u16_be(MOD_COORD_BASE + COORD_OFF_CB_SEL), 2)
        cpu.call(self.syms["fn_b7_cb_nav"], args=(0,))
        self.assertEqual(mem.read_u16_be(MOD_COORD_BASE + COORD_OFF_CB_SEL), 3)
        for key, group in ((2, 99), (3, 0), (3, 1), (2, 0)):
            cpu.call(self.syms["fn_b7_cb_nav"], args=(key,))
            self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_CB_GRP), group)
            self.assertEqual(mem.read_u16_be(MOD_COORD_BASE + COORD_OFF_CB_SEL), 0)
        mem.write_u8(MOD_COORD_BASE + COORD_OFF_CB_GRP, 25)
        cpu.call(self.syms["fn_b7_cb_nav"], args=(3,))
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_CB_GRP), 26)
        cpu.call(self.syms["fn_b7_cb_open"])
        cpu.call(self.syms["fn_b7_cb_nav"], args=(0,))
        drawn_texts.clear()
        cpu.call(self.syms["fn_draw_channel_browser"], stop_at={VA_DRAW_MM_EPILOGUE}, max_steps=8000)
        self.assertTrue(any("433.5000" in t and "SKIP" in t for t in drawn_texts))
        events.clear()
        res_tune = cpu.call(self.syms["fn_b7_cb_ent"])
        self.assertEqual(res_tune.returned_r1, 1)
        self.assertIn(("set_mr_grp", 0, 0), events)
        self.assertIn(("set_mr_ch", 3, 0), events)
        self.assertIn(("apply_mr_tune", 0), events)
        cpu.call(self.syms["fn_b7_cb_nav"], args=(0,))
        events.clear()
        self.assertEqual(cpu.call(self.syms["fn_b7_cb_ent"]).returned_r1, 0)
        self.assertEqual(events, [])

        # 3) UX-06 Frequency Editor (sub_page 11): edit digit, Cancel (0 mutation!), out-of-band reject, valid Apply!
        radio["opmode"] = 1
        radio["freq"] = 145_500_000
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_DIRECT_APP, 0)
        cpu.call(self.syms["fn_b7_fe_open"])
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), SUB_PAGE_FREQ_EDITOR)
        self.assertEqual(mem.read_u32_be(MOD_COORD_BASE + COORD_OFF_FE_EDIT_HZ), 145_500_000)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_FE_CUR), 2)
        cpu.call(self.syms["fn_b7_fe_nav"], args=(1,))
        self.assertEqual(mem.read_u32_be(MOD_COORD_BASE + COORD_OFF_FE_EDIT_HZ), 146_500_000)
        events.clear()
        cpu.regs[0] -= 16  # simulate stock PUSHM R6-R9 before 0xFFEC6A87!
        cpu.call(self.syms["fn_mm_back"])
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), 7)
        self.assertEqual(radio["freq"], 145_500_000)
        self.assertFalse(any(e[0] == "set_vfo_freq" for e in events))
        cpu.call(self.syms["fn_b7_fe_open"])
        cpu.call(self.syms["fn_b7_fe_nav"], args=(3,))
        cpu.call(self.syms["fn_b7_fe_nav"], args=(1,))
        self.assertEqual(mem.read_u32_be(MOD_COORD_BASE + COORD_OFF_FE_EDIT_HZ), 145_600_000)
        radio["in_band_err"] = 1
        self.assertEqual(cpu.call(self.syms["fn_b7_fe_ent"]).returned_r1, 0)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_FE_ERR), 1)
        self.assertEqual(radio["freq"], 145_500_000)
        radio["in_band_err"] = 0
        events.clear()
        self.assertEqual(cpu.call(self.syms["fn_b7_fe_ent"]).returned_r1, 1)
        self.assertEqual(radio["freq"], 145_600_000)
        self.assertIn(("set_vfo_freq", 145_600_000, 0), events)
        self.assertIn(("apply_rf", 0), events)

        # 4) UX-07 Tone & Squelch Panel (sub_page 12): Scanner Pro row 6 renders Band B / SQL OPEN / TSQL / TONE SCAN ON!
        radio["band"] = 1
        drawn_texts.clear()
        cpu.call(self.syms["fn_scan_exec_action"], args=(6,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), SUB_PAGE_TONE_SQL)
        cpu.call(self.syms["fn_draw_tone_panel"], stop_at={VA_DRAW_MM_EPILOGUE}, max_steps=8000)
        self.assertTrue(any("BAND: B" in t and "OPEN" in t for t in drawn_texts))
        self.assertTrue(any("TSQL" in t and "08" in t for t in drawn_texts))
        self.assertTrue(any("TONE SCAN: ON" in t for t in drawn_texts))

        # 5) SC-05 Instant Replay Lite (#32): Recording Active guard, No SD guard, and Clean Launch!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
        radio["rec_active"] = 1
        events.clear()
        self.assertEqual(cpu.call(self.syms["fn_b7_instant_replay"]).returned_r1, 2)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_REPLAY_ST), 2)
        self.assertEqual(events, [])
        radio["rec_active"] = 0
        radio["voice_chk_err"] = 1
        self.assertEqual(cpu.call(self.syms["fn_b7_instant_replay"]).returned_r1, 1)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_REPLAY_ST), 1)
        self.assertEqual(events, [])
        radio["voice_chk_err"] = 0
        self.assertEqual(cpu.call(self.syms["fn_b7_instant_replay"]).returned_r1, 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 0)
        self.assertEqual(events, [("voice_play_enter",)])

        # 6) Resource Budget & Scrollable 8-Action Scanner Pro Navigation
        rb = self.audit["resource_budget"]
        self.assertGreaterEqual(rb["flash"]["free_bytes"], 128 * 1024)
        self.assertLessEqual(rb["flash"]["text_bytes"], 32 * 1024)
        self.assertEqual(rb["sram"]["total_used_bytes"], 5120)
        self.assertEqual(rb["sram"]["free_bytes"], 64512)
        self.assertEqual(rb["sram"]["heap_bytes"], 0)
        self.assertLessEqual(rb["stack_max_bytes_by_hook"]["worst_case_native_frame_bytes"], 128)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 1)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 7)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_OPT_SEL, 0)
        mem.write_u8(MOD_COORD_BASE + COORD_OFF_SCAN_TOP, 0)
        for _ in range(7):
            cpu.call(self.syms["fn_mm_nav"], args=(0,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_OPT_SEL), 7)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_SCAN_TOP), 3)  # 5 visible rows -> max top = 8 - 5 = 3

    def test_beta71_quick_menu_no_duplicates_and_gps_filter(self):
        """Beta 7.1: Remove Scanner/RF Log from [QUICK] & hide GPS items (0x2B/0x2C/0x51) when GPS Select==0."""
        log_orig = word_unswap_rx_be(self.orig_c1)
        log_mod = word_unswap_rx_be(self.patched_c1)

        # 1) Verify patched QM1 (34 items, max=0x21) & QM2 (27 items, max=0x1A) in raw BE data space contain NO duplicate Scanner/RF Log!
        qm1_cnt_byte = self.patched_c1[0x1B931]
        qm2_cnt_byte = self.patched_c1[0x1B96D]
        self.assertEqual(qm1_cnt_byte, 33)  # 34 items (0..33)
        self.assertEqual(qm2_cnt_byte, 26)  # 27 items (0..26)
        qm1_tbl_va = struct.unpack_from(">I", self.patched_c1, 0x1B968)[0]
        qm2_tbl_va = struct.unpack_from(">I", self.patched_c1, 0x1B9A4)[0]
        qm1_ids = [struct.unpack_from(">H", self.patched_c1, (qm1_tbl_va - RX_FLASH_BASE) + i * 2)[0] for i in range(34)]
        qm2_ids = [struct.unpack_from(">H", self.patched_c1, (qm2_tbl_va - RX_FLASH_BASE) + i * 2)[0] for i in range(27)]
        self.assertNotIn(MOD_QM_SCAN_ID, qm1_ids)
        self.assertNotIn(MOD_QM_LOG_ID, qm1_ids)
        self.assertNotIn(MOD_QM_SCAN_ID, qm2_ids)
        self.assertNotIn(MOD_QM_LOG_ID, qm2_ids)
        self.assertEqual(qm1_ids[0], MOD_QM_SAVE_ID)
        self.assertEqual(qm1_ids[-1], MOD_QM_THEME_ID)
        self.assertEqual(qm2_ids[0], MOD_QM_SAVE_ID)
        self.assertEqual(qm2_ids[-1], MOD_QM_THEME_ID)

        gps_ids = {0x002B, 0x002C, 0x0051}
        qm1_gps_idx = [i for i, qid in enumerate(qm1_ids) if qid in gps_ids]
        qm2_gps_idx = [i for i, qid in enumerate(qm2_ids) if qid in gps_ids]
        # Stock QM1 (VFO/MR) has 0x002B & 0x002C; stock QM2 (DR) has 0x002B, 0x002C & 0x0051!
        self.assertGreaterEqual(len(qm1_gps_idx), 2)
        self.assertGreaterEqual(len(qm2_gps_idx), 2)

        cpu, mem = self._new_cpu()
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})

        # 2) GPS Select (0x0003D69A) == 0 (OFF): all 3 GPS items hidden (return 1) in BOTH QM1 & QM2!
        mem.write_u8(VA_RAM_GPS_SELECT, 0)
        for idx in qm1_gps_idx:
            res = cpu.call(self.syms["fn_qm1_vis"], args=(idx,), stop_at={VA_QM1_VIS_CONT})
            self.assertTrue(res.halted_by_rts)
            self.assertEqual(res.returned_r1, 1)
        for idx in qm2_gps_idx:
            res = cpu.call(self.syms["fn_qm2_vis"], args=(idx,), stop_at={VA_QM2_VIS_CONT})
            self.assertTrue(res.halted_by_rts)
            self.assertEqual(res.returned_r1, 1)

        # Items AFTER hidden GPS rows still delegate cleanly with exact shifted index (-1), & bottom Theme stays visible!
        after_qm1 = max(qm1_gps_idx) + 1
        self.assertNotIn(qm1_ids[after_qm1], gps_ids)
        res_after1 = cpu.call(self.syms["fn_qm1_vis"], args=(after_qm1,), stop_at={VA_QM1_VIS_CONT})
        self.assertEqual(res_after1.pc, VA_QM1_VIS_CONT)
        self.assertEqual(cpu.regs[6], after_qm1 - 1)
        after_qm2 = max(qm2_gps_idx) + 1
        self.assertNotIn(qm2_ids[after_qm2], gps_ids)
        res_after2 = cpu.call(self.syms["fn_qm2_vis"], args=(after_qm2,), stop_at={VA_QM2_VIS_CONT})
        self.assertEqual(res_after2.pc, VA_QM2_VIS_CONT)
        self.assertEqual(cpu.regs[1], after_qm2 - 1)
        self.assertEqual(cpu.call(self.syms["fn_qm1_vis"], args=(33,), stop_at={VA_QM1_VIS_CONT}).returned_r1, 0)
        self.assertEqual(cpu.call(self.syms["fn_qm2_vis"], args=(26,), stop_at={VA_QM2_VIS_CONT}).returned_r1, 0)

        # 3) GPS ON: both Internal GPS (1, including before fix!) and Manual (2) restore all 3 GPS items immediately!
        for gps_mode in (1, 2):
            mem.write_u8(VA_RAM_GPS_SELECT, gps_mode)
            for idx in qm1_gps_idx:
                res = cpu.call(self.syms["fn_qm1_vis"], args=(idx,), stop_at={VA_QM1_VIS_CONT})
                self.assertEqual(res.pc, VA_QM1_VIS_CONT)
                self.assertEqual(cpu.regs[6], idx - 1)
            for idx in qm2_gps_idx:
                res = cpu.call(self.syms["fn_qm2_vis"], args=(idx,), stop_at={VA_QM2_VIS_CONT})
                self.assertEqual(res.pc, VA_QM2_VIS_CONT)
                self.assertEqual(cpu.regs[1], idx - 1)

        # 4) Safe Mode bypasses GPS filter even when GPS==0 (pure stock behavior) and hides custom Quick Save/Theme!
        mem.write_u8(VA_RAM_GPS_SELECT, 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        res_sm = cpu.call(self.syms["fn_qm1_vis"], args=(qm1_gps_idx[0],), stop_at={VA_QM1_VIS_CONT})
        self.assertEqual(res_sm.pc, VA_QM1_VIS_CONT)
        self.assertEqual(cpu.regs[6], qm1_gps_idx[0] - 1)
        self.assertEqual(cpu.call(self.syms["fn_qm1_vis"], args=(0,), stop_at={VA_QM1_VIS_CONT}).returned_r1, 1)
        self.assertEqual(cpu.call(self.syms["fn_qm1_vis"], args=(33,), stop_at={VA_QM1_VIS_CONT}).returned_r1, 1)

    def test_beta71_waterfall_both_directions_exact_buffer_and_dr_neighbors(self):
        """Beta 7.1: Execute REAL stock 0xFFEB5A8C/0xFFEB5A6C on 0x00FF9471 (40x123B) in BOTH directions, DR neighbors & edge force."""
        wf_base = 0x00FF9471
        wf_rows, wf_cols = 40, 123
        mr_bank = {(2, ch): (144_000_000 + ch * 25_000, 0) for ch in range(50)}
        dr_freqs = {i: 438_000_000 + i * 25_000 for i in range(60)}
        dr_freqs[6] = 0  # empty DR slot to verify skipping!
        state = {
            "band": 0, "opmode": 2, "grp": 2, "ch": 22, "is_41": 1,
            "dr_idx": 10, "dr_cnt": 60, "sweeping": 1,
        }
        redraws = []

        def _dr_read(c):
            buf_ptr, idx = c.regs[1], c.regs[2]
            c.mem.write_u32_be(buf_ptr, dr_freqs.get(idx, 0))

        # Ghidra-verified exact behavioral model of stock 1.27 0xFFEB5A6C (scope_wf_clear)
        # and 0xFFEB5A8C (scope_wf_shift: R1=dir [0=RIGHT,1=LEFT], R2=shift, R3=start, R4=end inclusive)
        # operating directly on the real 40 x 123 B waterfall buffer at 0x00FF9471!
        def _stock_wf_clear(c):
            for off in range(wf_rows * wf_cols):
                c.mem.write_u8(wf_base + off, 0)

        def _stock_wf_shift(c):
            direction, shift, start, end = c.regs[1], c.regs[2], c.regs[3], c.regs[4]
            if shift == 0:
                return
            for r in range(wf_rows):
                row_va = wf_base + r * wf_cols
                if direction == 0:  # RIGHT: dst[col] = src[col - shift]
                    for col in range(end, start - 1, -1):
                        val = c.mem.read_u8(row_va + col - shift) if (col - shift) >= start else 0
                        c.mem.write_u8(row_va + col, val)
                else:               # LEFT: dst[col] = src[col + shift]
                    for col in range(start, end + 1):
                        val = c.mem.read_u8(row_va + col + shift) if (col + shift) <= end else 0
                        c.mem.write_u8(row_va + col, val)

        stubs = {
            VA_GET_ACTIVE_BAND: lambda c: c.regs.__setitem__(1, state["band"]),
            VA_GET_BAND_OPMODE: lambda c: c.regs.__setitem__(1, state["opmode"]),
            VA_GET_BAND_MEM_GRP: lambda c: c.regs.__setitem__(1, state["grp"]),
            VA_GET_BAND_MEM_CH: lambda c: c.regs.__setitem__(1, state["ch"]),
            VA_GET_BAND_FREQ: lambda c: c.regs.__setitem__(
                1, dr_freqs[state["dr_idx"]] if state["opmode"] == 0 else mr_bank[(state["grp"], state["ch"])][0]
            ),
            VA_SCOPE_IS_41: lambda c: c.regs.__setitem__(1, state["is_41"]),
            VA_SCOPE_IS_CENTER_OPT: lambda c: c.regs.__setitem__(1, 1),
            VA_SCOPE_BIN_VALID_CONT: lambda c: (c.regs.__setitem__(6, c._pop32()), c.regs.__setitem__(1, 1)),
            VA_SCOPE_WF_CLEAR: _stock_wf_clear,
            VA_SCOPE_WF_SHIFT: _stock_wf_shift,
            VA_GET_MR_FREQ: lambda c: c.regs.__setitem__(1, mr_bank.get((c.regs[1], c.regs[2]), (0, 0))[0]),
            VA_GET_MR_MODE: lambda c: c.regs.__setitem__(1, mr_bank.get((c.regs[1], c.regs[2]), (0, 0))[1]),
            VA_SCOPE_HW_GATE: lambda c: c.regs.__setitem__(1, 0),
            VA_FREQ_IN_BAND_CHK: lambda c: c.regs.__setitem__(1, 0),
            VA_SUBMUTE_HELPER1: lambda c: c.regs.__setitem__(1, state["sweeping"]),
            VA_GET_ACTIVE_DR_IDX: lambda c: c.regs.__setitem__(1, state["dr_idx"]),
            VA_GET_DR_COUNT: lambda c: c.regs.__setitem__(1, state["dr_cnt"]),
            VA_DR_READ_REC: _dr_read,
            VA_REQ_REDRAW: lambda c: redraws.append(1),
        }
        cpu, mem = self._new_cpu(hooks=stubs)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})
        cpu.call(self.syms["fn_memscope_on_tune"], args=(0,), max_steps=120000)
        seed = bytearray(wf_rows * wf_cols)
        for r in range(wf_rows):
            for c_idx in range(wf_cols):
                val = ((r * 7 + c_idx) % 250) + 1
                seed[r * wf_cols + c_idx] = val
                mem.write_u8(wf_base + r * wf_cols + c_idx, val)
        for b in range(41):
            mem.write_u8(VA_RAM_SCOPE_STRUCT + 0x12 + b, b + 5)

        # Pan UP +2 channels (ch 22 -> ch 24): bars AND 0x00FF9471 MUST shift LEFT by 2 across cols 0..122!
        state["ch"] = 24
        cpu.call(self.syms["fn_memscope_on_tune"], args=(0,), max_steps=300000)
        self.assertEqual(mem.read_u8(VA_RAM_SCOPE_DISP + 0x56), 2)
        self.assertEqual(mem.read_u8(VA_RAM_SCOPE_DISP + 0x55), 1)
        self.assertEqual(mem.read_u8(VA_RAM_SCOPE_STRUCT + 0x12 + 18), 20 + 5)  # center bar shifted left by 2
        self.assertEqual(mem.read_u8(VA_RAM_SCOPE_STRUCT + 0x12 + 40), 0)       # vacated right bar cleared
        after_left = mem.read_bytes(wf_base, wf_rows * wf_cols)
        for r in (0, 19, 39):
            # Visible window cols 41..81 strictly shifted LEFT by 2!
            for c_idx in range(41, 82):
                self.assertEqual(after_left[r * wf_cols + c_idx], seed[r * wf_cols + c_idx + 2])
            self.assertEqual(after_left[r * wf_cols + 121], 0)
            self.assertEqual(after_left[r * wf_cols + 122], 0)

        # Pan DOWN -1 channel (ch 24 -> ch 23): bars AND 0x00FF9471 MUST shift RIGHT by 1 across cols 0..122!
        state["ch"] = 23
        cpu.call(self.syms["fn_memscope_on_tune"], args=(0,), max_steps=300000)
        self.assertEqual(mem.read_u8(VA_RAM_SCOPE_STRUCT + 0x12 + 19), 20 + 5)  # shifted back right by 1!
        self.assertEqual(mem.read_u8(VA_RAM_SCOPE_STRUCT + 0x12 + 0), 0)        # vacated left bar cleared
        after_right = mem.read_bytes(wf_base, wf_rows * wf_cols)
        for r in (0, 19, 39):
            for c_idx in range(41, 82):
                self.assertEqual(after_right[r * wf_cols + c_idx], after_left[r * wf_cols + c_idx - 1])
            self.assertEqual(after_right[r * wf_cols + 0], 0)

        # 2) Repeat in 31-bin mode (stock cols 10..102): verify BOTH LEFT (+2) and RIGHT (-1) shift visible cols 41..71!
        state["is_41"] = 0
        state["ch"] = 20
        cpu.call(self.syms["fn_memscope_on_tune"], args=(0,), max_steps=300000)
        for r in range(wf_rows):
            for c_idx in range(wf_cols):
                mem.write_u8(wf_base + r * wf_cols + c_idx, ((r * 3 + c_idx) % 240) + 1)
        snap31 = mem.read_bytes(wf_base, wf_rows * wf_cols)
        state["ch"] = 22
        cpu.call(self.syms["fn_memscope_on_tune"], args=(0,), max_steps=300000)
        after31_l = mem.read_bytes(wf_base, wf_rows * wf_cols)
        for c_idx in range(41, 72):
            self.assertEqual(after31_l[c_idx], snap31[c_idx + 2])
        self.assertEqual(after31_l[101], 0)
        self.assertEqual(after31_l[102], 0)
        state["ch"] = 21
        cpu.call(self.syms["fn_memscope_on_tune"], args=(0,), max_steps=300000)
        after31_r = mem.read_bytes(wf_base, wf_rows * wf_cols)
        for c_idx in range(41, 72):
            self.assertEqual(after31_r[c_idx], after31_l[c_idx - 1])
        self.assertEqual(after31_r[10], 0)

        # 3) Real DR Neighbor Repeaters (opmode==0): populates left & right neighbors, skips empty dr_idx 6, & pans waterfall!
        state["is_41"] = 1
        state["opmode"] = 0
        state["dr_idx"] = 10
        cpu.call(self.syms["fn_memscope_on_tune"], args=(0,), max_steps=300000)
        # Source switch MR->DR MUST have cleared waterfall history!
        self.assertEqual(mem.read_bytes(wf_base, wf_rows * wf_cols), bytes(wf_rows * wf_cols))
        self.assertEqual(mem.read_u16_be(MOD_MEMSCOPE_BASE + 20 * 4 + 2), 10)  # center == DR 10
        self.assertEqual(mem.read_u16_be(MOD_MEMSCOPE_BASE + 19 * 4 + 2), 9)   # left neighbor == DR 9
        self.assertEqual(mem.read_u16_be(MOD_MEMSCOPE_BASE + 21 * 4 + 2), 11)  # right neighbor == DR 11
        self.assertEqual(mem.read_u16_be(MOD_MEMSCOPE_BASE + 16 * 4 + 2), 5)   # skipped empty DR 6!
        mem.write_u8(VA_RAM_SCOPE_STRUCT + 0x02, 21)
        self.assertEqual(cpu.call(self.syms["fn_memscope_get_freq"], args=(0,)).returned_r1, dr_freqs[11])
        # DR pan +1 (10 -> 11) shifts waterfall LEFT by 1!
        for c_idx in range(wf_cols):
            mem.write_u8(wf_base + c_idx, c_idx + 1)
        state["dr_idx"] = 11
        cpu.call(self.syms["fn_memscope_on_tune"], args=(0,), max_steps=300000)
        self.assertEqual(mem.read_u8(wf_base + 50), 52)  # col 50 received old col 51 (value 52)!

        # 4) Hook #44 (fn_scope_edge_force @ 0xFFF0B6B8): forces R1=1 in Center mode (R1=0) when Memory Scope active!
        res_ef = cpu.call(self.syms["fn_scope_edge_force"], args=(0,), stop_at={VA_SCOPE_EDGE_FORCE_CONT})
        self.assertEqual(res_ef.pc, VA_SCOPE_EDGE_FORCE_CONT)
        self.assertEqual(cpu.regs[1], 1)  # Center mode forced to render MGG-CC / DR XXX edge labels!

        # 5) Turning Memory Scope OFF via Scope & UI menu (sub_page=4, opt=2) clears waterfall & restores stock Center R1=0!
        for c_idx in range(wf_cols):
            mem.write_u8(wf_base + c_idx, 0x77)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 4)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_OPT_SEL, 2)
        cpu.call(self.syms["fn_essentials_toggle_opt"], max_steps=200000)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_CFG_MEMSCOPE), 0)
        self.assertEqual(mem.read_bytes(wf_base, wf_cols), bytes(wf_cols))
        res_ef_off = cpu.call(self.syms["fn_scope_edge_force"], args=(0,), stop_at={VA_SCOPE_EDGE_FORCE_CONT})
        self.assertEqual(res_ef_off.pc, VA_SCOPE_EDGE_FORCE_CONT)
        self.assertEqual(cpu.regs[1], 0)

    def test_beta71_scanner_pro_full_path_dial_vol_smeter_and_scroll(self):
        """Beta 7.1: Full Scanner Pro path (Ready Dial VFO/MR/PRG, Vol overlay, honest S-meter, Active dir flip, Hold lock, Scroll)."""
        events = []
        mr_bank = {(0, 2): 145_500_000, (0, 5): 145_600_000, (0, 8): 433_500_000}
        radio = {
            "band": 0, "freq": 145_500_000, "step_hz": 25_000, "mode": 0, "opmode": 1,
            "grp": 0, "ch": 2, "scan": 0, "run": 0, "sql": 0,
            "vfo_type": 0, "mr_type": 0, "skip_can": 0,
        }

        def _draw_text(c):
            s = c.mem.read_bytes(c.regs[1], c.regs[2])
            events.append(("text", s))

        def _read_prog_edge(c):
            out_f, _out_m, _out_s, _pidx = c.regs[1], c.regs[2], c.regs[3], c.regs[4]
            edge_idx = c.mem.read_u8(c.regs[0] + 4)  # stack arg 0 (above return address)
            c.mem.write_u32_be(out_f, 145_000_000 if edge_idx == 0 else 146_000_000)
            c.regs[1] = 1

        stubs = {
            VA_DRAW_TEXT: _draw_text,
            VA_DRAW_FREQ_DIGITS: lambda c: None,
            VA_FMT_FREQ_HZ: _stock_fmt_freq_hz,
            VA_DIRTY_RECT_MARK: lambda c: None,
            VA_REQ_REDRAW: lambda c: events.append(("redraw",)),
            VA_MM_NAV_SOUND: lambda c: None,
            VA_PUSH_SCREEN: lambda c: events.append(("push_screen", c.regs[1])),
            VA_GET_ACTIVE_BAND: lambda c: c.regs.__setitem__(1, radio["band"]),
            VA_GET_BAND_FREQ: lambda c: c.regs.__setitem__(1, radio["freq"]),
            VA_GET_BAND_FREQ_STEP: lambda c: (c.mem.write_u32_be(c.regs[1], radio["freq"]), c.mem.write_u8(c.regs[2], 5)),
            VA_STEP_IDX_TO_HZ: lambda c: c.regs.__setitem__(1, radio["step_hz"]),
            VA_GET_FREQ_BAND: lambda c: c.regs.__setitem__(1, 1 if 144_000_000 <= c.regs[1] <= 148_000_000 else 2),
            VA_FREQ_IN_BAND_CHK: lambda c: c.regs.__setitem__(1, 0 if 144_000_000 <= c.regs[1] <= 148_000_000 else 1),
            VA_SET_VFO_FREQ: lambda c: (radio.__setitem__("freq", c.regs[1]), events.append(("set_vfo", c.regs[1]))),
            VA_COMMIT_VFO_FREQ: lambda c: events.append(("commit_vfo", c.regs[1])),
            VA_APPLY_RF_TUNE: lambda c: events.append(("apply_rf", c.regs[1])),
            VA_READ_PROG_EDGE: _read_prog_edge,
            VA_GET_BAND_MODE: lambda c: c.regs.__setitem__(1, radio["mode"]),
            VA_GET_BAND_OPMODE: lambda c: c.regs.__setitem__(1, radio["opmode"]),
            VA_GET_BAND_MEM_GRP: lambda c: c.regs.__setitem__(1, radio["grp"]),
            VA_GET_BAND_MEM_CH: lambda c: c.regs.__setitem__(1, radio["ch"]),
            VA_GET_MR_FREQ: lambda c: c.regs.__setitem__(1, mr_bank.get((c.regs[1], c.regs[2]), 0)),
            VA_SET_MR_CH: lambda c: (radio.__setitem__("ch", c.regs[1]), events.append(("set_mr_ch", c.regs[1]))),
            VA_APPLY_MR_TUNE: lambda c: events.append(("apply_mr", c.regs[1])),
            VA_IS_SCANNING: lambda c: c.regs.__setitem__(1, radio["scan"]),
            VA_IS_SCAN_ACTIVE_RUN: lambda c: c.regs.__setitem__(1, radio["run"]),
            VA_IS_SQUELCH_OPEN: lambda c: c.regs.__setitem__(1, radio["sql"]),
            VA_GET_VFO_SCAN_TYPE: lambda c: c.regs.__setitem__(1, radio["vfo_type"]),
            VA_GET_MR_SCAN_TYPE: lambda c: c.regs.__setitem__(1, radio["mr_type"]),
            VA_SCAN_START_UI: lambda c: (radio.__setitem__("scan", 1), radio.__setitem__("run", 1), events.append(("scan_start",))),
            VA_SCAN_STOP: lambda c: (radio.__setitem__("scan", 0), radio.__setitem__("run", 0), events.append(("scan_stop",))),
            VA_SCAN_RESUME: lambda c: (radio.__setitem__("run", 1), events.append(("scan_resume",))),
            VA_SET_SCAN_DIR: lambda c: events.append(("set_scan_dir", c.regs[1], c.regs[2])),
            VA_TEMP_SKIP_CAN: lambda c: c.regs.__setitem__(1, radio["skip_can"]),
            VA_TEMP_SKIP_EXEC: lambda c: events.append(("temp_skip",)),
            VA_MW_INIT_STAGING: lambda c: events.append(("mw_init",)),
            VA_MW_SYNC_DISPLAY: lambda c: events.append(("mw_sync",)),
            VA_GET_BATT_ADC: lambda c: c.regs.__setitem__(1, 800),
            VA_ADC_TO_DV: lambda c: c.regs.__setitem__(1, 80),
            VA_IS_CHARGING: lambda c: c.regs.__setitem__(1, 0),
            VA_GET_POWER_SRC: lambda c: c.regs.__setitem__(1, 0),
        }
        cpu, mem = self._new_cpu(hooks=stubs)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})
        mem.write_u8(VA_RAM_THEME_BANK, 0)
        mem.write_u8(VA_RAM_LANG, 0)
        mem.write_u8(VA_SETTINGS_BASE + 0x1B53, 18)  # real Band A speaker volume RAM!
        mem.write_u8(VA_RAM_VOL_LEVEL, 99)           # stale snapshot union byte MUST be ignored!

        # 1) Open Scanner Pro via Main Menu slot 10 (MOD_SCAN_LEAF_ID) -> Ready state UI checks (EN & RU!)
        cpu.regs[14] = MOD_SCAN_LEAF_ID
        cpu.call(self.syms["fn_mm_ent"], stop_at={VA_MM_ENT_EPILOGUE})
        mem.write_u8(VA_RAM_LIVE_SMETER_BASE, 9)  # stale S-meter byte while squelch closed MUST render as 0!
        events.clear()
        cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900000, stop_at={VA_DRAW_MM_EPILOGUE})
        texts = [e[1] for e in events if e[0] == "text"]
        self.assertNotIn(b"IDLE", texts)
        self.assertFalse(any(b"S:" in t or b"PK:" in t for t in texts))
        self.assertIn(b"VFO ALL", texts)
        self.assertIn(b" 1/8  v", texts)
        # Check honest cleared S-meter bar: first bar pixel at (X=40, Y=112) must be track color, NOT active bar!
        bar_bg = mem.read_u16_be(VA_FRAMEBUFFER + (112 * 320 + 40) * 2)
        self.assertEqual(bar_bg, RGB565_FM_DAY_BAR_OFF)

        # Also verify Russian Ready state has ZERO "ОЖИДАНИЕ" (Shift-JIS / CP1251-mapped) and draws cleanly!
        mem.write_u8(VA_RAM_LANG, 1)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
        events.clear()
        cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900000, stop_at={VA_DRAW_MM_EPILOGUE})
        ru_texts = [e[1] for e in events if e[0] == "text"]
        self.assertFalse(any(b"S:" in t or b"PK:" in t for t in ru_texts))
        self.assertIn(b" 1/8  v", ru_texts)
        mem.write_u8(VA_RAM_LANG, 0)

        # Exercise the patched BSR and live menu paint, with no status tick.
        mem.write_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_TOP, 7)
        mem.write_u16_be(MOD_RAM_BASE + MOD_OFF_SM_A_CURR, 0x080A)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SM_A_TMR, 17)
        cpu.call(VA_MM_DIAL_HOOK, args=(3,), stop_at={VA_MM_DIAL_HOOK + 4})
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_TOP), 7)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_SM_A_CURR), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SM_A_TMR), 17)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_SCAN_SIG), 0xFFFF)
        cpu.call(VA_MM_DIAL_HOOK, args=(2,), stop_at={VA_MM_DIAL_HOOK + 4})
        for vol, index, step in ((0, 1, b"6.25"), (39, 2, b"8.33"), (18, 5, b"12.5")):
            mem.write_u8(VA_SETTINGS_BASE + 0x1B53, vol)
            mem.write_u8(0x4B524 + 0x306, index)
            events.clear()
            cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900000, stop_at={VA_DRAW_MM_EPILOGUE})
            self.assertTrue(any(e[0] == "text" and e[1].endswith(f"VOL {vol:02d}".encode()) for e in events))
            self.assertIn(("text", (b"TS  " + step + b" kHz").ljust(24)), events)
        # RIGHT opens context-specific input. Exercise the actual dial BSR on each page.
        for mode, page, offset in ((1, SUB_PAGE_FREQ_EDITOR, COORD_OFF_FE_EDIT_HZ),
                                   (2, SUB_PAGE_CHANNEL_BROWSER, COORD_OFF_CB_SEL)):
            radio["opmode"] = mode
            cpu.call(self.syms["fn_mm_nav"], args=(3,))
            self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), page)
            read = mem.read_u32_be if mode == 1 else mem.read_u16_be
            before = read(MOD_COORD_BASE + offset)
            mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 1)
            events.clear()
            cpu.call(VA_MM_DIAL_HOOK, args=(3,), stop_at={VA_MM_DIAL_HOOK + 4})
            self.assertGreater(read(MOD_COORD_BASE + offset), before)
            self.assertIn(("redraw",), events)
            self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 2)
            self.assertEqual(radio["freq"], 145_500_000)
            mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 7)
        radio["opmode"] = 1
        # 2) Ready VFO Dial CW (+25 kHz), CCW (-25 kHz), VFO BND boundary clamp, and Program Scan P02 wrap!
        events.clear()
        cpu.call(self.syms["fn_mm_dial"], args=(3,), max_steps=20000)  # CW
        self.assertEqual(radio["freq"], 145_525_000)
        self.assertIn(("set_vfo", 145_525_000), events)
        self.assertIn(("apply_rf", 0), events)
        cpu.call(self.syms["fn_mm_dial"], args=(2,), max_steps=20000)  # CCW
        self.assertEqual(radio["freq"], 145_500_000)
        # VFO BND edge block at 148.000 MHz CW
        radio["vfo_type"] = 1
        radio["freq"] = 148_000_000
        events.clear()
        cpu.call(self.syms["fn_mm_dial"], args=(3,), max_steps=20000)
        self.assertEqual(radio["freq"], 148_000_000)  # did NOT cross band edge!
        # Program Scan P02 wrap: at 146.000 MHz CW wraps to 145.000 MHz; at 145.000 MHz CCW wraps to 146.000 MHz!
        radio["vfo_type"] = 0x0C + 2
        radio["freq"] = 146_000_000
        cpu.call(self.syms["fn_mm_dial"], args=(3,), max_steps=20000)
        self.assertEqual(radio["freq"], 145_000_000)
        cpu.call(self.syms["fn_mm_dial"], args=(2,), max_steps=20000)
        self.assertEqual(radio["freq"], 146_000_000)

        # 3) Ready MR Dial: skips empty channels (2 -> 5 -> 8) & displays real 16-char MR channel name from 0x0004B84B!
        radio["opmode"] = 2
        radio["ch"] = 2
        for bi, bv in enumerate(b"RPT-2M MSK      "):
            mem.write_u8(VA_RAM_ACTIVE_MR_NAME + bi, bv)
        cpu.call(self.syms["fn_mm_dial"], args=(3,), max_steps=20000)
        self.assertEqual(radio["ch"], 5)
        cpu.call(self.syms["fn_mm_dial"], args=(3,), max_steps=20000)
        self.assertEqual(radio["ch"], 8)
        cpu.call(self.syms["fn_mm_dial"], args=(2,), max_steps=20000)
        self.assertEqual(radio["ch"], 5)
        events.clear()
        cpu.call(self.syms["fn_draw_scan_live"], max_steps=300000)
        self.assertTrue(any(e[0] == "text" and b"RPT-2M MSK" in e[1] for e in events))

        # 4) Volume overlay via REAL physical VOL hook (0xFFEB33AC) + REAL unified hw-clocked pump (0xFFE8A510)!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_OPT_SEL, 3)  # preserve cursor on row 3!
        mem.write_u8(VA_SETTINGS_BASE + 0x1B53, 26)      # real Band A speaker volume RAM = 26!
        events.clear()
        cpu.call(VA_PHYS_VOL_HOOK, args=(0,), stop_at={VA_PHYS_VOL_CONT}, max_steps=20000)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_VOL_TMR), 7)
        self.assertIn(("redraw",), events)
        events.clear()
        cpu.call(self.syms["fn_draw_scan_live"], max_steps=900000)
        self.assertTrue(any(e[0] == "text" and b"VOL 26" in e[1] for e in events))
        # Drain timer to 0 via 7 unified hw-clocked pump ticks (+25 each on 0x0004BA19) -> footer restores cleanly!
        hw_tick = mem.read_u8(VA_RAM_HW_TICK_BYTE)
        for _ in range(7):
            hw_tick = (hw_tick + 25) & 0xFF
            mem.write_u8(VA_RAM_HW_TICK_BYTE, hw_tick)
            cpu.call(VA_UI_PUMP_HOOK, stop_at={VA_UI_PUMP_HOOK + 4}, max_steps=20000)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_VOL_TMR), 0)
        events.clear()
        cpu.call(self.syms["fn_draw_scan_live"], max_steps=900000)
        self.assertNotIn(("text", b"VOL 26"), events)
        self.assertTrue(any(e[0] == "text" and e[1].endswith(b"VOL 26") for e in events))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_OPT_SEL), 3)

        # 5) Active Scan: Separate moving Sweep cue ("SWP", single cell) while stepping (NEVER fake S-meter!),
        #    Dial flips stock direction UP/DOWN; Signal -> honest RX S-meter lights up; Hold locks Dial!
        radio["opmode"] = 1
        radio["vfo_type"] = 0
        cpu.call(self.syms["fn_scan_exec_action"], args=(0,))  # Start Scan!
        self.assertEqual((radio["scan"], radio["run"]), (1, 1))
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_OPT_SEL, 0)
        cpu.call(self.syms["fn_mm_nav"], args=(3,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), 7)
        events.clear()
        cpu.call(self.syms["fn_mm_dial"], args=(3,), max_steps=20000)  # CW -> UP (0)
        cpu.call(self.syms["fn_mm_dial"], args=(2,), max_steps=20000)  # CCW -> DOWN (1)
        self.assertIn(("set_scan_dir", 0, 0), events)
        self.assertIn(("set_scan_dir", 1, 0), events)
        # Stepping: separate SWP indicator lights ONLY the active sweep_phase cell (cell 0 ON, cell 1 OFF; S-meter 0!)
        mem.write_u8(MOD_COORD_BASE + COORD_OFF_SWEEP_PH, 0)
        mem.write_u8(VA_RAM_LIVE_SMETER_BASE, 12)
        radio["sql"] = 1
        events.clear()
        cpu.call(self.syms["fn_draw_scan_live"], max_steps=900000)
        self.assertIn(("text", b"SWP"), events)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SM_A_CURR), 0)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (112 * 320 + 40) * 2), RGB565_FM_DAY_BAR_ON)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (112 * 320 + 59) * 2), RGB565_FM_DAY_BAR_OFF)
        self.assertIn(("text", b"SCAN +"), events)
        # Advance sweep phase to 1 via unified pump -> cell 0 OFF, cell 1 ON!
        hw_tick = (hw_tick + 25) & 0xFF
        mem.write_u8(VA_RAM_HW_TICK_BYTE, hw_tick)
        cpu.call(VA_UI_PUMP_HOOK, stop_at={VA_UI_PUMP_HOOK + 4}, max_steps=20000)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_SWEEP_PH), 1)
        cpu.call(self.syms["fn_draw_scan_live"], max_steps=900000)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (112 * 320 + 40) * 2), RGB565_FM_DAY_BAR_OFF)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (112 * 320 + 59) * 2), RGB565_FM_DAY_BAR_ON)
        mem.write_u8(VA_SETTINGS_BASE + 0x1B64, 0x40)
        cpu.call(self.syms["fn_mm_dial"], args=(2,))
        cpu.call(self.syms["fn_draw_scan_live"], max_steps=900000)
        self.assertIn(("text", b"SCAN -"), events)
        # Signal Found (run=0, sql=1, S=10) -> switches back to "RX " + active S-meter lights up!
        radio["run"] = 0
        mem.write_u8(VA_RAM_LIVE_SMETER_BASE, 10)
        events.clear()
        cpu.call(self.syms["fn_draw_scan_live"], max_steps=900000)
        self.assertIn(("text", b"RX "), events)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (112 * 320 + 40) * 2), RGB565_FM_DAY_BAR_ON)
        self.assertEqual(mem.read_u16_be(VA_FRAMEBUFFER + (112 * 320 + 59) * 2), RGB565_FM_DAY_BAR_ON)
        # Hold (Row 2) -> Dial is LOCKED (accidental turn cannot alter freq or scan dir!)
        cpu.call(self.syms["fn_scan_exec_action"], args=(2,))
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SCAN_HOLD), 1)
        events.clear()
        cpu.call(self.syms["fn_mm_dial"], args=(3,), max_steps=20000)
        cpu.call(self.syms["fn_mm_dial"], args=(2,), max_steps=20000)
        # Virtual Hold may precede the stock pause flag. The lock must still win.
        radio["run"] = 1
        cpu.call(VA_MM_DIAL_HOOK, args=(2,), stop_at={VA_MM_DIAL_HOOK + 4})
        self.assertEqual(events, [])

    def test_beta72_dual_band_dial_vol_unified_tick_hold_save_and_rflog(self):
        """Beta 7.2: Dual-band (A & B) physical DIAL/VOL, unified hw tick, Hold/Save return, RF Log NEW/TOP & Safe Mode."""
        events: list[tuple] = []
        radio = {
            "band": 1,               # Start on Band B!
            "opmode": 1,             # VFO
            "freq": {0: 145_500_000, 1: 433_500_000},
            "step_idx": {0: 5, 1: 5},  # 12.5 kHz
            "grp": 0,
            "ch": 2,
            "vfo_type": 0,
            "scan": 0,
            "run": 0,
            "sql": 0,
            "mr_freqs": {2: 433_500_000, 3: 118_100_000, 5: 434_000_000},
            "mr_modes": {2: 0, 3: 3, 5: 0},  # ch 3 is AM -> Band B hw-gate MUST skip ch 3!
        }

        def _get_freq_step(c):
            b = c.regs[3] & 1
            c.mem.write_u32_be(c.regs[1], radio["freq"][b])
            c.mem.write_u8(c.regs[2], radio["step_idx"][b])

        def _set_vfo(c):
            b = c.regs[3] & 1
            radio["freq"][b] = c.regs[1]
            events.append(("set_vfo", b, c.regs[1]))

        def _hw_gate(c):
            # Band B (1) rejects AM (mode 3/4) and WFM (mode 2)!
            b, mode = c.regs[1] & 1, c.regs[2]
            c.regs[1] = 1 if (b == 1 and mode in (2, 3, 4)) else 0

        def _draw_text(c):
            raw = c.mem.read_bytes(c.regs[1], c.regs[2])
            events.append(("text", raw))

        stubs = {
            VA_GET_ACTIVE_BAND: lambda c: c.regs.__setitem__(1, radio["band"]),
            VA_GET_BAND_FREQ: lambda c: c.regs.__setitem__(1, radio["freq"][c.regs[1] & 1]),
            VA_GET_BAND_MODE: lambda c: c.regs.__setitem__(1, 0),
            VA_GET_BAND_OPMODE: lambda c: c.regs.__setitem__(1, radio["opmode"]),
            VA_GET_BAND_MEM_GRP: lambda c: c.regs.__setitem__(1, radio["grp"]),
            VA_GET_BAND_MEM_CH: lambda c: c.regs.__setitem__(1, radio["ch"]),
            VA_GET_BAND_FREQ_STEP: _get_freq_step,
            VA_STEP_IDX_TO_HZ: lambda c: c.regs.__setitem__(1, 12_500),
            VA_FREQ_IN_BAND_CHK: lambda c: c.regs.__setitem__(1, 0),
            VA_SET_VFO_FREQ: _set_vfo,
            VA_COMMIT_VFO_FREQ: lambda c: events.append(("commit_vfo", c.regs[2], c.regs[1])),
            VA_APPLY_RF_TUNE: lambda c: events.append(("apply_rf", c.regs[1])),
            VA_GET_MR_FREQ: lambda c: c.regs.__setitem__(1, radio["mr_freqs"].get(c.regs[2], 0)),
            VA_GET_MR_MODE: lambda c: c.regs.__setitem__(1, radio["mr_modes"].get(c.regs[2], 0)),
            VA_SCOPE_HW_GATE: _hw_gate,
            VA_SET_MR_CH: lambda c: radio.__setitem__("ch", c.regs[1]),
            VA_APPLY_MR_TUNE: lambda c: events.append(("apply_mr", c.regs[1], radio["ch"])),
            VA_IS_SCANNING: lambda c: c.regs.__setitem__(1, radio["scan"]),
            VA_IS_SCAN_ACTIVE_RUN: lambda c: c.regs.__setitem__(1, radio["run"]),
            VA_IS_SQUELCH_OPEN: lambda c: c.regs.__setitem__(1, radio["sql"]),
            VA_GET_VFO_SCAN_TYPE: lambda c: c.regs.__setitem__(1, radio["vfo_type"]),
            VA_GET_MR_SCAN_TYPE: lambda c: c.regs.__setitem__(1, 0),
            VA_TEMP_SKIP_CAN: lambda c: c.regs.__setitem__(1, 0),
            VA_SET_SCAN_DIR: lambda c: events.append(("set_scan_dir", c.regs[1], c.regs[2])),
            VA_SCAN_START_UI: lambda c: (radio.__setitem__("scan", 1), radio.__setitem__("run", 1)),
            VA_SCAN_STOP: lambda c: (radio.__setitem__("scan", 0), radio.__setitem__("run", 0)),
            VA_SCAN_RESUME: lambda c: radio.__setitem__("run", 1),
            VA_FMT_FREQ_HZ: _stock_fmt_freq_hz,
            VA_DRAW_FREQ_DIGITS: lambda c: None,
            VA_DRAW_TEXT: _draw_text,
            VA_DIRTY_RECT_MARK: lambda c: None,
            VA_REQ_REDRAW: lambda c: events.append(("redraw",)),
            VA_MM_NAV_SOUND: lambda c: None,
            VA_STATUS_CLOCK_FN: lambda c: None,
            VA_GET_BATT_ADC: lambda c: c.regs.__setitem__(1, 800),
            VA_ADC_TO_DV: lambda c: c.regs.__setitem__(1, 82),
            VA_IS_CHARGING: lambda c: c.regs.__setitem__(1, 0),
            VA_GET_POWER_SRC: lambda c: c.regs.__setitem__(1, 0),
            VA_MW_INIT_STAGING: lambda c: None,
            VA_MW_NORM_BAND: lambda c: None,
            VA_MW_SYNC_DISPLAY: lambda c: None,
            VA_PUSH_SCREEN: lambda c: (
                c.mem.write_u16_be(VA_RAM_TOP_SCREEN_ID, c.regs[1]),
                events.append(("push_screen", c.regs[1])),
            ),
        }
        cpu, mem = self._new_cpu(hooks=stubs)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})
        mem.write_u8(VA_RAM_THEME_BANK, 1)  # Night Amber
        mem.write_u8(VA_RAM_LANG, 0)
        mem.write_u8(VA_RAM_VOL_LEVEL, 99)  # Stale snapshot union byte MUST NEVER be read!

        # 1) Physical VOL on BOTH Band A (0x3D727) and Band B (0x3D728) across 00, 01, 18, 39!
        cpu.regs[14] = MOD_SCAN_LEAF_ID
        cpu.call(self.syms["fn_mm_ent"], stop_at={VA_MM_ENT_EPILOGUE})
        for band, vol in ((0, 0), (0, 1), (0, 18), (0, 39), (1, 0), (1, 1), (1, 18), (1, 39)):
            radio["band"] = band
            mem.write_u8(VA_SETTINGS_BASE + 0x1B53 + band, vol)
            events.clear()
            cpu.call(VA_PHYS_VOL_HOOK, args=(0,), stop_at={VA_PHYS_VOL_CONT}, max_steps=20000)
            self.assertIn(("redraw",), events)
            self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_VOL_TMR), 7)
            events.clear()
            cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900000, stop_at={VA_DRAW_MM_EPILOGUE})
            band_tag = b"MAIN A" if band == 0 else b"MAIN B"
            vol_tag = f"VOL {vol:02d}".encode()
            self.assertTrue(any(e[0] == "text" and band_tag in e[1] and vol_tag in e[1] for e in events))

        # 2) Band B Physical DIAL: VFO +12.5 kHz / -12.5 kHz, and MR MUST skip Band B AM ch 3 (2 -> 5)!
        radio["band"] = 1
        radio["opmode"] = 1
        cpu.call(VA_MM_DIAL_HOOK, args=(3,), stop_at={VA_MM_DIAL_HOOK + 4}, max_steps=30000)
        self.assertEqual(radio["freq"][1], 433_512_500)
        cpu.call(VA_MM_DIAL_HOOK, args=(2,), stop_at={VA_MM_DIAL_HOOK + 4}, max_steps=30000)
        self.assertEqual(radio["freq"][1], 433_500_000)
        radio["opmode"] = 2
        radio["ch"] = 2
        cpu.call(VA_MM_DIAL_HOOK, args=(3,), stop_at={VA_MM_DIAL_HOOK + 4}, max_steps=30000)
        self.assertEqual(radio["ch"], 5)  # skipped ch 3 (AM on Band B)!

        # 3) Single unified MOD_OFF_SCAN_TICK timebase: status bar & scan paint MUST NOT bump tick; pump DOES!
        mem.write_u16_be(MOD_RAM_BASE + MOD_OFF_SCAN_TICK, 100)
        cpu.call(self.syms["fn_battery_pro_status"], stop_at={VA_STATUS_CLOCK_FN}, max_steps=20000)
        cpu.call(self.syms["fn_draw_scan_live"], max_steps=900000)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_SCAN_TICK), 100)
        # Advance hardware timer byte by <25 -> still 100; cross 25 -> exactly 101!
        hw = mem.read_u8(VA_RAM_HW_TICK_BYTE)
        hw = (hw + 10) & 0xFF
        mem.write_u8(VA_RAM_HW_TICK_BYTE, hw)
        cpu.call(VA_UI_PUMP_HOOK, stop_at={VA_UI_PUMP_HOOK + 4}, max_steps=20000)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_SCAN_TICK), 100)
        hw = (hw + 15) & 0xFF
        mem.write_u8(VA_RAM_HW_TICK_BYTE, hw)
        cpu.call(VA_UI_PUMP_HOOK, stop_at={VA_UI_PUMP_HOOK + 4}, max_steps=20000)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_SCAN_TICK), 101)

        # 4) Band B Hold + Save (0xD3) + CLR return -> restores Scanner Pro with cursor on Row 2 (Resume)!
        radio["band"] = 1
        radio["opmode"] = 1
        cpu.call(self.syms["fn_scan_exec_action"], args=(0,))  # Start Scan on Band B
        radio["run"] = 0                                        # Signal found!
        cpu.call(self.syms["fn_scan_exec_action"], args=(2,))  # Hold!
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SCAN_HOLD), 1)
        events.clear()
        cpu.call(self.syms["fn_scan_exec_action"], args=(4,))  # Save Ch -> pushes 0xD3!
        self.assertIn(("push_screen", SCREEN_WRITE_NEW_CH), events)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_RETURN_TO_SCAN), 1)
        # User cancels/completes 0xD3 -> fn_mm_back pops straight back to Scanner Pro Row 2 (Resume)!
        cpu.call(self.syms["fn_mm_back"], stop_at={VA_SCREEN_POP_CONT}, max_steps=30000)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), 7)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_OPT_SEL), 2)

        # 5) RF Log localized NEW/TOP (EN) and НОВ/ТОП (RU) — NO ambiguous "REC", and cursor preserved on sort!
        mem.write_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_COUNT, 3)
        mem.write_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_HEAD, 3)
        mem.write_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_SEL, 1)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_LOG_SORT, 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, 8)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
        mem.write_u8(VA_RAM_LANG, 0)
        events.clear()
        cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900000, stop_at={VA_DRAW_MM_EPILOGUE})
        en_texts = [e[1] for e in events if e[0] == "text"]
        self.assertIn(b"NEW", en_texts)
        self.assertNotIn(b"REC", en_texts)
        # Toggle sort RIGHT -> cursor stays 1 (preserved!), badge flips to TOP!
        cpu.call(self.syms["fn_mm_nav"], args=(3,), max_steps=30000)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_LOG_SORT), 1)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_LOG_SEL), 1)
        events.clear()
        cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900000, stop_at={VA_DRAW_MM_EPILOGUE})
        self.assertIn(b"TOP", [e[1] for e in events if e[0] == "text"])

        # 6) Safe Mode 100% bypass for Hook #45 (phys_vol_knob) & Hook #46 (ui_pump_tick)!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        mem.write_u8(MOD_COORD_BASE + COORD_OFF_VOL_TMR, 0)
        prev_tick = mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_SCAN_TICK)
        events.clear()
        cpu.call(VA_PHYS_VOL_HOOK, args=(0,), stop_at={VA_PHYS_VOL_CONT}, max_steps=20000)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_VOL_TMR), 0)
        self.assertNotIn(("redraw",), events)
        hw = (hw + 25) & 0xFF
        mem.write_u8(VA_RAM_HW_TICK_BYTE, hw)
        cpu.call(VA_UI_PUMP_HOOK, stop_at={VA_UI_PUMP_HOOK + 4}, max_steps=20000)
        self.assertEqual(mem.read_u16_be(MOD_RAM_BASE + MOD_OFF_SCAN_TICK), prev_tick)

    def test_beta72_frequency_packs_i52f_validation_band_b_dial_and_zero_user_mem_writes(self):
        """Beta 8.0: I52F v1 CRC validation, Band B A_ONLY hide, Live RX tune, fast DIAL/Group switch, Pack Scan & [CLR] restore."""
        import zlib
        events: list[tuple] = []
        radio = {
            "band": 0,
            "opmode": [1, 1],
            "freq": [145_500_000, 433_500_000],
            "mod": [0, 0],
            "sql": [0, 0],
            "vol": [18, 12],
        }

        def _set_vfo(c):
            b = c.regs[3] & 1
            radio["freq"][b] = c.regs[1]
            events.append(("set_vfo", b, c.regs[1]))

        def _set_mod(c):
            b = c.regs[2] & 1
            radio["mod"][b] = c.regs[1] & 0xFF
            events.append(("set_mod", b, c.regs[1] & 0xFF))

        def _switch_op(c):
            b = radio["band"]
            radio["opmode"][b] = 1 if c.regs[1] == 0 else (2 if c.regs[1] == 1 else 0)
            events.append(("switch_op", b, c.regs[1]))

        stubs = {
            VA_GET_ACTIVE_BAND: lambda c: c.regs.__setitem__(1, radio["band"]),
            VA_GET_BAND_OPMODE: lambda c: c.regs.__setitem__(1, radio["opmode"][c.regs[1] & 1]),
            VA_GET_BAND_FREQ: lambda c: c.regs.__setitem__(1, radio["freq"][c.regs[1] & 1]),
            VA_GET_BAND_MODE: lambda c: c.regs.__setitem__(1, radio["mod"][c.regs[1] & 1]),
            VA_IS_SQUELCH_OPEN: lambda c: c.regs.__setitem__(1, radio["sql"][c.regs[1] & 1]),
            VA_GET_LIVE_VOL: lambda c: c.regs.__setitem__(1, radio["vol"][c.regs[1] & 1]),
            VA_IS_SCANNING: lambda c: c.regs.__setitem__(1, 0),
            VA_FREQ_IN_BAND_CHK: lambda c: c.regs.__setitem__(1, 0),
            VA_SCOPE_HW_GATE: lambda c: c.regs.__setitem__(1, 1 if ((c.regs[1] & 1) == 1 and (c.regs[2] & 0xFF) in (2, 3, 4)) else 0),
            VA_SWITCH_OPMODE: _switch_op,
            VA_SET_VFO_FREQ: _set_vfo,
            VA_COMMIT_VFO_FREQ: lambda c: events.append(("commit_vfo", c.regs[2] & 1, c.regs[1])),
            VA_SET_MOD_MODE: _set_mod,
            VA_APPLY_RF_TUNE: lambda c: events.append(("apply_rf", c.regs[1] & 1)),
            VA_FMT_FREQ_HZ: _stock_fmt_freq_hz,
            VA_DRAW_FREQ_DIGITS: lambda c: events.append((
                "freq_digits",
                "".join(chr(b + 0x30) if b <= 9 else chr(b) for b in c.mem.read_bytes(c.regs[1], c.regs[2])).encode(),
            )),
            VA_DRAW_TEXT: lambda c: events.append(("text", c.mem.read_bytes(c.regs[1], c.regs[2]))),
            VA_DIRTY_RECT_MARK: lambda c: None,
            VA_REQ_REDRAW: lambda c: events.append(("redraw",)),
            VA_MM_NAV_SOUND: lambda c: None,
            VA_SET_MR_GRP: lambda c: events.append(("FORBIDDEN_SET_MR_GRP", c.regs[1])),
            VA_SET_MR_CH: lambda c: events.append(("FORBIDDEN_SET_MR_CH", c.regs[1])),
            VA_APPLY_MR_TUNE: lambda c: events.append(("apply_mr", c.regs[1])),
        }
        cpu, mem = self._new_cpu(hooks=stubs)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})

        # Populate synthetic user MR/DR/Group-Link/settings RAM and snapshot for byte-identical check!
        user_ranges = [
            (VA_SETTINGS_BASE, 64),
            (0x0004B524 + 0x2F0, 128),
            (VA_RAM_GROUP_LINK_BASE, 26),
        ]
        for base_addr, length in user_ranges:
            for i in range(length):
                mem.write_u8(base_addr + i, ((base_addr + i * 7) ^ 0x5A) & 0xFF)
        user_before = {a: mem.read_bytes(a, n) for a, n in user_ranges}

        # 1) Validate embedded compiled RU+MOW+MOS pack (154 records, 2,855 B) in native RXv2 CPU!
        pk_info = self.audit["resource_budget"]["frequency_packs"]
        self.assertEqual(pk_info["pack_record_count"], 154)
        self.assertEqual(pk_info["pack_blob_bytes"], 2855)
        blob_va = int(pk_info["pack_blob_va"], 16)
        blob_len = pk_info["pack_blob_bytes"]
        res_ok = cpu.call(self.syms["fn_b7_pack_validate"], args=(blob_va, blob_len), max_steps=1_500_000)
        self.assertEqual(res_ok.returned_r1, 1)

        # 2) Corrupt/truncated/unsafe pack rejection tests (CRC flip, truncation, bad flags, missing RX_ONLY)
        orig_blob = bytearray(mem.read_bytes(blob_va, blob_len))
        scratch_va = 0x00072000
        mem.map_data(scratch_va, bytes(orig_blob[:-5]))
        self.assertEqual(
            cpu.call(self.syms["fn_b7_pack_validate"], args=(scratch_va, len(orig_blob) - 5), max_steps=1_500_000).returned_r1,
            0,
        )
        bad_crc = bytearray(orig_blob)
        bad_crc[-1] ^= 0xFF
        mem.map_data(scratch_va, bytes(bad_crc))
        self.assertEqual(
            cpu.call(self.syms["fn_b7_pack_validate"], args=(scratch_va, len(bad_crc)), max_steps=1_500_000).returned_r1,
            0,
        )
        bad_flags = bytearray(orig_blob)
        bad_flags[12 + 8] &= ~0x01
        bad_flags[-4:] = struct.pack(">I", zlib.crc32(bad_flags[:-4]) & 0xFFFFFFFF)
        mem.map_data(scratch_va, bytes(bad_flags))
        self.assertEqual(
            cpu.call(self.syms["fn_b7_pack_validate"], args=(scratch_va, len(bad_flags)), max_steps=1_500_000).returned_r1,
            0,
        )

        # 3) Open Frequency Packs directly via Main Menu slot 11 (MOD_PACKS_LEAF_ID) -> Stage 0 Region & Group counts!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 0)
        cpu.regs[14] = MOD_PACKS_LEAF_ID
        cpu.call(self.syms["fn_mm_ent"], stop_at={VA_MM_ENT_EPILOGUE}, max_steps=1_500_000)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), SUB_PAGE_FREQ_PACKS)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_DIRECT_APP), 1)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_PK_VALID), 1)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_PK_REG), 1)

        self.assertEqual(cpu.call(self.syms["fn_b7_pack_count"], args=(0, 0), max_steps=300_000).returned_r1, 131)
        mem.write_u8(MOD_COORD_BASE + COORD_OFF_PK_REG, 7)
        self.assertEqual(cpu.call(self.syms["fn_b7_pack_count"], args=(0, 0), max_steps=300_000).returned_r1, 154)
        self.assertEqual(cpu.call(self.syms["fn_b7_pack_count"], args=(0, 5), max_steps=300_000).returned_r1, 13)
        self.assertEqual(cpu.call(self.syms["fn_b7_pack_count"], args=(0, 3), max_steps=300_000).returned_r1, 16)
        self.assertEqual(cpu.call(self.syms["fn_b7_pack_count"], args=(0, 1), max_steps=300_000).returned_r1, 69)
        self.assertEqual(cpu.call(self.syms["fn_b7_pack_count"], args=(0, 2), max_steps=300_000).returned_r1, 8)
        self.assertEqual(cpu.call(self.syms["fn_b7_pack_count"], args=(1, 5), max_steps=300_000).returned_r1, 0)
        self.assertEqual(cpu.call(self.syms["fn_b7_pack_count"], args=(1, 3), max_steps=300_000).returned_r1, 0)
        self.assertEqual(cpu.call(self.syms["fn_b7_pack_count"], args=(1, 0), max_steps=300_000).returned_r1, 125)

        def _call_back(ms=300_000):
            cpu._push32(cpu._sentinel_lr)
            cpu.regs[0] -= 12
            return cpu.call(self.syms["fn_mm_back"], max_steps=ms)

        # 4) Band B Airband -> explains "Band A only (MAIN B)", NEVER tunes or switches MAIN!
        radio["band"] = 1
        mem.write_u8(MOD_COORD_BASE + COORD_OFF_PK_SEL, 7)  # row 7 -> grp 5 (Airband; row 1 is Load to MR)
        events.clear()
        cpu.call(self.syms["fn_mm_ent"], stop_at={VA_MM_ENT_EPILOGUE}, max_steps=300_000)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_PK_STAGE), 1)
        self.assertEqual(radio["freq"][1], 433_500_000)  # untouched!
        cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900_000, stop_at={VA_DRAW_MM_EPILOGUE})
        self.assertEqual(radio["band"], 1)
        self.assertIn(("text", b"Band A only (MAIN B)"), events)
        _call_back()

        # 5) Band A LPD433 (row 3 -> grp 1): ENT immediately live-tunes LPD CH 01 (433.075 MHz, FM) & saves orig 145.500!
        radio["band"] = 0
        radio["freq"][0] = 145_500_000
        radio["mod"][0] = 0
        mem.write_u8(MOD_COORD_BASE + COORD_OFF_PK_SEL, 3)  # row 3 -> grp 1 (LPD433)
        events.clear()
        cpu.call(self.syms["fn_mm_ent"], stop_at={VA_MM_ENT_EPILOGUE}, max_steps=500_000)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_PK_STAGE), 1)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_PK_LIVE), 1)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_PK_SAVED), 1)
        self.assertEqual(radio["freq"][0], 433_075_000)

        # Fast DIAL CW/CCW channel surfing immediately retunes!
        cpu.call(VA_MM_DIAL_HOOK, args=(3,), stop_at={VA_MM_DIAL_HOOK + 4}, max_steps=500_000)  # CW -> CH 02 (433.100)
        self.assertEqual(mem.read_u16_be(MOD_COORD_BASE + COORD_OFF_PK_IDX), 1)
        self.assertEqual(radio["freq"][0], 433_100_000)
        cpu.call(VA_MM_DIAL_HOOK, args=(2,), stop_at={VA_MM_DIAL_HOOK + 4}, max_steps=500_000)  # CCW -> CH 01 (433.075)
        self.assertEqual(radio["freq"][0], 433_075_000)
        cpu.call(VA_MM_DIAL_HOOK, args=(2,), stop_at={VA_MM_DIAL_HOOK + 4}, max_steps=500_000)  # CCW wrap -> CH 69 (434.775)
        self.assertEqual(mem.read_u16_be(MOD_COORD_BASE + COORD_OFF_PK_IDX), 68)
        self.assertEqual(radio["freq"][0], 434_775_000)

        # Fast LEFT/RIGHT group jump: RIGHT from LPD (grp 1) -> PMR446 (grp 2, 446.00625 MHz, FM-N=1)!
        cpu.call(self.syms["fn_mm_nav"], args=(3,), max_steps=500_000)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_PK_GRP), 2)
        self.assertEqual(mem.read_u16_be(MOD_COORD_BASE + COORD_OFF_PK_IDX), 0)
        self.assertEqual(radio["freq"][0], 446_006_250)
        self.assertEqual(radio["mod"][0], 1)  # FM-N!

        # 6) Hands-Free Pack Group Scan ([ENT] toggles PK_LIVE=2): unified 4 Hz tick steps when SQL closed, pauses on RX!
        cpu.call(self.syms["fn_mm_ent"], stop_at={VA_MM_ENT_EPILOGUE}, max_steps=300_000)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_PK_LIVE), 2)
        hw = mem.read_u8(VA_RAM_HW_TICK_BYTE)
        hw = (hw + 25) & 0xFF
        mem.write_u8(VA_RAM_HW_TICK_BYTE, hw)
        cpu.call(VA_UI_PUMP_HOOK, stop_at={VA_UI_PUMP_HOOK + 4}, max_steps=500_000)
        self.assertEqual(mem.read_u16_be(MOD_COORD_BASE + COORD_OFF_PK_IDX), 1)
        self.assertEqual(radio["freq"][0], 446_018_750)
        # Signal opens squelch -> next 4 Hz tick PAUSES scan on CH 2 & renders RX SIG! + live VOL!
        radio["sql"][0] = 1
        mem.write_u8(VA_RAM_LIVE_SMETER_BASE, 10)
        hw = (hw + 25) & 0xFF
        mem.write_u8(VA_RAM_HW_TICK_BYTE, hw)
        cpu.call(VA_UI_PUMP_HOOK, stop_at={VA_UI_PUMP_HOOK + 4}, max_steps=500_000)
        self.assertEqual(mem.read_u16_be(MOD_COORD_BASE + COORD_OFF_PK_IDX), 1)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_PK_SCAN_HOLD), 1)
        events.clear()
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
        cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900_000, stop_at={VA_DRAW_MM_EPILOGUE})
        self.assertIn(("text", b"RX SIG!"), events)
        self.assertIn(("text", b"VOL 18"), events)
        self.assertIn(("freq_digits", b"446.0187"), events)

        # 7) CLR from Stage 1 stops Pack Scan AND cleanly restores original 145.500 MHz FM VFO!
        _call_back(500_000)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_PK_STAGE), 0)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_PK_LIVE), 0)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_PK_SAVED), 0)
        self.assertEqual(radio["freq"][0], 145_500_000)
        self.assertEqual(radio["mod"][0], 0)
        _call_back()
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_REDRAW_MM), 1)

        # 8) HARD INVARIANT: ZERO MR writes AND 100% byte-identical user memories & settings!
        forbidden = [e for e in events if str(e[0]).startswith("FORBIDDEN_")]
        self.assertEqual(forbidden, [])
        for a, n in user_ranges:
            self.assertEqual(mem.read_bytes(a, n), user_before[a], f"User RAM mutated at 0x{a:08X}!")

    def test_beta80_monitor_dual_vfo_and_rx_diagnostics_live_tick_and_safemode(self):
        """Beta 8.0 (#68): UX-10 Dual-VFO Monitor, UX-11 Read-Only RX Diagnostics (GPS/SQL/BAT), 4 Hz 0-px idle tick & Safe Mode."""
        events: list[tuple] = []
        radio = {
            "band": 0,
            "opmode": [1, 2],
            "freq": [145_500_000, 439_200_000],
            "mod": [0, 5],
            "sql": [1, 0],
            "scan": [0, 0],
            "vol": [22, 14],
            "rec": 0,
            "sd_err": 0,
        }
        stubs = {
            VA_GET_ACTIVE_BAND: lambda c: c.regs.__setitem__(1, radio["band"]),
            VA_GET_BAND_OPMODE: lambda c: c.regs.__setitem__(1, radio["opmode"][c.regs[1] & 1]),
            VA_GET_BAND_FREQ: lambda c: c.regs.__setitem__(1, radio["freq"][c.regs[1] & 1]),
            VA_GET_BAND_MODE: lambda c: c.regs.__setitem__(1, radio["mod"][c.regs[1] & 1]),
            VA_IS_SQUELCH_OPEN: lambda c: c.regs.__setitem__(1, radio["sql"][c.regs[1] & 1]),
            VA_IS_SCANNING: lambda c: c.regs.__setitem__(1, radio["scan"][c.regs[1] & 1]),
            VA_GET_LIVE_VOL: lambda c: c.regs.__setitem__(1, radio["vol"][c.regs[1] & 1]),
            VA_IS_QSO_RECORDING: lambda c: c.regs.__setitem__(1, radio["rec"]),
            VA_VOICE_PLAY_CHECK: lambda c: c.regs.__setitem__(1, radio["sd_err"]),
            VA_GET_BATT_ADC: lambda c: c.regs.__setitem__(1, 800),
            VA_ADC_TO_DV: lambda c: c.regs.__setitem__(1, 80),
            VA_FMT_FREQ_HZ: _stock_fmt_freq_hz,
            VA_DRAW_TEXT: lambda c: events.append(("text", c.mem.read_bytes(c.regs[1], c.regs[2]))),
            VA_DIRTY_RECT_MARK: lambda c: None,
            VA_REQ_REDRAW: lambda c: events.append(("redraw",)),
            VA_MM_NAV_SOUND: lambda c: None,
        }
        cpu, mem = self._new_cpu(hooks=stubs)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})

        # 1) Open UX-10 Dual-VFO Monitor directly from Main Menu slot 13 (MOD_MON_LEAF_ID)!
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 0)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SM_A_PEAK, 9)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SM_B_PEAK, 6)
        mem.write_u16_be(MOD_RAM_BASE + MOD_OFF_SM_RX_HITS, 7)
        mem.write_u8(VA_RAM_LIVE_SMETER_BASE, 8)
        cpu.regs[14] = MOD_MON_LEAF_ID
        cpu.call(self.syms["fn_mm_ent"], stop_at={VA_MM_ENT_EPILOGUE}, max_steps=100_000)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), SUB_PAGE_MONITOR)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_DIRECT_APP), 1)

        events.clear()
        cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900_000, stop_at={VA_DRAW_MM_EPILOGUE})
        texts = [e[1] for e in events if e[0] == "text"]
        self.assertIn(b"Monitor A/B", texts)
        self.assertIn(b"VOL 22", texts)
        self.assertTrue(any(b"MAIN A  VFO FM" in t for t in texts))
        self.assertTrue(any(b"SUB  B  MR  DV" in t for t in texts))
        self.assertTrue(any(b"145.5000 MHz" in t for t in texts))
        self.assertTrue(any(b"439.2000 MHz" in t for t in texts))

        self.assertEqual(cpu.call(self.syms["fn_b8_live_tick"], args=(SUB_PAGE_MONITOR,), max_steps=50_000).returned_r1, 1)
        self.assertEqual(cpu.call(self.syms["fn_b8_live_tick"], args=(SUB_PAGE_MONITOR,), max_steps=50_000).returned_r1, 0)
        cpu.call(self.syms["fn_mm_ent"], stop_at={VA_MM_ENT_EPILOGUE}, max_steps=50_000)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SM_A_PEAK), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SM_B_PEAK), 0)
        cpu._push32(cpu._sentinel_lr)
        cpu.regs[0] -= 12
        cpu.call(self.syms["fn_mm_back"], max_steps=50_000)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_REDRAW_MM), 1)

        # 2) Open UX-11 Read-Only RX Diagnostics directly from Main Menu slot 16 (MOD_DIAG_LEAF_ID)!
        mem.write_u8(VA_RAM_GPS_SELECT, 1)
        mem.write_u8(VA_RAM_GPS_FIX_BYTE, 0xFF)
        cpu.regs[14] = MOD_DIAG_LEAF_ID
        cpu.call(self.syms["fn_mm_ent"], stop_at={VA_MM_ENT_EPILOGUE}, max_steps=100_000)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), SUB_PAGE_RX_DIAG)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_DIRECT_APP), 1)
        events.clear()
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
        cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900_000, stop_at={VA_DRAW_MM_EPILOGUE})
        dtexts = [e[1] for e in events if e[0] == "text"]
        self.assertIn(b"RX Diagnostics", dtexts)
        self.assertTrue(any(b"MAIN: A  OP:VFO  VOL:22" in t for t in dtexts))
        self.assertTrue(any(b"SQL A:OPEN B:CLSD SC:IDL" in t for t in dtexts))
        self.assertTrue(any(b"GPS: INT  FIX: SEARCH" in t for t in dtexts))
        self.assertTrue(any(b"SD: READY REC: IDLE" in t for t in dtexts))
        self.assertTrue(any(b"BAT: 8.0V B8.0  46 HOOKS" in t for t in dtexts))

        self.assertEqual(cpu.call(self.syms["fn_b8_live_tick"], args=(SUB_PAGE_RX_DIAG,), max_steps=50_000).returned_r1, 1)
        self.assertEqual(cpu.call(self.syms["fn_b8_live_tick"], args=(SUB_PAGE_RX_DIAG,), max_steps=50_000).returned_r1, 0)
        mem.write_u8(VA_RAM_GPS_FIX_BYTE, 0x01)
        self.assertEqual(cpu.call(self.syms["fn_b8_live_tick"], args=(SUB_PAGE_RX_DIAG,), max_steps=50_000).returned_r1, 1)
        events.clear()
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
        cpu.call(self.syms["fn_draw_stub_check"], args=(0,), max_steps=900_000, stop_at={VA_DRAW_MM_EPILOGUE})
        self.assertTrue(any(b"GPS: INT  FIX: FIXED" in e[1] for e in events if e[0] == "text"))

        cpu._push32(cpu._sentinel_lr)
        cpu.regs[0] -= 12
        cpu.call(self.syms["fn_mm_back"], max_steps=50_000)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 0)
        self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_REDRAW_MM), 1)

    def test_beta81_main_menu_18_items_direct_launch_and_clr_return(self):
        """Beta 8.1: All 8 custom Main Menu leaves (0x01F8..0x01FF) launch directly & [CLR] returns cleanly to Main Menu."""
        stubs = {
            VA_GET_ACTIVE_BAND: lambda c: c.regs.__setitem__(1, 0),
            VA_GET_BAND_OPMODE: lambda c: c.regs.__setitem__(1, 1),
            VA_GET_BAND_FREQ: lambda c: c.regs.__setitem__(1, 145_500_000),
            VA_GET_BAND_MEM_GRP: lambda c: c.regs.__setitem__(1, 0),
            VA_GET_BAND_MEM_CH: lambda c: c.regs.__setitem__(1, 0),
            VA_REQ_REDRAW: lambda c: None,
            VA_MM_NAV_SOUND: lambda c: None,
        }
        cpu, mem = self._new_cpu(hooks=stubs)
        cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})

        expected_direct = (
            (MOD_SCAN_LEAF_ID, 7, 1),
            (MOD_PACKS_LEAF_ID, SUB_PAGE_FREQ_PACKS, 1),
            (MOD_RFLOG_LEAF_ID, 8, 1),
            (MOD_MON_LEAF_ID, SUB_PAGE_MONITOR, 1),
            (MOD_CH_LEAF_ID, SUB_PAGE_CHANNEL_BROWSER, 1),
            (MOD_FREQ_LEAF_ID, SUB_PAGE_FREQ_EDITOR, 1),
            (MOD_DIAG_LEAF_ID, SUB_PAGE_RX_DIAG, 1),
            (MOD_LEAF_ID, 0, 0),
        )
        for leaf_id, exp_sub, exp_direct in expected_direct:
            mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 0)
            mem.write_u8(MOD_RAM_BASE + MOD_OFF_REDRAW_MM, 0)
            cpu.regs[14] = leaf_id
            res = cpu.call(self.syms["fn_mm_ent"], stop_at={VA_MM_ENT_EPILOGUE}, max_steps=1_500_000)
            self.assertEqual(res.pc, VA_MM_ENT_EPILOGUE)
            self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 2)
            self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE), exp_sub)
            self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_DIRECT_APP), exp_direct)
            # Pressing [CLR] returns straight to Main Menu (STUB_OPEN=0, REDRAW_MM=1)
            cpu._push32(cpu._sentinel_lr)
            cpu.regs[0] -= 12
            cpu.call(self.syms["fn_mm_back"], max_steps=100_000)
            self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN), 0)
            self.assertEqual(mem.read_u8(MOD_RAM_BASE + MOD_OFF_REDRAW_MM), 1)

    def test_beta81_mr_packs_preload_paced_import_safemode_nonempty_and_manual_idempotency(self):
        """Beta 8.1: Native stock MR Frequency Packs loader (paced 4 ch/tick, Safe Mode, non-empty guard, idempotent manual import)."""
        def _setup_mr_cpu(preload_on: bool):
            mr_slots: dict[tuple[int, int], dict] = {}
            mr_grp_names: dict[int, bytes] = {}
            sync_calls = [0]
            next_slot = [0]

            def _hook_write_new(c):
                grp, ch = c.regs[1] & 0xFF, c.regs[2] & 0xFF
                rec_bytes = c.mem.read_bytes(VA_RAM_MW_STAGING, 0x39)
                freq_hz = struct.unpack_from(">I", rec_bytes, 0x00)[0]
                mod_mode = rec_bytes[0x09]
                step_idx = rec_bytes[0x0A]
                name = rec_bytes[0x29:0x39]
                slot_id = next_slot[0]
                next_slot[0] += 1
                c.mem.write_u16_be(VA_RAM_MR_IDX_TABLE + grp * 200 + ch * 2, slot_id)
                c.mem.write_u16_be(VA_RAM_MR_FREE_HEAD, slot_id + 1 if slot_id + 1 < 1000 else 0xFFFF)
                mr_slots[(grp, ch)] = {
                    "freq": freq_hz, "mode": mod_mode, "step": step_idx, "name": name,
                    "cache_freq": None, "cache_mode": None,
                }

            def _hook_set_freq_cache(c):
                mr_slots[(c.regs[2] & 0xFF, c.regs[3] & 0xFF)]["cache_freq"] = c.regs[1]

            def _hook_set_mode_cache(c):
                mr_slots[(c.regs[2] & 0xFF, c.regs[3] & 0xFF)]["cache_mode"] = c.regs[1] & 0xFF

            def _hook_get_mr_freq(c):
                entry = mr_slots.get((c.regs[1] & 0xFF, c.regs[2] & 0xFF))
                c.regs[1] = entry["freq"] if entry else 0

            def _hook_set_grp_name(c):
                grp = c.regs[2] & 0xFF
                nm = c.mem.read_bytes(c.regs[1], 16)
                mr_grp_names[grp] = nm
                phys = c.mem.read_u8(VA_RAM_MR_GRP_ORDER + grp)
                for bi, bv in enumerate(nm):
                    c.mem.write_u8(VA_RAM_MR_GRP_NAME_BASE + phys * 0x13 + bi, bv)

            def _hook_sync_counts(c):
                sync_calls[0] += 1

            stubs = {
                VA_MR_WRITE_NEW: _hook_write_new,
                VA_MR_SET_FREQ_CACHE: _hook_set_freq_cache,
                VA_MR_SET_MODE_CACHE: _hook_set_mode_cache,
                VA_GET_MR_FREQ: _hook_get_mr_freq,
                VA_MR_SET_GRP_NAME: _hook_set_grp_name,
                VA_MR_SYNC_COUNTS: _hook_sync_counts,
                VA_REQ_REDRAW: lambda c: None,
                VA_MM_NAV_SOUND: lambda c: None,
            }
            cpu, mem = self._new_cpu(hooks=stubs)
            cpu.call(self.syms["fn_boot_init"], stop_at={VA_STOCK_PRE_RTOS_INIT})
            # Initialize stock MR RAM tables: all 11 groups empty (0xFFFF), free head=0, identity group order 0..10, blank names!
            mem.map_data(VA_RAM_MR_IDX_TABLE, b"\xFF\xFF" * (11 * 100))
            mem.write_u16_be(VA_RAM_MR_FREE_HEAD, 0)
            mem.write_u16_be(VA_RAM_MR_DISP_CACHE, 0x0001)
            mem.map_data(VA_RAM_MR_GRP_ORDER, bytes(range(16)))
            for g in range(11):
                mem.map_data(VA_RAM_MR_GRP_NAME_BASE + g * 0x13, b" " * 16 + b"\x00\x00\x00")
            # Patch the 1-byte build-time preload flag in mapped flash image for this test scenario
            flag_off = self.audit["resource_budget"]["frequency_packs"]["mr_preload_flag_offset"]
            flag_va = RX_FLASH_BASE + flag_off
            mem.write_u8(flag_va, 1 if preload_on else 0)
            return cpu, mem, mr_slots, mr_grp_names, sync_calls

        # Case 1: Default build (preload_packs_mr=False) -> 0 automatic writes; manual Row 1 import writes all 154 ch & is idempotent!
        cpu, mem, mr_slots, mr_grp_names, sync_calls = _setup_mr_cpu(preload_on=False)
        for _ in range(12):
            self.assertEqual(cpu.call(self.syms["fn_b8_mr_preload_tick"], max_steps=1_500_000).returned_r1, 0)
        self.assertEqual(len(mr_slots), 0)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_MR_IMP_ST), 0)

        # Trigger manual import via Freq Packs Stage 0 Row 1 ([ENT])
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_STUB_OPEN, 2)
        mem.write_u8(MOD_RAM_BASE + MOD_OFF_SUB_PAGE, SUB_PAGE_FREQ_PACKS)
        mem.write_u8(MOD_COORD_BASE + COORD_OFF_PK_STAGE, 0)
        mem.write_u8(MOD_COORD_BASE + COORD_OFF_PK_SEL, 1)  # Row 1: Load to MR (00..10)
        cpu.call(self.syms["fn_mm_ent"], stop_at={VA_MM_ENT_EPILOGUE}, max_steps=1_500_000)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_MR_IMP_ST), 1)
        # First tick writes exactly 4 channels (paced for zero UI freeze / WDT safety!)
        self.assertEqual(cpu.call(self.syms["fn_b8_mr_preload_tick"], max_steps=1_500_000).returned_r1, 0)
        self.assertEqual(len(mr_slots), 4)
        # Pump remaining ticks until done (154 / 4 = 39 ticks total)
        done_sig = 0
        for _ in range(45):
            if cpu.call(self.syms["fn_b8_mr_preload_tick"], max_steps=1_500_000).returned_r1 == 1:
                done_sig += 1
                break
        self.assertEqual(done_sig, 1)
        self.assertEqual(mem.read_u8(MOD_COORD_BASE + COORD_OFF_MR_IMP_ST), 2)
        self.assertEqual(len(mr_slots), 154)
        self.assertEqual(len(mr_grp_names), 11)
        self.assertEqual(mr_grp_names[0], b"LPD 433         ")
        self.assertEqual(mr_grp_names[1], b"PMR 446         ")
        self.assertEqual(mr_grp_names[7], b"HAM VHF         ")
        self.assertEqual(mr_grp_names[8], b"HAM UHF         ")
        self.assertEqual(sync_calls[0], 1)
        self.assertEqual(mem.read_u16_be(VA_RAM_MR_DISP_CACHE), 0xFFFF)
        # Verify exact LPD CH01 (grp 0, ch 0) & PMR CH01 (grp 1, ch 0) step/mode/cache!
        self.assertEqual(mr_slots[(0, 0)]["freq"], 433_075_000)
        self.assertEqual(mr_slots[(0, 0)]["mode"], 0)   # FM
        self.assertEqual(mr_slots[(0, 0)]["step"], 8)   # 25 kHz
        self.assertEqual(mr_slots[(0, 0)]["cache_freq"], 433_075_000)
        self.assertEqual(mr_slots[(1, 0)]["freq"], 446_006_250)
        self.assertEqual(mr_slots[(1, 0)]["mode"], 1)   # FM-N
        self.assertEqual(mr_slots[(1, 0)]["step"], 1)   # 6.25 kHz!

        # Re-running manual import MUST write 0 duplicates (100% idempotent)!
        cpu.call(self.syms["fn_b8_mr_start_manual_import"], max_steps=1_500_000)
        for _ in range(45):
            if cpu.call(self.syms["fn_b8_mr_preload_tick"], max_steps=1_500_000).returned_r1 == 1:
                break
        self.assertEqual(len(mr_slots), 154)

        # Case 2: Preload ON + empty MR -> waits 6 ticks (~1.5s), then imports all 154 channels & 11 group names!
        cpu2, mem2, mr2, grp2, sync2 = _setup_mr_cpu(preload_on=True)
        for _ in range(6):
            cpu2.call(self.syms["fn_b8_mr_preload_tick"], max_steps=1_500_000)
            self.assertEqual(len(mr2), 0)
        for _ in range(45):
            if cpu2.call(self.syms["fn_b8_mr_preload_tick"], max_steps=1_500_000).returned_r1 == 1:
                break
        self.assertEqual(mem2.read_u8(MOD_COORD_BASE + COORD_OFF_MR_IMP_ST), 2)
        self.assertEqual(len(mr2), 154)
        self.assertEqual(len(grp2), 11)
        self.assertEqual(sync2[0], 1)

        # Case 3: Preload ON + user already has 1 saved channel in group 00 -> MUST skip (ST=3) with 0 writes!
        cpu3, mem3, mr3, grp3, sync3 = _setup_mr_cpu(preload_on=True)
        mem3.write_u16_be(VA_RAM_MR_IDX_TABLE + 0, 0x0000)  # existing user channel in grp 00 ch 00!
        for _ in range(10):
            cpu3.call(self.syms["fn_b8_mr_preload_tick"], max_steps=1_500_000)
        self.assertEqual(mem3.read_u8(MOD_COORD_BASE + COORD_OFF_MR_IMP_ST), 3)
        self.assertEqual(len(mr3), 0)
        self.assertEqual(len(grp3), 0)
        self.assertEqual(sync3[0], 0)

        # Case 4: Safe Mode -> 0 automatic AND 0 manual writes!
        cpu4, mem4, mr4, grp4, sync4 = _setup_mr_cpu(preload_on=True)
        mem4.write_u8(MOD_RAM_BASE + MOD_OFF_SAFE_MODE, 1)
        for _ in range(10):
            cpu4.call(self.syms["fn_b8_mr_preload_tick"], max_steps=1_500_000)
        cpu4.call(self.syms["fn_b8_mr_start_manual_import"], max_steps=1_500_000)
        self.assertEqual(len(mr4), 0)
        self.assertEqual(mem4.read_u8(MOD_COORD_BASE + COORD_OFF_MR_IMP_ST), 0)

    def test_safety_gates_refuse_126_and_preserve_boot_block(self):
        with self.assertRaises(ValueError):
            build_beta4_native_overlay(self.orig_c1, self.orig_c1, self.font_path, release="1.26")
        self.assertEqual(self.patched_c1[0x1FE000:], self.orig_c1[0x1FE000:])


if __name__ == "__main__":
    unittest.main()
