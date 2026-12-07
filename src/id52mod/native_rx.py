"""Beta 5 Native Renesas RXv2 Big-Endian Assembler, Safe Mode, Essentials Submenu, S-Meter & FM Radio UI.

Strictly targets official original Icom ID-52A/E release 1.27 (non-RF, non-TX, non-calibration,
non-boot-block UI/system hooks only). Every hook site's exact stock bytes are verified before
patching; every assembled routine checks the Safe Mode flag at 0x0005F004 first so holding/pressing
[SQL] (key 0x01) at power-on bypasses all custom native code and runs 100% pure stock logic.
"""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
import json
from pathlib import Path
import struct

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

from .beta5_assets import (
    ESSENTIALS_LIST_ITEMS,
    MAIN_MENU_LIST_ITEMS,
    RGB565_FM_DAY_BAR_OFF,
    RGB565_FM_DAY_BAR_ON,
    RGB565_FM_DAY_CONSOLE,
    RGB565_FM_NEEDLE_HI,
    RGB565_FM_NEEDLE_RED,
    RGB565_FM_NIGHT_BAR_OFF,
    RGB565_FM_NIGHT_BAR_ON,
    RGB565_FM_NIGHT_CONSOLE,
    RGB565_HUB_SEL_DAY,
    RGB565_HUB_SEL_NIGHT,
    RGB565_LIST_BG_DAY,
    RGB565_LIST_BG_NIGHT,
    RGB565_LIST_DIV_DAY,
    RGB565_LIST_DIV_NIGHT,
    RGB565_LIST_FTR_DAY,
    RGB565_LIST_FTR_NIGHT,
    RGB565_LIST_HDR_DAY,
    RGB565_LIST_HDR_NIGHT,
    RGB565_LIST_SEL_DAY,
    RGB565_LIST_SEL_NIGHT,
    RGB565_LIST_TRK_DAY,
    RGB565_LIST_TRK_NIGHT,
    RGB565_SM_PEAK_DAY,
    RGB565_SM_PEAK_NIGHT,
    render_essentials_hub_and_pages,
    render_fm_radio_beta5_assets,
    render_list_icons_beta5,
)
from .container import digest
from .rx_toolkit import RX_FLASH_BASE, word_swap_rx_be, word_unswap_rx_be
from .ui_artwork import rgb565
from .ui_labels import encode_prefixed_ui_string


# ---------------------------------------------------------------------------
# Verified official 1.27 memory map (Ghidra 11.3.2 + _INITSCT proof)
# ---------------------------------------------------------------------------
NATIVE_FLASH_OFFSET = 0x1A0000
NATIVE_FLASH_LIMIT = 0x1F0000  # 320 KiB pure 0xFF window (32 KiB blocks), 56 KiB below boot block 0x1FE000
NATIVE_FLASH_VA = RX_FLASH_BASE + NATIVE_FLASH_OFFSET

# Static RAM control block in provably unreferenced internal SRAM (0x0005E800..0x0006FFFF):
# strictly above all _INITSCT / 0xfff7e75b / 0xfff7e77c BSS sections (end 0x0005E7E9)
# and strictly below flash staging buffer / RAM flasher (0x00070000..0x0007F000).
MOD_RAM_BASE = 0x0005F000
MOD_RAM_MAGIC = 0x49443532  # "ID52"
MOD_OFF_MAGIC = 0x00        # u32 BE
MOD_OFF_SAFE_MODE = 0x04    # u8: 0=normal, 1=Safe Mode (all hooks bypass to stock)
MOD_OFF_STUB_OPEN = 0x05    # u8: 0=Main Menu, 1=Stub drawn, 2=Stub open & needs draw
MOD_OFF_BOOT_WIN = 0x06     # u8: 1=armed during boot until first key press
MOD_OFF_BOOT_KEY = 0x07     # u8: diagnostic first key code observed at boot
MOD_OFF_FLAGS = 0x08        # u8: bit0=native hooks active
MOD_OFF_REDRAW_MM = 0x09    # u8: 1=force full Main Menu redraw on return from stub
MOD_OFF_SUB_PAGE = 0x0A     # u8: 0=Essentials List, 1=Battery, 2=S-Meter, 3=FM Radio, 4=Scope, 5=Profiles, 6=About
MOD_OFF_HUB_SEL = 0x0B      # u8: 0..8 selected item in 9-item Essentials List
MOD_OFF_OPT_SEL = 0x0C      # u8: 0..3 selected option row in active module/profile page
MOD_OFF_HUB_TOP = 0x0D      # u8: 0..3 scroll top of 9-item Essentials List (6 visible)
MOD_OFF_MM_TOP = 0x0E       # u8: 0..5 scroll top of 11-item Main Menu List (6 visible)
MOD_OFF_MM_DRAWN = 0x0F     # u8: last drawn Main Menu List signature (init 0xFF)
MOD_OFF_BATT_DV = 0x10      # u8: live factory-calibrated battery decivolts (82 = 8.2V)
MOD_OFF_BATT_MIN = 0x11     # u8: session minimum decivolts (init 0xFF)
MOD_OFF_BATT_MAX = 0x12     # u8: session maximum decivolts (init 0x00)
MOD_OFF_BATT_DRAWN = 0x13   # u8: last drawn status-bar decivolts (init 0xFE)
MOD_OFF_HUB_BATT_SIG = 0x14 # u8: last drawn Battery/S-Meter live signature (init 0xFE)
MOD_OFF_CFG_BATT_BAR = 0x15   # u8: Battery Pro status-bar voltage (1=ON, 0=OFF)
MOD_OFF_CFG_BATT_RATE = 0x16  # u8: Battery Pro refresh rate (0=Live, 1=10s, 2=1m)
MOD_OFF_BATT_TICK = 0x17      # u8: Battery Pro cadence tick counter
MOD_OFF_CFG_SMETER_EN = 0x18  # u8: S-Meter Pro peak-hold marker (1=ON, 0=OFF)
MOD_OFF_CFG_SMETER_DEC = 0x19 # u8: S-Meter Pro peak decay (0=1s, 1=3s, 2=Hold)
MOD_OFF_CFG_FM_UI = 0x1A      # u8: FM Radio Mode custom retro UI (1=ON, 0=OFF)
MOD_OFF_CFG_FM_BAND = 0x1B    # u8: FM Radio dial scale (0=88-108, 1=76-108)
MOD_OFF_CFG_SCOPE_DAY = 0x1C  # u8: Daylight light waterfall backdrop (1=ON, 0=OFF)
MOD_OFF_CFG_SCOPE_PILL = 0x1D # u8: Dual-Watch opaque edge-freq pills (1=ON, 0=OFF)
MOD_OFF_CFG_MM_LIST = 0x1E    # u8: Main Menu style (1=Scrollable List, 0=3x3 Grid)
MOD_OFF_CFG_QM_THEME = 0x1F   # u8: Show <<Theme: Day/Night>> in stock [QUICK] menu (1=ON, 0=OFF)
MOD_OFF_SM_A_CURR = 0x20      # u8: VFO A live S-meter segments (0..14)
MOD_OFF_SM_A_PEAK = 0x21      # u8: VFO A peak-hold segments (0..14)
MOD_OFF_SM_A_TMR = 0x22       # u8: VFO A peak-hold decay timer
MOD_OFF_SM_B_CURR = 0x24      # u8: VFO B live S-meter segments (0..14)
MOD_OFF_SM_B_PEAK = 0x25      # u8: VFO B peak-hold segments (0..14)
MOD_OFF_SM_B_TMR = 0x26       # u8: VFO B peak-hold decay timer
MOD_OFF_SM_LIVE_SIG = 0x28    # u16 BE: lossless 4x4-bit packed S-Meter live signature (init 0xFFFF)
MOD_OFF_PROFILE_IDX = 0x2A    # u8: active Radio Profile preset index (0..3)
MOD_OFF_SM_RX_PREV = 0x2B     # u8: previous RX carrier state for hit edge detection
MOD_OFF_SM_RX_HITS = 0x2C     # u16 BE: session RX hit counter (0..999)

# Verified 1.27 firmware addresses & constants
VA_BOOT_INIT_CALL = 0xFFE00457      # stock: BSR.A 0xFFEB73B0 (4 B)
VA_STOCK_PRE_RTOS_INIT = 0xFFEB73B0

VA_STATUS_BAR_HOOK = 0xFFF168C7     # stock: POPM R6-R8; BRA.W 0xFFF167C3 (5 B)
VA_STATUS_CLOCK_FN = 0xFFF167C3     # stock status-bar clock renderer
VA_GET_BATT_ADC = 0xFFEC793B        # get_live_battery_adc() -> R1 (Sub-CPU SPI 0x4B242..43)
VA_ADC_TO_DV = 0xFFEC8865           # adc_to_decivolts(R1=raw_adc) -> R1 (decivolts, 0xFF=HI V)
VA_GET_POWER_SRC = 0xFFEC8894       # get_power_source() -> R1 (0=battery, !=0 ext/USB)
VA_IS_CHARGING = 0xFFEC89E5         # is_charging() -> R1 (0 or 1)

VA_RAM_FM_FLAGS = 0x0003D92E        # 0x3BBD4+0x1D5A: bit2 (0x04) == 1 ONLY in FM Radio Mode!
VA_SMETER_CLEAR_HOOK = 0xFFF1B718   # stock: BSR.A 0xFFF11CB9 (4 B)
VA_SMETER_DRAW_HOOK = 0xFFF1B738    # stock: BSR.A 0xFFF11CFA (4 B)
VA_SMETER_DRAW_STOCK = 0xFFF11CFA   # stock 14-segment S-meter primitive

VA_KEY_BOOT_MATRIX_HOOK = 0xFFEAFD96  # stock: MOV.L #0x4BE28, R14 (6 B)
VA_RAM_KEY_MATRIX_VALID = 0x0004BE28  # bit 7 == 1 once key matrix initialized
VA_RAM_KEY_MATRIX_ROW0 = 0x0004BE1E   # bit 0 == 1 while physical [SQL] key is held
VA_KEY_DISPATCH_HOOK = 0xFFEB0051     # stock: MOV.L #0x4BD69, R6 (6 B)
VA_RAM_KEY_CODE = 0x0004BD69
KEY_CODE_SQL = 0x01                   # verified in 0xFFE034BA row0 bit0: physical side [SQL] button

VA_SCOPE_EDGE_LEFT_HOOK = 0xFFF0B718  # stock: MOV.B R10,0x4[SP]; MOV.W #0,0xc[SP] (6 B)
VA_SCOPE_EDGE_RIGHT_HOOK = 0xFFF0B770 # stock: MOV.B R10,0x4[SP]; MOV.W #0,0xc[SP] (6 B)

VA_FM_DRAW_HOOK = 0xFFF1CD23          # stock in 0xFFF1CC79 (Single-Band/FM Radio Mode): MOV.L 0x14[SP],R2; MOVU.W R2,R14; CMP #0,R14 (6 B)
VA_FM_DRAW_STOCK_CONT = 0xFFF1CD29    # stock: BEQ.S 0xFFF1CD31
VA_FM_DRAW_EPILOGUE = 0xFFF1CF3A      # stock: RTSD #0x3C, R6-R13
VA_FM_VOL_BAR = 0xFFF14A2F            # stock FM popup volume bar (reference only; 0xFFF14B34 stays 100% stock!)
VA_FM_ALT_BAR = 0xFFF14AC0            # stock FM secondary overlay (reference only)
VA_FMT_FREQ_HZ = 0xFFF2DB76           # format_freq_hz(freq_hz=R1, out_buf=R2)
VA_DRAW_FREQ_DIGITS = 0xFFF127B8      # draw_freq_digits(...)
VA_DRAW_TEXT = 0xFFF121D7             # draw_text(...)
VA_STR_MHZ = 0xFFE5A2C8               # stock "MHz" ASCII string
VA_RAM_SNAP_CURR = 0x00FF8000         # live display snapshot base
VA_RAM_SNAP_PREV = 0x00FF8A38         # previous display snapshot base

VA_WF_HOOK = 0xFFF0B8CB             # stock: CMP #0,R1 .. MOV.L #0x30,R1 (17 B)
VA_WF_RESUME = 0xFFF0B8DC           # stock: BNE.B 0xFFF0B8EB
VA_POS_TABLE = 0xFFE159A8
VA_RAM_THEME_BANK = 0x00FFA7C3      # 0=Daylight, 1=Night
VA_RAM_LANG = 0x00FF8003            # 0=English, 1=Russian (JP slot)
VA_RAM_SNAP_PREV_B1 = 0x00FF8A39    # prev snapshot byte 1 (XOR forces full redraw)
VA_FRAMEBUFFER = 0x0000B8DC         # 320x280 RGB565BE framebuffer (stride 640 B)

VA_MENU_LIST_TABLE = 0xFFE1FD38     # 12-byte menu list descriptors
VA_STOCK_MM_CHILDREN = 0xFFE02076   # 10 x 3-byte Main Menu children
VA_MM_CNT_HOOK = 0xFFE767B6         # stock: MOV.L #0xFFE1FD38,R2; MOVU.B [R2,R1],R12 (9 B)
VA_MM_PTR_HOOK = 0xFFE76A46         # stock: MUL #0xc,R1; ADD R2,R1; MOV.L 0x4[R1],R1 (6 B)
VA_MM_SAVE_HOOK = 0xFFE766A7        # stock: ADD R1,R2; MOV.L 0x4[R2],R1 (4 B)

VA_MM_SLOT_CNT_HOOK = 0xFFE7898F    # stock: MOV.L #0xa,R15; SUB #1,R1 (4 B)
VA_MM_LEAF_ICON_HOOK = 0xFFE789F4   # stock: MUL #0x14,R7; ADD R3,R7; ADD #0xc,R7 (7 B)
VA_LEAF_TABLE = 0xFFE20930

VA_MM_NAV_HOOK = 0xFFE9F713         # stock: PUSH.L R6; MOV.L R1,R6 (4 B)
VA_MM_NAV_STOCK_CONT = 0xFFE9F717
VA_MM_NAV_SOUND = 0xFFE7C95E
VA_MM_CURSOR_RAM = 0x00044300
VA_MM_TOP_RAM = 0x00044302
VA_MM_SAVE_SEL = 0xFFE77198
VA_REQ_REDRAW = 0xFFE89B03

VA_MM_CHK_HOOK = 0xFFE778A5         # stock: MOVU.B R1,R14; CMP #0,R14 (4 B)
VA_MM_CHK_STOCK_CONT = 0xFFE778A9
VA_MM_CHK_ENABLED = 0xFFE778E4      # MOV.L #0,R1; RTSD #8,R6-R7

VA_MM_ENT_HOOK = 0xFFE77992         # stock: MOV.L #0xFFE20930,R15 (6 B)
VA_MM_ENT_STOCK_CONT = 0xFFE77998
VA_MM_ENT_EPILOGUE = 0xFFE779A1     # RTSD #4,R6-R6

VA_SCREEN_POP_HOOK = 0xFFEC6A87     # stock: MOV.L #0x3BBD4,R6 (6 B)
VA_SCREEN_POP_CONT = 0xFFEC6A8D
VA_SETTINGS_BASE = 0x0003BBD4

VA_CLOSE_MENUS_HOOK = 0xFFEC6C30    # stock: MOV.L #0x3BBD4,R6 (6 B)

VA_DRAW_MM_STUB_HOOK = 0xFFF2E0A0   # stock: MOV.L #0xFFE159A8,R13 (6 B)
VA_DRAW_MM_STOCK_CONT = 0xFFF2E0A6
VA_DRAW_MM_EPILOGUE = 0xFFF2E1C2    # RTSD #0x34,R6-R13

VA_DRAW_MM_TILE_HOOK = 0xFFF2E162   # stock: MOV.L [R6],R15; MOV.B R14,R7; MOV.L [SP],R2 (6 B)
VA_DRAW_MM_TILE_CONT = 0xFFF2E168
VA_DRAW_MM_TILE_NEXT = 0xFFF2E1B9

VA_FILL_RECT_THEME = 0xFFF11CB9     # fill_rect_theme_word(word_idx=R1, rect_ptr=R2)
VA_DIRTY_RECT_MARK = 0xFFF2D8A4     # mark_dirty_rect(rect_ptr=R1)
VA_BLIT_RGB565 = 0xFFF1023D         # blit_rgb565(h=R1, w=R2, xy_ptr=R3, rgb565_ptr=R4)

MOD_LEAF_ID = 0x01FF
MOD_ICON_ID = 0x0B  # 11
MOD_QM_THEME_ID = 0x01FE

# Verified 1.27 Language, Channel-Name Editor & Quick Menu addresses
VA_RAM_DISP_LANG = 0x0003D683       # Display Language (0=EN, 1=RU/JP slot)
VA_RAM_SYS_LANG = 0x0003D684        # System Language (0=EN, 1=RU/JP slot)
VA_RAM_BG_COLOR = 0x0003D686        # Background Color (0=Black/Night, 1=White/Daylight)

VA_LANG_HIDE_HOOK = 0xFFE7606D      # stock: CMP #0xd1,R14; BNE.W 0xffe75fc2 (6 B)
VA_LANG_HIDE_NOT_D1 = 0xFFE75FC2
VA_LANG_HIDE_CONT = 0xFFE76073
VA_LANG_HIDE_RET = 0xFFE760A1

VA_LANG_EFF_HOOK = 0xFFE7738A       # stock: MOV.L #0x3BBD4,R14 (6 B)
VA_LANG_EFF_CONT = 0xFFE77390

VA_EDITOR_LANG_HOOK = 0xFFEA36CA    # stock: BSR.A 0xFFE77343 (4 B)
VA_GET_SYS_LANG = 0xFFE77343

VA_QM1_VIS_HOOK = 0xFFE945E5        # stock: PUSHM R6-R12; MOV.L R1,R6 (4 B)
VA_QM1_VIS_CONT = 0xFFE945E9
VA_QM2_VIS_HOOK = 0xFFE947A8        # stock: PUSHM R6-R7; MOV.L #0xFFE09572,R14 (8 B)
VA_QM2_VIS_CONT = 0xFFE947B0
VA_QM_EXEC_HOOK = 0xFFE92BD3        # stock: MOV.L R7,R1; MUL #0x3C,R1; ADD R6,R1 (7 B)
VA_QM_EXEC_CONT = 0xFFE92BDA
VA_QM_EXEC_DONE = 0xFFE92BFA
VA_QM_CLOSE = 0xFFE92487
VA_QM_DRAW_HOOK = 0xFFF2A0D3        # stock: MOVU.B 0x3[R8],R2; MUL #0x3C,R14; ADD R14,R1 (8 B)
VA_QM_DRAW_CONT = 0xFFF2A0DB
VA_QM_DRAW_DEREF = 0xFFF2A0E4

# Verified 1.27 code-immediate Japanese strings in MR/MW Memory Write & Memory Group screens
# Every entry is strictly inside the lang==1 (Japanese) branch: MOV.L #stock_va, R<reg> (FB <reg>2 <imm32>)
MR_MW_CODE_JP_SITES: tuple[tuple[int, int, int, str], ...] = (
    (0xFFE79760, 2, 0xFFE533D6, "(Без группы)"),
    (0xFFE7AC59, 2, 0xFFE533D6, "(Без группы)"),
    (0xFFE7ED75, 2, 0xFFE533D6, "(Без группы)"),
    (0xFFE7AC2D, 2, 0xFFE533F0, "Память"),
    (0xFFE7AC7E, 7, 0xFFE533FF, "Группа"),
    (0xFFE7AD91, 14, 0xFFE53414, "Куда"),
    (0xFFE7C928, 14, 0xFFE53414, "Куда"),
    (0xFFE7B09C, 2, 0xFFE53427, "-- Без имени --"),
    (0xFFE7BFEE, 2, 0xFFE53457, "Последн.(MAIN)"),
    (0xFFE7BFCD, 2, 0xFFE53462, "Последний"),
    (0xFFE7C825, 8, 0xFFE53499, "Радио-группа"),
    (0xFFE7ED1A, 2, 0xFFE534B0, "Прием"),
    (0xFFE7ED54, 2, 0xFFE534C2, "Вся память"),
    (0xFFEA2818, 11, 0xFFE53EC5, "Все"),
    (0xFFEA2937, 4, 0xFFE53ED7, "<<В конец>>"),
    (0xFFEA2BEB, 11, 0xFFE53ED7, "<<В конец>>"),
    (0xFFEA2E71, 1, 0xFFE53F36, "Список групп"),
)


# ---------------------------------------------------------------------------
# Deterministic Renesas RXv2 Big-Endian Assembler (logical fetch byte order)
# ---------------------------------------------------------------------------
class RxAsm:
    """Minimal, exact Renesas RXv2 instruction encoder verified against stock 1.27 opcodes."""

    def __init__(self, base_va: int):
        self.base_va = base_va
        self.buf = bytearray()
        self.labels: dict[str, int] = {}
        self.fixups: list[tuple[int, str, str | int]] = []

    @property
    def pc(self) -> int:
        return self.base_va + len(self.buf)

    def label(self, name: str) -> None:
        if name in self.labels:
            raise ValueError(f"Duplicate label: {name}")
        self.labels[name] = self.pc

    def align(self, boundary: int = 4, fill: int = 0x03) -> None:
        while (self.pc % boundary) != 0:
            self.buf.append(fill)

    def emit(self, *vals: int) -> None:
        for v in vals:
            self.buf.append(v & 0xFF)

    def emit_bytes(self, data: bytes) -> None:
        self.buf.extend(data)

    def nop(self, count: int = 1) -> None:
        for _ in range(count):
            self.emit(0x03)

    def rts(self) -> None:
        self.emit(0x02)

    def rtsd(self, imm8: int, reg_lo: int, reg_hi: int) -> None:
        if imm8 % 4 != 0 or not 0 <= imm8 <= 1020:
            raise ValueError(f"Invalid RTSD imm8: {imm8}")
        self.emit(0x3F, ((reg_lo & 0xF) << 4) | (reg_hi & 0xF), imm8 >> 2)

    def push_l(self, rd: int) -> None:
        self.emit(0x7E, 0xA0 | (rd & 0xF))

    def pushm(self, reg_lo: int, reg_hi: int) -> None:
        self.emit(0x6E, ((reg_lo & 0xF) << 4) | (reg_hi & 0xF))

    def popm(self, reg_lo: int, reg_hi: int) -> None:
        self.emit(0x6F, ((reg_lo & 0xF) << 4) | (reg_hi & 0xF))

    def mov_l_imm(self, imm: int, rd: int) -> None:
        rd &= 0xF
        if 0 <= imm <= 15:
            self.emit(0x66, (imm << 4) | rd)
        elif -128 <= imm <= 127:
            self.emit(0x75, 0x40 | rd, imm & 0xFF)
        elif -32768 <= imm <= 32767:
            self.emit(0xFB, (rd << 4) | 0xA, imm & 0xFF, (imm >> 8) & 0xFF)
        else:
            self.emit(0xFB, (rd << 4) | 0x2)
            self.buf.extend(struct.pack("<I", imm & 0xFFFFFFFF))

    def mov_l_sym(self, sym: str, rd: int) -> None:
        self.emit(0xFB, ((rd & 0xF) << 4) | 0x2)
        self.fixups.append((len(self.buf), "imm32", sym))
        self.buf.extend(b"\x00\x00\x00\x00")

    def mov_l_reg(self, rs: int, rd: int) -> None:
        self.emit(0xEF, ((rs & 0xF) << 4) | (rd & 0xF))

    def mov_b_reg(self, rs: int, rd: int) -> None:
        self.emit(0xCF, ((rs & 0xF) << 4) | (rd & 0xF))

    def movu_b_reg(self, rs: int, rd: int) -> None:
        self.emit(0x5B, ((rs & 0xF) << 4) | (rd & 0xF))

    def movu_w_reg(self, rs: int, rd: int) -> None:
        self.emit(0x5F, ((rs & 0xF) << 4) | (rd & 0xF))

    def movu_b_ind(self, rs: int, rd: int, disp: int = 0) -> None:
        if disp == 0:
            self.emit(0x58, ((rs & 0xF) << 4) | (rd & 0xF))
        elif 0 < disp <= 255:
            self.emit(0x59, ((rs & 0xF) << 4) | (rd & 0xF), disp)
        elif 256 <= disp <= 65535:
            self.emit(0x5A, ((rs & 0xF) << 4) | (rd & 0xF), disp & 0xFF, (disp >> 8) & 0xFF)
        else:
            raise ValueError(f"Unsupported MOVU.B disp: {disp}")

    def movu_w_ind(self, rs: int, rd: int, disp: int = 0) -> None:
        if disp == 0:
            self.emit(0x5C, ((rs & 0xF) << 4) | (rd & 0xF))
        elif 0 < disp <= 510 and disp % 2 == 0:
            self.emit(0x5D, ((rs & 0xF) << 4) | (rd & 0xF), disp >> 1)
        else:
            raise ValueError(f"Unsupported MOVU.W disp: {disp}")

    def mov_w_ind(self, rs: int, rd: int) -> None:
        self.emit(0xDC, ((rs & 0xF) << 4) | (rd & 0xF))

    def mov_l_ind(self, rs: int, rd: int, disp: int = 0) -> None:
        if disp == 0:
            self.emit(0xEC, ((rs & 0xF) << 4) | (rd & 0xF))
        elif 0 < disp <= 1020 and disp % 4 == 0:
            self.emit(0xED, ((rs & 0xF) << 4) | (rd & 0xF), disp >> 2)
        elif 1024 <= disp <= 262140 and disp % 4 == 0:
            sc = disp >> 2
            self.emit(0xEE, ((rs & 0xF) << 4) | (rd & 0xF), sc & 0xFF, (sc >> 8) & 0xFF)
        else:
            raise ValueError(f"Unsupported MOV.L load disp: {disp}")

    def mov_b_store(self, rs: int, rd: int, disp: int = 0) -> None:
        if disp == 0:
            self.emit(0xC3, ((rd & 0xF) << 4) | (rs & 0xF))
        elif 0 < disp <= 255:
            self.emit(0xC7, ((rd & 0xF) << 4) | (rs & 0xF), disp)
        else:
            raise ValueError(f"Unsupported MOV.B store disp: {disp}")

    def mov_b_store_imm(self, imm8: int, rd: int) -> None:
        self.emit(0xF8, ((rd & 0xF) << 4) | 0x4, imm8 & 0xFF)

    def mov_w_store(self, rs: int, rd: int, disp: int = 0) -> None:
        if disp == 0:
            self.emit(0xD3, ((rd & 0xF) << 4) | (rs & 0xF))
        elif 0 < disp <= 510 and disp % 2 == 0:
            self.emit(0xD7, ((rd & 0xF) << 4) | (rs & 0xF), disp >> 1)
        else:
            raise ValueError(f"Unsupported MOV.W store disp: {disp}")

    def mov_w_store_imm(self, imm8: int, rd: int) -> None:
        self.emit(0xF8, ((rd & 0xF) << 4) | 0x5, imm8 & 0xFF)

    def mov_l_store(self, rs: int, rd: int, disp: int = 0) -> None:
        if disp == 0:
            self.emit(0xE3, ((rd & 0xF) << 4) | (rs & 0xF))
        elif 0 < disp <= 1020 and disp % 4 == 0:
            self.emit(0xE7, ((rd & 0xF) << 4) | (rs & 0xF), disp >> 2)
        else:
            raise ValueError(f"Unsupported MOV.L store disp: {disp}")

    def movu_b_indexed(self, ri: int, rb: int, rd: int) -> None:
        # MOVU.B [Ri, Rb], Rd (reads byte at Rb + Ri)
        self.emit(0xFE, 0xC0 | (ri & 0xF), ((rb & 0xF) << 4) | (rd & 0xF))

    def mov_l_indexed(self, ri: int, rb: int, rd: int) -> None:
        # MOV.L [Ri, Rb], Rd (reads u32 BE at Rb + Ri * 4)
        self.emit(0xFE, 0x60 | (ri & 0xF), ((rb & 0xF) << 4) | (rd & 0xF))

    def add_reg(self, rs: int, rd: int) -> None:
        self.emit(0x4B, ((rs & 0xF) << 4) | (rd & 0xF))

    def add_imm(self, imm4: int, rd: int) -> None:
        if not 0 <= imm4 <= 15:
            raise ValueError(f"ADD #imm4 out of range: {imm4}")
        self.emit(0x62, (imm4 << 4) | (rd & 0xF))

    def add_simm8(self, simm8: int, rs: int, rd: int) -> None:
        if not -128 <= simm8 <= 127:
            raise ValueError(f"ADD #simm8 out of range: {simm8}")
        self.emit(0x71, ((rs & 0xF) << 4) | (rd & 0xF), simm8 & 0xFF)

    def sub_reg(self, rs: int, rd: int) -> None:
        self.emit(0x43, ((rs & 0xF) << 4) | (rd & 0xF))

    def sub_imm(self, imm4: int, rd: int) -> None:
        if not 0 <= imm4 <= 15:
            raise ValueError(f"SUB #imm4 out of range: {imm4}")
        self.emit(0x60, (imm4 << 4) | (rd & 0xF))

    def and_imm(self, imm: int, rd: int) -> None:
        rd &= 0xF
        if 0 <= imm <= 15:
            self.emit(0x64, (imm << 4) | rd)
        elif 0 <= imm <= 65535:
            self.emit(0x76, 0x20 | rd, imm & 0xFF, (imm >> 8) & 0xFF)
        else:
            raise ValueError(f"AND #imm out of range: {imm}")

    def mul_imm(self, imm: int, rd: int) -> None:
        rd &= 0xF
        if 0 <= imm <= 15:
            self.emit(0x63, (imm << 4) | rd)
        elif -128 <= imm <= 127:
            self.emit(0x75, 0x10 | rd, imm & 0xFF)
        else:
            raise ValueError(f"MUL #imm out of range: {imm}")

    def divu_imm(self, imm: int, rd: int) -> None:
        # Verified against stock 1.27 0xFFEC8872 (DIVU #0x0a,R1 = fd 74 91 0a)
        # and 0xFFF2DB7D (DIVU #0x64,R14 = fd 74 9e 64).
        if not 1 <= imm <= 127:
            raise ValueError(f"DIVU #imm8 out of range: {imm}")
        self.emit(0xFD, 0x74, 0x90 | (rd & 0xF), imm & 0xFF)

    def divu_imm24(self, imm: int, rd: int) -> None:
        # Verified against stock 1.27 0xFFEC886A (DIVU #0x8bdd0,R1 = fd 7c 91 d0 bd 08)
        # and 0xFFF2DBA8 (DIVU #0xf4240,R1 = fd 7c 91 40 42 0f).
        if not 1 <= imm <= 0x7FFFFF:
            raise ValueError(f"DIVU #imm24 out of range: {imm}")
        self.emit(0xFD, 0x7C, 0x90 | (rd & 0xF), imm & 0xFF, (imm >> 8) & 0xFF, (imm >> 16) & 0xFF)

    def shll_imm(self, count: int, rd: int) -> None:
        if not 0 <= count <= 15:
            raise ValueError(f"SHLL #imm out of range: {count}")
        self.emit(0x6C, (count << 4) | (rd & 0xF))

    def shlr_imm(self, count: int, rd: int) -> None:
        if not 0 <= count <= 15:
            raise ValueError(f"SHLR #imm out of range: {count}")
        self.emit(0x68, (count << 4) | (rd & 0xF))

    def cmp_reg(self, rs: int, rd: int) -> None:
        self.emit(0x47, ((rs & 0xF) << 4) | (rd & 0xF))

    def cmp_imm(self, imm: int, rd: int) -> None:
        rd &= 0xF
        if 0 <= imm <= 15:
            self.emit(0x61, (imm << 4) | rd)
        elif 0 <= imm <= 255:
            self.emit(0x75, 0x50 | rd, imm)
        elif -32768 <= imm <= 32767:
            self.emit(0x76, 0x00 | rd, imm & 0xFF, (imm >> 8) & 0xFF)
        else:
            raise ValueError(f"CMP #imm out of range: {imm}")

    def sceq_l(self, rd: int) -> None:
        self.emit(0xFC, 0xDB, (rd & 0xF) << 4)

    def _branch_b(self, opcode: int, target: str) -> None:
        self.fixups.append((len(self.buf), "rel8", target))
        self.emit(opcode, 0x00)

    def beq_b(self, target: str) -> None:
        self._branch_b(0x20, target)

    def bne_b(self, target: str) -> None:
        self._branch_b(0x21, target)

    def bgeu_b(self, target: str) -> None:
        self._branch_b(0x22, target)

    def bltu_b(self, target: str) -> None:
        self._branch_b(0x23, target)

    def bgtu_b(self, target: str) -> None:
        self._branch_b(0x24, target)

    def bleu_b(self, target: str) -> None:
        self._branch_b(0x25, target)

    def bra_b(self, target: str) -> None:
        self._branch_b(0x2E, target)

    def bra_a(self, target: int | str) -> None:
        self.fixups.append((len(self.buf), "rel24", target))
        self.emit(0x04, 0x00, 0x00, 0x00)

    def bsr_a(self, target: int | str) -> None:
        self.fixups.append((len(self.buf), "rel24", target))
        self.emit(0x05, 0x00, 0x00, 0x00)

    def finish(self) -> tuple[bytes, dict[str, int]]:
        for off, kind, target in self.fixups:
            target_va = target if isinstance(target, int) else self.labels[target]
            instr_va = self.base_va + off
            if kind == "rel8":
                disp = target_va - instr_va
                if not -128 <= disp <= 127:
                    raise ValueError(f"rel8 branch to {target} out of range ({disp})")
                self.buf[off + 1] = disp & 0xFF
            elif kind == "rel24":
                disp = target_va - instr_va
                if not -0x800000 <= disp <= 0x7FFFFF:
                    raise ValueError(f"rel24 branch to {target} out of range ({disp})")
                self.buf[off + 1] = disp & 0xFF
                self.buf[off + 2] = (disp >> 8) & 0xFF
                self.buf[off + 3] = (disp >> 16) & 0xFF
            elif kind == "imm32":
                struct.pack_into("<I", self.buf, off, target_va & 0xFFFFFFFF)
            else:
                raise ValueError(f"Unknown fixup kind: {kind}")
        self.align(4, fill=0x03)
        return bytes(self.buf), dict(self.labels)


def encode_branch24(opcode: int, src_va: int, dst_va: int) -> bytes:
    disp = dst_va - src_va
    if not -0x800000 <= disp <= 0x7FFFFF:
        raise ValueError(f"24-bit branch out of range: 0x{src_va:08x} -> 0x{dst_va:08x}")
    return bytes([opcode, disp & 0xFF, (disp >> 8) & 0xFF, (disp >> 16) & 0xFF])


def rgb565_bytes(image: Image.Image) -> bytes:
    """Convert an RGB PIL image into native big-endian RGB565 pixel bytes."""
    raw = image.convert("RGB").tobytes()
    words = [
        rgb565((raw[i], raw[i + 1], raw[i + 2]))
        for i in range(0, len(raw), 3)
    ]
    return struct.pack(f">{len(words)}H", *words)


def rle_encode_rgb565(image: Image.Image) -> bytes:
    """Encode an RGB image as PackBits-16 big-endian RGB565 terminated by 0x0000.

    Word stream (big-endian u16):
      - 0x0000:            end of stream
      - 0x0001..0x7FFF:    repeat next u16 RGB565 pixel N times
      - 0x8001..0xFFFF:    copy next (N & 0x7FFF) literal u16 RGB565 pixels
    """
    raw = rgb565_bytes(image)
    words = [w for (w,) in struct.iter_unpack(">H", raw)]
    out = bytearray()
    idx = 0
    total = len(words)
    while idx < total:
        # Check for a repeat run of >= 3 identical pixels
        run = 1
        color = words[idx]
        while idx + run < total and words[idx + run] == color and run < 0x7FFF:
            run += 1
        if run >= 3:
            out.extend(struct.pack(">HH", run, color))
            idx += run
            continue
        # Otherwise gather literal pixels until a run of >= 3 starts (or max 0x7FFF)
        lit_start = idx
        idx += 1
        while idx < total and (idx - lit_start) < 0x7FFF:
            if idx + 2 < total and words[idx] == words[idx + 1] == words[idx + 2]:
                break
            idx += 1
        lit = words[lit_start:idx]
        out.extend(struct.pack(">H", 0x8000 | len(lit)))
        out.extend(struct.pack(f">{len(lit)}H", *lit))
    out.extend(struct.pack(">H", 0))
    return bytes(out)


def rle_decode_rgb565(blob: bytes, expected_pixels: int = 320 * 280) -> bytes:
    """Reference Python decoder mirroring our PackBits-16 RX RLE blitter."""
    out = bytearray()
    pos = 0
    while pos + 2 <= len(blob):
        (hdr,) = struct.unpack_from(">H", blob, pos)
        pos += 2
        if hdr == 0:
            break
        if hdr & 0x8000:
            count = hdr & 0x7FFF
            out.extend(blob[pos:pos + count * 2])
            pos += count * 2
        else:
            (color,) = struct.unpack_from(">H", blob, pos)
            pos += 2
            out.extend(struct.pack(">H", color) * hdr)
    if len(out) != expected_pixels * 2:
        raise ValueError(f"RLE decoded {len(out) // 2} pixels, expected {expected_pixels}")
    return bytes(out)


def rle4_encode_rgb565(image: Image.Image) -> bytes:
    """Encode an RGB PIL image as a compact 16-color big-endian RGB565 Nibble-RLE stream.

    Format:
      - 32 bytes: 16 x uint16_t big-endian RGB565 palette entries
      - Stream of 1-byte tokens:
          * high nibble c = color index (0..15)
          * low nibble  n = count (1..15)
          * if n == 0: next byte is extended count (1..255); 0 = end of stream
      - Terminated by 0x00 0x00.
    """
    q = image.convert("RGB").quantize(colors=16, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    pal = q.getpalette()[:48]
    if len(pal) < 48:
        pal = list(pal) + [0] * (48 - len(pal))
    pal565 = [
        ((pal[i * 3] >> 3) << 11) | ((pal[i * 3 + 1] >> 2) << 5) | (pal[i * 3 + 2] >> 3)
        for i in range(16)
    ]
    out = bytearray(struct.pack(">16H", *pal565))
    px = q.tobytes()
    total = len(px)
    i = 0
    while i < total:
        c = px[i]
        j = i + 1
        while j < total and px[j] == c and (j - i) < 255:
            j += 1
        cnt = j - i
        if cnt <= 15:
            out.append((c << 4) | cnt)
        else:
            out.append(c << 4)
            out.append(cnt)
        i = j
    out.extend(b"\x00\x00")
    return bytes(out)


def rle4_decode_rgb565(blob: bytes, expected_pixels: int = 320 * 280) -> bytes:
    """Reference Python decoder mirroring our 16-color Nibble-RLE RX blitter."""
    pal = struct.unpack_from(">16H", blob, 0)
    pos = 32
    out = bytearray()
    while pos < len(blob):
        tok = blob[pos]
        pos += 1
        c = (tok >> 4) & 0x0F
        cnt = tok & 0x0F
        if cnt == 0:
            cnt = blob[pos]
            pos += 1
            if cnt == 0:
                break
        out.extend(struct.pack(">H", pal[c]) * cnt)
    if len(out) != expected_pixels * 2:
        raise ValueError(f"RLE4 decoded {len(out) // 2} pixels, expected {expected_pixels}")
    return bytes(out)


# ---------------------------------------------------------------------------
# Glossy 3D 11th Main Menu Tile + Native Stub Screen Artwork Generators
# ---------------------------------------------------------------------------
def _examples_root() -> Path:
    return Path(__file__).resolve().parents[2] / "examples" / "night-amber"


def _render_svg_rgba(svg_path: Path, size: tuple[int, int]) -> Image.Image:
    from cairosvg import svg2png

    raw = svg2png(bytestring=svg_path.read_bytes(), output_width=size[0], output_height=size[1])
    with Image.open(BytesIO(raw)) as im:
        rgba = im.convert("RGBA")
    bounds = rgba.getchannel("A").getbbox()
    if bounds is None:
        raise ValueError(f"SVG {svg_path} has no visible artwork")
    w, h = bounds[2] - bounds[0], bounds[3] - bounds[1]
    fit = min(size[0] / w, size[1] / h)
    return rgba.crop(bounds).resize((round(w * fit), round(h * fit)), Image.Resampling.LANCZOS)


def render_tile11_assets(font_path: Path) -> tuple[list[bytes], list[bytes], list[Image.Image]]:
    """Render the 11th Main Menu tile ('ID52Mod' / 'Мод') in exact stock Main Menu card style.

    Returns:
      - icon_rgb565: 4 raw RGB565BE 106x55 buffers [day_norm, day_sel, night_norm, night_sel]
      - label_rgb565: 8 raw RGB565BE 106x24 buffers
                      [day_en_norm, day_en_sel, day_ru_norm, day_ru_sel,
                       night_en_norm, night_en_sel, night_ru_norm, night_ru_sel]
      - preview_tiles: 4 combined 106x79 RGB images [day_en_sel, day_ru_sel, night_en_sel, night_ru_sel]
    """
    mm_dir = _examples_root() / "main-menu"
    manifest = json.loads((mm_dir / "manifest.json").read_text(encoding="utf-8"))
    settings = manifest["rasterization"]
    geometry = manifest["geometry"]
    scale = settings["supersample"]
    fit_size = (settings["icon_fit"][0] * scale, settings["icon_fit"][1] * scale)
    icons_rgba = (
        _render_svg_rgba(mm_dir / "rich" / "id52mod.svg", fit_size),
        _render_svg_rgba(mm_dir / "rich" / "id52mod-night.svg", fit_size),
    )
    font = ImageFont.truetype(str(font_path), settings["label_font_size"] * scale)

    def _make_label_mask(text: str) -> Image.Image:
        l, t, r, b = font.getbbox(text)
        m = Image.new("L", (r - l, b - t), 0)
        ImageDraw.Draw(m).text((-l, -t), text, fill=255, font=font)
        return m.crop(m.getbbox())

    label_masks = {
        "english": _make_label_mask("ID52Mod"),
        "russian": _make_label_mask("Мод"),
    }

    def _render_part(part: str, state: str, bank_idx: int, lang: str = "english") -> Image.Image:
        bank = manifest["banks"][bank_idx]
        style = bank[state]
        w, h = geometry[part][0] * scale, geometry[part][1] * scale
        outer_h = (geometry["icon"][1] + geometry["english"][1]) * scale
        inset = settings["card_inset"] * scale
        bounds = (inset, inset, w - inset - 1, outer_h - inset - 1)
        radius = settings["card_radius"] * scale

        panel = Image.new("RGB", (w, outer_h), bank["matte"])
        shape = Image.new("L", panel.size, 0)
        ImageDraw.Draw(shape).rounded_rectangle(bounds, radius=radius, fill=255)
        grad = Image.linear_gradient("L").resize(panel.size, Image.Resampling.BILINEAR)
        surface = ImageOps.colorize(grad, style["card_top"], style["card_bottom"])
        if "inner_glow" in style:
            glow = Image.new("L", panel.size, 0)
            ImageDraw.Draw(glow).rounded_rectangle(bounds, radius=radius, outline=255, width=6 * scale)
            glow = glow.filter(ImageFilter.GaussianBlur(radius=4 * scale))
            glow = ImageChops.multiply(glow, shape).point(lambda v: int(v * 0.55))
            surface.paste(style["inner_glow"], (0, 0), glow)
        panel.paste(surface, mask=shape)
        if style["edge_width"]:
            ImageDraw.Draw(panel).rounded_rectangle(
                bounds, radius=radius, outline=style["edge"], width=style["edge_width"] * scale,
            )
        row = 0 if part == "icon" else geometry["icon"][1] * scale
        card = panel.crop((0, row, w, row + h))
        cx, cy = settings["icon_center" if part == "icon" else "label_center"]
        if part == "icon":
            ic = icons_rgba[bank_idx]
            card.paste(ic, (cx * scale - ic.width // 2, cy * scale - ic.height // 2), ic)
        else:
            lm = label_masks[lang]
            card.paste(style["text"], (cx * scale - lm.width // 2, cy * scale - lm.height // 2), lm)
        return card.resize(tuple(geometry[part]), Image.Resampling.BOX)

    icon_rgb565: list[bytes] = []
    label_rgb565: list[bytes] = []
    previews: list[Image.Image] = []
    for bank_idx in (0, 1):
        icons_b = [_render_part("icon", st, bank_idx) for st in ("normal", "selected")]
        for im in icons_b:
            icon_rgb565.append(rgb565_bytes(im))
        for lang in ("english", "russian"):
            labels_bl = [_render_part("english", st, bank_idx, lang) for st in ("normal", "selected")]
            for im in labels_bl:
                label_rgb565.append(rgb565_bytes(im))
            combo = Image.new("RGB", (106, 79))
            combo.paste(icons_b[1], (0, 0))
            combo.paste(labels_bl[1], (0, 55))
            previews.append(combo)
    return icon_rgb565, label_rgb565, previews


def render_stub_screens(font_path: Path, beta_label: str = "beta 4.9") -> tuple[list[bytes], list[Image.Image]]:
    """Render 4 full-screen 320x280 Live Battery Pro Hub templates [day_en, day_ru, night_en, night_ru].

    Live voltage, session Min/Max, power state, and the 10-segment bar are drawn dynamically at runtime
    by fn_draw_stub_check onto the Ramp-0-paper card surfaces (#FFFFFF Day / #000000 Night).
    The returned previews also simulate realistic live telemetry (8.2V, 7.9V / 8.3V, LI-ION).
    """
    mm_dir = _examples_root() / "main-menu"
    icons = (
        _render_svg_rgba(mm_dir / "rich" / "id52mod.svg", (36, 36)),
        _render_svg_rgba(mm_dir / "rich" / "id52mod-night.svg", (36, 36)),
    )
    f_head = ImageFont.truetype(str(font_path), 16)
    f_sub = ImageFont.truetype(str(font_path), 13)
    f_body = ImageFont.truetype(str(font_path), 14)
    f_small = ImageFont.truetype(str(font_path), 12)
    f_big = ImageFont.truetype(str(font_path), 24)

    palettes = (
        {
            "bg": "#f4f7f5", "hdr": "#0c6d76", "hdr_ink": "#ffffff",
            "card": "#ffffff", "edge": "#c2d4d3", "accent": "#0d7a7a",
            "ink": "#1d2930", "muted": "#4b6064", "pill_bg": "#e4f4f4",
            "pill_edge": "#0d7a7a", "pill_ink": "#0a4c52", "track": "#e3eceb",
            "bar_on": "#0c6d76", "bar_off": "#d6e6e4",
        },
        {
            "bg": "#0e1012", "hdr": "#2a2013", "hdr_ink": "#f7b32b",
            "card": "#000000", "edge": "#3c352a", "accent": "#f5a623",
            "ink": "#f5a615", "muted": "#a89b86", "pill_bg": "#2b1f10",
            "pill_edge": "#ee9e1f", "pill_ink": "#ffebc2", "track": "#221b11",
            "bar_on": "#f5a623", "bar_off": "#3a2d18",
        },
    )
    fw_val = f"1.27 {beta_label} · [SQL]"
    copy = {
        "english": {
            "hdr": "ID52Mod  ·  Battery Pro",
            "hero_lbl": "LIVE VOLTAGE",
            "hero_sub": "Factory ADC · Live",
            "row_mm": "Session Min / Max",
            "row_pwr": "Power Source",
            "row_fw": "Firmware / Safe",
            "footer": "[CLR] or [ENT]  —  Return to Menu",
        },
        "russian": {
            "hdr": "ID52Mod  ·  Батарея Pro",
            "hero_lbl": "НАПРЯЖЕНИЕ",
            "hero_sub": "Калибровка АЦП · Live",
            "row_mm": "Мин / Макс",
            "row_pwr": "Питание",
            "row_fw": "Прошивка / Сейф",
            "footer": "[CLR] или [ENT]  —  Назад в меню",
        },
    }

    rles: list[bytes] = []
    images: list[Image.Image] = []
    for bank_idx, pal in enumerate(palettes):
        for lang in ("english", "russian"):
            text = copy[lang]
            im = Image.new("RGB", (320, 280), pal["bg"])
            d = ImageDraw.Draw(im)
            # Top header bar
            d.rectangle((0, 0, 319, 34), fill=pal["hdr"])
            d.rectangle((0, 35, 319, 36), fill=pal["accent"])
            d.text((14, 17), text["hdr"], font=f_head, fill=pal["hdr_ink"], anchor="lm")

            # Hero Live Voltage card (card fill matches Ramp 0 paper so runtime VA_DRAW_TEXT is seamless!)
            d.rounded_rectangle((12, 44, 307, 134), radius=8, fill=pal["card"], outline=pal["edge"], width=1)
            im.paste(icons[bank_idx], (22, 54), icons[bank_idx])
            d.text((66, 62), text["hero_lbl"], font=f_sub, fill=pal["muted"], anchor="lm")
            d.text((66, 80), text["hero_sub"], font=f_small, fill=pal["accent"], anchor="lm")
            # 10-segment live voltage bar track frame at Y=106..124
            d.rounded_rectangle((22, 105, 297, 124), radius=4, fill=pal["track"], outline=pal["edge"], width=1)

            # Live Telemetry & Firmware info card (Ramp 0 paper fill for seamless dynamic labels)
            d.rounded_rectangle((12, 142, 307, 236), radius=8, fill=pal["card"], outline=pal["edge"], width=1)
            d.text((22, 159), text["row_mm"], font=f_body, fill=pal["muted"], anchor="lm")
            d.line((22, 173, 297, 173), fill=pal["edge"], width=1)
            d.text((22, 189), text["row_pwr"], font=f_body, fill=pal["muted"], anchor="lm")
            d.line((22, 203, 297, 203), fill=pal["edge"], width=1)
            d.text((22, 219), text["row_fw"], font=f_body, fill=pal["muted"], anchor="lm")
            d.text((296, 219), fw_val, font=f_small, fill=pal["ink"], anchor="rm")

            # Footer pill
            d.rounded_rectangle((12, 245, 307, 270), radius=6, fill=pal["pill_bg"], outline=pal["pill_edge"], width=1)
            d.text((160, 257), text["footer"], font=f_sub, fill=pal["pill_ink"], anchor="mm")

            # Encode the clean template (dynamic slots filled live at runtime on the radio!)
            rles.append(rle_encode_rgb565(im))

            # Render realistic 1x preview showing how live runtime telemetry looks on-screen
            prev = im.copy()
            dp = ImageDraw.Draw(prev)
            dp.text((294, 70), "8.2V", font=f_big, fill=pal["ink"], anchor="rm")
            for i in range(10):
                sx = 26 + i * 27
                dp.rectangle((sx, 109, sx + 22, 120), fill=pal["bar_on"] if i < 9 else pal["bar_off"])
            dp.text((294, 159), "7.9V / 8.3V", font=f_body, fill=pal["ink"], anchor="rm")
            dp.text((294, 189), "LI-ION", font=f_body, fill=pal["ink"], anchor="rm")
            images.append(prev)
    return rles, images


def render_fm_radio_assets(
    font_path: Path,
) -> tuple[list[bytes], list[bytes], bytes, list[bytes], list[bytes], list[Image.Image]]:
    """Render target Beta 4.9 FM Radio assets matching the retro analog tuner mockup.

    Returns:
      - radio_rles:  2 PackBits-16 RLE RGB565BE blobs (196x92)  [day, night]
      - pill_rles:   4 PackBits-16 RLE RGB565BE blobs (100x21)  [day_en, day_ru, night_en, night_ru]
      - dial_rle:    1 PackBits-16 RLE RGB565BE blob  (320x46)  88..108 analog FM scale on #191611
      - arrow_rles:  4 PackBits-16 RLE RGB565BE blobs (12x14)   [day_L, day_R, night_L, night_R]
      - badge_rles:  2 PackBits-16 RLE RGB565BE blobs (56x22)   [FM_outlined, ATT_active] on #191611
      - previews:    4 full 320x280 1x RGB proof images [day_en, day_ru, night_en, night_ru]
    """
    from cairosvg import svg2png

    fm_dir = _examples_root() / "fm-radio"
    radio_imgs: list[Image.Image] = []
    radio_rles: list[bytes] = []
    for name in ("vintage-radio-day.svg", "vintage-radio-night.svg"):
        png_bytes = svg2png(bytestring=(fm_dir / name).read_bytes(), output_width=196, output_height=92)
        with Image.open(BytesIO(png_bytes)) as im:
            rgb = im.convert("RGB")
        radio_imgs.append(rgb)
        radio_rles.append(rle_encode_rgb565(rgb))

    scale = 4
    # 1. Top-left rounded pill badges (100x21): dark charcoal + gold ink in Day, amber + dark in Night
    pill_w, pill_h = 100, 21
    f_pill_4x = ImageFont.truetype(str(font_path), 12 * scale)
    themes = (
        {
            "bg": "#ffffff", "pill_fill": "#191611", "pill_ink": "#f5b841",
            "ink": "#1d2930", "arrow": "#191611",
            "status_bg": "#a5a6a5", "status_line": "#191611",
        },
        {
            "bg": "#000000", "pill_fill": "#f5a623", "pill_ink": "#0e1012",
            "ink": "#f5a615", "arrow": "#f5a623",
            "status_bg": "#393d39", "status_line": "#f5a623",
        },
    )
    pill_imgs: list[Image.Image] = []
    pill_rles: list[bytes] = []
    for pal in themes:
        for label in ("FM RADIO", "FM РАДИО"):
            hi = Image.new("RGB", (pill_w * scale, pill_h * scale), pal["bg"])
            d = ImageDraw.Draw(hi)
            d.rounded_rectangle(
                (0, 0, pill_w * scale - 1, pill_h * scale - 1),
                radius=10 * scale,
                fill=pal["pill_fill"],
            )
            d.text((pill_w * scale // 2, pill_h * scale // 2), label, font=f_pill_4x, fill=pal["pill_ink"], anchor="mm")
            pill = hi.resize((pill_w, pill_h), Image.Resampling.LANCZOS)
            pill_imgs.append(pill)
            pill_rles.append(rle_encode_rgb565(pill))

    # 2. Left & right triangle arrows (12x14) for ◄ 101.2 MHz ►
    arrow_imgs: list[Image.Image] = []
    arrow_rles: list[bytes] = []
    aw, ah = 12, 14
    for pal in themes:
        for direction in ("left", "right"):
            hi = Image.new("RGB", (aw * scale, ah * scale), pal["bg"])
            d = ImageDraw.Draw(hi)
            if direction == "left":
                pts = [(aw * scale - 2 * scale, 1 * scale), (2 * scale, ah * scale // 2), (aw * scale - 2 * scale, ah * scale - 1 * scale)]
            else:
                pts = [(2 * scale, 1 * scale), (aw * scale - 2 * scale, ah * scale // 2), (2 * scale, ah * scale - 1 * scale)]
            d.polygon(pts, fill=pal["arrow"])
            ar = hi.resize((aw, ah), Image.Resampling.LANCZOS)
            arrow_imgs.append(ar)
            arrow_rles.append(rle_encode_rgb565(ar))

    # 3. Analog FM dial scale (320x46) on dark obsidian #191611 (RGB565 0x18A2)
    # Exact 50 px per 4 MHz: 88@35, 92@85, 96@135, 100@185, 104@235, 108@285
    # Matches needle formula: nx = 35 + (((clamp(freq_khz / 100, 880, 1080) - 880) * 5) >> 2)
    console_bg = "#191611"
    dial_w, dial_h = 320, 46
    hi_d = Image.new("RGB", (dial_w * scale, dial_h * scale), console_bg)
    dd = ImageDraw.Draw(hi_d)
    f_dial_4x = ImageFont.truetype(str(font_path), 13 * scale)
    # Subtle top amber separator & warm horizontal ruler baseline at y = 21
    dd.line((0, 0, dial_w * scale - 1, 0), fill="#4a391d", width=scale)
    dd.line((18 * scale, 21 * scale, 302 * scale, 21 * scale), fill="#d99a2e", width=round(1.6 * scale))
    # Graduated ticks from 86.4 MHz to 109.6 MHz (step = 0.8 MHz = 10 px, major every 4 MHz = 50 px)
    for step in range(-2, 28):
        tx = 35 + step * 10
        if tx < 20 or tx > 300:
            continue
        if step % 5 == 0 and 0 <= step <= 25:
            # Major labeled tick (88, 92, 96, 100, 104, 108)
            dd.line((tx * scale, 9 * scale, tx * scale, 21 * scale), fill="#ffd26a", width=round(1.8 * scale))
            lbl = str(88 + (step // 5) * 4)
            dd.text((tx * scale, 33 * scale), lbl, font=f_dial_4x, fill="#f5b841", anchor="mm")
        else:
            # Medium tick every 2 MHz, fine tick every 0.8 MHz
            top_y = 14 if (step % 5 in (2, 3)) else 16
            dd.line((tx * scale, top_y * scale, tx * scale, 21 * scale), fill="#b8832c", width=round(1.2 * scale))
    dial_img = hi_d.resize((dial_w, dial_h), Image.Resampling.LANCZOS)
    dial_rle = rle_encode_rgb565(dial_img)

    # 4. Bottom-right pill badges (56x22) on #191611: [FM outlined, ATT solid amber]
    bw, bh = 56, 22
    f_badge_4x = ImageFont.truetype(str(font_path), 13 * scale)
    badge_imgs: list[Image.Image] = []
    badge_rles: list[bytes] = []
    for lbl, fill_c, outline_c, ink_c in (
        ("FM", console_bg, "#f5b43c", "#f5b841"),
        ("ATT", "#f5b43c", "#ffd26a", "#191611"),
    ):
        hi_b = Image.new("RGB", (bw * scale, bh * scale), console_bg)
        db = ImageDraw.Draw(hi_b)
        db.rounded_rectangle(
            (scale, scale, bw * scale - scale - 1, bh * scale - scale - 1),
            radius=9 * scale,
            fill=fill_c,
            outline=outline_c,
            width=round(1.6 * scale),
        )
        db.text((bw * scale // 2, bh * scale // 2), lbl, font=f_badge_4x, fill=ink_c, anchor="mm")
        bi = hi_b.resize((bw, bh), Image.Resampling.LANCZOS)
        badge_imgs.append(bi)
        badge_rles.append(rle_encode_rgb565(bi))

    # 5. Build 4 accurate 1x 320x280 visual proofs (with live status bar 8.2V + 101.2 MHz + needle + 10 blocks)
    f_status = ImageFont.truetype(str(font_path), 14)
    f_freq = ImageFont.truetype(str(font_path), 31)
    f_mhz = ImageFont.truetype(str(font_path), 20)
    previews: list[Image.Image] = []
    for bank_idx, pal in enumerate(themes):
        for lang_idx in (0, 1):
            im = Image.new("RGB", (320, 280), pal["bg"])
            d = ImageDraw.Draw(im)
            # Simulated stock top status strip Y=0..23 with live Battery Pro 8.2V
            d.rectangle((0, 0, 319, 22), fill=pal["status_bg"])
            d.line((0, 23, 319, 23), fill=pal["status_line"], width=1)
            d.rectangle((8, 6, 30, 16), outline=pal["ink"], width=1)
            d.rectangle((10, 8, 26, 14), fill=pal["ink"])
            d.rectangle((31, 9, 33, 13), fill=pal["ink"])
            d.text((42, 11), "8.2V", font=f_status, fill=pal["ink"], anchor="lm")
            d.text((310, 11), "SD  12:39", font=f_status, fill=pal["ink"], anchor="rm")
            # Top-left FM RADIO / FM РАДИО pill (12, 28)
            im.paste(pill_imgs[bank_idx * 2 + lang_idx], (12, 28))
            # Centered golden-ebony vintage radio (62, 50)
            im.paste(radio_imgs[bank_idx], (62, 50))
            # Frequency row: ◄  101.2 MHz  ►
            im.paste(arrow_imgs[bank_idx * 2], (26, 158))
            im.paste(arrow_imgs[bank_idx * 2 + 1], (282, 158))
            d.text((186, 165), "101.2", font=f_freq, fill=pal["ink"], anchor="rm")
            d.text((192, 168), "MHz", font=f_mhz, fill=pal["ink"], anchor="lm")
            # Lower dark analog tuner console (Y=186..279)
            d.rectangle((0, 186, 319, 279), fill=console_bg)
            im.paste(dial_img, (0, 188))
            # Live tuning needle at 101.2 MHz -> nx = 35 + ((132 * 5) >> 2) = 200
            nx = 200
            d.rectangle((nx - 3, 191, nx + 2, 214), fill=console_bg)
            d.rectangle((nx - 2, 192, nx + 1, 213), fill="#f5a623")
            d.rectangle((nx - 1, 193, nx, 212), fill="#ffd066")
            # Left 4-bar ascending signal icon
            for b_i in range(4):
                bx = 20 + b_i * 6
                bh_px = 4 + b_i * 4
                d.rectangle((bx, 262 - bh_px, bx + 3, 261), fill="#f5b43c")
            # Center 10 horizontal warm-amber signal blocks (showing 7/10 active)
            for s_i in range(10):
                sx = 54 + s_i * 17
                d.rectangle((sx, 249, sx + 13, 261), fill="#f5b43c" if s_i < 7 else "#4a3a1e")
            # Right outlined FM pill badge (244, 245)
            im.paste(badge_imgs[0], (244, 245))
            previews.append(im)
    return radio_rles, pill_rles, dial_rle, arrow_rles, badge_rles, previews


# ---------------------------------------------------------------------------
# Hook Patch Definitions & Beta 4 Native Overlay Builder (1.27 only)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class HookSite:
    name: str
    va: int
    expected_logical: bytes
    target_symbol: str
    call_mode: str  # "bsr" or "bra"


# Every expected logical byte string below was directly extracted from official 52E127.dat
# via work/dump_opcodes.py and verified against headless Ghidra 11.3.2 disassembly.
BETA4_HOOK_SITES: tuple[HookSite, ...] = (
    HookSite(
        "boot_init",
        VA_BOOT_INIT_CALL,
        bytes.fromhex("05 59 6f 0b"),  # BSR.A 0xFFEB73B0
        "fn_boot_init",
        "bsr",
    ),
    HookSite(
        "key_boot_sql",
        VA_KEY_BOOT_MATRIX_HOOK,
        bytes.fromhex("fb e2 28 be 04 00"),  # MOV.L #0x4BE28, R14
        "fn_key_boot_sql",
        "bsr",
    ),
    HookSite(
        "key_safemode",
        VA_KEY_DISPATCH_HOOK,
        bytes.fromhex("fb 62 69 bd 04 00"),  # MOV.L #0x4BD69, R6
        "fn_key_safemode",
        "bsr",
    ),
    HookSite(
        "scope_edge_left",
        VA_SCOPE_EDGE_LEFT_HOOK,
        bytes.fromhex("c7 0a 04 3d 06 00"),  # MOV.B R10,0x4[SP]; MOV.W #0,0xc[SP]
        "fn_scope_edge_bg",
        "bsr",
    ),
    HookSite(
        "scope_edge_right",
        VA_SCOPE_EDGE_RIGHT_HOOK,
        bytes.fromhex("c7 0a 04 3d 06 00"),  # MOV.B R10,0x4[SP]; MOV.W #0,0xc[SP]
        "fn_scope_edge_bg",
        "bsr",
    ),
    HookSite(
        "draw_fm_radio",
        VA_FM_DRAW_HOOK,
        bytes.fromhex("a9 0a 5f 2e 61 0e"),  # MOV.L 0x14[SP],R2; MOVU.W R2,R14; CMP #0,R14
        "fn_draw_fm_radio",
        "bra",
    ),
    HookSite(
        "waterfall_daylight",
        VA_WF_HOOK,
        bytes.fromhex(
            "61 01 ef 46 ef 37 ef 28 fb 22 a8 59 e1 ff 75 41 30"
        ),  # CMP #0,R1; MOV R4,R6; MOV R3,R7; MOV R2,R8; MOV #0xFFE159A8,R2; MOV #0x30,R1
        "fn_waterfall_hook",
        "bsr",
    ),
    HookSite(
        "mm_list_count",
        VA_MM_CNT_HOOK,
        bytes.fromhex("fb 22 38 fd e1 ff fe c2 1c"),  # MOV.L #0xFFE1FD38,R2; MOVU.B [R2,R1],R12
        "fn_mm_count",
        "bsr",
    ),
    HookSite(
        "mm_list_ptr",
        VA_MM_PTR_HOOK,
        bytes.fromhex("63 c1 4b 21 a8 19"),  # MUL #0xc,R1; ADD R2,R1; MOV.L 0x4[R1],R1
        "fn_mm_ptr",
        "bsr",
    ),
    HookSite(
        "mm_save_ptr",
        VA_MM_SAVE_HOOK,
        bytes.fromhex("4b 12 a8 29"),  # ADD R1,R2; MOV.L 0x4[R2],R1
        "fn_mm_save_ptr",
        "bsr",
    ),
    HookSite(
        "mm_slot_count",
        VA_MM_SLOT_CNT_HOOK,
        bytes.fromhex("66 af 60 11"),  # MOV.L #0xa,R15; SUB #1,R1
        "fn_mm_slot_count",
        "bsr",
    ),
    HookSite(
        "mm_leaf_icon",
        VA_MM_LEAF_ICON_HOOK,
        bytes.fromhex("75 17 14 4b 37 62 c7"),  # MUL #0x14,R7; ADD R3,R7; ADD #0xc,R7
        "fn_mm_leaf_icon",
        "bsr",
    ),
    HookSite(
        "mm_dir_nav",
        VA_MM_NAV_HOOK,
        bytes.fromhex("7e a6 ef 16"),  # PUSH.L R6; MOV.L R1,R6
        "fn_mm_nav",
        "bra",
    ),
    HookSite(
        "mm_chk_enabled",
        VA_MM_CHK_HOOK,
        bytes.fromhex("5b 1e 61 0e"),  # MOVU.B R1,R14; CMP #0,R14
        "fn_mm_chk",
        "bra",
    ),
    HookSite(
        "mm_ent_dispatch",
        VA_MM_ENT_HOOK,
        bytes.fromhex("fb f2 30 09 e2 ff"),  # MOV.L #0xFFE20930,R15
        "fn_mm_ent",
        "bra",
    ),
    HookSite(
        "screen_pop_back",
        VA_SCREEN_POP_HOOK,
        bytes.fromhex("fb 62 d4 bb 03 00"),  # MOV.L #0x3BBD4,R6
        "fn_mm_back",
        "bra",
    ),
    HookSite(
        "close_menus_clear",
        VA_CLOSE_MENUS_HOOK,
        bytes.fromhex("fb 62 d4 bb 03 00"),  # MOV.L #0x3BBD4,R6
        "fn_mm_close_clear",
        "bsr",
    ),
    HookSite(
        "draw_mm_stub",
        VA_DRAW_MM_STUB_HOOK,
        bytes.fromhex("fb d2 a8 59 e1 ff"),  # MOV.L #0xFFE159A8,R13
        "fn_draw_stub_check",
        "bra",
    ),
    HookSite(
        "battery_pro_status",
        VA_STATUS_BAR_HOOK,
        bytes.fromhex("6f 68 38 fa fe"),  # POPM R6-R8; BRA.W 0xFFF167C3
        "fn_battery_pro_status",
        "bra",
    ),
    HookSite(
        "smeter_pro_clear",
        VA_SMETER_CLEAR_HOOK,
        bytes.fromhex("05 a1 65 ff"),  # BSR.A 0xFFF11CB9
        "fn_smeter_pro_clear",
        "bsr",
    ),
    HookSite(
        "smeter_pro_draw",
        VA_SMETER_DRAW_HOOK,
        bytes.fromhex("05 c2 65 ff"),  # BSR.A 0xFFF11CFA
        "fn_smeter_pro_draw",
        "bsr",
    ),
    HookSite(
        "draw_mm_tile11",
        VA_DRAW_MM_TILE_HOOK,
        bytes.fromhex("ec 6f cf e7 ec 02"),  # MOV.L [R6],R15; MOV.B R14,R7; MOV.L [SP],R2
        "fn_draw_tile11",
        "bra",
    ),
    HookSite(
        "lang_hide_disp",
        VA_LANG_HIDE_HOOK,
        bytes.fromhex("75 5e d1 3b 52 ff"),  # CMP #0xd1,R14; BNE.W 0xffe75fc2
        "fn_lang_hide_disp",
        "bra",
    ),
    HookSite(
        "lang_eff_sync",
        VA_LANG_EFF_HOOK,
        bytes.fromhex("fb e2 d4 bb 03 00"),  # MOV.L #0x3BBD4,R14
        "fn_lang_eff_sync",
        "bra",
    ),
    HookSite(
        "editor_force_en",
        VA_EDITOR_LANG_HOOK,
        bytes.fromhex("05 79 3c fd"),  # BSR.A 0xFFE77343
        "fn_editor_force_en",
        "bsr",
    ),
    HookSite(
        "qm1_vis_theme",
        VA_QM1_VIS_HOOK,
        bytes.fromhex("6e 6c ef 16"),  # PUSHM R6-R12; MOV.L R1,R6
        "fn_qm1_vis",
        "bra",
    ),
    HookSite(
        "qm2_vis_theme",
        VA_QM2_VIS_HOOK,
        bytes.fromhex("6e 67 fb e2 72 95 e0 ff"),  # PUSHM R6-R7; MOV.L #0xFFE09572,R14
        "fn_qm2_vis",
        "bra",
    ),
    HookSite(
        "qm_exec_theme",
        VA_QM_EXEC_HOOK,
        bytes.fromhex("ef 71 75 11 3c 4b 61"),  # MOV.L R7,R1; MUL #0x3C,R1; ADD R6,R1
        "fn_qm_exec",
        "bra",
    ),
    HookSite(
        "qm_draw_theme",
        VA_QM_DRAW_HOOK,
        bytes.fromhex("59 82 03 75 1e 3c 4b e1"),  # MOVU.B 0x3[R8],R2; MUL #0x3C,R14; ADD R14,R1
        "fn_qm_draw",
        "bra",
    ),
)

# 4 x 11 Main Menu 3x3 + Page-2 transition table (dir: 0=DOWN, 1=UP, 2=LEFT, 3=RIGHT)
NAV_TABLE_11 = bytes([
    # dir 0 (DOWN):  0..5->+3, 6->9(SET), 7->10(ID52Mod), 8->2, 9->0, 10->1
    3, 4, 5, 6, 7, 8, 9, 10, 2, 0, 1,
    # dir 1 (UP):    0->9, 1->10, 2->8, 3..8->-3, 9->6, 10->7
    9, 10, 8, 0, 1, 2, 3, 4, 5, 6, 7,
    # dir 2 (LEFT):  sequential wrap 0->10
    10, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9,
    # dir 3 (RIGHT): sequential wrap 10->0
    1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 0,
])


def _assemble_beta4_code(
    mm_children_va: int,
    icon11_ptr_va: int,
    nav_table_va: int,
    rect_full_va: int,
    tile11_icons_va: int,
    tile11_labels_va: int,
    stub_rles_va: int,
    ess_meta_va: int,
    fm_meta_va: int,
    list_meta_va: int,
) -> tuple[bytes, dict[str, int]]:
    """Assemble all Beta 5 Final RXv2 handlers at NATIVE_FLASH_VA (0xFFFA0000)."""
    a = RxAsm(NATIVE_FLASH_VA)

    # 1. fn_boot_init: initialize 0x0005F000 control block & Beta 5 Final Essentials defaults
    a.label("fn_boot_init")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_l_imm(MOD_RAM_MAGIC, 15)
    a.mov_l_store(15, 14)                     # [0x5F000] = "ID52"
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_SAFE_MODE)  # safe_mode = 0
    a.mov_b_store(15, 14, MOD_OFF_STUB_OPEN)  # stub_open = 0
    a.mov_b_store(15, 14, MOD_OFF_BOOT_KEY)   # boot_key = 0
    a.mov_b_store(15, 14, MOD_OFF_REDRAW_MM)  # need_mm_redraw = 0
    a.mov_b_store(15, 14, MOD_OFF_SUB_PAGE)   # sub_page = 0 (Essentials List)
    a.mov_b_store(15, 14, MOD_OFF_HUB_SEL)    # hub_sel = 0
    a.mov_b_store(15, 14, MOD_OFF_OPT_SEL)    # opt_sel = 0
    a.mov_b_store(15, 14, MOD_OFF_HUB_TOP)    # hub_top = 0
    a.mov_b_store(15, 14, MOD_OFF_MM_TOP)     # mm_top = 0
    a.mov_b_store(15, 14, MOD_OFF_BATT_DV)    # batt_dv = 0
    a.mov_b_store(15, 14, MOD_OFF_BATT_MAX)   # batt_max = 0
    a.mov_b_store(15, 14, MOD_OFF_CFG_BATT_RATE)  # batt_rate = 0 (Live)
    a.mov_b_store(15, 14, MOD_OFF_BATT_TICK)      # batt_tick = 0
    a.mov_b_store(15, 14, MOD_OFF_CFG_FM_BAND)    # fm_band = 0 (88-108 MHz)
    a.mov_b_store(15, 14, MOD_OFF_SM_A_CURR)
    a.mov_b_store(15, 14, MOD_OFF_SM_A_PEAK)
    a.mov_b_store(15, 14, MOD_OFF_SM_A_TMR)
    a.mov_b_store(15, 14, MOD_OFF_SM_B_CURR)
    a.mov_b_store(15, 14, MOD_OFF_SM_B_PEAK)
    a.mov_b_store(15, 14, MOD_OFF_SM_B_TMR)
    a.mov_b_store(15, 14, MOD_OFF_PROFILE_IDX)    # profile_idx = 0
    a.mov_b_store(15, 14, MOD_OFF_SM_RX_PREV)     # rx_prev = 0
    a.mov_w_store(15, 14, MOD_OFF_SM_RX_HITS)     # rx_hits = 0
    a.mov_l_imm(0xFFFF, 15)
    a.mov_w_store(15, 14, MOD_OFF_SM_LIVE_SIG)    # sm_live_sig = 0xFFFF (unseen)
    a.mov_l_imm(0xFF, 15)
    a.mov_b_store(15, 14, MOD_OFF_BATT_MIN)       # batt_min = 0xFF (unseen)
    a.mov_b_store(15, 14, MOD_OFF_MM_DRAWN)       # mm_drawn = 0xFF (unseen)
    a.mov_l_imm(0xFE, 15)
    a.mov_b_store(15, 14, MOD_OFF_BATT_DRAWN)     # batt_drawn = 0xFE
    a.mov_b_store(15, 14, MOD_OFF_HUB_BATT_SIG)   # hub_sig = 0xFE
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, MOD_OFF_BOOT_WIN)       # boot_window = 1 (armed)
    a.mov_b_store(15, 14, MOD_OFF_FLAGS)          # flags = 1
    a.mov_b_store(15, 14, MOD_OFF_CFG_BATT_BAR)   # Battery Pro status bar = ON
    a.mov_b_store(15, 14, MOD_OFF_CFG_SMETER_EN)  # S-Meter Pro peak hold = ON
    a.mov_b_store(15, 14, MOD_OFF_CFG_SMETER_DEC) # S-Meter Pro decay = 1 (3s)
    a.mov_b_store(15, 14, MOD_OFF_CFG_FM_UI)      # FM Radio Mode retro UI = ON
    a.mov_b_store(15, 14, MOD_OFF_CFG_SCOPE_DAY)  # Daylight light waterfall = ON
    a.mov_b_store(15, 14, MOD_OFF_CFG_SCOPE_PILL) # Dual-Watch edge pills = ON
    a.mov_b_store(15, 14, MOD_OFF_CFG_MM_LIST)    # Main Menu Scrollable List = ON
    a.mov_b_store(15, 14, MOD_OFF_CFG_QM_THEME)   # Quick Menu Theme Switch = ON
    a.bra_a(VA_STOCK_PRE_RTOS_INIT)

    # 1b. fn_lang_hide_disp (0xFFE7606D): hide redundant Display Language (0xd1) in Normal Mode
    a.align(4)
    a.label("fn_lang_hide_disp")
    a.cmp_imm(0xD1, 14)
    a.bne_b("lhd_not_d1")
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.movu_b_ind(15, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("lhd_stock_d1")
    a.mov_l_imm(1, 1)                     # return 1 = hidden!
    a.bra_a(VA_LANG_HIDE_RET)
    a.label("lhd_stock_d1")
    a.bra_a(VA_LANG_HIDE_CONT)
    a.label("lhd_not_d1")
    a.bra_a(VA_LANG_HIDE_NOT_D1)

    # 1c. fn_lang_eff_sync (0xFFE7738A): unified 1-click Language setting (returns RAM 0x3D684 & syncs 0x3D683)
    a.align(4)
    a.label("fn_lang_eff_sync")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("les_stock")
    a.mov_l_imm(VA_RAM_SYS_LANG, 14)
    a.movu_b_ind(14, 1)                   # R1 = System Language (0=EN, 1=RU)
    a.mov_l_imm(VA_RAM_DISP_LANG, 14)
    a.mov_b_store(1, 14)                  # keep Display Language synced for stock callers
    a.rts()
    a.label("les_stock")
    a.mov_l_imm(VA_SETTINGS_BASE, 14)
    a.bra_a(VA_LANG_EFF_CONT)

    # 1d. fn_editor_force_en (0xFFEA36CA): force Channel Name editor to open in English ABC (zero Kanji/Kana)
    a.align(4)
    a.label("fn_editor_force_en")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("efe_stock")
    a.mov_l_imm(0, 1)                     # 0 -> stock 0xFFEA36DC selects mode 2 (ABC/abc/123/!"#)
    a.rts()
    a.label("efe_stock")
    a.bra_a(VA_GET_SYS_LANG)

    # 1e. fn_qm1_vis (0xFFE945E5): VFO/MR [QUICK] visibility — index 0 is <<Theme: Day/Night>>
    a.align(4)
    a.label("fn_qm1_vis")
    a.cmp_imm(0, 1)
    a.bne_b("qm1_stock")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("qm1_hide")
    a.movu_b_ind(14, 15, MOD_OFF_CFG_QM_THEME)
    a.cmp_imm(0, 15)
    a.beq_b("qm1_hide")
    a.mov_l_imm(0, 1)                     # 0 = VISIBLE at top of [QUICK]
    a.rts()
    a.label("qm1_hide")
    a.mov_l_imm(1, 1)                     # 1 = HIDDEN (100% stock in Safe Mode or when disabled)
    a.rts()
    a.label("qm1_stock")
    a.sub_imm(1, 1)                       # map ext index 1..32 -> stock index 0..31
    a.pushm(6, 12)
    a.mov_l_reg(1, 6)
    a.bra_a(VA_QM1_VIS_CONT)

    # 1f. fn_qm2_vis (0xFFE947A8): DR [QUICK] visibility — index 0 is <<Theme: Day/Night>>
    a.align(4)
    a.label("fn_qm2_vis")
    a.cmp_imm(0, 1)
    a.bne_b("qm2_stock")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("qm2_hide")
    a.movu_b_ind(14, 15, MOD_OFF_CFG_QM_THEME)
    a.cmp_imm(0, 15)
    a.beq_b("qm2_hide")
    a.mov_l_imm(0, 1)
    a.rts()
    a.label("qm2_hide")
    a.mov_l_imm(1, 1)
    a.rts()
    a.label("qm2_stock")
    a.sub_imm(1, 1)                       # map ext index 1..25 -> stock index 0..24
    a.pushm(6, 7)
    a.mov_l_imm(0xFFE09572, 14)
    a.bra_a(VA_QM2_VIS_CONT)

    # 1g. fn_qm_exec (0xFFE92BD3): execute <<Theme: Day/Night>> (MOD_QM_THEME_ID = 0x01FE)
    a.align(4)
    a.label("fn_qm_exec")
    a.cmp_imm(MOD_QM_THEME_ID, 7)
    a.bne_b("qme_stock")
    # Flip Background Color (0=Night <-> 1=Daylight), close Quick Menu, trigger instant full redraw!
    a.mov_l_imm(VA_RAM_BG_COLOR, 14)
    a.movu_b_ind(14, 15)
    a.mov_l_imm(1, 1)
    a.sub_reg(15, 1)
    a.and_imm(1, 1)
    a.mov_b_store(1, 14)
    a.bsr_a(VA_QM_CLOSE)
    a.bsr_a(VA_REQ_REDRAW)
    a.mov_l_imm(5, 14)
    a.mov_b_store(14, 0, 3)               # 0x3[SP] = 5 (stock Quick Menu done code)
    a.bra_a(VA_QM_EXEC_DONE)
    a.label("qme_stock")
    a.mov_l_reg(7, 1)
    a.mul_imm(0x3C, 1)
    a.add_reg(6, 1)
    a.bra_a(VA_QM_EXEC_CONT)

    # 1h. fn_qm_draw (0xFFF2A0D3): draw dynamic label for MOD_QM_THEME_ID (0x01FE)
    a.align(4)
    a.label("fn_qm_draw")
    a.cmp_imm(MOD_QM_THEME_ID, 14)
    a.bne_b("qmd_stock")
    # idx = (lang & 1) * 2 + (bg_color & 1): 0=Daylight(when Night), 1=Night(when Day), 2=Светлая, 3=Темная
    a.movu_b_ind(8, 2, 3)                 # 0x3[R8] = lang (0=EN, 1=RU)
    a.and_imm(1, 2)
    a.shll_imm(1, 2)
    a.mov_l_imm(VA_RAM_BG_COLOR, 14)
    a.movu_b_ind(14, 14)
    a.and_imm(1, 14)
    a.add_reg(2, 14)
    a.shll_imm(2, 14)
    a.mov_l_imm(list_meta_va, 1)
    a.mov_l_ind(1, 1, 0x24)               # qm_theme_ptrs_va
    a.add_reg(1, 14)                      # R14 = &qm_theme_ptrs[idx]
    a.bra_a(VA_QM_DRAW_DEREF)             # stock 0xFFF2A0E4: MOV.L [R14], R14
    a.label("qmd_stock")
    a.movu_b_ind(8, 2, 3)
    a.mul_imm(0x3C, 14)
    a.add_reg(14, 1)
    a.bra_a(VA_QM_DRAW_CONT)

    # 1i. Helper: fn_apply_profile(R1=prof_idx 0..3) — 1-tap non-TX Radio Profile presets
    # 0=Daylight Field, 1=Night Stealth, 2=Bench Monitor, 3=Classic Minimal
    a.align(4)
    a.label("fn_apply_profile")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.and_imm(3, 1)
    a.mov_b_store(1, 14, MOD_OFF_PROFILE_IDX)
    a.mov_l_imm(0xFE, 15)
    a.mov_b_store(15, 14, MOD_OFF_BATT_DRAWN)
    a.mov_l_imm(0xFF, 15)
    a.mov_b_store(15, 14, MOD_OFF_MM_DRAWN)
    a.mov_l_imm(VA_RAM_BG_COLOR, 2)
    a.cmp_imm(0, 1)
    a.bne_b("prof_chk1")
    # Profile 0: Daylight Field (Daylight theme, Batt Live, S-Meter 3s, FM Retro, Light WF, List Menu)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 2)                  # bg = 1 (Daylight)
    a.mov_b_store(15, 14, MOD_OFF_CFG_BATT_BAR)
    a.mov_b_store(15, 14, MOD_OFF_CFG_SMETER_EN)
    a.mov_b_store(15, 14, MOD_OFF_CFG_SMETER_DEC)  # 3s
    a.mov_b_store(15, 14, MOD_OFF_CFG_FM_UI)
    a.mov_b_store(15, 14, MOD_OFF_CFG_SCOPE_DAY)
    a.mov_b_store(15, 14, MOD_OFF_CFG_SCOPE_PILL)
    a.mov_b_store(15, 14, MOD_OFF_CFG_MM_LIST)
    a.mov_b_store(15, 14, MOD_OFF_CFG_QM_THEME)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_CFG_BATT_RATE)   # Live
    a.rts()
    a.label("prof_chk1")
    a.cmp_imm(1, 1)
    a.bne_b("prof_chk2")
    # Profile 1: Night Stealth (Night theme, Batt 10s, S-Meter 3s, FM Retro, List Menu)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 2)                  # bg = 0 (Night)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, MOD_OFF_CFG_BATT_BAR)
    a.mov_b_store(15, 14, MOD_OFF_CFG_BATT_RATE)   # 10s
    a.mov_b_store(15, 14, MOD_OFF_CFG_SMETER_EN)
    a.mov_b_store(15, 14, MOD_OFF_CFG_SMETER_DEC)  # 3s
    a.mov_b_store(15, 14, MOD_OFF_CFG_FM_UI)
    a.mov_b_store(15, 14, MOD_OFF_CFG_SCOPE_DAY)
    a.mov_b_store(15, 14, MOD_OFF_CFG_SCOPE_PILL)
    a.mov_b_store(15, 14, MOD_OFF_CFG_MM_LIST)
    a.mov_b_store(15, 14, MOD_OFF_CFG_QM_THEME)
    a.rts()
    a.label("prof_chk2")
    a.cmp_imm(2, 1)
    a.bne_b("prof_3")
    # Profile 2: Bench Monitor (Daylight, Batt Live, S-Meter HOLD, DW Pills ON, List Menu)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 2)                  # bg = 1 (Daylight)
    a.mov_b_store(15, 14, MOD_OFF_CFG_BATT_BAR)
    a.mov_b_store(15, 14, MOD_OFF_CFG_SMETER_EN)
    a.mov_b_store(15, 14, MOD_OFF_CFG_FM_UI)
    a.mov_b_store(15, 14, MOD_OFF_CFG_SCOPE_DAY)
    a.mov_b_store(15, 14, MOD_OFF_CFG_SCOPE_PILL)
    a.mov_b_store(15, 14, MOD_OFF_CFG_MM_LIST)
    a.mov_b_store(15, 14, MOD_OFF_CFG_QM_THEME)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_CFG_BATT_RATE)   # Live
    a.mov_l_imm(2, 15)
    a.mov_b_store(15, 14, MOD_OFF_CFG_SMETER_DEC)  # HOLD
    a.rts()
    a.label("prof_3")
    # Profile 3: Classic Minimal (Batt bar OFF, S-Meter Peak OFF, Stock FM, 3x3 Grid)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_CFG_BATT_BAR)
    a.mov_b_store(15, 14, MOD_OFF_CFG_SMETER_EN)
    a.mov_b_store(15, 14, MOD_OFF_CFG_FM_UI)
    a.mov_b_store(15, 14, MOD_OFF_CFG_SCOPE_DAY)
    a.mov_b_store(15, 14, MOD_OFF_CFG_SCOPE_PILL)
    a.mov_b_store(15, 14, MOD_OFF_CFG_MM_LIST)     # Classic 3x3 Grid
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, MOD_OFF_CFG_QM_THEME)    # keep Quick Theme available
    a.rts()

    # 2a. fn_key_boot_sql: latch safe_mode=1 if physical [SQL] (0x0004BE1E bit 0) is held at power-on.
    a.align(4)
    a.label("fn_key_boot_sql")
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.movu_b_ind(15, 14, MOD_OFF_BOOT_WIN)
    a.cmp_imm(0, 14)
    a.beq_b("boot_sql_done")
    a.mov_l_imm(VA_RAM_KEY_MATRIX_VALID, 14)
    a.movu_b_ind(14, 14)
    a.shlr_imm(7, 14)
    a.cmp_imm(0, 14)
    a.beq_b("boot_sql_done")
    a.mov_l_imm(VA_RAM_KEY_MATRIX_ROW0, 14)
    a.movu_b_ind(14, 14)
    a.and_imm(1, 14)
    a.cmp_imm(0, 14)
    a.beq_b("boot_sql_done")
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 15, MOD_OFF_SAFE_MODE)
    a.mov_b_store(14, 15, MOD_OFF_BOOT_KEY)
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 15, MOD_OFF_BOOT_WIN)
    a.mov_b_store(14, 15, MOD_OFF_FLAGS)
    a.label("boot_sql_done")
    a.mov_l_imm(VA_RAM_KEY_MATRIX_VALID, 14)
    a.rts()

    # 2b. fn_key_safemode: latch safe_mode=1 if first key pressed after boot is [SQL] (0x01)
    a.align(4)
    a.label("fn_key_safemode")
    a.mov_l_imm(VA_RAM_KEY_CODE, 6)
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.movu_b_ind(15, 14, MOD_OFF_BOOT_WIN)
    a.cmp_imm(0, 14)
    a.beq_b("key_sm_done")
    a.movu_b_ind(6, 14)
    a.cmp_imm(0, 14)
    a.beq_b("key_sm_done")
    a.mov_b_store(14, 15, MOD_OFF_BOOT_KEY)
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 15, MOD_OFF_BOOT_WIN)
    a.movu_b_ind(6, 14)
    a.cmp_imm(KEY_CODE_SQL, 14)
    a.bne_b("key_sm_done")
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 15, MOD_OFF_SAFE_MODE)
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 15, MOD_OFF_FLAGS)
    a.label("key_sm_done")
    a.rts()

    # 2c. fn_scope_edge_bg: opaque edge freqs ONLY in Dual-Watch/No-Waterfall (R7!=0x21) & CFG_SCOPE_PILL==1
    a.align(4)
    a.label("fn_scope_edge_bg")
    a.mov_l_imm(0, 14)
    a.mov_w_store(14, 0, 0x10)            # stock: MOV.W #0, caller_0xc[SP]
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.movu_b_ind(15, 14, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 14)
    a.bne_b("scope_edge_stock")
    a.movu_b_ind(15, 14, MOD_OFF_CFG_SCOPE_PILL)
    a.cmp_imm(0, 14)
    a.beq_b("scope_edge_stock")
    a.cmp_imm(0x21, 7)                    # R7 == 0x21 -> Single-Band Waterfall (keep transparent)
    a.beq_b("scope_edge_stock")
    a.mov_l_imm(0, 14)
    a.bra_b("scope_edge_write")
    a.label("scope_edge_stock")
    a.mov_l_reg(10, 14)
    a.label("scope_edge_write")
    a.mov_b_store(14, 0, 0x08)
    a.rts()

    # 3. fn_waterfall_hook: Daylight light waterfall backdrop (gated by Safe Mode & CFG_SCOPE_DAY)
    a.align(4)
    a.label("fn_waterfall_hook")
    a.mov_l_reg(1, 15)
    a.mov_l_reg(4, 6)
    a.mov_l_reg(3, 7)
    a.mov_l_reg(2, 8)
    a.mov_l_imm(VA_POS_TABLE, 2)
    a.mov_l_imm(0x30, 1)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 14, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 14)
    a.bne_b("wf_done")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 14, MOD_OFF_CFG_SCOPE_DAY)
    a.cmp_imm(0, 14)
    a.beq_b("wf_done")
    a.mov_l_imm(2, 1)
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 14)
    a.and_imm(1, 14)
    a.mov_l_imm(1, 8)
    a.sub_reg(14, 8)
    a.label("wf_done")
    a.cmp_imm(0, 15)
    a.rts()

    # 4a-5b. Main Menu 11-tile hooks (unchanged, 100% Safe Mode gated)
    a.align(4)
    a.label("fn_mm_count")
    a.mov_l_imm(VA_MENU_LIST_TABLE, 2)
    a.movu_b_indexed(1, 2, 12)
    a.cmp_imm(0, 1)
    a.bne_b("mm_cnt_done")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 14, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 14)
    a.bne_b("mm_cnt_done")
    a.mov_l_imm(11, 12)
    a.label("mm_cnt_done")
    a.rts()

    a.align(4)
    a.label("fn_mm_ptr")
    a.cmp_imm(0, 1)
    a.bne_b("mm_ptr_stock")
    a.mov_l_imm(MOD_RAM_BASE, 2)
    a.movu_b_ind(2, 2, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 2)
    a.bne_b("mm_ptr_stock_reload")
    a.mov_l_imm(mm_children_va, 1)
    a.rts()
    a.label("mm_ptr_stock_reload")
    a.mov_l_imm(VA_MENU_LIST_TABLE, 2)
    a.label("mm_ptr_stock")
    a.mul_imm(12, 1)
    a.add_reg(2, 1)
    a.mov_l_ind(1, 1, 4)
    a.rts()

    a.align(4)
    a.label("fn_mm_save_ptr")
    a.cmp_imm(0, 1)
    a.bne_b("mm_save_stock")
    a.mov_l_imm(MOD_RAM_BASE, 5)
    a.movu_b_ind(5, 5, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 5)
    a.bne_b("mm_save_stock")
    a.mov_l_imm(mm_children_va, 1)
    a.rts()
    a.label("mm_save_stock")
    a.add_reg(1, 2)
    a.mov_l_ind(2, 1, 4)
    a.rts()

    a.align(4)
    a.label("fn_mm_slot_count")
    a.sub_imm(1, 1)
    a.mov_l_imm(10, 15)
    a.mov_l_imm(MOD_RAM_BASE, 5)
    a.movu_b_ind(5, 5, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 5)
    a.bne_b("mm_sc_done")
    a.mov_l_imm(11, 15)
    a.label("mm_sc_done")
    a.rts()

    a.align(4)
    a.label("fn_mm_leaf_icon")
    a.cmp_imm(MOD_LEAF_ID, 7)
    a.bne_b("mm_li_stock")
    a.mov_l_imm(MOD_RAM_BASE, 8)
    a.movu_b_ind(8, 8, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 8)
    a.bne_b("mm_li_stock")
    a.mov_l_imm(icon11_ptr_va, 7)
    a.rts()
    a.label("mm_li_stock")
    a.mul_imm(0x14, 7)
    a.add_reg(3, 7)
    a.add_imm(0x0C, 7)
    a.rts()

    # 6a0. Helper: fn_ess_toggle_inline(R1=hub_sel 0..2) — instant 1-tap toggles on Essentials List rows 0..2
    a.align(4)
    a.label("fn_ess_toggle_inline")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.cmp_imm(0, 1)
    a.bne_b("eti_chk1")
    # Row 0: Theme Daylight (1) <-> Night (0) in stock VA_RAM_BG_COLOR (0x0003D686)
    a.mov_l_imm(VA_RAM_BG_COLOR, 15)
    a.movu_b_ind(15, 2)
    a.mov_l_imm(1, 3)
    a.sub_reg(2, 3)
    a.and_imm(1, 3)
    a.mov_b_store(3, 15)
    a.mov_l_imm(0xFF, 3)
    a.mov_b_store(3, 14, MOD_OFF_MM_DRAWN)
    a.rts()
    a.label("eti_chk1")
    a.cmp_imm(1, 1)
    a.bne_b("eti_row2")
    # Row 1: Main Menu Style (1=List <-> 0=Grid)
    a.movu_b_ind(14, 2, MOD_OFF_CFG_MM_LIST)
    a.mov_l_imm(1, 3)
    a.sub_reg(2, 3)
    a.and_imm(1, 3)
    a.mov_b_store(3, 14, MOD_OFF_CFG_MM_LIST)
    a.mov_l_imm(0xFF, 3)
    a.mov_b_store(3, 14, MOD_OFF_MM_DRAWN)
    a.rts()
    a.label("eti_row2")
    # Row 2: Quick Menu Theme Switch (1=ON <-> 0=OFF)
    a.movu_b_ind(14, 2, MOD_OFF_CFG_QM_THEME)
    a.mov_l_imm(1, 3)
    a.sub_reg(2, 3)
    a.and_imm(1, 3)
    a.mov_b_store(3, 14, MOD_OFF_CFG_QM_THEME)
    a.rts()

    # 6a. Helper: fn_essentials_toggle_opt() — toggles/cycles the currently selected option on SUB_PAGE 1..5
    a.align(4)
    a.label("fn_essentials_toggle_opt")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 1, MOD_OFF_SUB_PAGE)
    a.movu_b_ind(14, 2, MOD_OFF_OPT_SEL)
    # Page 1: Battery Pro (0=bar ON/OFF, 1=rate 0->1->2->0, 2=reset min/max)
    a.cmp_imm(1, 1)
    a.bne_b("tog_chk_p2")
    a.cmp_imm(0, 2)
    a.bne_b("tog_p1_r1")
    a.movu_b_ind(14, 3, MOD_OFF_CFG_BATT_BAR)
    a.mov_l_imm(1, 4)
    a.sub_reg(3, 4)
    a.and_imm(1, 4)
    a.mov_b_store(4, 14, MOD_OFF_CFG_BATT_BAR)
    a.mov_l_imm(0xFE, 4)
    a.mov_b_store(4, 14, MOD_OFF_BATT_DRAWN)
    a.rts()
    a.label("tog_p1_r1")
    a.cmp_imm(1, 2)
    a.bne_b("tog_p1_r2")
    a.movu_b_ind(14, 3, MOD_OFF_CFG_BATT_RATE)
    a.add_imm(1, 3)
    a.cmp_imm(3, 3)
    a.bltu_b("tog_p1_r1_st")
    a.mov_l_imm(0, 3)
    a.label("tog_p1_r1_st")
    a.mov_b_store(3, 14, MOD_OFF_CFG_BATT_RATE)
    a.mov_l_imm(0, 3)
    a.mov_b_store(3, 14, MOD_OFF_BATT_TICK)
    a.rts()
    a.label("tog_p1_r2")
    a.mov_l_imm(0xFF, 3)
    a.mov_b_store(3, 14, MOD_OFF_BATT_MIN)
    a.mov_l_imm(0, 3)
    a.mov_b_store(3, 14, MOD_OFF_BATT_MAX)
    a.rts()

    # Page 2: S-Meter Pro (0=en ON/OFF, 1=decay 0->1->2->0, 2=reset peaks)
    a.label("tog_chk_p2")
    a.cmp_imm(2, 1)
    a.bne_b("tog_chk_p3")
    a.cmp_imm(0, 2)
    a.bne_b("tog_p2_r1")
    a.movu_b_ind(14, 3, MOD_OFF_CFG_SMETER_EN)
    a.mov_l_imm(1, 4)
    a.sub_reg(3, 4)
    a.and_imm(1, 4)
    a.mov_b_store(4, 14, MOD_OFF_CFG_SMETER_EN)
    a.rts()
    a.label("tog_p2_r1")
    a.cmp_imm(1, 2)
    a.bne_b("tog_p2_r2")
    a.movu_b_ind(14, 3, MOD_OFF_CFG_SMETER_DEC)
    a.add_imm(1, 3)
    a.cmp_imm(3, 3)
    a.bltu_b("tog_p2_r1_st")
    a.mov_l_imm(0, 3)
    a.label("tog_p2_r1_st")
    a.mov_b_store(3, 14, MOD_OFF_CFG_SMETER_DEC)
    a.rts()
    a.label("tog_p2_r2")
    a.mov_l_imm(0, 3)
    a.mov_b_store(3, 14, MOD_OFF_SM_A_PEAK)
    a.mov_b_store(3, 14, MOD_OFF_SM_A_TMR)
    a.mov_b_store(3, 14, MOD_OFF_SM_B_PEAK)
    a.mov_b_store(3, 14, MOD_OFF_SM_B_TMR)
    a.rts()

    # Page 3: FM Radio Pro (0=retro UI ON/OFF, 1=band 88-108 / 76-108)
    a.label("tog_chk_p3")
    a.cmp_imm(3, 1)
    a.bne_b("tog_chk_p4")
    a.cmp_imm(0, 2)
    a.bne_b("tog_p3_r1")
    a.movu_b_ind(14, 3, MOD_OFF_CFG_FM_UI)
    a.mov_l_imm(1, 4)
    a.sub_reg(3, 4)
    a.and_imm(1, 4)
    a.mov_b_store(4, 14, MOD_OFF_CFG_FM_UI)
    a.rts()
    a.label("tog_p3_r1")
    a.movu_b_ind(14, 3, MOD_OFF_CFG_FM_BAND)
    a.mov_l_imm(1, 4)
    a.sub_reg(3, 4)
    a.and_imm(1, 4)
    a.mov_b_store(4, 14, MOD_OFF_CFG_FM_BAND)
    a.rts()

    # Page 4: Scope & Display (0=Daylight waterfall ON/OFF, 1=Dual-Watch edge pills ON/OFF)
    a.label("tog_chk_p4")
    a.cmp_imm(4, 1)
    a.bne_b("tog_chk_p5")
    a.cmp_imm(0, 2)
    a.bne_b("tog_p4_r1")
    a.movu_b_ind(14, 3, MOD_OFF_CFG_SCOPE_DAY)
    a.mov_l_imm(1, 4)
    a.sub_reg(3, 4)
    a.and_imm(1, 4)
    a.mov_b_store(4, 14, MOD_OFF_CFG_SCOPE_DAY)
    a.rts()
    a.label("tog_p4_r1")
    a.movu_b_ind(14, 3, MOD_OFF_CFG_SCOPE_PILL)
    a.mov_l_imm(1, 4)
    a.sub_reg(3, 4)
    a.and_imm(1, 4)
    a.mov_b_store(4, 14, MOD_OFF_CFG_SCOPE_PILL)
    a.rts()

    # Page 5: Radio Profiles (0..3 -> instant apply via fn_apply_profile)
    a.label("tog_chk_p5")
    a.cmp_imm(5, 1)
    a.bne_b("tog_done_noop")
    a.mov_l_reg(2, 1)
    a.bra_a("fn_apply_profile")
    a.label("tog_done_noop")
    a.rts()

    # 6b. Helper: fn_trigger_ui_redraw() — sets stub_open=2, dirties prev snapshot & calls VA_REQ_REDRAW
    a.align(4)
    a.label("fn_trigger_ui_redraw")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_l_imm(2, 15)
    a.mov_b_store(15, 14, MOD_OFF_STUB_OPEN)
    a.mov_l_imm(0xFE, 15)
    a.mov_b_store(15, 14, MOD_OFF_HUB_BATT_SIG)
    a.mov_l_imm(0xFFFF, 15)
    a.mov_w_store(15, 14, MOD_OFF_SM_LIVE_SIG)
    a.mov_l_imm(VA_RAM_SNAP_PREV_B1, 1)
    a.movu_b_ind(1, 2)
    a.add_imm(1, 2)
    a.mov_b_store(2, 1)
    a.bra_a(VA_REQ_REDRAW)

    # 6c. fn_mm_nav: 11-item Main Menu (Scrollable List OR 3x3 Grid) + Scrollable 9-item Essentials List & Sub-Pages!
    a.align(4)
    a.label("fn_mm_nav")
    a.push_l(6)
    a.mov_l_reg(1, 6)                     # R6 = dir (0=DOWN, 1=UP, 2=LEFT, 3=RIGHT)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.beq_b("mm_nav_not_safe")
    a.bra_a(VA_MM_NAV_STOCK_CONT)
    a.label("mm_nav_not_safe")
    a.movu_b_ind(14, 15, MOD_OFF_STUB_OPEN)
    a.cmp_imm(0, 15)
    a.beq_b("mm_nav_not_ess")
    a.bra_a("mm_nav_in_ess")
    a.label("mm_nav_not_ess")
    a.cmp_imm(4, 6)
    a.bltu_b("mm_nav_valid_dir")
    a.bra_a("mm_nav_ret5")
    a.label("mm_nav_valid_dir")
    a.mov_l_imm(1, 1)
    a.bsr_a(VA_MM_NAV_SOUND)
    a.mov_l_imm(VA_MM_CURSOR_RAM, 15)
    a.movu_w_ind(15, 5)
    a.cmp_imm(11, 5)
    a.bltu_b("mm_nav_ok_cur")
    a.mov_l_imm(0, 5)
    a.label("mm_nav_ok_cur")
    # Check Main Menu mode: CFG_MM_LIST==1 -> smooth 11-item vertical list; 0 -> classic 3x3 Grid
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 4, MOD_OFF_CFG_MM_LIST)
    a.cmp_imm(0, 4)
    a.beq_b("mm_nav_grid")
    # List navigation: dir 0(DOWN)/3(RIGHT) -> +1 mod 11; dir 1(UP)/2(LEFT) -> -1 mod 11
    a.mov_l_reg(5, 4)
    a.cmp_imm(0, 6)
    a.beq_b("mm_list_inc")
    a.cmp_imm(3, 6)
    a.beq_b("mm_list_inc")
    # Decrement with wrap (0 -> 10)
    a.cmp_imm(0, 4)
    a.bne_b("mm_list_dec")
    a.mov_l_imm(11, 4)
    a.label("mm_list_dec")
    a.sub_imm(1, 4)
    a.bra_b("mm_list_clamp_top")
    a.label("mm_list_inc")
    a.add_imm(1, 4)
    a.cmp_imm(11, 4)
    a.bltu_b("mm_list_clamp_top")
    a.mov_l_imm(0, 4)
    a.label("mm_list_clamp_top")
    # Clamp MOD_OFF_MM_TOP (0..5) so cursor R4 stays inside [top, top + 5]
    a.movu_b_ind(14, 5, MOD_OFF_MM_TOP)
    a.cmp_reg(5, 4)
    a.bgeu_b("mm_top_chk_hi")
    a.mov_l_reg(4, 5)                     # top = cursor
    a.bra_b("mm_top_st")
    a.label("mm_top_chk_hi")
    a.add_simm8(5, 5, 1)                  # R1 = top + 5
    a.cmp_reg(1, 4)
    a.bleu_b("mm_top_st")
    a.mov_l_reg(4, 5)
    a.sub_imm(5, 5)                       # top = cursor - 5
    a.label("mm_top_st")
    a.mov_b_store(5, 14, MOD_OFF_MM_TOP)
    a.mov_l_imm(0xFF, 1)
    a.mov_b_store(1, 14, MOD_OFF_MM_DRAWN)
    a.bra_b("mm_nav_commit")

    a.label("mm_nav_grid")
    a.mov_l_reg(6, 14)
    a.mul_imm(11, 14)
    a.add_reg(5, 14)
    a.mov_l_imm(nav_table_va, 4)
    a.movu_b_indexed(14, 4, 4)
    a.label("mm_nav_commit")
    a.mov_w_store(4, 15)
    a.mov_l_imm(VA_MM_TOP_RAM, 14)
    a.mov_w_store_imm(0, 14)
    a.bsr_a(VA_MM_SAVE_SEL)
    a.mov_l_imm(VA_RAM_SNAP_PREV_B1, 1)
    a.movu_b_ind(1, 2)
    a.add_imm(1, 2)
    a.mov_b_store(2, 1)
    a.bsr_a(VA_REQ_REDRAW)
    a.label("mm_nav_ret5")
    a.mov_l_imm(5, 1)
    a.rtsd(4, 6, 6)
    a.label("mm_nav_stock")
    a.bra_a(VA_MM_NAV_STOCK_CONT)
    a.label("mm_nav_in_ess_tramp")
    a.bra_a("mm_nav_in_ess")

    # Interactive navigation while inside ID52Mod Essentials (stub_open != 0)
    a.label("mm_nav_in_ess")
    a.cmp_imm(4, 6)
    a.bgeu_b("mm_nav_ret5")
    a.mov_l_imm(1, 1)
    a.bsr_a(VA_MM_NAV_SOUND)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SUB_PAGE)
    a.cmp_imm(0, 15)
    a.bne_b("mm_nav_ess_page")
    # 9-item Scrollable Essentials List: UP/DOWN moves cursor 0..8; LEFT/RIGHT toggles inline rows 0..2!
    a.movu_b_ind(14, 4, MOD_OFF_HUB_SEL)
    a.cmp_imm(2, 6)
    a.bltu_b("mm_nav_hub_ud")
    # LEFT/RIGHT: if hub_sel < 3 -> toggle inline option immediately!
    a.cmp_imm(3, 4)
    a.bgeu_b("mm_nav_ret5")
    a.mov_l_reg(4, 1)
    a.bsr_a("fn_ess_toggle_inline")
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a("mm_nav_ret5")
    a.label("mm_nav_hub_ud")
    a.cmp_imm(0, 6)                       # dir == 0 -> DOWN (+1)
    a.bne_b("mm_nav_hub_up")
    a.add_imm(1, 4)
    a.cmp_imm(9, 4)
    a.bltu_b("mm_nav_hub_clamp")
    a.mov_l_imm(0, 4)
    a.bra_b("mm_nav_hub_clamp")
    a.label("mm_nav_hub_up")
    a.cmp_imm(0, 4)
    a.bne_b("mm_nav_hub_dec")
    a.mov_l_imm(9, 4)
    a.label("mm_nav_hub_dec")
    a.sub_imm(1, 4)
    a.label("mm_nav_hub_clamp")
    a.mov_b_store(4, 14, MOD_OFF_HUB_SEL)
    # Clamp MOD_OFF_HUB_TOP (0..3) so hub_sel R4 stays inside [hub_top, hub_top + 5]
    a.movu_b_ind(14, 5, MOD_OFF_HUB_TOP)
    a.cmp_reg(5, 4)
    a.bgeu_b("hub_top_chk_hi")
    a.mov_l_reg(4, 5)
    a.bra_b("hub_top_st")
    a.label("hub_top_chk_hi")
    a.add_simm8(5, 5, 1)
    a.cmp_reg(1, 4)
    a.bleu_b("hub_top_st")
    a.mov_l_reg(4, 5)
    a.sub_imm(5, 5)
    a.label("hub_top_st")
    a.mov_b_store(5, 14, MOD_OFF_HUB_TOP)
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a("mm_nav_ret5")

    # Module / Profile page navigation (SUB_PAGE 1..5): UP/DOWN moves row, LEFT/RIGHT toggles/applies!
    a.label("mm_nav_ess_page")
    a.cmp_imm(6, 15)                      # Page 6 (About) is read-only info
    a.beq_b("mm_nav_ess_ret_tramp")
    a.cmp_imm(2, 6)
    a.bltu_b("mm_nav_page_ud")
    a.bsr_a("fn_essentials_toggle_opt")
    a.bsr_a("fn_trigger_ui_redraw")
    a.label("mm_nav_ess_ret_tramp")
    a.bra_a("mm_nav_ret5")
    a.label("mm_nav_page_ud")
    # max_rows: 3 for pages 1 & 2, 2 for pages 3 & 4, 4 for page 5 (Profiles)
    a.mov_l_imm(4, 5)
    a.cmp_imm(5, 15)
    a.beq_b("mm_nav_rows_ok")
    a.mov_l_imm(3, 5)
    a.cmp_imm(3, 15)
    a.bltu_b("mm_nav_rows_ok")
    a.mov_l_imm(2, 5)
    a.label("mm_nav_rows_ok")
    a.movu_b_ind(14, 4, MOD_OFF_OPT_SEL)
    a.cmp_imm(0, 6)                       # dir == 0 -> DOWN (+1)
    a.bne_b("mm_nav_page_up")
    a.add_imm(1, 4)
    a.cmp_reg(5, 4)
    a.bltu_b("mm_nav_opt_st")
    a.mov_l_imm(0, 4)
    a.bra_b("mm_nav_opt_st")
    a.label("mm_nav_page_up")
    a.cmp_imm(0, 4)
    a.bne_b("mm_nav_opt_dec")
    a.mov_l_reg(5, 4)
    a.label("mm_nav_opt_dec")
    a.sub_imm(1, 4)
    a.label("mm_nav_opt_st")
    a.mov_b_store(4, 14, MOD_OFF_OPT_SEL)
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a("mm_nav_ret5")

    # 7a. fn_mm_chk: treat leaf 0x01FF as always enabled (return 0)
    a.align(4)
    a.label("fn_mm_chk")
    a.movu_w_reg(7, 14)
    a.cmp_imm(MOD_LEAF_ID, 14)
    a.bne_b("mm_chk_stock")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 14, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 14)
    a.bne_b("mm_chk_stock")
    a.bra_a(VA_MM_CHK_ENABLED)
    a.label("mm_chk_stock")
    a.movu_b_reg(1, 14)
    a.cmp_imm(0, 14)
    a.bra_a(VA_MM_CHK_STOCK_CONT)

    # 7b. fn_mm_ent: ENT opens Essentials List, toggles inline rows 0..2, opens Sub-Pages 1..6, or toggles Options!
    a.align(4)
    a.label("fn_mm_ent")
    a.cmp_imm(MOD_LEAF_ID, 14)
    a.bne_b("mm_ent_stock")
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.movu_b_ind(15, 1, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 1)
    a.bne_b("mm_ent_stock")
    a.movu_b_ind(15, 1, MOD_OFF_STUB_OPEN)
    a.cmp_imm(0, 1)
    a.bne_b("mm_ent_already_open")
    # Open 9-item Essentials List
    a.mov_l_imm(0, 2)
    a.mov_b_store(2, 15, MOD_OFF_SUB_PAGE)
    a.mov_b_store(2, 15, MOD_OFF_OPT_SEL)
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a(VA_MM_ENT_EPILOGUE)
    a.label("mm_ent_already_open")
    a.movu_b_ind(15, 1, MOD_OFF_SUB_PAGE)
    a.cmp_imm(0, 1)
    a.bne_b("mm_ent_in_page")
    # Essentials List: rows 0..2 toggle inline; rows 3..8 open sub_page (hub_sel - 2 = 1..6)!
    a.movu_b_ind(15, 2, MOD_OFF_HUB_SEL)
    a.cmp_imm(3, 2)
    a.bgeu_b("mm_ent_open_sub")
    a.mov_l_reg(2, 1)
    a.bsr_a("fn_ess_toggle_inline")
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a(VA_MM_ENT_EPILOGUE)
    a.label("mm_ent_open_sub")
    a.sub_imm(2, 2)                       # 3->1(Batt), 4->2(S-Meter), 5->3(FM), 6->4(Scope), 7->5(Profiles), 8->6(About)
    a.mov_b_store(2, 15, MOD_OFF_SUB_PAGE)
    a.mov_l_imm(0, 2)
    a.mov_b_store(2, 15, MOD_OFF_OPT_SEL)
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a(VA_MM_ENT_EPILOGUE)
    a.label("mm_ent_in_page")
    # Page 6 (About): ENT returns to Essentials List
    a.cmp_imm(6, 1)
    a.bne_b("mm_ent_toggle_sub")
    a.mov_l_imm(0, 2)
    a.mov_b_store(2, 15, MOD_OFF_SUB_PAGE)
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a(VA_MM_ENT_EPILOGUE)
    a.label("mm_ent_toggle_sub")
    a.bsr_a("fn_essentials_toggle_opt")
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a(VA_MM_ENT_EPILOGUE)
    a.label("mm_ent_stock")
    a.mov_l_imm(VA_LEAF_TABLE, 15)
    a.bra_a(VA_MM_ENT_STOCK_CONT)

    # 7c. fn_mm_back: CLR steps back Module/Profile/About Page -> Essentials List -> Main Menu cleanly!
    a.align(4)
    a.label("fn_mm_back")
    a.mov_l_imm(MOD_RAM_BASE, 6)
    a.movu_b_ind(6, 14, MOD_OFF_STUB_OPEN)
    a.cmp_imm(0, 14)
    a.beq_b("mm_back_stock")
    a.movu_b_ind(6, 14, MOD_OFF_SUB_PAGE)
    a.cmp_imm(0, 14)
    a.beq_b("mm_back_to_main")
    # Sub-page -> return to 9-item Essentials List
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 6, MOD_OFF_SUB_PAGE)
    a.mov_b_store(14, 6, MOD_OFF_OPT_SEL)
    a.bsr_a("fn_trigger_ui_redraw")
    a.rtsd(0x10, 6, 9)
    a.label("mm_back_to_main")
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 6, MOD_OFF_STUB_OPEN)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 6, MOD_OFF_REDRAW_MM)
    a.mov_l_imm(0xFF, 14)
    a.mov_b_store(14, 6, MOD_OFF_MM_DRAWN)
    a.mov_l_imm(VA_RAM_SNAP_PREV_B1, 1)
    a.movu_b_ind(1, 2)
    a.add_imm(1, 2)
    a.mov_b_store(2, 1)
    a.bsr_a(VA_REQ_REDRAW)
    a.rtsd(0x10, 6, 9)
    a.label("mm_back_stock")
    a.mov_l_imm(VA_SETTINGS_BASE, 6)
    a.bra_a(VA_SCREEN_POP_CONT)

    # 7d. fn_mm_close_clear: clear all ID52Mod menu state when closing menus
    a.align(4)
    a.label("fn_mm_close_clear")
    a.mov_l_imm(MOD_RAM_BASE, 6)
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 6, MOD_OFF_STUB_OPEN)
    a.mov_b_store(14, 6, MOD_OFF_REDRAW_MM)
    a.mov_b_store(14, 6, MOD_OFF_SUB_PAGE)
    a.mov_l_imm(0xFF, 14)
    a.mov_b_store(14, 6, MOD_OFF_MM_DRAWN)
    a.mov_l_imm(VA_SETTINGS_BASE, 6)
    a.rts()

    # 8a-helper. fn_draw_opt_val(R1=str_ptr_6b, R2=row_idx, R11=ess_meta_va)
    a.align(4)
    a.label("fn_draw_opt_val")
    a.add_simm8(-0x10, 0, 0)
    a.shll_imm(3, 2)
    a.mov_l_ind(11, 14, 0x18)             # row_val_rects_va
    a.add_reg(2, 14)                      # R14 = &row_val_rects[row_idx]
    a.mov_l_imm(6, 2)                     # len = 6
    a.mov_l_imm(3, 3)                     # Font 3 (21 px)
    a.mov_l_imm(0, 4)                     # align = 0
    a.mov_l_store(4, 0, 0x00)             # Ramp 0
    a.mov_b_store(4, 0, 0x04)             # opaque
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 0, 0x05)            # ASCII
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)
    a.add_simm8(0x10, 0, 0)
    a.rts()

    # 8a-helper2. fn_draw_sel_border(R1=x0, R2=y0, R3=w, R4=h, R5=rgb565) — 3px frame
    a.align(4)
    a.label("fn_draw_sel_border")
    a.pushm(6, 10)
    a.mov_l_reg(1, 6)                     # x0
    a.mov_l_reg(2, 7)                     # y0
    a.mov_l_reg(3, 8)                     # w
    a.mov_l_reg(4, 9)                     # h
    a.mov_l_reg(5, 10)                    # color
    # Top edge (x0, y0, w, 3)
    a.mov_l_imm(3, 4)
    a.bsr_a("fn_fill_fb_rect")
    # Bottom edge (x0, y0 + h - 3, w, 3)
    a.mov_l_reg(6, 1)
    a.mov_l_reg(7, 2)
    a.add_reg(9, 2)
    a.sub_imm(3, 2)
    a.mov_l_reg(8, 3)
    a.mov_l_imm(3, 4)
    a.mov_l_reg(10, 5)
    a.bsr_a("fn_fill_fb_rect")
    # Left edge (x0, y0, 3, h)
    a.mov_l_reg(6, 1)
    a.mov_l_reg(7, 2)
    a.mov_l_imm(3, 3)
    a.mov_l_reg(9, 4)
    a.mov_l_reg(10, 5)
    a.bsr_a("fn_fill_fb_rect")
    # Right edge (x0 + w - 3, y0, 3, h)
    a.mov_l_reg(6, 1)
    a.add_reg(8, 1)
    a.sub_imm(3, 1)
    a.mov_l_reg(7, 2)
    a.mov_l_imm(3, 3)
    a.mov_l_reg(9, 4)
    a.mov_l_reg(10, 5)
    a.bsr_a("fn_fill_fb_rect")
    a.rtsd(0x14, 6, 10)

    # 8a-helper3. fn_draw_ess_page_opts(R1=sub_page 1..4, R11=ess_meta_va)
    a.align(4)
    a.label("fn_draw_ess_page_opts")
    a.pushm(6, 8)
    a.mov_l_reg(1, 6)                     # R6 = sub_page (1..4)
    a.mov_l_imm(MOD_RAM_BASE, 7)
    # Draw selection frame around selected row OPT_SEL (y = 130 + opt*36, x=12, w=296, h=32)
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 14)
    a.and_imm(1, 14)
    a.mov_l_imm(RGB565_HUB_SEL_DAY, 8)
    a.cmp_imm(0, 14)
    a.beq_b("ess_opt_col_ok")
    a.mov_l_imm(RGB565_HUB_SEL_NIGHT, 8)
    a.label("ess_opt_col_ok")
    a.movu_b_ind(7, 2, MOD_OFF_OPT_SEL)
    a.mul_imm(36, 2)
    a.mov_l_imm(130, 14)
    a.add_reg(14, 2)                      # y0 = 130 + opt_sel * 36
    a.mov_l_imm(12, 1)
    a.mov_l_imm(296, 3)
    a.mov_l_imm(32, 4)
    a.mov_l_reg(8, 5)
    a.bsr_a("fn_draw_sel_border")

    # Page 1: Battery Pro (row0=BAR ON/OFF, row1=RATE LIVE/10s/1m, row2=[ENT])
    a.cmp_imm(1, 6)
    a.bne_b("ess_opts_p2")
    a.movu_b_ind(7, 14, MOD_OFF_CFG_BATT_BAR)
    a.mov_l_ind(11, 1, 0x1C)              # "ON    "
    a.cmp_imm(0, 14)
    a.bne_b("ess_p1_r0_ok")
    a.mov_l_ind(11, 1, 0x20)              # "OFF   "
    a.label("ess_p1_r0_ok")
    a.mov_l_imm(0, 2)
    a.bsr_a("fn_draw_opt_val")
    a.movu_b_ind(7, 14, MOD_OFF_CFG_BATT_RATE)
    a.mov_l_ind(11, 1, 0x24)              # "LIVE  "
    a.cmp_imm(1, 14)
    a.bne_b("ess_p1_r1_c2")
    a.mov_l_ind(11, 1, 0x28)              # "10 SEC"
    a.bra_b("ess_p1_r1_ok")
    a.label("ess_p1_r1_c2")
    a.cmp_imm(2, 14)
    a.bne_b("ess_p1_r1_ok")
    a.mov_l_ind(11, 1, 0x2C)              # "1 MIN "
    a.label("ess_p1_r1_ok")
    a.mov_l_imm(1, 2)
    a.bsr_a("fn_draw_opt_val")
    a.mov_l_ind(11, 1, 0x44)              # "[ENT] "
    a.mov_l_imm(2, 2)
    a.bsr_a("fn_draw_opt_val")
    a.bra_a("ess_opts_done")

    # Page 2: S-Meter Pro (row0=PEAK ON/OFF, row1=DECAY 1s/3s/HOLD, row2=[ENT])
    a.label("ess_opts_p2")
    a.cmp_imm(2, 6)
    a.bne_b("ess_opts_p3")
    a.movu_b_ind(7, 14, MOD_OFF_CFG_SMETER_EN)
    a.mov_l_ind(11, 1, 0x1C)
    a.cmp_imm(0, 14)
    a.bne_b("ess_p2_r0_ok")
    a.mov_l_ind(11, 1, 0x20)
    a.label("ess_p2_r0_ok")
    a.mov_l_imm(0, 2)
    a.bsr_a("fn_draw_opt_val")
    a.movu_b_ind(7, 14, MOD_OFF_CFG_SMETER_DEC)
    a.mov_l_ind(11, 1, 0x30)              # "1 SEC "
    a.cmp_imm(1, 14)
    a.bne_b("ess_p2_r1_c2")
    a.mov_l_ind(11, 1, 0x34)              # "3 SEC "
    a.bra_b("ess_p2_r1_ok")
    a.label("ess_p2_r1_c2")
    a.cmp_imm(2, 14)
    a.bne_b("ess_p2_r1_ok")
    a.mov_l_ind(11, 1, 0x38)              # "HOLD  "
    a.label("ess_p2_r1_ok")
    a.mov_l_imm(1, 2)
    a.bsr_a("fn_draw_opt_val")
    a.mov_l_ind(11, 1, 0x44)              # "[ENT] "
    a.mov_l_imm(2, 2)
    a.bsr_a("fn_draw_opt_val")
    a.bra_a("ess_opts_done")

    # Page 3: FM Radio Pro (row0=FM UI ON/OFF, row1=88-108 / 76-108)
    a.label("ess_opts_p3")
    a.cmp_imm(3, 6)
    a.bne_b("ess_opts_p4")
    a.movu_b_ind(7, 14, MOD_OFF_CFG_FM_UI)
    a.mov_l_ind(11, 1, 0x1C)
    a.cmp_imm(0, 14)
    a.bne_b("ess_p3_r0_ok")
    a.mov_l_ind(11, 1, 0x20)
    a.label("ess_p3_r0_ok")
    a.mov_l_imm(0, 2)
    a.bsr_a("fn_draw_opt_val")
    a.movu_b_ind(7, 14, MOD_OFF_CFG_FM_BAND)
    a.mov_l_ind(11, 1, 0x3C)              # "88-108"
    a.cmp_imm(0, 14)
    a.beq_b("ess_p3_r1_ok")
    a.mov_l_ind(11, 1, 0x40)              # "76-108"
    a.label("ess_p3_r1_ok")
    a.mov_l_imm(1, 2)
    a.bsr_a("fn_draw_opt_val")
    a.bra_b("ess_opts_done")

    # Page 4: Scope & Display (row0=DAYLIGHT WF ON/OFF, row1=DW PILLS ON/OFF)
    a.label("ess_opts_p4")
    a.movu_b_ind(7, 14, MOD_OFF_CFG_SCOPE_DAY)
    a.mov_l_ind(11, 1, 0x1C)
    a.cmp_imm(0, 14)
    a.bne_b("ess_p4_r0_ok")
    a.mov_l_ind(11, 1, 0x20)
    a.label("ess_p4_r0_ok")
    a.mov_l_imm(0, 2)
    a.bsr_a("fn_draw_opt_val")
    a.movu_b_ind(7, 14, MOD_OFF_CFG_SCOPE_PILL)
    a.mov_l_ind(11, 1, 0x1C)
    a.cmp_imm(0, 14)
    a.bne_b("ess_p4_r1_ok")
    a.mov_l_ind(11, 1, 0x20)
    a.label("ess_p4_r1_ok")
    a.mov_l_imm(1, 2)
    a.bsr_a("fn_draw_opt_val")
    a.label("ess_opts_done")
    a.rtsd(0x0C, 6, 8)

    # 8a-helper4. fn_draw_smeter_page_live(R11=ess_meta_va) — formats "A:09/09  B:03/07" on Page 2
    a.align(4)
    a.label("fn_draw_smeter_page_live")
    a.add_simm8(-0x24, 0, 0)              # [SP..0x0F]=draw_text args, 0x10..0x21[SP]=18B ASCII
    a.mov_l_imm(MOD_RAM_BASE, 14)
    # Write "A:XX/YY   B:XX/YY " (18 bytes)
    a.mov_l_imm(0x41, 15)                 # 'A'
    a.mov_b_store(15, 0, 0x10)
    a.mov_l_imm(0x3A, 15)                 # ':'
    a.mov_b_store(15, 0, 0x11)
    a.mov_b_store(15, 0, 0x1B)
    a.mov_l_imm(0x2F, 15)                 # '/'
    a.mov_b_store(15, 0, 0x14)
    a.mov_b_store(15, 0, 0x1E)
    a.mov_l_imm(0x20, 15)                 # ' '
    a.mov_b_store(15, 0, 0x17)
    a.mov_b_store(15, 0, 0x18)
    a.mov_b_store(15, 0, 0x19)
    a.mov_b_store(15, 0, 0x21)
    a.mov_l_imm(0x42, 15)                 # 'B'
    a.mov_b_store(15, 0, 0x1A)
    # Format 4 two-digit values (00..14) via inline helper loop
    for ram_off, sp_off in (
        (MOD_OFF_SM_A_CURR, 0x12),
        (MOD_OFF_SM_A_PEAK, 0x15),
        (MOD_OFF_SM_B_CURR, 0x1C),
        (MOD_OFF_SM_B_PEAK, 0x1F),
    ):
        a.movu_b_ind(14, 1, ram_off)
        a.mov_l_reg(1, 2)
        a.divu_imm(10, 2)                 # tens (0..1)
        a.mov_l_reg(2, 3)
        a.mul_imm(10, 3)
        a.sub_reg(3, 1)                   # ones (0..9)
        a.add_simm8(0x30, 2, 2)
        a.add_simm8(0x30, 1, 1)
        a.mov_b_store(2, 0, sp_off)
        a.mov_b_store(1, 0, sp_off + 1)
    a.add_simm8(0x10, 0, 1)               # R1 = buf
    a.mov_l_imm(18, 2)                    # len = 18
    a.mov_l_imm(2, 3)                     # Font 2 (18 px)
    a.mov_l_imm(0, 4)
    a.mov_l_store(4, 0, 0x00)             # Ramp 0
    a.mov_b_store(4, 0, 0x04)             # opaque
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 0, 0x05)            # ASCII
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(11, 15, 0x0C)             # rect_smeter_live
    a.mov_l_store(15, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)
    a.add_simm8(0x24, 0, 0)
    a.rts()

    # 8a-helper3. fn_draw_str_entry(R1=entry_8b_ptr, R2=ramp_id, R3=rect_ptr) — Font 3 Shift-JIS/ASCII text draw
    a.align(4)
    a.label("fn_draw_str_entry")
    a.add_simm8(-0x10, 0, 0)
    a.mov_l_store(2, 0, 0x00)             # ramp_id (10=normal list, 12=selected/header, 0=card)
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 0, 0x04)            # opaque = 0 (fills Ramp paper seamlessly)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 0, 0x05)            # sjis = 1 (handles both ASCII & 2-byte Shift-JIS Cyrillic)
    a.mov_b_store(14, 0, 0x06)
    a.mov_l_store(3, 0, 0x08)             # rect_ptr
    a.mov_w_store(14, 0, 0x0C)            # scroll = 0
    a.mov_l_ind(1, 2, 4)                  # R2 = byte_len
    a.mov_l_ind(1, 1, 0)                  # R1 = str_ptr
    a.mov_l_imm(3, 3)                     # Font 3 (21 px)
    a.mov_l_imm(0, 4)                     # align = 0 (left)
    a.bsr_a(VA_DRAW_TEXT)
    a.add_simm8(0x10, 0, 0)
    a.rts()

    # 8a-helper4. fn_draw_list_hdr(R1=hdr_str_idx, R2=cur_1based, R3=total_cnt)
    # Expects R9=theme(0/1), R11=list_meta_va; preserves R6..R13.
    a.align(4)
    a.label("fn_draw_list_hdr")
    a.pushm(6, 8)
    a.mov_l_reg(1, 6)                     # hdr_str_idx
    a.mov_l_reg(2, 7)                     # cur_1based (1..11)
    a.mov_l_reg(3, 8)                     # total_cnt (9 or 11)
    # Fill header bar (0, 0, 320, 35) in Ramp 12 Teal/Amber
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(35, 4)
    a.mov_l_imm(RGB565_LIST_HDR_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dlh_col_ok")
    a.mov_l_imm(RGB565_LIST_HDR_NIGHT, 5)
    a.label("dlh_col_ok")
    a.bsr_a("fn_fill_fb_rect")
    # Draw header title (Ramp 12)
    a.mov_l_reg(6, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x10)             # hdr_strs_va
    a.add_reg(14, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_ind(11, 3, 0x28)              # rect_hdr_title_va
    a.bsr_a("fn_draw_str_entry")
    # Format "NN/MM" on stack (5 bytes) & draw right counter in Ramp 12
    a.add_simm8(-0x18, 0, 0)
    # cur tens & ones
    a.mov_l_reg(7, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 7)                      # R7 = cur % 10
    a.add_simm8(0x30, 14, 14)
    a.mov_b_store(14, 0, 0x10)
    a.add_simm8(0x30, 7, 7)
    a.mov_b_store(7, 0, 0x11)
    a.mov_l_imm(0x2F, 14)                 # '/'
    a.mov_b_store(14, 0, 0x12)
    # tot tens & ones
    a.mov_l_reg(8, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 8)
    a.add_simm8(0x30, 14, 14)
    a.mov_b_store(14, 0, 0x13)
    a.add_simm8(0x30, 8, 8)
    a.mov_b_store(8, 0, 0x14)
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 0, 0x15)
    a.add_simm8(0x10, 0, 1)               # str_ptr = SP + 0x10
    a.mov_l_imm(5, 2)                     # len = 5
    a.mov_l_imm(3, 3)                     # Font 3
    a.mov_l_imm(0, 4)
    a.mov_l_imm(12, 15)
    a.mov_l_store(15, 0, 0x00)            # Ramp 12
    a.mov_b_store(4, 0, 0x04)             # opaque
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 0, 0x05)            # sjis=1
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(11, 15, 0x2C)             # rect_hdr_cnt_va
    a.mov_l_store(15, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)
    a.add_simm8(0x18, 0, 0)
    a.rtsd(0x0C, 6, 8)

    # 8a-helper5. fn_draw_mm_list(): procedural 11-item Scrollable Main Menu List (6 visible rows + scrollbar)!
    # Called from fn_draw_stub_check when stub_open==0 && CFG_MM_LIST==1; exits via VA_DRAW_MM_EPILOGUE.
    a.align(4)
    a.label("fn_draw_mm_list")
    a.mov_l_imm(list_meta_va, 11)
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 9)
    a.and_imm(1, 9)                       # R9 = theme (0=Day, 1=Night)
    a.mov_l_imm(VA_RAM_LANG, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)                      # R10 = lang (0=EN, 1=RU)
    # Read cursor (0..10) & clamp mm_top (0..5)
    a.mov_l_imm(VA_MM_CURSOR_RAM, 14)
    a.movu_w_ind(14, 6)                   # R6 = cursor (0..10)
    a.cmp_imm(11, 6)
    a.bltu_b("mml_cur_ok")
    a.mov_l_imm(0, 6)
    a.label("mml_cur_ok")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 7, MOD_OFF_MM_TOP)   # R7 = mm_top (0..5)
    a.cmp_imm(6, 7)
    a.bltu_b("mml_top_inb")
    a.mov_l_imm(0, 7)
    a.label("mml_top_inb")
    a.cmp_reg(7, 6)
    a.bgeu_b("mml_top_hi")
    a.mov_l_reg(6, 7)
    a.bra_b("mml_top_ok")
    a.label("mml_top_hi")
    a.add_simm8(5, 7, 15)
    a.cmp_reg(15, 6)
    a.bleu_b("mml_top_ok")
    a.mov_l_reg(6, 7)
    a.sub_imm(5, 7)
    a.label("mml_top_ok")
    a.mov_b_store(7, 14, MOD_OFF_MM_TOP)
    # Compute idle signature = (cursor<<2) | (theme<<1) | lang; skip if unchanged & R1==0 & REDRAW_MM==0
    a.mov_l_reg(6, 15)
    a.shll_imm(2, 15)
    a.mov_l_reg(9, 12)
    a.shll_imm(1, 12)
    a.add_reg(12, 15)
    a.add_reg(10, 15)
    a.and_imm(0xFF, 15)
    a.cmp_imm(0, 1)
    a.bne_b("mml_paint")
    a.movu_b_ind(14, 12, MOD_OFF_REDRAW_MM)
    a.cmp_imm(0, 12)
    a.bne_b("mml_paint")
    a.movu_b_ind(14, 12, MOD_OFF_MM_DRAWN)
    a.cmp_reg(12, 15)
    a.bne_b("mml_paint")
    a.bra_a(VA_DRAW_MM_EPILOGUE)

    a.label("mml_paint")
    a.mov_b_store(15, 14, MOD_OFF_MM_DRAWN)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_REDRAW_MM)
    # Clear entire 320x280 framebuffer to Ramp 10 canvas paper (White Day / Black Night)
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(280, 4)
    a.mov_l_imm(RGB565_LIST_BG_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("mml_bg_ok")
    a.mov_l_imm(RGB565_LIST_BG_NIGHT, 5)
    a.label("mml_bg_ok")
    a.bsr_a("fn_fill_fb_rect")
    # Draw header ("Main Menu" / "Главное меню" + "NN/11")
    a.mov_l_reg(10, 1)                    # hdr_idx = 0 (EN) or 1 (RU)
    a.add_simm8(1, 6, 2)                  # cur_1based = cursor + 1
    a.mov_l_imm(11, 3)
    a.bsr_a("fn_draw_list_hdr")
    # Loop R8 = 0..5 visible rows (Y = 38 + R8 * 39, height 39 px)
    a.mov_l_imm(0, 8)
    a.label("mml_row_loop")
    a.mov_l_reg(7, 12)
    a.add_reg(8, 12)                      # R12 = item_idx = mm_top + R8 (0..10)
    a.mov_l_reg(8, 13)
    a.mul_imm(39, 13)
    a.add_simm8(38, 13, 13)               # R13 = ry = 38 + R8 * 39
    # Selected row fill vs divider line
    a.cmp_reg(6, 12)
    a.bne_b("mml_row_norm")
    a.mov_l_imm(0, 1)
    a.mov_l_reg(13, 2)
    a.mov_l_imm(305, 3)
    a.mov_l_imm(38, 4)
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("mml_sel_col")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.label("mml_sel_col")
    a.bsr_a("fn_fill_fb_rect")
    a.bra_b("mml_row_icon")
    a.label("mml_row_norm")
    a.mov_l_imm(0, 1)
    a.add_simm8(38, 13, 2)
    a.mov_l_imm(305, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("mml_div_col")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("mml_div_col")
    a.bsr_a("fn_fill_fb_rect")
    # Blit 28x28 icon at (10, ry + 5)
    a.label("mml_row_icon")
    a.mov_l_reg(9, 14)
    a.mul_imm(11, 14)
    a.add_reg(12, 14)                     # bank*11 + item_idx
    a.mov_l_ind(11, 15, 0x00)             # mm_icons_va
    a.mov_l_indexed(14, 15, 1)            # rle_ptr
    a.mov_l_imm(10, 2)
    a.add_simm8(5, 13, 3)
    a.mov_l_imm(28, 4)
    a.bsr_a("fn_rle_blit_rect")
    # Draw title in Ramp 12 (selected) or Ramp 10 (normal)
    a.mov_l_reg(10, 1)
    a.mul_imm(11, 1)
    a.add_reg(12, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x08)             # mm_titles_va
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)
    a.cmp_reg(6, 12)
    a.bne_b("mml_ramp_ok")
    a.mov_l_imm(12, 2)
    a.label("mml_ramp_ok")
    a.mov_l_reg(8, 3)
    a.shll_imm(3, 3)
    a.mov_l_ind(11, 14, 0x34)             # mm_row_rects_va
    a.add_reg(14, 3)
    a.bsr_a("fn_draw_str_entry")
    # Draw ">" chevron on right
    a.mov_l_ind(11, 1, 0x18)              # val_strs_va
    a.add_simm8(12 * 8, 1, 1)             # entry 12 = ">"
    a.mov_l_imm(10, 2)
    a.cmp_reg(6, 12)
    a.bne_b("mml_chev_ramp")
    a.mov_l_imm(12, 2)
    a.label("mml_chev_ramp")
    a.mov_l_reg(8, 3)
    a.shll_imm(3, 3)
    a.mov_l_ind(11, 14, 0x38)             # mm_chev_rects_va
    a.add_reg(14, 3)
    a.bsr_a("fn_draw_str_entry")
    a.add_imm(1, 8)
    a.cmp_imm(6, 8)
    a.bltu_b("mml_row_loop_tramp")
    a.bra_b("mml_scrollbar")
    a.label("mml_row_loop_tramp")
    a.bra_a("mml_row_loop")

    # Right scrollbar (X=306..319, Y=38..277; thumb height 124, y = 42 + mm_top * 21)
    a.label("mml_scrollbar")
    a.mov_l_imm(306, 1)
    a.mov_l_imm(38, 2)
    a.mov_l_imm(14, 3)
    a.mov_l_imm(240, 4)
    a.mov_l_imm(RGB565_LIST_TRK_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("mml_trk_ok")
    a.mov_l_imm(RGB565_LIST_TRK_NIGHT, 5)
    a.label("mml_trk_ok")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(309, 1)
    a.mov_l_reg(7, 2)
    a.mul_imm(21, 2)
    a.add_simm8(42, 2, 2)
    a.mov_l_imm(8, 3)
    a.mov_l_imm(124, 4)
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("mml_thb_ok")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.label("mml_thb_ok")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(rect_full_va, 1)
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.bra_a(VA_DRAW_MM_EPILOGUE)

    # 8a-helper6. fn_draw_ess_list(): procedural 9-item Scrollable ID52Mod Essentials List (6 visible rows)!
    # Called from fn_draw_stub_check when stub_open!=0 && sub_page==0; exits via VA_DRAW_MM_EPILOGUE.
    a.align(4)
    a.label("fn_draw_ess_list")
    a.mov_l_imm(list_meta_va, 11)
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 9)
    a.and_imm(1, 9)                       # R9 = theme (0=Day, 1=Night)
    a.mov_l_imm(VA_RAM_LANG, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)                      # R10 = lang (0=EN, 1=RU)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 6, MOD_OFF_HUB_SEL)  # R6 = hub_sel (0..8)
    a.cmp_imm(9, 6)
    a.bltu_b("esl_sel_ok")
    a.mov_l_imm(0, 6)
    a.label("esl_sel_ok")
    a.movu_b_ind(14, 7, MOD_OFF_HUB_TOP)  # R7 = hub_top (0..3)
    a.cmp_imm(4, 7)
    a.bltu_b("esl_top_ok")
    a.mov_l_imm(0, 7)
    a.label("esl_top_ok")
    # Clear screen to Ramp 10 canvas paper
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(280, 4)
    a.mov_l_imm(RGB565_LIST_BG_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("esl_bg_ok")
    a.mov_l_imm(RGB565_LIST_BG_NIGHT, 5)
    a.label("esl_bg_ok")
    a.bsr_a("fn_fill_fb_rect")
    # Header ("ID52Mod" + "0N/09")
    a.add_simm8(2, 10, 1)                 # hdr_idx = 2 (EN) or 3 (RU)
    a.add_simm8(1, 6, 2)                  # cur_1based = hub_sel + 1
    a.mov_l_imm(9, 3)
    a.bsr_a("fn_draw_list_hdr")
    # Loop R8 = 0..5 visible rows (Y = 36 + R8 * 36, height 36 px)
    a.mov_l_imm(0, 8)
    a.label("esl_row_loop")
    a.mov_l_reg(7, 12)
    a.add_reg(8, 12)                      # R12 = item_idx = hub_top + R8 (0..8)
    a.mov_l_reg(8, 13)
    a.mul_imm(36, 13)
    a.add_simm8(36, 13, 13)               # R13 = ry = 36 + R8 * 36
    # Selected row fill vs divider
    a.cmp_reg(6, 12)
    a.bne_b("esl_row_norm")
    a.mov_l_imm(0, 1)
    a.mov_l_reg(13, 2)
    a.mov_l_imm(305, 3)
    a.mov_l_imm(35, 4)
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("esl_sel_col")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.label("esl_sel_col")
    a.bsr_a("fn_fill_fb_rect")
    a.bra_b("esl_row_icon")
    a.label("esl_row_norm")
    a.mov_l_imm(0, 1)
    a.add_simm8(35, 13, 2)
    a.mov_l_imm(305, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("esl_div_col")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("esl_div_col")
    a.bsr_a("fn_fill_fb_rect")
    # Blit 24x24 icon at (10, ry + 6)
    a.label("esl_row_icon")
    a.mov_l_reg(9, 14)
    a.mul_imm(9, 14)
    a.add_reg(12, 14)
    a.mov_l_ind(11, 15, 0x04)             # ess_icons_va
    a.mov_l_indexed(14, 15, 1)
    a.mov_l_imm(10, 2)
    a.add_simm8(6, 13, 3)
    a.mov_l_imm(24, 4)
    a.bsr_a("fn_rle_blit_rect")
    # Draw title
    a.mov_l_reg(10, 1)
    a.mul_imm(9, 1)
    a.add_reg(12, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x0C)             # ess_titles_va
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)
    a.cmp_reg(6, 12)
    a.bne_b("esl_t_ramp")
    a.mov_l_imm(12, 2)
    a.label("esl_t_ramp")
    a.mov_l_reg(8, 3)
    a.shll_imm(3, 3)
    a.mov_l_ind(11, 14, 0x3C)             # ess_row_rects_va
    a.add_reg(14, 3)
    a.bsr_a("fn_draw_str_entry")
    # Pick right-side value string index (R14) for item R12 (0..8)
    a.mov_l_imm(12, 14)                   # default: ">"
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.cmp_imm(0, 12)
    a.bne_b("esl_val_chk1")
    # Item 0: Theme -> 0=Daylight, 1=Night (+2 if RU)
    a.mov_l_reg(9, 14)
    a.mov_l_reg(10, 1)
    a.shll_imm(1, 1)
    a.add_reg(1, 14)
    a.bra_b("esl_val_draw")
    a.label("esl_val_chk1")
    a.cmp_imm(1, 12)
    a.bne_b("esl_val_chk2")
    # Item 1: Main Menu -> 4=List, 5=Grid (+2 if RU)
    a.mov_l_imm(4, 14)
    a.movu_b_ind(15, 1, MOD_OFF_CFG_MM_LIST)
    a.cmp_imm(0, 1)
    a.bne_b("esl_v1_lang")
    a.mov_l_imm(5, 14)
    a.label("esl_v1_lang")
    a.mov_l_reg(10, 1)
    a.shll_imm(1, 1)
    a.add_reg(1, 14)
    a.bra_b("esl_val_draw")
    a.label("esl_val_chk2")
    a.cmp_imm(2, 12)
    a.bne_b("esl_val_draw")
    # Item 2: Quick Theme -> 8=ON, 9=OFF (+2 if RU)
    a.mov_l_imm(8, 14)
    a.movu_b_ind(15, 1, MOD_OFF_CFG_QM_THEME)
    a.cmp_imm(0, 1)
    a.bne_b("esl_v2_lang")
    a.mov_l_imm(9, 14)
    a.label("esl_v2_lang")
    a.mov_l_reg(10, 1)
    a.shll_imm(1, 1)
    a.add_reg(1, 14)
    a.label("esl_val_draw")
    a.shll_imm(3, 14)
    a.mov_l_ind(11, 1, 0x18)              # val_strs_va
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)
    a.cmp_reg(6, 12)
    a.bne_b("esl_v_ramp")
    a.mov_l_imm(12, 2)
    a.label("esl_v_ramp")
    a.mov_l_reg(8, 3)
    a.shll_imm(3, 3)
    a.mov_l_ind(11, 14, 0x40)             # ess_val_rects_va
    a.add_reg(14, 3)
    a.bsr_a("fn_draw_str_entry")
    a.add_imm(1, 8)
    a.cmp_imm(6, 8)
    a.bltu_b("esl_row_loop_tramp")
    a.bra_b("esl_chrome")
    a.label("esl_row_loop_tramp")
    a.bra_a("esl_row_loop")

    # Right scrollbar (X=306..319, Y=36..251; thumb height 138, y = 40 + hub_top * 24) + Footer (Y=253..279)
    a.label("esl_chrome")
    a.mov_l_imm(306, 1)
    a.mov_l_imm(36, 2)
    a.mov_l_imm(14, 3)
    a.mov_l_imm(216, 4)
    a.mov_l_imm(RGB565_LIST_TRK_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("esl_trk_ok")
    a.mov_l_imm(RGB565_LIST_TRK_NIGHT, 5)
    a.label("esl_trk_ok")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(309, 1)
    a.mov_l_reg(7, 2)
    a.mul_imm(24, 2)
    a.add_simm8(40, 2, 2)
    a.mov_l_imm(8, 3)
    a.mov_l_imm(138, 4)
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("esl_thb_ok")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.label("esl_thb_ok")
    a.bsr_a("fn_fill_fb_rect")
    # Seamless footer strip (1px divider at Y=252, canvas paper Y=253..279 matching Ramp 0 zero-seam!)
    a.mov_l_imm(0, 1)
    a.mov_l_imm(252, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("esl_ftr_div")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("esl_ftr_div")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_reg(10, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x14)             # ftr_strs_va (0=EN, 1=RU)
    a.add_reg(14, 1)
    a.mov_l_imm(0, 2)                     # Ramp 0 (seamless on canvas paper!)
    a.mov_l_ind(11, 3, 0x30)              # rect_ftr_va
    a.bsr_a("fn_draw_str_entry")
    a.mov_l_imm(rect_full_va, 1)
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.bra_a(VA_DRAW_MM_EPILOGUE)

    # 8a-helper7. fn_draw_profiles_page(): 4 one-tap non-TX Radio Profiles (sub_page == 5)
    a.align(4)
    a.label("fn_draw_profiles_page")
    a.mov_l_imm(list_meta_va, 11)
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 9)
    a.and_imm(1, 9)
    a.mov_l_imm(VA_RAM_LANG, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 6, MOD_OFF_OPT_SEL)  # cursor 0..3
    a.movu_b_ind(14, 7, MOD_OFF_PROFILE_IDX)  # active profile 0..3
    # Clear screen
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(280, 4)
    a.mov_l_imm(RGB565_LIST_BG_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("prp_bg_ok")
    a.mov_l_imm(RGB565_LIST_BG_NIGHT, 5)
    a.label("prp_bg_ok")
    a.bsr_a("fn_fill_fb_rect")
    a.add_simm8(4, 10, 1)                 # hdr_idx 4/5 ("Radio Profiles" / "Профили радио")
    a.add_simm8(1, 6, 2)
    a.mov_l_imm(4, 3)
    a.bsr_a("fn_draw_list_hdr")
    a.mov_l_imm(0, 8)
    a.label("prp_loop")
    a.mov_l_reg(8, 13)
    a.mul_imm(44, 13)
    a.add_simm8(54, 13, 13)               # ry = 54 + R8 * 44
    a.cmp_reg(6, 8)
    a.bne_b("prp_norm")
    a.mov_l_imm(8, 1)
    a.mov_l_reg(13, 2)
    a.mov_l_imm(304, 3)
    a.mov_l_imm(40, 4)
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("prp_scol")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.label("prp_scol")
    a.bsr_a("fn_fill_fb_rect")
    a.bra_b("prp_txt")
    a.label("prp_norm")
    a.mov_l_imm(8, 1)
    a.add_simm8(40, 13, 2)
    a.mov_l_imm(304, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("prp_dcol")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("prp_dcol")
    a.bsr_a("fn_fill_fb_rect")
    a.label("prp_txt")
    a.mov_l_reg(10, 1)
    a.shll_imm(2, 1)
    a.add_reg(8, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x1C)             # prof_strs_va
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)
    a.cmp_reg(6, 8)
    a.bne_b("prp_ramp")
    a.mov_l_imm(12, 2)
    a.label("prp_ramp")
    a.mov_l_reg(8, 3)
    a.shll_imm(3, 3)
    a.mov_l_ind(11, 14, 0x44)             # prof_row_rects_va
    a.add_reg(14, 3)
    a.bsr_a("fn_draw_str_entry")
    # If active profile == R8, draw "ACTIVE" / "АКТИВ." badge on right
    a.cmp_reg(7, 8)
    a.bne_b("prp_next")
    a.add_simm8(13, 10, 1)                # val_strs[13]=ACTIVE, [14]=АКТИВ.
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x18)
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)
    a.cmp_reg(6, 8)
    a.bne_b("prp_vramp")
    a.mov_l_imm(12, 2)
    a.label("prp_vramp")
    a.mov_l_reg(8, 3)
    a.shll_imm(3, 3)
    a.mov_l_ind(11, 14, 0x48)             # prof_val_rects_va
    a.add_reg(14, 3)
    a.bsr_a("fn_draw_str_entry")
    a.label("prp_next")
    a.add_imm(1, 8)
    a.cmp_imm(4, 8)
    a.bltu_b("prp_loop_tramp")
    a.bra_b("prp_ftr")
    a.label("prp_loop_tramp")
    a.bra_a("prp_loop")
    a.label("prp_ftr")
    a.add_simm8(2, 10, 1)                 # ftr_strs[2/3]
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x14)
    a.add_reg(14, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_ind(11, 3, 0x30)
    a.bsr_a("fn_draw_str_entry")
    a.mov_l_imm(rect_full_va, 1)
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.bra_a(VA_DRAW_MM_EPILOGUE)

    # 8a-helper8. fn_draw_about_page(): Beta 5 Final Info, [SQL] Safe Mode & Session RX Hits (sub_page == 6)
    a.align(4)
    a.label("fn_draw_about_page")
    a.mov_l_imm(list_meta_va, 11)
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 9)
    a.and_imm(1, 9)
    a.mov_l_imm(VA_RAM_LANG, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(280, 4)
    a.mov_l_imm(RGB565_LIST_BG_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("abp_bg_ok")
    a.mov_l_imm(RGB565_LIST_BG_NIGHT, 5)
    a.label("abp_bg_ok")
    a.bsr_a("fn_fill_fb_rect")
    a.add_simm8(6, 10, 1)                 # hdr_idx 6/7 ("About & Safe" / "О прошивке")
    a.mov_l_imm(1, 2)
    a.mov_l_imm(1, 3)
    a.bsr_a("fn_draw_list_hdr")
    a.mov_l_imm(0, 8)
    a.label("abp_loop")
    a.mov_l_reg(10, 1)
    a.shll_imm(2, 1)
    a.add_reg(8, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x20)             # about_strs_va
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)
    a.mov_l_reg(8, 3)
    a.shll_imm(3, 3)
    a.mov_l_ind(11, 14, 0x4C)             # about_row_rects_va
    a.add_reg(14, 3)
    a.bsr_a("fn_draw_str_entry")
    a.add_imm(1, 8)
    a.cmp_imm(4, 8)
    a.bltu_b("abp_loop")
    # Format live session stats line: "RX Hits: NNN" on stack (12 bytes)
    a.add_simm8(-0x20, 0, 0)
    for i, ch in enumerate(b"RX Hits: "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + i)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_w_ind(14, 6, MOD_OFF_SM_RX_HITS)
    a.mov_l_reg(6, 14)
    a.divu_imm(100, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(100, 15)
    a.sub_reg(15, 6)
    a.add_simm8(0x30, 14, 14)
    a.mov_b_store(14, 0, 0x19)
    a.mov_l_reg(6, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 6)
    a.add_simm8(0x30, 14, 14)
    a.mov_b_store(14, 0, 0x1A)
    a.add_simm8(0x30, 6, 6)
    a.mov_b_store(6, 0, 0x1B)
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 0, 0x1C)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_imm(3, 3)
    a.mov_l_imm(0, 4)
    a.mov_l_imm(10, 15)
    a.mov_l_store(15, 0, 0x00)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(11, 15, 0x50)             # rect_about_stat_va
    a.mov_l_store(15, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)
    a.add_simm8(0x20, 0, 0)
    a.mov_l_imm(rect_full_va, 1)
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.bra_a(VA_DRAW_MM_EPILOGUE)

    # 8a. fn_draw_stub_check: Renders Scrollable Main Menu List, 9-item Essentials List, or Sub-Pages 1..6!
    a.align(4)
    a.label("fn_draw_stub_check")
    a.mov_l_imm(VA_POS_TABLE, 13)         # stock: R13 = 0xFFE159A8
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("draw_stub_stock")
    a.movu_b_ind(14, 15, MOD_OFF_STUB_OPEN)
    a.cmp_imm(0, 15)
    a.bne_b("draw_stub_is_open")
    # Main Menu: if CFG_MM_LIST == 1 -> render crisp 11-item Scrollable List!
    a.movu_b_ind(14, 15, MOD_OFF_CFG_MM_LIST)
    a.cmp_imm(0, 15)
    a.bne_b("draw_mm_list_tramp")
    # Returning from ID52Mod to 3x3 Grid -> force full Main Menu redraw once
    a.movu_b_ind(14, 15, MOD_OFF_REDRAW_MM)
    a.cmp_imm(0, 15)
    a.beq_b("draw_stub_stock")
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_REDRAW_MM)
    a.mov_l_imm(1, 1)
    a.mov_l_store(1, 0, 4)
    a.label("draw_stub_stock")
    a.bra_a(VA_DRAW_MM_STOCK_CONT)
    a.label("draw_mm_list_tramp")
    a.bra_a("fn_draw_mm_list")

    a.label("draw_stub_is_open")
    a.mov_l_imm(ess_meta_va, 11)          # R11 = Essentials metadata table
    a.movu_b_ind(14, 12, MOD_OFF_SUB_PAGE)  # R12 = sub_page (0..6)
    a.cmp_imm(2, 15)
    a.beq_b("draw_stub_paint")
    a.cmp_imm(0, 1)
    a.bne_b("draw_stub_paint")
    a.bra_a("draw_stub_live")

    a.label("draw_stub_paint")
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, MOD_OFF_STUB_OPEN)
    a.mov_l_imm(0xFE, 15)
    a.mov_b_store(15, 14, MOD_OFF_HUB_BATT_SIG)
    a.mov_l_imm(0xFFFF, 15)
    a.mov_w_store(15, 14, MOD_OFF_SM_LIVE_SIG)
    # Procedural pages: 0=Essentials List, 5=Radio Profiles, 6=About & Safe Mode
    a.cmp_imm(0, 12)
    a.bne_b("dsp_chk5")
    a.bra_a("fn_draw_ess_list")
    a.label("dsp_chk5")
    a.cmp_imm(5, 12)
    a.bne_b("dsp_chk6")
    a.bra_a("fn_draw_profiles_page")
    a.label("dsp_chk6")
    a.cmp_imm(6, 12)
    a.bne_b("dsp_mod_rle")
    a.bra_a("fn_draw_about_page")

    a.label("dsp_mod_rle")
    a.mov_l_imm(2, 1)
    a.mov_l_imm(rect_full_va, 2)
    a.bsr_a(VA_FILL_RECT_THEME)
    # R10 = (theme_bank & 1) * 2 + (lang & 1) (0..3)
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)
    a.shll_imm(1, 10)
    a.mov_l_imm(VA_RAM_LANG, 15)
    a.movu_b_ind(15, 15)
    a.and_imm(1, 15)
    a.add_reg(15, 10)

    # Module Page (1..4): blit page RLE + draw row selection border & current option values!
    a.label("draw_paint_mod_page")
    a.mov_l_reg(12, 14)
    a.sub_imm(1, 14)
    a.shll_imm(2, 14)
    a.add_reg(10, 14)                     # (page - 1)*4 + (theme*2 + lang)
    a.mov_l_ind(11, 15, 0x14)             # page_rles_va
    a.mov_l_indexed(14, 15, 1)
    a.bsr_a("fn_rle_blit_fb")
    a.mov_l_reg(12, 1)
    a.bsr_a("fn_draw_ess_page_opts")

    # Live telemetry update on Page 1 (Battery Pro) & Page 2 (S-Meter Pro); Hub & Pages 3-4 exit cleanly!
    a.label("draw_stub_live")
    a.cmp_imm(1, 12)
    a.beq_b("draw_live_batt")
    a.cmp_imm(2, 12)
    a.bne_b("draw_live_done")
    # Page 2 (S-Meter Pro): lossless 16-bit packed key (4x4 bits: a_curr, a_peak, b_curr, b_peak; 0..14 each)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 9, MOD_OFF_SM_A_CURR)
    a.and_imm(0x0F, 9)
    a.shll_imm(4, 9)
    a.movu_b_ind(14, 15, MOD_OFF_SM_A_PEAK)
    a.and_imm(0x0F, 15)
    a.add_reg(15, 9)
    a.shll_imm(4, 9)
    a.movu_b_ind(14, 15, MOD_OFF_SM_B_CURR)
    a.and_imm(0x0F, 15)
    a.add_reg(15, 9)
    a.shll_imm(4, 9)
    a.movu_b_ind(14, 15, MOD_OFF_SM_B_PEAK)
    a.and_imm(0x0F, 15)
    a.add_reg(15, 9)
    a.movu_w_ind(14, 15, MOD_OFF_SM_LIVE_SIG)
    a.cmp_reg(15, 9)
    a.beq_b("draw_live_done")
    a.mov_w_store(9, 14, MOD_OFF_SM_LIVE_SIG)
    a.bsr_a("fn_draw_smeter_page_live")
    a.label("draw_live_done")
    a.bra_a(VA_DRAW_MM_EPILOGUE)

    # Page 1 (Battery Pro): live voltage, 10-seg bar, Min/Max & Power Source
    a.label("draw_live_batt")
    a.bsr_a(VA_GET_BATT_ADC)
    a.bsr_a(VA_ADC_TO_DV)
    a.mov_l_reg(1, 6)                     # R6 = live dv
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_b_store(6, 14, MOD_OFF_BATT_DV)
    a.cmp_imm(0, 6)
    a.beq_b("hub_minmax_done")
    a.cmp_imm(0xFF, 6)
    a.beq_b("hub_minmax_done")
    a.movu_b_ind(14, 15, MOD_OFF_BATT_MIN)
    a.cmp_reg(15, 6)
    a.bgeu_b("hub_chk_max")
    a.mov_b_store(6, 14, MOD_OFF_BATT_MIN)
    a.label("hub_chk_max")
    a.movu_b_ind(14, 15, MOD_OFF_BATT_MAX)
    a.cmp_reg(15, 6)
    a.bleu_b("hub_minmax_done")
    a.mov_b_store(6, 14, MOD_OFF_BATT_MAX)
    a.label("hub_minmax_done")
    a.bsr_a(VA_IS_CHARGING)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 7)                     # R7 = is_charging
    a.bsr_a(VA_GET_POWER_SRC)
    a.and_imm(3, 1)
    a.mov_l_reg(1, 8)                     # R8 = power_src
    a.mov_l_reg(7, 9)
    a.shll_imm(7, 9)
    a.mov_l_reg(8, 15)
    a.shll_imm(5, 15)
    a.add_reg(15, 9)
    a.add_reg(6, 9)
    a.and_imm(0xFF, 9)
    a.cmp_imm(0xFE, 9)
    a.bne_b("hub_sig_ok")
    a.mov_l_imm(0xFD, 9)
    a.label("hub_sig_ok")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_HUB_BATT_SIG)
    a.cmp_reg(15, 9)
    a.bne_b("hub_do_draw")
    a.bra_a(VA_DRAW_MM_EPILOGUE)

    a.label("hub_do_draw")
    a.mov_b_store(9, 14, MOD_OFF_HUB_BATT_SIG)
    a.add_simm8(-0x24, 0, 0)              # [SP..0x0F]=draw_text args, 0x10..0x22[SP]=text buf
    # 1) Big live voltage (Font 4, Ramp 0, opaque) at [R11+0x04]
    a.mov_l_reg(6, 1)
    a.add_simm8(0x10, 0, 2)
    a.bsr_a("fn_fmt_dv")
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(5, 2)
    a.mov_l_imm(4, 3)                     # Font 4
    a.mov_l_imm(0, 4)
    a.mov_l_store(4, 0, 0x00)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(11, 14, 0x04)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)

    # 2) Compact Min/Max + Power line in Font 2 (19 chars "7.9V /8.2V  LI-ION ") at [R11+0x08]
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 1, MOD_OFF_BATT_MIN)
    a.cmp_imm(0xFF, 1)
    a.bne_b("hub_min_ok")
    a.mov_l_imm(0, 1)
    a.label("hub_min_ok")
    a.add_simm8(0x10, 0, 2)
    a.bsr_a("fn_fmt_dv")                  # 0x10..0x14
    a.mov_l_imm(0x2F, 14)                 # '/'
    a.mov_b_store(14, 0, 0x15)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 1, MOD_OFF_BATT_MAX)
    a.add_simm8(0x16, 0, 2)
    a.bsr_a("fn_fmt_dv")                  # 0x16..0x1A
    a.mov_l_imm(0x20, 14)                 # ' '
    a.mov_b_store(14, 0, 0x1B)
    # Copy 6-byte power state string ("LI-ION"/"CHARGE"/"EXT DC") to 0x1C..0x21[SP]
    a.cmp_imm(0, 7)
    a.beq_b("hub_pwr_nochg")
    a.mov_l_ind(11, 14, 0x4C)             # "CHARGE"
    a.bra_b("hub_pwr_cp")
    a.label("hub_pwr_nochg")
    a.cmp_imm(0, 8)
    a.bne_b("hub_pwr_ext")
    a.cmp_imm(95, 6)
    a.bgeu_b("hub_pwr_ext")
    a.mov_l_ind(11, 14, 0x48)             # "LI-ION"
    a.bra_b("hub_pwr_cp")
    a.label("hub_pwr_ext")
    a.mov_l_ind(11, 14, 0x50)             # "EXT DC"
    a.label("hub_pwr_cp")
    for ci in range(6):
        a.movu_b_ind(14, 15, ci)
        a.mov_b_store(15, 0, 0x1C + ci)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(18, 2)                    # 18 chars
    a.mov_l_imm(2, 3)                     # Font 2
    a.mov_l_imm(0, 4)
    a.mov_l_store(4, 0, 0x00)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(11, 14, 0x08)             # rect_hub_minmax
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)
    a.add_simm8(0x24, 0, 0)

    # 3) 10-segment live voltage bar (Y=103..111, X=26+i*27, w=22, h=9)
    a.mov_l_imm(0, 9)
    a.cmp_imm(60, 6)
    a.bleu_b("hub_segs_ok")
    a.cmp_imm(84, 6)
    a.bltu_b("hub_segs_calc")
    a.mov_l_imm(10, 9)
    a.bra_b("hub_segs_ok")
    a.label("hub_segs_calc")
    a.mov_l_reg(6, 9)
    a.mov_l_imm(60, 14)
    a.sub_reg(14, 9)
    a.mul_imm(10, 9)
    a.divu_imm(24, 9)
    a.add_imm(1, 9)
    a.label("hub_segs_ok")
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 14)
    a.and_imm(1, 14)
    a.cmp_imm(0, 14)
    a.bne_b("hub_bar_night")
    a.mov_l_imm(RGB565_FM_DAY_BAR_ON, 7)
    a.mov_l_imm(RGB565_FM_DAY_BAR_OFF, 8)
    a.bra_b("hub_bar_low")
    a.label("hub_bar_night")
    a.mov_l_imm(0xF524, 7)
    a.mov_l_imm(0x3963, 8)
    a.label("hub_bar_low")
    a.cmp_imm(0, 6)
    a.beq_b("hub_bar_loop_init")
    a.cmp_imm(68, 6)
    a.bgeu_b("hub_bar_loop_init")
    a.mov_l_imm(RGB565_FM_NEEDLE_RED, 7)
    a.label("hub_bar_loop_init")
    a.mov_l_imm(0, 10)
    a.label("hub_bar_loop")
    a.mov_l_reg(10, 1)
    a.mul_imm(27, 1)
    a.add_simm8(26, 1, 1)
    a.mov_l_imm(103, 2)
    a.mov_l_imm(22, 3)
    a.mov_l_imm(9, 4)
    a.mov_l_reg(7, 5)
    a.cmp_reg(9, 10)
    a.bltu_b("hub_bar_on")
    a.mov_l_reg(8, 5)
    a.label("hub_bar_on")
    a.bsr_a("fn_fill_fb_rect")
    a.add_imm(1, 10)
    a.cmp_imm(10, 10)
    a.bltu_b("hub_bar_loop")
    a.mov_l_ind(11, 1, 0x10)
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.bra_a(VA_DRAW_MM_EPILOGUE)

    # 8c. Helper: fn_fmt_dv(R1 = dv 0..255, R2 = dst_5b)
    a.align(4)
    a.label("fn_fmt_dv")
    a.cmp_imm(0, 1)
    a.bne_b("fmtdv_not_zero")
    a.mov_l_imm(0x2D, 3)
    a.mov_b_store(3, 2, 0)
    a.mov_b_store(3, 2, 1)
    a.mov_b_store(3, 2, 3)
    a.mov_l_imm(0x2E, 3)
    a.mov_b_store(3, 2, 2)
    a.mov_l_imm(0x56, 3)
    a.mov_b_store(3, 2, 4)
    a.rts()
    a.label("fmtdv_not_zero")
    a.cmp_imm(0xFF, 1)
    a.bne_b("fmtdv_num")
    a.mov_l_imm(0x48, 3)
    a.mov_b_store(3, 2, 0)
    a.mov_l_imm(0x49, 3)
    a.mov_b_store(3, 2, 1)
    a.mov_l_imm(0x20, 3)
    a.mov_b_store(3, 2, 2)
    a.mov_b_store(3, 2, 4)
    a.mov_l_imm(0x56, 3)
    a.mov_b_store(3, 2, 3)
    a.rts()
    a.label("fmtdv_num")
    a.mov_l_reg(1, 3)
    a.divu_imm(10, 3)
    a.mov_l_reg(3, 4)
    a.mul_imm(10, 4)
    a.mov_l_reg(1, 14)
    a.sub_reg(4, 14)
    a.cmp_imm(10, 3)
    a.bgeu_b("fmtdv_2d")
    a.add_simm8(0x30, 3, 3)
    a.mov_b_store(3, 2, 0)
    a.mov_l_imm(0x2E, 3)
    a.mov_b_store(3, 2, 1)
    a.add_simm8(0x30, 14, 14)
    a.mov_b_store(14, 2, 2)
    a.mov_l_imm(0x56, 3)
    a.mov_b_store(3, 2, 3)
    a.mov_l_imm(0x20, 3)
    a.mov_b_store(3, 2, 4)
    a.rts()
    a.label("fmtdv_2d")
    a.mov_l_reg(3, 4)
    a.divu_imm(10, 4)
    a.mov_l_reg(4, 1)
    a.mul_imm(10, 1)
    a.sub_reg(1, 3)
    a.add_simm8(0x30, 4, 4)
    a.mov_b_store(4, 2, 0)
    a.add_simm8(0x30, 3, 3)
    a.mov_b_store(3, 2, 1)
    a.mov_l_imm(0x2E, 3)
    a.mov_b_store(3, 2, 2)
    a.add_simm8(0x30, 14, 14)
    a.mov_b_store(14, 2, 3)
    a.mov_l_imm(0x56, 3)
    a.mov_b_store(3, 2, 4)
    a.rts()

    # 8d. fn_battery_pro_status: Live voltage in top status bar with ON/OFF toggle & Live/10s/1m cadence!
    a.align(4)
    a.label("fn_battery_pro_status")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 14, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 14)
    a.beq_b("batt_st_active")
    a.popm(6, 8)
    a.bra_a(VA_STATUS_CLOCK_FN)
    a.label("batt_st_active")
    a.bsr_a(VA_STATUS_CLOCK_FN)
    a.bsr_a(VA_GET_BATT_ADC)
    a.bsr_a(VA_ADC_TO_DV)
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.mov_b_store(1, 15, MOD_OFF_BATT_DV)
    a.cmp_imm(0, 1)
    a.beq_b("batt_st_mm_done")
    a.cmp_imm(0xFF, 1)
    a.beq_b("batt_st_mm_done")
    a.movu_b_ind(15, 14, MOD_OFF_BATT_MIN)
    a.cmp_reg(14, 1)
    a.bgeu_b("batt_st_chk_max")
    a.mov_b_store(1, 15, MOD_OFF_BATT_MIN)
    a.label("batt_st_chk_max")
    a.movu_b_ind(15, 14, MOD_OFF_BATT_MAX)
    a.cmp_reg(14, 1)
    a.bleu_b("batt_st_mm_done")
    a.mov_b_store(1, 15, MOD_OFF_BATT_MAX)
    a.label("batt_st_mm_done")
    # Respect Menu-11 Status Bar Voltage ON/OFF toggle!
    a.movu_b_ind(15, 14, MOD_OFF_CFG_BATT_BAR)
    a.cmp_imm(0, 14)
    a.beq_b("batt_st_inval_ret")
    # Yield slot (40..86) whenever USB-COM icon (0x1[R7] bit 0) is active
    a.movu_b_ind(7, 14, 0x01)
    a.and_imm(1, 14)
    a.cmp_imm(0, 14)
    a.beq_b("batt_st_no_usb")
    a.label("batt_st_inval_ret")
    a.mov_l_imm(0xFE, 14)
    a.mov_b_store(14, 15, MOD_OFF_BATT_DRAWN)
    a.popm(6, 8)
    a.rts()
    a.label("batt_st_no_usb")
    # Always draw immediately on force_full (R8!=0) OR USB-COM cleared OR not yet drawn (0xFE)
    a.movu_w_reg(8, 14)
    a.cmp_imm(0, 14)
    a.bne_b("batt_st_draw_reset_tk")
    a.movu_b_ind(6, 14, 0x01)
    a.and_imm(1, 14)
    a.cmp_imm(0, 14)
    a.bne_b("batt_st_draw_reset_tk")
    a.movu_b_ind(15, 14, MOD_OFF_BATT_DRAWN)
    a.cmp_imm(0xFE, 14)
    a.beq_b("batt_st_draw_reset_tk")
    # Cadence check: 0=Live (draw on dv change), 1=10s (40 ticks), 2=1m (240 ticks)
    a.movu_b_ind(15, 3, MOD_OFF_CFG_BATT_RATE)
    a.cmp_imm(0, 3)
    a.bne_b("batt_st_cadence")
    a.cmp_reg(14, 1)                      # dv == last_drawn?
    a.bne_b("batt_st_draw_reset_tk")
    a.popm(6, 8)
    a.rts()
    a.label("batt_st_cadence")
    a.mov_l_imm(40, 4)                    # 10s threshold
    a.cmp_imm(1, 3)
    a.beq_b("batt_st_thr_ok")
    a.mov_l_imm(240, 4)                   # 1m threshold
    a.label("batt_st_thr_ok")
    a.movu_b_ind(15, 3, MOD_OFF_BATT_TICK)
    a.add_imm(1, 3)
    a.cmp_reg(4, 3)                       # tick < threshold?
    a.bgeu_b("batt_st_cad_due")
    a.mov_b_store(3, 15, MOD_OFF_BATT_TICK)
    a.popm(6, 8)
    a.rts()
    a.label("batt_st_cad_due")
    a.mov_l_imm(0, 3)
    a.mov_b_store(3, 15, MOD_OFF_BATT_TICK)
    a.cmp_reg(14, 1)                      # skip LCD write if voltage unchanged
    a.bne_b("batt_st_draw")
    a.popm(6, 8)
    a.rts()
    a.label("batt_st_draw_reset_tk")
    a.mov_l_imm(0, 3)
    a.mov_b_store(3, 15, MOD_OFF_BATT_TICK)
    a.label("batt_st_draw")
    a.mov_b_store(1, 15, MOD_OFF_BATT_DRAWN)
    a.add_simm8(-0x18, 0, 0)
    a.add_simm8(0x10, 0, 2)
    a.bsr_a("fn_fmt_dv")
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(5, 2)
    a.mov_l_imm(2, 3)                     # Font 2
    a.mov_l_imm(0, 4)
    a.mov_l_imm(3, 14)
    a.mov_l_store(14, 0, 0x00)            # Ramp 3 (exact status-bar ink/paper)
    a.mov_b_store(4, 0, 0x04)             # opaque
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)            # ASCII
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_imm(ess_meta_va, 14)
    a.mov_l_ind(14, 14, 0x00)             # rect_batt_status = (40, 3, 86, 20)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)
    a.add_simm8(0x18, 0, 0)
    a.popm(6, 8)
    a.rts()

    # 8e. S-Meter Pro Peak-Hold Hooks (0xFFF1B718 clear & 0xFFF1B738 draw)
    # Helper: fn_smeter_update_peak(R1=rect_ptr, R2=curr_seg 0..14)
    a.align(4)
    a.label("fn_smeter_update_peak")
    a.pushm(6, 9)
    a.mov_l_reg(1, 6)                     # R6 = rect_ptr
    a.mov_l_reg(2, 7)                     # R7 = curr_seg
    a.cmp_imm(14, 7)
    a.bleu_b("smp_clamped")
    a.mov_l_imm(14, 7)
    a.label("smp_clamped")
    # Identify VFO A (y0 < 140) vs VFO B (y0 >= 140) -> R8 = vfo_ram_base
    a.mov_l_imm(MOD_RAM_BASE + MOD_OFF_SM_A_CURR, 8)
    a.movu_w_ind(6, 14, 2)                # y0
    a.cmp_imm(140, 14)
    a.bltu_b("smp_vfo_ok")
    a.mov_l_imm(MOD_RAM_BASE + MOD_OFF_SM_B_CURR, 8)
    a.label("smp_vfo_ok")
    a.mov_b_store(7, 8, 0)                # store curr_seg
    # Track session RX hits (0 -> >0 rising edge across VFO A/B, capped at 999)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SM_A_CURR)
    a.movu_b_ind(14, 9, MOD_OFF_SM_B_CURR)
    a.add_reg(9, 15)                      # R15 = combined signal activity (0 = idle, >0 = RX)
    a.movu_b_ind(14, 9, MOD_OFF_SM_RX_PREV)
    a.cmp_imm(0, 15)
    a.bne_b("smp_rx_active")
    a.mov_b_store(15, 14, MOD_OFF_SM_RX_PREV)
    a.bra_b("smp_rx_done")
    a.label("smp_rx_active")
    a.cmp_imm(0, 9)
    a.bne_b("smp_rx_done")                # already active
    a.mov_l_imm(1, 9)
    a.mov_b_store(9, 14, MOD_OFF_SM_RX_PREV)
    a.movu_w_ind(14, 9, MOD_OFF_SM_RX_HITS)
    a.cmp_imm(999, 9)
    a.bgeu_b("smp_rx_done")
    a.add_imm(1, 9)
    a.mov_w_store(9, 14, MOD_OFF_SM_RX_HITS)
    a.label("smp_rx_done")
    # Decay reload from CFG_SMETER_DEC: 0->8 (1s), 1->24 (3s), 2->0xFF (Hold)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 9, MOD_OFF_CFG_SMETER_DEC)
    a.mov_l_imm(8, 15)
    a.cmp_imm(0, 9)
    a.beq_b("smp_rel_ok")
    a.mov_l_imm(24, 15)
    a.cmp_imm(1, 9)
    a.beq_b("smp_rel_ok")
    a.mov_l_imm(0xFF, 15)
    a.label("smp_rel_ok")
    a.movu_b_ind(8, 14, 1)                # R14 = old peak_seg
    a.cmp_reg(14, 7)                      # curr_seg >= peak_seg?
    a.bltu_b("smp_decay")
    a.mov_b_store(7, 8, 1)                # peak_seg = curr_seg
    a.mov_b_store(15, 8, 2)               # peak_tmr = reload
    a.mov_l_reg(7, 14)
    a.bra_b("smp_chk_draw")
    a.label("smp_decay")
    a.cmp_imm(2, 9)                       # Hold mode -> never decay
    a.beq_b("smp_chk_draw")
    a.movu_b_ind(8, 15, 2)                # peak_tmr
    a.cmp_imm(0, 15)
    a.beq_b("smp_step_dn")
    a.sub_imm(1, 15)
    a.mov_b_store(15, 8, 2)
    a.bra_b("smp_chk_draw")
    a.label("smp_step_dn")
    a.cmp_imm(0, 14)
    a.beq_b("smp_chk_draw")
    a.sub_imm(1, 14)
    a.mov_b_store(14, 8, 1)
    a.mov_l_imm(4, 15)
    a.mov_b_store(15, 8, 2)
    a.label("smp_chk_draw")
    # Draw crisp peak-hold bar ONLY when peak_seg > curr_seg and peak_seg >= 1
    a.cmp_reg(7, 14)                      # peak_seg <= curr_seg?
    a.bleu_b("smp_exit")
    a.cmp_imm(0, 14)
    a.beq_b("smp_exit")
    a.sub_imm(1, 14)                      # idx = peak_seg - 1 (0..13)
    # Match exact stock 0xFFE073E4 geometry: w=8, step=10, heights 6 (0..4) / 9 (5..9) / 12 (10..13)
    a.movu_w_ind(6, 1, 0)                 # x0
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.add_reg(15, 1)                      # px = x0 + idx * 10
    a.movu_w_ind(6, 2, 2)                 # y0
    a.cmp_imm(5, 14)
    a.bgeu_b("smp_h_mid")
    a.add_imm(6, 2)                       # py = y0 + 6
    a.mov_l_imm(6, 4)                     # h = 6
    a.bra_b("smp_h_ok")
    a.label("smp_h_mid")
    a.cmp_imm(10, 14)
    a.bgeu_b("smp_h_hi")
    a.add_imm(3, 2)                       # py = y0 + 3
    a.mov_l_imm(9, 4)                     # h = 9
    a.bra_b("smp_h_ok")
    a.label("smp_h_hi")
    a.mov_l_imm(12, 4)                    # py = y0, h = 12
    a.label("smp_h_ok")
    a.mov_l_imm(8, 3)                     # w = 8
    a.mov_l_imm(VA_RAM_THEME_BANK, 15)
    a.movu_b_ind(15, 15)
    a.and_imm(1, 15)
    a.mov_l_imm(RGB565_SM_PEAK_DAY, 5)
    a.cmp_imm(0, 15)
    a.beq_b("smp_col_ok")
    a.mov_l_imm(RGB565_SM_PEAK_NIGHT, 5)
    a.label("smp_col_ok")
    a.bsr_a("fn_fill_fb_rect")
    a.label("smp_exit")
    a.rtsd(0x10, 6, 9)

    # Hook #21: fn_smeter_pro_clear (hooks BSR.A 0xFFF11CB9 at 0xFFF1B718; R6=meter_ptr, R7=rect_ptr)
    a.align(4)
    a.label("fn_smeter_pro_clear")
    a.bsr_a(VA_FILL_RECT_THEME)           # stock clear
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("sm_clr_ret")
    a.movu_b_ind(14, 15, MOD_OFF_CFG_SMETER_EN)
    a.cmp_imm(0, 15)
    a.beq_b("sm_clr_ret")
    # If carrier dropped ([R6] & 0x06 == 0), update curr=0 and keep/decay peak marker cleanly!
    a.movu_b_ind(6, 14)
    a.and_imm(0x06, 14)
    a.cmp_imm(0, 14)
    a.bne_b("sm_clr_ret")
    a.mov_l_reg(7, 1)
    a.mov_l_imm(0, 2)
    a.bsr_a("fn_smeter_update_peak")
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.label("sm_clr_ret")
    a.rts()

    # Hook #22: fn_smeter_pro_draw (hooks BSR.A 0xFFF11CFA at 0xFFF1B738; R1=segs, R7=rect_ptr)
    a.align(4)
    a.label("fn_smeter_pro_draw")
    a.push_l(6)
    a.mov_l_reg(1, 6)                     # save curr_seg (0..14)
    # Forward exact stock 2 stack args ([SP]=6, 0x4[SP]=R7) to VA_SMETER_DRAW_STOCK
    a.add_simm8(-0x08, 0, 0)
    a.mov_l_imm(6, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_store(7, 0, 0x04)
    a.bsr_a(VA_SMETER_DRAW_STOCK)
    a.add_simm8(0x08, 0, 0)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("sm_drw_ret")
    a.movu_b_ind(14, 15, MOD_OFF_CFG_SMETER_EN)
    a.cmp_imm(0, 15)
    a.beq_b("sm_drw_ret")
    a.mov_l_reg(7, 1)
    a.mov_l_reg(6, 2)
    a.bsr_a("fn_smeter_update_peak")
    a.label("sm_drw_ret")
    a.rtsd(4, 6, 6)

    # Helper: fn_rle_blit_fb(R1 = rle4_src_ptr) -> decodes 16-color Nibble-RLE RGB565 to 0x0000B8DC
    a.align(4)
    a.label("fn_rle_blit_fb")
    a.mov_l_imm(VA_FRAMEBUFFER, 2)
    a.mov_l_reg(1, 3)                     # R3 = 16-entry BE RGB565 palette base
    a.add_simm8(32, 1, 1)                 # R1 = nibble-RLE byte stream
    a.label("rle_next")
    a.movu_b_ind(1, 4)
    a.add_imm(1, 1)
    a.mov_l_reg(4, 5)
    a.and_imm(0x0F, 4)                    # R4 = count (0..15)
    a.cmp_imm(0, 4)
    a.bne_b("rle_have_cnt")
    a.movu_b_ind(1, 4)                    # extended count (1..255; 0 = EOF)
    a.add_imm(1, 1)
    a.cmp_imm(0, 4)
    a.beq_b("rle_done")
    a.label("rle_have_cnt")
    a.shlr_imm(4, 5)                      # R5 = color index (0..15)
    a.shll_imm(1, 5)                      # R5 = byte offset (0..30)
    a.add_reg(3, 5)
    a.movu_w_ind(5, 5)                    # R5 = palette[color] RGB565
    a.label("rle_fill")
    a.mov_w_store(5, 2)
    a.add_imm(2, 2)
    a.sub_imm(1, 4)
    a.bne_b("rle_fill")
    a.bra_b("rle_next")
    a.label("rle_done")
    a.rts()

    # 8b. fn_draw_tile11: render 11th Main Menu tile ('ID52Mod' / 'Мод')
    a.align(4)
    a.label("fn_draw_tile11")
    a.movu_b_reg(14, 15)
    a.cmp_imm(MOD_ICON_ID, 15)
    a.bne_b("tile11_stock")
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.movu_b_ind(15, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.beq_b("tile11_custom")
    a.label("tile11_stock")
    a.mov_l_ind(6, 15)
    a.mov_b_reg(14, 7)
    a.mov_l_ind(0, 2)
    a.bra_a(VA_DRAW_MM_TILE_CONT)
    a.label("tile11_custom")
    a.mov_l_ind(0, 2)
    a.cmp_reg(2, 10)
    a.sceq_l(9)
    a.mov_l_imm(VA_RAM_THEME_BANK, 15)
    a.movu_b_ind(15, 7)
    a.and_imm(1, 7)
    a.mov_l_ind(6, 8)
    a.shll_imm(3, 8)
    a.add_reg(13, 8)
    a.mov_l_reg(8, 1)
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.mov_l_reg(7, 14)
    a.shll_imm(1, 14)
    a.add_reg(9, 14)
    a.mov_l_imm(tile11_icons_va, 15)
    a.mov_l_indexed(14, 15, 4)
    a.mov_l_imm(55, 1)
    a.mov_l_imm(106, 2)
    a.mov_l_reg(8, 3)
    a.bsr_a(VA_BLIT_RGB565)
    a.mov_l_ind(6, 8, 4)
    a.shll_imm(3, 8)
    a.add_reg(13, 8)
    a.mov_l_reg(8, 1)
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.mov_l_reg(7, 14)
    a.shll_imm(2, 14)
    a.mov_l_imm(VA_RAM_LANG, 15)
    a.movu_b_ind(15, 15)
    a.and_imm(1, 15)
    a.shll_imm(1, 15)
    a.add_reg(15, 14)
    a.add_reg(9, 14)
    a.mov_l_imm(tile11_labels_va, 15)
    a.mov_l_indexed(14, 15, 4)
    a.mov_l_imm(24, 1)
    a.mov_l_imm(106, 2)
    a.mov_l_reg(8, 3)
    a.bsr_a(VA_BLIT_RGB565)
    a.bra_a(VA_DRAW_MM_TILE_NEXT)

    # 9a. Helper: fn_rle_blit_rect(R1=rle_src, R2=x0, R3=y0, R4=w)
    a.align(4)
    a.label("fn_rle_blit_rect")
    a.pushm(6, 9)
    a.mov_l_reg(3, 6)
    a.mul_imm(10, 6)
    a.shll_imm(6, 6)
    a.shll_imm(1, 2)
    a.add_reg(2, 6)
    a.mov_l_imm(VA_FRAMEBUFFER, 14)
    a.add_reg(14, 6)
    a.mov_l_reg(4, 8)
    a.mov_l_reg(4, 7)
    a.mov_l_imm(640, 9)
    a.mov_l_reg(4, 14)
    a.shll_imm(1, 14)
    a.sub_reg(14, 9)
    a.mov_l_imm(0x8000, 5)
    a.label("rler_next")
    a.movu_w_ind(1, 2)
    a.add_imm(2, 1)
    a.cmp_imm(0, 2)
    a.beq_b("rler_done")
    a.cmp_reg(5, 2)
    a.bgeu_b("rler_lit")
    a.movu_w_ind(1, 3)
    a.add_imm(2, 1)
    a.label("rler_fill")
    a.mov_w_store(3, 6)
    a.add_imm(2, 6)
    a.sub_imm(1, 7)
    a.bne_b("rler_fill_ok")
    a.add_reg(9, 6)
    a.mov_l_reg(8, 7)
    a.label("rler_fill_ok")
    a.sub_imm(1, 2)
    a.bne_b("rler_fill")
    a.bra_b("rler_next")
    a.label("rler_lit")
    a.sub_reg(5, 2)
    a.label("rler_copy")
    a.movu_w_ind(1, 3)
    a.add_imm(2, 1)
    a.mov_w_store(3, 6)
    a.add_imm(2, 6)
    a.sub_imm(1, 7)
    a.bne_b("rler_copy_ok")
    a.add_reg(9, 6)
    a.mov_l_reg(8, 7)
    a.label("rler_copy_ok")
    a.sub_imm(1, 2)
    a.bne_b("rler_copy")
    a.bra_b("rler_next")
    a.label("rler_done")
    a.rtsd(0x10, 6, 9)

    # 9b. Helper: fn_fill_fb_rect(R1=x0, R2=y0, R3=w, R4=h, R5=rgb565)
    a.align(4)
    a.label("fn_fill_fb_rect")
    a.pushm(6, 8)
    a.mov_l_reg(2, 6)
    a.mul_imm(10, 6)
    a.shll_imm(6, 6)
    a.shll_imm(1, 1)
    a.add_reg(1, 6)
    a.mov_l_imm(VA_FRAMEBUFFER, 14)
    a.add_reg(14, 6)
    a.mov_l_imm(640, 8)
    a.mov_l_reg(3, 14)
    a.shll_imm(1, 14)
    a.sub_reg(14, 8)
    a.label("frect_row")
    a.mov_l_reg(3, 7)
    a.label("frect_col")
    a.mov_w_store(5, 6)
    a.add_imm(2, 6)
    a.sub_imm(1, 7)
    a.bne_b("frect_col")
    a.add_reg(8, 6)
    a.sub_imm(1, 4)
    a.bne_b("frect_row")
    a.rtsd(0x0C, 6, 8)

    # 9b2. Helper: fn_fm_draw_console_base(R9=theme_bank, R11=fm_meta_va)
    # Draws theme-matched lower console backdrop (LIGHT #eef3f2 in Day, DARK #191611 in Night) + 4-bar icon!
    a.align(4)
    a.label("fn_fm_draw_console_base")
    a.push_l(6)
    a.mov_l_imm(RGB565_FM_DAY_CONSOLE, 5)
    a.mov_l_imm(RGB565_FM_DAY_BAR_ON, 6)
    a.cmp_imm(0, 9)
    a.beq_b("fmc_col_ok")
    a.mov_l_imm(RGB565_FM_NIGHT_CONSOLE, 5)
    a.mov_l_imm(RGB565_FM_NIGHT_BAR_ON, 6)
    a.label("fmc_col_ok")
    a.mov_l_imm(0, 1)
    a.mov_l_imm(186, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(94, 4)
    a.bsr_a("fn_fill_fb_rect")
    for bx, by, bh in ((20, 258, 4), (26, 254, 8), (32, 250, 12), (38, 246, 16)):
        a.mov_l_imm(bx, 1)
        a.mov_l_imm(by, 2)
        a.mov_l_imm(4, 3)
        a.mov_l_imm(bh, 4)
        a.mov_l_reg(6, 5)
        a.bsr_a("fn_fill_fb_rect")
    a.rtsd(4, 6, 6)

    # 9c. fn_draw_fm_radio: Beta 5 Retro Analog FM Radio UI hooked in 0xFFF1CC79 at 0xFFF1CD23!
    # FM Radio ON (0xFFF14B34) is UNHOOKED (100% pure stock!).
    # FM Radio Mode (Single-Band mode 0x10[0x00FF8000] == 3, Scope 0x274 == 0) opens our Retro UI!
    a.align(4)
    a.label("fn_draw_fm_radio")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("fm_go_stock")
    a.movu_b_ind(14, 15, MOD_OFF_CFG_FM_UI)
    a.cmp_imm(0, 15)
    a.beq_b("fm_go_stock")
    # Check Single-Band mode == 3 (FM Radio Mode!) AND Scope overlay 0x274 == 0
    a.mov_l_imm(VA_RAM_SNAP_CURR, 14)
    a.movu_b_ind(14, 15, 0x10)
    a.cmp_imm(3, 15)
    a.bne_b("fm_go_stock")
    a.movu_b_ind(14, 15, 0x274)
    a.cmp_imm(0, 15)
    a.beq_b("fm_custom")
    a.label("fm_go_stock")
    # Replay exact 6 replaced bytes at 0xFFF1CD23 and resume stock 0xFFF1CD29 (R6 & SP untouched!)
    a.mov_l_ind(0, 2, 0x14)               # MOV.L 0x14[SP], R2
    a.movu_w_reg(2, 14)                   # MOVU.W R2, R14
    a.cmp_imm(0, 14)                      # CMP #0, R14
    a.bra_a(VA_FM_DRAW_STOCK_CONT)

    a.label("fm_custom")
    # Inside 0xFFF1CC79: R6-R13 are already saved by PUSHM R6-R13; 0x14[SP] = force_full; exit via 0xFFF1CF3A!
    a.mov_l_ind(0, 6, 0x14)               # R6 = force_full
    a.mov_l_imm(VA_RAM_SNAP_CURR, 7)
    a.mov_l_imm(VA_RAM_SNAP_PREV, 8)
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 9)
    a.and_imm(1, 9)                       # R9 = theme_bank (0=Day, 1=Night)
    a.mov_l_imm(VA_RAM_LANG, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)                      # R10 = lang (0=EN, 1=RU)
    a.mov_l_imm(fm_meta_va, 11)
    a.mov_l_imm(0, 12)                    # R12 = full_redraw flag

    # Full-canvas trigger: force_full!=0 OR mode/band/lang/scope changed OR canvas sentinels overwritten
    a.movu_w_reg(6, 14)
    a.cmp_imm(0, 14)
    a.bne_b("fm_set_full")
    a.movu_b_ind(7, 14, 0x10)
    a.movu_b_ind(8, 15, 0x10)
    a.cmp_reg(15, 14)
    a.bne_b("fm_set_full")
    a.movu_b_ind(7, 14, 0x08)
    a.movu_b_ind(8, 15, 0x08)
    a.cmp_reg(15, 14)
    a.bne_b("fm_set_full")
    a.movu_b_ind(7, 14, 0x03)
    a.movu_b_ind(8, 15, 0x03)
    a.cmp_reg(15, 14)
    a.bne_b("fm_set_full")
    a.movu_b_ind(7, 14, 0x274)
    a.movu_b_ind(8, 15, 0x274)
    a.cmp_reg(15, 14)
    a.bne_b("fm_set_full")
    # Self-healing sentinels: upper (160, 26) == 0xFFFF/0x0000, lower (160, 275) == DAY_CONSOLE/NIGHT_CONSOLE
    a.mov_l_imm(0xFFFF, 15)
    a.cmp_imm(0, 9)
    a.beq_b("fm_sent_up_ok")
    a.mov_l_imm(0x0000, 15)
    a.label("fm_sent_up_ok")
    a.mov_l_imm(VA_FRAMEBUFFER + (26 * 320 + 160) * 2, 14)
    a.movu_w_ind(14, 14)
    a.cmp_reg(15, 14)
    a.bne_b("fm_set_full")
    a.mov_l_imm(RGB565_FM_DAY_CONSOLE, 15)
    a.cmp_imm(0, 9)
    a.beq_b("fm_sent_lo_ok")
    a.mov_l_imm(RGB565_FM_NIGHT_CONSOLE, 15)
    a.label("fm_sent_lo_ok")
    a.mov_l_imm(VA_FRAMEBUFFER + (275 * 320 + 160) * 2, 14)
    a.movu_w_ind(14, 14)
    a.cmp_reg(15, 14)
    a.beq_b("fm_chk_full_done")
    a.label("fm_set_full")
    a.mov_l_imm(1, 12)
    a.label("fm_chk_full_done")

    # 1) Upper canvas + pill + vintage radio + ◄/► arrows + theme-matched lower console + FM pill badge
    a.cmp_imm(0, 12)
    a.bne_b("fm_do_bg")
    a.bra_a("fm_skip_bg")
    a.label("fm_do_bg")
    a.mov_l_imm(2, 1)
    a.mov_l_ind(11, 2, 0x08)
    a.bsr_a(VA_FILL_RECT_THEME)
    a.mov_l_reg(9, 14)
    a.shll_imm(1, 14)
    a.add_reg(10, 14)
    a.mov_l_ind(11, 15, 0x04)
    a.mov_l_indexed(14, 15, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_imm(28, 3)
    a.mov_l_imm(100, 4)
    a.bsr_a("fn_rle_blit_rect")
    a.mov_l_ind(11, 15, 0x00)
    a.mov_l_indexed(9, 15, 1)
    a.mov_l_imm(62, 2)
    a.mov_l_imm(50, 3)
    a.mov_l_imm(196, 4)
    a.bsr_a("fn_rle_blit_rect")
    a.mov_l_reg(9, 14)
    a.shll_imm(1, 14)
    a.mov_l_ind(11, 15, 0x2C)
    a.mov_l_indexed(14, 15, 1)
    a.mov_l_imm(26, 2)
    a.mov_l_imm(158, 3)
    a.mov_l_imm(12, 4)
    a.bsr_a("fn_rle_blit_rect")
    a.mov_l_reg(9, 14)
    a.shll_imm(1, 14)
    a.add_imm(1, 14)
    a.mov_l_ind(11, 15, 0x2C)
    a.mov_l_indexed(14, 15, 1)
    a.mov_l_imm(282, 2)
    a.mov_l_imm(158, 3)
    a.mov_l_imm(12, 4)
    a.bsr_a("fn_rle_blit_rect")
    a.bsr_a("fn_fm_draw_console_base")
    a.mov_l_reg(9, 14)
    a.shll_imm(1, 14)                     # theme * 2 -> FM badge (0=Day FM, 2=Night FM)
    a.mov_l_ind(11, 15, 0x30)             # fm_badges_va
    a.mov_l_indexed(14, 15, 1)
    a.mov_l_imm(244, 2)
    a.mov_l_imm(245, 3)
    a.mov_l_imm(56, 4)
    a.bsr_a("fn_rle_blit_rect")
    a.mov_l_ind(11, 1, 0x18)
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.label("fm_skip_bg")

    # 2) Centered frequency from FM Radio Mode snapshot 0x14[R7] (exact 1 Hz!) + live RED dial needle
    a.cmp_imm(0, 12)
    a.bne_b("fm_draw_freq")
    a.mov_l_ind(7, 14, 0x14)
    a.mov_l_ind(8, 15, 0x14)
    a.cmp_reg(15, 14)
    a.bne_b("fm_draw_freq")
    a.movu_b_ind(7, 14, 0x2E)
    a.movu_b_ind(8, 15, 0x2E)
    a.and_imm(0xC0, 14)
    a.and_imm(0xC0, 15)
    a.cmp_reg(15, 14)
    a.bne_b("fm_draw_freq")
    a.bra_a("fm_skip_freq")

    a.label("fm_draw_freq")
    a.mov_l_imm(2, 1)
    a.mov_l_ind(11, 2, 0x10)
    a.bsr_a(VA_FILL_RECT_THEME)
    a.add_simm8(-0x10, 0, 0)
    a.mov_l_imm(0x20202020, 14)
    a.mov_l_store(14, 0, 0x04)
    a.mov_l_store(14, 0, 0x08)
    a.mov_l_imm(0x20, 14)
    a.mov_b_store(14, 0, 0x0C)
    a.mov_l_ind(7, 1, 0x14)               # R1 = freq_hz (1 Hz units, e.g. 102500000)
    a.add_simm8(0x04, 0, 2)
    a.bsr_a(VA_FMT_FREQ_HZ)
    a.add_simm8(0x04, 0, 1)
    a.mov_l_imm(6, 2)                     # R2 = cnt (4..6)
    a.movu_b_ind(0, 14, 0x09)
    a.cmp_imm(0, 14)
    a.bne_b("fm_keep_tr0")
    a.sub_imm(1, 2)
    a.label("fm_keep_tr0")
    a.movu_b_ind(0, 14, 0x04)
    a.cmp_imm(0x20, 14)
    a.bne_b("fm_keep_sp0")
    a.add_imm(1, 1)
    a.sub_imm(1, 2)
    a.label("fm_keep_sp0")
    a.mov_l_reg(2, 14)
    a.sub_imm(4, 14)
    a.cmp_imm(3, 14)
    a.bltu_b("fm_idx_ok")
    a.mov_l_imm(1, 14)
    a.label("fm_idx_ok")
    a.mov_l_store(14, 0, 0x00)
    a.shll_imm(3, 14)
    a.mov_l_ind(11, 15, 0x20)
    a.add_reg(14, 15)
    a.movu_b_ind(7, 3, 0x2E)
    a.shlr_imm(6, 3)
    a.and_imm(1, 3)
    a.mov_l_imm(3, 4)                     # R4 = freq_font_id = 3 (24x31)
    a.add_simm8(-0x14, 0, 0)
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 0, 0x00)
    a.mov_l_store(14, 0, 0x04)
    a.mov_b_store(14, 0, 0x08)
    a.mov_l_store(15, 0, 0x0C)
    a.mov_w_store(14, 0, 0x10)
    a.bsr_a(VA_DRAW_FREQ_DIGITS)
    a.add_simm8(0x14, 0, 0)
    a.mov_l_ind(7, 14, 0x14)
    a.cmp_imm(0, 14)
    a.beq_b("fm_skip_mhz")
    a.mov_l_ind(0, 14, 0x00)
    a.shll_imm(3, 14)
    a.mov_l_ind(11, 15, 0x24)
    a.add_reg(14, 15)
    a.add_simm8(-0x10, 0, 0)
    a.mov_l_imm(VA_STR_MHZ, 1)
    a.mov_l_imm(3, 2)
    a.mov_l_imm(4, 3)
    a.mov_l_imm(0, 4)
    a.mov_l_store(4, 0, 0x00)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_store(15, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)
    a.add_simm8(0x10, 0, 0)
    a.label("fm_skip_mhz")
    a.add_simm8(0x10, 0, 0)
    a.bsr_a("fn_fm_draw_dial_needle")
    a.label("fm_skip_freq")

    # 3) Theme-matched 10-block signal meter from Single-Band S-meter byte 0x73[R7]
    a.cmp_imm(0, 12)
    a.bne_b("fm_draw_meter")
    a.movu_b_ind(7, 14, 0x73)
    a.movu_b_ind(8, 15, 0x73)
    a.cmp_reg(15, 14)
    a.bne_b("fm_draw_meter")
    a.bra_a("fm_exit")

    a.label("fm_draw_meter")
    a.mov_l_imm(0, 6)
    a.movu_b_ind(7, 14, 0x73)
    a.mov_l_reg(14, 15)
    a.and_imm(0x06, 15)
    a.cmp_imm(0, 15)
    a.beq_b("fm_bars_ready")
    a.mov_l_reg(14, 15)
    a.and_imm(0x08, 15)
    a.cmp_imm(0, 15)
    a.bne_b("fm_bars_ready")
    a.shlr_imm(4, 14)
    a.and_imm(0x0F, 14)
    a.cmp_imm(10, 14)
    a.bltu_b("fm_bars_clamp")
    a.mov_l_imm(10, 14)
    a.label("fm_bars_clamp")
    a.mov_l_reg(14, 6)
    a.label("fm_bars_ready")
    # Pick theme-matched 10-block colors: R8=active, R10=inactive
    a.mov_l_imm(RGB565_FM_DAY_BAR_ON, 8)
    a.mov_l_imm(RGB565_FM_DAY_BAR_OFF, 10)
    a.cmp_imm(0, 9)
    a.beq_b("fm_mcol_ok")
    a.mov_l_imm(RGB565_FM_NIGHT_BAR_ON, 8)
    a.mov_l_imm(RGB565_FM_NIGHT_BAR_OFF, 10)
    a.label("fm_mcol_ok")
    a.mov_l_imm(0, 7)
    a.label("fm_bar_loop")
    a.mov_l_reg(7, 1)
    a.mul_imm(17, 1)
    a.add_simm8(54, 1, 1)
    a.mov_l_imm(249, 2)
    a.mov_l_imm(14, 3)
    a.mov_l_imm(13, 4)
    a.mov_l_reg(8, 5)
    a.cmp_reg(6, 7)
    a.bltu_b("fm_bar_on")
    a.mov_l_reg(10, 5)
    a.label("fm_bar_on")
    a.bsr_a("fn_fill_fb_rect")
    a.add_imm(1, 7)
    a.cmp_imm(10, 7)
    a.bltu_b("fm_bar_loop")
    a.mov_l_ind(11, 1, 0x18)
    a.bsr_a(VA_DIRTY_RECT_MARK)

    a.label("fm_exit")
    a.bra_a(VA_FM_DRAW_EPILOGUE)

    # 9d. Helper: fn_fm_draw_dial_needle (R7=snap_curr, R9=theme_bank, R11=fm_meta_va; preserves R7..R12)
    # Uses verified exact 1 Hz unit of 0x14[R7] via DIVU #100000 (0x186A0) -> freq_x10!
    # Draws theme-matched analog scale + crisp interactive RED moving tuning needle!
    a.align(4)
    a.label("fn_fm_draw_dial_needle")
    a.push_l(6)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 14, MOD_OFF_CFG_FM_BAND)  # 0=88-108, 1=76-108
    a.and_imm(1, 14)
    a.shll_imm(1, 14)
    a.add_reg(9, 14)                      # dial_idx = band*2 + theme (0..3)
    a.mov_l_ind(11, 15, 0x28)             # fm_dials_va
    a.mov_l_indexed(14, 15, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(188, 3)
    a.mov_l_imm(320, 4)
    a.bsr_a("fn_rle_blit_rect")

    # Compute freq_x10 = freq_hz / 100000 (e.g. 102,500,000 -> 1025 for 102.5 MHz!)
    a.mov_l_ind(7, 6, 0x14)
    a.divu_imm24(100000, 6)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 14, MOD_OFF_CFG_FM_BAND)
    a.cmp_imm(0, 14)
    a.bne_b("fmd_band76")
    # 88-108 MHz: nx = 35 + (((clamp(freq_x10, 880, 1080) - 880) * 5) >> 2)
    a.mov_l_imm(880, 14)
    a.cmp_reg(14, 6)
    a.bgeu_b("fmd_lo88_ok")
    a.mov_l_reg(14, 6)
    a.label("fmd_lo88_ok")
    a.mov_l_imm(1080, 15)
    a.cmp_reg(15, 6)
    a.bleu_b("fmd_hi88_ok")
    a.mov_l_reg(15, 6)
    a.label("fmd_hi88_ok")
    a.sub_reg(14, 6)
    a.mul_imm(5, 6)
    a.shlr_imm(2, 6)
    a.add_simm8(35, 6, 6)                 # nx = 35..285 (102.5 MHz -> 216!)
    a.bra_b("fmd_draw_needle")
    a.label("fmd_band76")
    # 76-108 MHz: nx = 32 + (((clamp(freq_x10, 760, 1080) - 760) * 4) / 5)
    a.mov_l_imm(760, 14)
    a.cmp_reg(14, 6)
    a.bgeu_b("fmd_lo76_ok")
    a.mov_l_reg(14, 6)
    a.label("fmd_lo76_ok")
    a.mov_l_imm(1080, 15)
    a.cmp_reg(15, 6)
    a.bleu_b("fmd_hi76_ok")
    a.mov_l_reg(15, 6)
    a.label("fmd_hi76_ok")
    a.sub_reg(14, 6)
    a.shll_imm(2, 6)
    a.divu_imm(5, 6)
    a.add_simm8(32, 6, 6)                 # nx = 32..288

    a.label("fmd_draw_needle")
    # Crisp interactive RED needle: 1px theme halo + 3px red bar + 1px coral center highlight
    a.mov_l_imm(RGB565_FM_DAY_CONSOLE, 5)
    a.cmp_imm(0, 9)
    a.beq_b("fmd_halo_ok")
    a.mov_l_imm(RGB565_FM_NIGHT_CONSOLE, 5)
    a.label("fmd_halo_ok")
    a.add_simm8(-2, 6, 1)
    a.mov_l_imm(191, 2)
    a.mov_l_imm(5, 3)
    a.mov_l_imm(24, 4)
    a.bsr_a("fn_fill_fb_rect")
    a.add_simm8(-1, 6, 1)
    a.mov_l_imm(192, 2)
    a.mov_l_imm(3, 3)
    a.mov_l_imm(22, 4)
    a.mov_l_imm(RGB565_FM_NEEDLE_RED, 5)
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_reg(6, 1)
    a.mov_l_imm(193, 2)
    a.mov_l_imm(1, 3)
    a.mov_l_imm(20, 4)
    a.mov_l_imm(RGB565_FM_NEEDLE_HI, 5)
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_ind(11, 1, 0x34)
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.rtsd(4, 6, 6)

    return a.finish()


def build_beta4_native_overlay(
    orig_c1: bytes,
    ui_patched_c1: bytes,
    font_path: Path,
    *,
    release: str,
    beta_label: str = "beta 5",
) -> tuple[bytes, dict, dict[str, list[Image.Image]]]:
    """Apply verified Beta 5 native RXv2 code, Safe Mode, Essentials Icon Submenu, S-Meter & FM UI.

    Strictly refuses any release other than '1.27', verifies exact stock opcodes at all 22 hook
    sites, verifies target flash slab 0x1A0000..0x1EFFFF is 100% erased 0xFF prior to writing,
    and returns (patched_c1, audit_report, preview_images).
    """
    if release != "1.27":
        raise ValueError(
            f"Native Beta 4/5 RX overlay is strictly verified for official release 1.27 only (got {release!r})"
        )
    if len(orig_c1) != 0x200000 or len(ui_patched_c1) != 0x200000:
        raise ValueError("Expected 2 MiB component1.bin")

    # 1. Verify EVERY hook site's exact stock bytes in logical fetch order
    logical_orig = word_unswap_rx_be(orig_c1)
    logical_mod = bytearray(word_unswap_rx_be(ui_patched_c1))
    for site in BETA4_HOOK_SITES:
        off = site.va - RX_FLASH_BASE
        actual = logical_orig[off:off + len(site.expected_logical)]
        if actual != site.expected_logical:
            raise ValueError(
                f"Hook site {site.name} at 0x{site.va:08x} mismatch: "
                f"expected {site.expected_logical.hex()}, got {actual.hex()}"
            )

    # 2. Render 11th Main Menu Tile + List Icons + 4 Module Pages + Light/Dark FM Radio Assets
    icon_rgb565, label_rgb565, tile_previews = render_tile11_assets(font_path)
    hub_rles, page_rles, ess_previews = render_essentials_hub_and_pages(
        font_path, rle4_encode_rgb565, beta_label=beta_label,
    )
    mm_list_rles, ess_list_rles, _, _ = render_list_icons_beta5(rle_encode_rgb565)
    fm_radio_rles, fm_pill_rles, fm_dial_rles, fm_arrow_rles, fm_badge_rles, fm_previews = (
        render_fm_radio_beta5_assets(font_path, rle_encode_rgb565)
    )

    # 3. Lay out .rodata + RGB565 assets at fixed offsets inside 0x1A2400..0x1EFFFF
    # (.text occupies 0x1A0000..0x1A23FF, max 9 KiB)
    ro_offset = 0x1A2400
    ro_base_va = RX_FLASH_BASE + ro_offset
    ro = bytearray()

    def _alloc(blob: bytes, align: int = 4) -> int:
        while len(ro) % align:
            ro.append(0xFF)
        va = ro_base_va + len(ro)
        ro.extend(blob)
        return va

    def _alloc_ui_str(text: str, label: str) -> tuple[int, int]:
        norm = text.replace("ё", "е").replace("Ё", "Е")
        raw = encode_prefixed_ui_string(norm, label)
        return _alloc(raw, align=4), len(raw) - 1

    stock_10 = orig_c1[0x2076:0x2076 + 30]
    if len(stock_10) != 30 or stock_10[:3] != b"\x01\x00\x03":
        raise ValueError("Unexpected stock Main Menu child list at 0xFFE02076")
    mm_children_va = _alloc(stock_10 + bytes([0x03, (MOD_LEAF_ID >> 8) & 0xFF, MOD_LEAF_ID & 0xFF]))
    icon11_byte_va = _alloc(bytes([MOD_ICON_ID, 0x00, 0x00, 0x00]))
    icon11_ptr_va = _alloc(struct.pack(">I", icon11_byte_va))
    nav_table_va = _alloc(NAV_TABLE_11)
    rect_full_va = _alloc(struct.pack(">4H", 0, 0, 319, 279))

    # Extended Quick Menu ID tables for QM[1] (VFO/MR) and QM[2] (DR): prepend MOD_QM_THEME_ID (0x01FE)
    stock_qm1_ids = orig_c1[0x9532:0x9532 + 64]
    stock_qm2_ids = orig_c1[0x9572:0x9572 + 50]
    if orig_c1[0x1B931] != 0x1F or struct.unpack_from(">I", orig_c1, 0x1B968)[0] != 0xFFE09532:
        raise ValueError("Unexpected QM[1] header bytes at 0x1B931/0x1B968")
    if orig_c1[0x1B96D] != 0x18 or struct.unpack_from(">I", orig_c1, 0x1B9A4)[0] != 0xFFE09572:
        raise ValueError("Unexpected QM[2] header bytes at 0x1B96D/0x1B9A4")
    qm1_ext_ids_va = _alloc(struct.pack(">H", MOD_QM_THEME_ID) + stock_qm1_ids, align=4)
    qm2_ext_ids_va = _alloc(struct.pack(">H", MOD_QM_THEME_ID) + stock_qm2_ids, align=4)

    # Russian MR/MW code-referenced strings deduplicated in .rodata
    mr_mw_str_vas: dict[str, int] = {}
    for _, _, _, ru_txt in MR_MW_CODE_JP_SITES:
        if ru_txt not in mr_mw_str_vas:
            va_s, _ = _alloc_ui_str(ru_txt, f"mr_mw:{ru_txt}")
            mr_mw_str_vas[ru_txt] = va_s

    icon_vas = [_alloc(buf, align=4) for buf in icon_rgb565]
    label_vas = [_alloc(buf, align=4) for buf in label_rgb565]
    stub_rle_vas = [_alloc(buf, align=4) for buf in hub_rles]
    page_rle_vas = [_alloc(buf, align=4) for buf in page_rles]
    mm_list_icon_vas = [_alloc(buf, align=4) for buf in mm_list_rles]
    ess_list_icon_vas = [_alloc(buf, align=4) for buf in ess_list_rles]
    fm_radio_vas = [_alloc(buf, align=4) for buf in fm_radio_rles]
    fm_pill_vas = [_alloc(buf, align=4) for buf in fm_pill_rles]
    fm_dial_vas = [_alloc(buf, align=4) for buf in fm_dial_rles]
    fm_arrow_vas = [_alloc(buf, align=4) for buf in fm_arrow_rles]
    fm_badge_vas = [_alloc(buf, align=4) for buf in fm_badge_rles]

    tile11_icons_va = _alloc(b"".join(struct.pack(">I", va) for va in icon_vas))
    tile11_labels_va = _alloc(b"".join(struct.pack(">I", va) for va in label_vas))
    stub_rles_va = _alloc(b"".join(struct.pack(">I", va) for va in stub_rle_vas)) if stub_rle_vas else _alloc(b"\x00\x00\x00\x00")
    page_rles_va = _alloc(b"".join(struct.pack(">I", va) for va in page_rle_vas))
    mm_icons_va = _alloc(b"".join(struct.pack(">I", va) for va in mm_list_icon_vas))
    ess_icons_va = _alloc(b"".join(struct.pack(">I", va) for va in ess_list_icon_vas))
    fm_radios_va = _alloc(b"".join(struct.pack(">I", va) for va in fm_radio_vas))
    fm_pills_va = _alloc(b"".join(struct.pack(">I", va) for va in fm_pill_vas))
    fm_dials_va = _alloc(b"".join(struct.pack(">I", va) for va in fm_dial_vas))
    fm_arrows_va = _alloc(b"".join(struct.pack(">I", va) for va in fm_arrow_vas))
    fm_badges_va = _alloc(b"".join(struct.pack(">I", va) for va in fm_badge_vas))

    # Procedural List UI string tables & metadata (list_meta_va: 21 x u32 = 84 B)
    def _pack_str_table(texts: list[str], prefix: str) -> int:
        entries = []
        for idx, t in enumerate(texts):
            s_va, s_len = _alloc_ui_str(t, f"{prefix}[{idx}]")
            entries.append(struct.pack(">2I", s_va, s_len))
        return _alloc(b"".join(entries))

    mm_titles_va = _pack_str_table(
        [en for _, en, _ in MAIN_MENU_LIST_ITEMS] + [ru for _, _, ru in MAIN_MENU_LIST_ITEMS],
        "mm_title",
    )
    ess_titles_va = _pack_str_table(
        [en for _, en, _ in ESSENTIALS_LIST_ITEMS] + [ru for _, _, ru in ESSENTIALS_LIST_ITEMS],
        "ess_title",
    )
    hdr_strs_va = _pack_str_table(
        [
            "Main Menu", "Главное меню",
            "ID52Mod", "ID52Mod",
            "Radio Profiles", "Профили радио",
            "About & Safe", "О прошивке",
        ],
        "hdr_str",
    )
    ftr_strs_va = _pack_str_table(
        [
            "[ENT] Open/Toggle  [CLR] Back",
            "[ENT] Вкл/Откр  [CLR] Назад",
            "[ENT] Apply Preset  [CLR] Back",
            "[ENT] Применить  [CLR] Назад",
        ],
        "ftr_str",
    )
    val_strs_va = _pack_str_table(
        [
            "Daylight", "Night", "Светлая", "Темная",
            "List", "Grid", "Список", "Сетка",
            "ON", "OFF", "ВКЛ", "ВЫКЛ",
            ">", "ACTIVE", "АКТИВ.", "Retro", "Stock", "Ретро",
        ],
        "val_str",
    )
    prof_strs_va = _pack_str_table(
        [
            "Daylight Field", "Night Stealth", "Bench Monitor", "Classic Minimal",
            "Полевой (день)", "Ночной режим", "Мониторинг", "Классический",
        ],
        "prof_str",
    )
    about_strs_va = _pack_str_table(
        [
            f"ID52Mod 1.27 {beta_label}",
            "Safe Mode: Hold [SQL] at boot",
            "QUICK: Theme Daylight/Night",
            "RF/TX/Boot: 100% Stock",
            f"ID52Mod 1.27 {beta_label}",
            "Сейф: [SQL] при включении",
            "QUICK: Тема Светлая/Темная",
            "RF/TX/Boot: 100% сток",
        ],
        "about_str",
    )
    qm_theme_vas = [
        _alloc_ui_str(t, f"qm_theme[{i}]")[0]
        for i, t in enumerate((
            "<<Theme: Daylight>>",
            "<<Theme: Night>>",
            "<<Тема: Светлая>>",
            "<<Тема: Темная>>",
        ))
    ]
    qm_theme_ptrs_va = _alloc(b"".join(struct.pack(">I", va) for va in qm_theme_vas))

    rect_hdr_title_va = _alloc(struct.pack(">4H", 10, 7, 236, 28))
    rect_hdr_cnt_va = _alloc(struct.pack(">4H", 248, 7, 312, 28))
    rect_ftr_va = _alloc(struct.pack(">4H", 8, 256, 312, 277))
    mm_row_rects_va = _alloc(b"".join(struct.pack(">4H", 48, 38 + r * 39 + 8, 282, 38 + r * 39 + 29) for r in range(6)))
    mm_chev_rects_va = _alloc(b"".join(struct.pack(">4H", 284, 38 + r * 39 + 8, 302, 38 + r * 39 + 29) for r in range(6)))
    ess_row_rects_va = _alloc(b"".join(struct.pack(">4H", 42, 36 + r * 36 + 7, 206, 36 + r * 36 + 28) for r in range(6)))
    ess_val_rects_va = _alloc(b"".join(struct.pack(">4H", 208, 36 + r * 36 + 7, 302, 36 + r * 36 + 28) for r in range(6)))
    prof_row_rects_va = _alloc(b"".join(struct.pack(">4H", 16, 54 + r * 44 + 10, 214, 54 + r * 44 + 32) for r in range(4)))
    prof_val_rects_va = _alloc(b"".join(struct.pack(">4H", 216, 54 + r * 44 + 10, 304, 54 + r * 44 + 32) for r in range(4)))
    about_row_rects_va = _alloc(b"".join(struct.pack(">4H", 16, 50 + r * 38, 304, 50 + r * 38 + 24) for r in range(4)))
    rect_about_stat_va = _alloc(struct.pack(">4H", 16, 208, 304, 232))

    list_meta_va = _alloc(
        struct.pack(
            ">21I",
            mm_icons_va,
            ess_icons_va,
            mm_titles_va,
            ess_titles_va,
            hdr_strs_va,
            ftr_strs_va,
            val_strs_va,
            prof_strs_va,
            about_strs_va,
            qm_theme_ptrs_va,
            rect_hdr_title_va,
            rect_hdr_cnt_va,
            rect_ftr_va,
            mm_row_rects_va,
            mm_chev_rects_va,
            ess_row_rects_va,
            ess_val_rects_va,
            prof_row_rects_va,
            prof_val_rects_va,
            about_row_rects_va,
            rect_about_stat_va,
        )
    )

    # Essentials & Battery/S-Meter metadata table (22 x u32 = 88 B)
    rect_batt_status_va = _alloc(struct.pack(">4H", 40, 3, 86, 20))
    rect_hub_volt_va = _alloc(struct.pack(">4H", 218, 46, 298, 72))
    rect_hub_minmax_va = _alloc(struct.pack(">4H", 136, 74, 298, 96))
    rect_smeter_live_va = _alloc(struct.pack(">4H", 22, 92, 298, 114))
    rect_hub_bar_va = _alloc(struct.pack(">4H", 24, 102, 296, 113))
    row_val_rects_va = _alloc(
        struct.pack(">4H", 214, 136, 298, 157)
        + struct.pack(">4H", 214, 172, 298, 193)
        + struct.pack(">4H", 214, 208, 298, 229)
    )
    str_on_va = _alloc(b"ON    \x00")
    str_off_va = _alloc(b"OFF   \x00")
    str_live_va = _alloc(b"LIVE  \x00")
    str_10s_va = _alloc(b"10 SEC\x00")
    str_1m_va = _alloc(b"1 MIN \x00")
    str_1s_va = _alloc(b"1 SEC \x00")
    str_3s_va = _alloc(b"3 SEC \x00")
    str_hold_va = _alloc(b"HOLD  \x00")
    str_88_va = _alloc(b"88-108\x00")
    str_76_va = _alloc(b"76-108\x00")
    str_ent_va = _alloc(b"[ENT] \x00")
    str_liion_va = _alloc(b"LI-ION\x00")
    str_chg_va = _alloc(b"CHARGE\x00")
    str_extdc_va = _alloc(b"EXT DC\x00")
    hub_tile_xy_va = _alloc(struct.pack(">8H", 12, 46, 166, 46, 12, 148, 166, 148))
    ess_meta_va = _alloc(
        struct.pack(
            ">22I",
            rect_batt_status_va,
            rect_hub_volt_va,
            rect_hub_minmax_va,
            rect_smeter_live_va,
            rect_hub_bar_va,
            page_rles_va,
            row_val_rects_va,
            str_on_va,
            str_off_va,
            str_live_va,
            str_10s_va,
            str_1m_va,
            str_1s_va,
            str_3s_va,
            str_hold_va,
            str_88_va,
            str_76_va,
            str_ent_va,
            str_liion_va,
            str_chg_va,
            str_extdc_va,
            hub_tile_xy_va,
        )
    )

    # FM Radio layout rects, "ATT" string & metadata pointer table
    rect_fm_upper_va = _alloc(struct.pack(">4H", 0, 24, 319, 185))
    rect_fm_att_va = _alloc(struct.pack(">4H", 262, 28, 307, 49))
    rect_fm_freq_band_va = _alloc(struct.pack(">4H", 46, 147, 273, 182))
    rect_fm_vol_clear_va = _alloc(struct.pack(">4H", 14, 202, 305, 255))
    rect_fm_console_va = _alloc(struct.pack(">4H", 0, 186, 319, 279))
    rect_fm_dial_va = _alloc(struct.pack(">4H", 0, 188, 319, 233))
    str_att_va = _alloc(b"ATT\x00")
    fm_freq_rects_va = _alloc(
        struct.pack(">4H", 92, 148, 178, 181)
        + struct.pack(">4H", 80, 148, 190, 181)
        + struct.pack(">4H", 68, 148, 202, 181)
    )
    fm_mhz_rects_va = _alloc(
        struct.pack(">4H", 180, 154, 232, 181)
        + struct.pack(">4H", 192, 154, 244, 181)
        + struct.pack(">4H", 204, 154, 256, 181)
    )
    fm_meta_va = _alloc(
        struct.pack(
            ">14I",
            fm_radios_va,
            fm_pills_va,
            rect_fm_upper_va,
            rect_fm_att_va,
            rect_fm_freq_band_va,
            rect_fm_vol_clear_va,
            rect_fm_console_va,
            str_att_va,
            fm_freq_rects_va,
            fm_mhz_rects_va,
            fm_dials_va,
            fm_arrows_va,
            fm_badges_va,
            rect_fm_dial_va,
        )
    )

    while len(ro) % 4:
        ro.append(0xFF)

    # 4. Assemble RXv2 .text at 0xFFFA0000
    text_logical, symbols = _assemble_beta4_code(
        mm_children_va=mm_children_va,
        icon11_ptr_va=icon11_ptr_va,
        nav_table_va=nav_table_va,
        rect_full_va=rect_full_va,
        tile11_icons_va=tile11_icons_va,
        tile11_labels_va=tile11_labels_va,
        stub_rles_va=stub_rles_va,
        ess_meta_va=ess_meta_va,
        fm_meta_va=fm_meta_va,
        list_meta_va=list_meta_va,
    )
    if len(text_logical) > (ro_offset - NATIVE_FLASH_OFFSET):
        raise ValueError(f"Native .text ({len(text_logical)} B) overflowed {ro_offset - NATIVE_FLASH_OFFSET} B code slot")

    total_end = ro_offset + len(ro)
    if total_end > NATIVE_FLASH_LIMIT:
        raise ValueError(
            f"Native flash payload ends at 0x{total_end:06x}, exceeding limit 0x{NATIVE_FLASH_LIMIT:06x}"
        )

    # Verify target flash span is 100% erased 0xFF in both original and UI-patched component1!
    if any(b != 0xFF for b in orig_c1[NATIVE_FLASH_OFFSET:total_end]):
        raise ValueError("Target native flash span is not erased 0xFF in original component1")
    if any(b != 0xFF for b in ui_patched_c1[NATIVE_FLASH_OFFSET:total_end]):
        raise ValueError("Target native flash span overlaps UI-patched component1 data")

    # 5. Patch all 29 hook sites & 17 MR/MW Russian MOV.L code immediates in logical instruction space
    hook_records = []
    for site in BETA4_HOOK_SITES:
        target_va = symbols[site.target_symbol]
        opcode = 0x05 if site.call_mode == "bsr" else 0x04
        patch_bytes = encode_branch24(opcode, site.va, target_va) + (b"\x03" * (len(site.expected_logical) - 4))
        off = site.va - RX_FLASH_BASE
        logical_mod[off:off + len(patch_bytes)] = patch_bytes
        hook_records.append({
            "name": site.name,
            "va": f"0x{site.va:08x}",
            "size": len(patch_bytes),
            "target_symbol": site.target_symbol,
            "target_va": f"0x{target_va:08x}",
            "before_logical_hex": site.expected_logical.hex(),
            "after_logical_hex": patch_bytes.hex(),
        })

    for instr_va, reg_num, stock_target_va, ru_txt in MR_MW_CODE_JP_SITES:
        off = instr_va - RX_FLASH_BASE
        expected = bytes([0xFB, ((reg_num & 0xF) << 4) | 0x02]) + struct.pack("<I", stock_target_va)
        actual = bytes(logical_orig[off:off + 6])
        if actual != expected:
            raise ValueError(
                f"MR/MW code string site at 0x{instr_va:08x} mismatch: expected {expected.hex()}, got {actual.hex()}"
            )
        patched = bytes([0xFB, ((reg_num & 0xF) << 4) | 0x02]) + struct.pack("<I", mr_mw_str_vas[ru_txt])
        logical_mod[off:off + 6] = patched

    # Write .text (logical order) at 0x1A0000 before word-swapping
    logical_mod[NATIVE_FLASH_OFFSET:NATIVE_FLASH_OFFSET + len(text_logical)] = text_logical

    # Convert logical instruction image back to big-endian word-swapped flash layout
    raw_out = bytearray(word_swap_rx_be(bytes(logical_mod)))

    # Write big-endian .rodata + RGB565 data DIRECTLY in raw flash space (data fetch is NOT word-swapped!)
    raw_out[ro_offset:ro_offset + len(ro)] = ro

    # Wire QM[1] (VFO/MR) & QM[2] (DR) extended item arrays (Safe Mode hides idx 0 via fn_qm1_vis/fn_qm2_vis!)
    raw_out[0x1B931] = 0x20
    struct.pack_into(">I", raw_out, 0x1B968, qm1_ext_ids_va)
    raw_out[0x1B96D] = 0x19
    struct.pack_into(">I", raw_out, 0x1B9A4, qm2_ext_ids_va)

    # Hard safety invariant: boot block 0x1FE000..0x1FFFFF MUST remain untouched!
    if raw_out[0x1FE000:] != orig_c1[0x1FE000:]:
        raise RuntimeError("SAFETY VIOLATION: boot block modified by native overlay")

    audit = {
        "schema": 1,
        "release": release,
        "safe_mode_key": "SQL (key_code 0x01 / 0x0004BE1E bit 0 at boot)",
        "ram_control_block": f"0x{MOD_RAM_BASE:08x}..0x{MOD_RAM_BASE + 0x3f:08x}",
        "flash_text_va": f"0x{NATIVE_FLASH_VA:08x}",
        "flash_text_size": len(text_logical),
        "flash_rodata_va": f"0x{ro_base_va:08x}",
        "flash_rodata_size": len(ro),
        "flash_total_end": f"0x{total_end:06x}",
        "stub_rle_sizes": [len(r) for r in hub_rles],
        "mm_list_icon_rle_sizes": [len(r) for r in mm_list_rles],
        "ess_list_icon_rle_sizes": [len(r) for r in ess_list_rles],
        "page_rle_sizes": [len(r) for r in page_rles],
        "fm_radio_rle_sizes": [len(r) for r in fm_radio_rles],
        "fm_pill_rle_sizes": [len(r) for r in fm_pill_rles],
        "fm_dial_rle_sizes": [len(r) for r in fm_dial_rles],
        "mr_mw_code_string_patches": len(MR_MW_CODE_JP_SITES),
        "symbols": {k: f"0x{v:08x}" for k, v in sorted(symbols.items())},
        "hooks": hook_records,
        "component1_sha256": digest(bytes(raw_out)),
    }
    previews = {
        "tile11": tile_previews,
        "mm_list_screens": ess_previews["mm_list"],
        "stub_screens": ess_previews["hub"],
        "essentials_battery": ess_previews["battery"],
        "essentials_smeter": ess_previews["smeter"],
        "essentials_fm": ess_previews["fm"],
        "essentials_scope": ess_previews["scope"],
        "fm_radio_screens": fm_previews,
    }
    return bytes(raw_out), audit, previews
