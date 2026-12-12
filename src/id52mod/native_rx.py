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
    _draw_hub_icon,
    render_essentials_hub_and_pages,
    render_fm_radio_beta5_assets,
    render_list_icons_beta5,
)
from .beta7_scanner import (
    COORD_OFF_AVOID_TICK,
    COORD_OFF_CB_FAV_BM,
    COORD_OFF_PAINTED_VOL,
    COORD_OFF_CB_GRP,
    COORD_OFF_CB_SEL,
    COORD_OFF_CB_TOP,
    COORD_OFF_FE_BAND,
    COORD_OFF_FE_CUR,
    COORD_OFF_FE_EDIT_HZ,
    COORD_OFF_FE_ERR,
    COORD_OFF_FE_ORIG_HZ,
    COORD_OFF_LAST_VOL,
    COORD_OFF_MS_MODE_A,
    COORD_OFF_MS_MODE_B,
    COORD_OFF_MS_PREV_CH_A,
    COORD_OFF_MS_PREV_CH_B,
    COORD_OFF_MS_PREV_GRP_A,
    COORD_OFF_MS_PREV_GRP_B,
    COORD_OFF_PK_CNT,
    COORD_OFF_PK_GRP,
    COORD_OFF_PK_IDX,
    COORD_OFF_PK_LEN,
    COORD_OFF_PK_PTR,
    COORD_OFF_PK_REG,
    COORD_OFF_PK_SEL,
    COORD_OFF_PK_STAGE,
    COORD_OFF_PK_TOP,
    COORD_OFF_PK_VALID,
    COORD_OFF_PUMP_ACC,
    COORD_OFF_PUMP_LAST,
    COORD_OFF_REPLAY_ST,
    COORD_OFF_SCAN_TOP,
    COORD_OFF_SMART_GRP,
    COORD_OFF_SWEEP_PH,
    COORD_OFF_TEMP_AVOID,
    COORD_OFF_TONE_SEL,
    COORD_OFF_VOL_TMR,
    MOD_COORD_BASE,
    MOD_COORD_SIZE,
    MOD_MEMSCOPE_BAND_STRIDE,
    MOD_MEMSCOPE_BASE,
    MOD_MEMSCOPE_DR_FREQ_BASE,
    MOD_MEMSCOPE_SIZE,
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
    VA_FREQ_IN_BAND_CHK,
    VA_GET_ACTIVE_DR_IDX,
    VA_GET_DR_COUNT,
    VA_GET_DTCS_CODE,
    VA_GET_LIVE_VOL,
    VA_GET_MR_FREQ,
    VA_GET_MR_MODE,
    VA_GET_MR_SKIP,
    VA_GET_TONE_IDX,
    VA_GET_TONE_MODE,
    VA_IS_QSO_RECORDING,
    VA_IS_TONE_SCAN,
    VA_PHYS_VOL_CONT,
    VA_PHYS_VOL_HOOK,
    VA_RAM_HW_TICK_BYTE,
    VA_RAM_SCOPE_STRUCT,
    VA_SCOPE_BIN_VALID_CONT,
    VA_SCOPE_BIN_VALID_HOOK,
    VA_SCOPE_GET_FREQ_CONT,
    VA_SCOPE_GET_FREQ_HOOK,
    VA_SCOPE_GET_MOD_CONT,
    VA_SCOPE_GET_MOD_HOOK,
    VA_SCOPE_HW_GATE,
    VA_SCOPE_IS_41,
    VA_SCOPE_ON_TUNE_CONT,
    VA_SCOPE_ON_TUNE_HOOK,
    VA_SCOPE_SET_SWEEP_CONT,
    VA_SCOPE_SET_SWEEP_HOOK,
    VA_SCOPE_WF_CLEAR,
    VA_SCOPE_WF_SHIFT,
    VA_SET_MR_CH,
    VA_SET_MR_GRP,
    VA_SET_VFO_FREQ,
    VA_TEMP_SKIP_CANCEL,
    VA_UI_PUMP_HOOK,
    VA_UI_PUMP_ORIG,
    VA_VOICE_PLAY_CHECK,
    VA_VOICE_PLAY_ENTER,
    emit_beta7_init,
    emit_beta7_productivity_pages,
    emit_beta7_scope_and_coordinator,
)
from .beta7_packs import (
    emit_beta7_packs_code,
    pack_freq_packs_rodata,
)
from .beta8_monitor import (
    emit_beta8_monitor_and_diag_code,
    pack_beta8_rodata,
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
MOD_OFF_SUB_PAGE = 0x0A     # u8: 0=ID52Mod List, 1=Battery, 2=S-Meter, 3=FM, 4=Scope, 5=Profiles, 6=About, 7=Scan, 8=RF Log, 9=D-STAR&SD
MOD_OFF_HUB_SEL = 0x0B      # u8: 0..7 selected item in 8-item Settings-only ID52Mod List
MOD_OFF_OPT_SEL = 0x0C      # u8: 0..3 selected option row in active module/profile/scan page
MOD_OFF_HUB_TOP = 0x0D      # u8: 0..2 scroll top of 8-item ID52Mod List (6 visible)
MOD_OFF_MM_TOP = 0x0E       # u8: 0..12 scroll top of 18-item Main Menu List (6 visible)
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
MOD_OFF_SM_RX_PREV = 0x2B     # u8: reserved (legacy)
MOD_OFF_SM_RX_HITS = 0x2C     # u16 BE: session RX hit counter (0..999, driven by [R6] & 0x06 carrier open)
MOD_OFF_SM_A_ACT = 0x2E       # u8: VFO A true squelch/RX carrier active state (0=idle, 1=RX active)
MOD_OFF_SM_B_ACT = 0x2F       # u8: VFO B true squelch/RX carrier active state (0=idle, 1=RX active)
MOD_OFF_SCAN_HOLD = 0x30      # u8: UX-01 Dedicated Scan Screen Hold state (0=Normal, 1=Held)
MOD_OFF_SCAN_SAVED_PAUSE = 0x31  # u8: saved stock Pause Timer (0x0003D66B) before Hold (default 4 = 10s)
MOD_OFF_SCAN_SIG = 0x32       # u16 BE: UX-01 Scan Screen live redraw signature (init 0xFFFF)
MOD_OFF_LOG_COUNT = 0x34      # u16 BE: SC-02 RF Event Log active entry count (0..128)
MOD_OFF_LOG_HEAD = 0x36       # u16 BE: SC-02 RF Event Log circular write cursor (0..127)
MOD_OFF_LOG_SEL = 0x38        # u16 BE: UX-04 Discovery selected row index (0..127)
MOD_OFF_LOG_TOP = 0x3A        # u16 BE: UX-04 Discovery scroll top index (0..123)
MOD_OFF_LOG_SORT = 0x3C       # u8: UX-04 Discovery view mode (0=Recent, 1=Top Hits)
MOD_OFF_LOG_CLR_ARM = 0x3D    # u8: UX-04 2-step Clear Log confirmation (0=idle, 1=armed)
MOD_OFF_SCAN_TICK = 0x3E      # u16 BE: monotonic ~4 Hz session tick for RX duration tracking
MOD_OFF_ACT_A_IDX = 0x40      # u8: active RF Log ring index for VFO A (0..127, 0xFF=none)
MOD_OFF_ACT_B_IDX = 0x41      # u8: active RF Log ring index for VFO B (0..127, 0xFF=none)
MOD_OFF_QM_LAUNCH = 0x42      # u8: 1 if Scan Screen / RF Log launched directly from [QUICK]
MOD_OFF_SWEEP_LOCK = 0x43     # u8: SC-02 sweep-exclusion guard (bit0=Band A, bit1=Band B, bit2=global scope sweep)
MOD_OFF_CFG_DSTAR_GW = 0x44   # u8: #63a Digital Repeater Set ON (GW) auto-'G' on RPT2[7] (0=OFF stock, 1=ON (GW))
MOD_OFF_CFG_FAST_PIC = 0x45   # u8: #63b Faster Share Picture RX Display 8 KiB FATFS chunks (1=ON, 0=OFF stock)
MOD_OFF_DIRECT_APP = 0x46     # u8: 0=via ID52Mod, 1=opened Scanner/RF Log from Main Menu, 2=direct Scanner->RF Log
MOD_OFF_SCAN_SIG2 = 0x48      # u16 BE: bit-packed UX-01 Scan Screen live state signature 2 (seg/act/hold/scan/run/band/mode/op)
MOD_OFF_RETURN_TO_SCAN = 0x4A # u8: 1=return straight to UX-01 Scan Screen when Write-to-New-CH (0xD3) pops
MOD_OFF_SCAN_PROG_IDX = 0x4B  # u8: active Program Scan edge index (0..24 for P00..P24)
MOD_OFF_SCAN_ACT_SIG = 0x4C   # u8: UX-01 action-row availability/range signature (init 0xFF)

# Static SC-02 RF Event Log Ring Buffer in verified unreferenced SRAM (0x0005F100..0x000600FF)
# Fixed 32-byte BE record x 128 entries = 4,096 B (0 heap, 0 dynamic alloc, 65,408 B SRAM still free!)
# Record layout (+0x00..+0x1F):
#   +0x00 u32 freq_hz | +0x04 u16 first_tick | +0x06 u16 duration_ticks | +0x08 u16 hit_count
#   +0x0A u8 peak_smeter (0..14) | +0x0B u8 flags (bit0=band, bits1..3=opmode, bits4..7=mod_mode)
#   +0x0C..+0x1F reserved (20 B zeroed)
MOD_RAM_CTRL_SIZE = 0x80
MOD_RFLOG_BASE = 0x0005F100
MOD_RFLOG_CAPACITY = 128
MOD_RFLOG_STRIDE = 32
MOD_SRAM_FREE_WINDOW = 0x00070000 - MOD_RAM_BASE  # 69,632 B verified free SRAM (0x0005F000..0x0006FFFF)
MOD_FLASH_TEXT_SLOT = 0x9000                       # 36,864 B .text slot (0x1A0000..0x1A8FFF)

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

MAIN_MENU_COUNT = 18        # 10 stock + 8 dedicated ID52Mod apps (exact 2 full 3x3 Grid pages / 18-item List)
MOD_SCAN_LEAF_ID = 0x01F8   # Main Menu slot 10: Scanner
MOD_PACKS_LEAF_ID = 0x01F9  # Main Menu slot 11: Freq Packs (Live RX & MR preload/import)
MOD_RFLOG_LEAF_ID = 0x01FA  # Main Menu slot 12: RF Log
MOD_MON_LEAF_ID = 0x01FB    # Main Menu slot 13: Dual-VFO Monitor A/B
MOD_CH_LEAF_ID = 0x01FC     # Main Menu slot 14: MR Channel Browser Pro
MOD_FREQ_LEAF_ID = 0x01FD   # Main Menu slot 15: Direct Frequency Input
MOD_DIAG_LEAF_ID = 0x01FE   # Main Menu slot 16: RX Diagnostics
MOD_LEAF_ID = 0x01FF        # Main Menu slot 17: ID52Mod (always last, settings only)
MOD_SCAN_ICON_ID = 0x0B     # 11 (Scanner Grid tile)
MOD_PACKS_ICON_ID = 0x0C    # 12 (Freq Packs Grid tile)
MOD_RFLOG_ICON_ID = 0x0D    # 13 (RF Log Grid tile)
MOD_MON_ICON_ID = 0x0E      # 14 (Monitor A/B Grid tile)
MOD_CH_ICON_ID = 0x0F       # 15 (MR Channels Grid tile)
MOD_FREQ_ICON_ID = 0x10     # 16 (Freq Input Grid tile)
MOD_DIAG_ICON_ID = 0x11     # 17 (RX Diagnostics Grid tile)
MOD_ICON_ID = 0x12          # 18 (ID52Mod Grid tile)
MOD_QM_SCAN_ID = 0x01FB   # UX-01 Dedicated Scan Screen (top of [QUICK])
MOD_QM_LOG_ID = 0x01FC    # UX-04 RF Discovery / Event Log (top of [QUICK])
MOD_QM_SAVE_ID = 0x01FD   # UX-02 Quick Save Channel -> stock Write to New CH 0xD3 (top of [QUICK])
MOD_QM_THEME_ID = 0x01FE  # 1-tap Theme Daylight/Night (bottom of [QUICK], always ON in Normal Mode)

# Verified 1.27 Beta 6/6.5 Main Menu RIGHT key, Scanner, VFO, Stock Write-to-New-CH (0xD3) & PLUS #61/#63 VAs (Ghidra 11.3.2)
VA_MM_RIGHT_HOOK = 0xFFE7568E       # stock in D-pad RIGHT handler 0xFFE7566E: BSR.A 0xFFE9F713 (4 B)
VA_MM_ENT_HANDLER = 0xFFE9F661      # stock Main Menu [ENT] handler called by 0xFFE7572E
VA_PUSH_SCREEN = 0xFFEC6CD2         # stock push_screen(screen_id=R1): 0x001=Main Menu, 0xD3=Write to New CH
SCREEN_WRITE_NEW_CH = 0xD3          # stock Memory Write ("Write to New CH") screen (verified in 0xFFE93693)
VA_GET_ACTIVE_BAND = 0xFFEAF503     # () -> R1 = active band (0=A, 1=B)
VA_GET_BAND_FREQ = 0xFFE98A2B       # (R1=band) -> R1 = live u32 frequency in Hz
VA_GET_BAND_MODE = 0xFFE98BF1       # (R1=band) -> R1 = live u8 modulation mode (0=FM,1=FMN,2=AM,3=AMN,4/5=DV)
VA_GET_BAND_OPMODE = 0xFFE98693     # (R1=band) -> R1 = live u8 opmode (0=DR,1=VFO,2=MR,3=CALL,4=WX)
VA_GET_BAND_MEM_GRP = 0xFFE98D1B    # (R1=band) -> R1 = current memory group for Write to New CH
VA_GET_BAND_MEM_CH = 0xFFE98CC3     # (R1=band) -> R1 = current memory channel for Write to New CH
VA_MW_INIT_STAGING = 0xFFEA19C7     # (grp=R1, ch=R2, is_new=R3, band=R4) -> populates 0x0004B29F staging record
VA_MW_NORM_BAND = 0xFFEA11E8        # (staging_ptr=R1) -> normalizes band defaults on 0x0004B29F
VA_MW_SYNC_DISPLAY = 0xFFEA0FAA     # () -> syncs 0x0004B29F staging record -> 0x00044E96 display struct
VA_RAM_MW_STAGING = 0x0004B29F      # stock Memory Write staging buffer (+0x00=u32 freq_hz, +0x09=u8 mod_mode)
VA_IS_SCANNING = 0xFFE70B53         # (R1=band) -> R1 = 1 if scanning, 0 if idle
VA_IS_SCAN_ACTIVE_RUN = 0xFFE70B76  # (R1=band) -> R1 = 1 if actively stepping, 0 if paused/idle
VA_SCAN_START_UI = 0xFFE71C5E       # (R1=band) -> exact stock scan launch (preps DSP/UI + 0xFFE6F923 + 0xFFE6FDE6)
VA_SCAN_STOP = 0xFFE6FA68           # (R1=band) -> exact stock scan stop
VA_SCAN_RESUME = 0xFFE6FDE6         # (R1=band) -> exact stock scan force-resume / next step
VA_SWITCH_OPMODE = 0xFFEB1A35       # (R1=cmd 0=VFO/1=MR/6=DR, R2=0) -> stock opmode switcher (stops scan & refreshes RF)
VA_GET_VFO_SCAN_TYPE = 0xFFE9B0E2   # (R1=band) -> R1 = VFO scan type (0=ALL, 1=BAND, 0x0C..0x24=P00..P24)
VA_SET_VFO_SCAN_TYPE = 0xFFE9B0EF   # (R1=type, R2=band) -> set VFO scan type
VA_GET_MR_SCAN_TYPE = 0xFFE9B0FC    # (R1=band) -> R1 = MR scan type (0=ALL, 1=NEAR, 2=SEL, 4..29=GROUP)
VA_SET_MR_SCAN_TYPE = 0xFFE9B109    # (R1=type, R2=band) -> set MR scan type
VA_SCAN_CHECK_PEDGE = 0xFFE6EEA7    # (R1=vfo_type 0x0C..0x24, R2=band) -> 0 iff programmed/valid (and loads bounds)
VA_TEMP_SKIP_CAN = 0xFFE722A1       # (R1=band) -> R1 != 0 iff Temp Skip Set is currently valid (QM 0x002F guard)
VA_TEMP_SKIP_EXEC = 0xFFE722FE      # (R1=band) -> real stock Temp Skip Set + resume (QM 0x002F; 0xFFE72333 was Cancel!)
VA_GET_RESUME_TIMER_HOOK = 0xFFE9BA3E  # stock: MOV.L #0x3BBD4,R14 (6 B); 0x1A97 table 0xFFE09778[6] = 0xFFFF (HOLD)
VA_GET_RESUME_TIMER_CONT = 0xFFE9BA44  # stock: ADD R1,R14; MOVU.B 0x1A97[R14],R1; RTS
VA_GET_PAUSE_TIMER_HOOK = 0xFFE9BA4B   # stock: MOV.L #0x3BBD4,R14 (6 B); 0x1A95 table 0xFFE09786[10] = 0xFFFF (HOLD)
VA_GET_PAUSE_TIMER_CONT = 0xFFE9BA51   # stock: ADD R1,R14; MOVU.B 0x1A95[R14],R1; RTS
VA_RAM_LIVE_SMETER_BASE = 0x0004BD81   # live hardware S-meter byte array: [0]=Band A, [1]=Band B (0..15)
VA_IS_SQUELCH_OPEN = 0xFFEFAA4A        # (R1=band) -> R1 != 0 iff live squelch/carrier open
VA_RAM_TOP_SCREEN_ID = 0x0003D932      # 0x3BBD4 + 0x1D5E: u16 BE active top screen ID (0x00D3=Write to New CH)
VA_RAM_PAUSE_TIMER = 0x0003D66B     # reference only (0x1A97 Resume Timer; NEVER mutated by Scanner Pro!)

# Verified 1.27 #61 (PLUS 1.12 Scan / Sub Band Mute fix) VAs
VA_SUB_MUTE_HOOK = 0xFFEFAC60       # stock: PUSHM R6-R8; MOV.L R1,R6 (4 B)
VA_SUB_MUTE_STOCK_CONT = 0xFFEFAC64 # stock: BSR.A 0xFFEAF503
VA_SUB_MUTE_MUTE_TAIL = 0xFFEFACB9  # stock MUTE tail (expects R7=target, R8=0x4F0B8)
VA_SUB_MUTE_UNMUTE_TAIL = 0xFFEFACCE # stock UNMUTE tail (expects R6=target, R8=0x4F0B8)
VA_IS_DUALWATCH = 0xFFEAF4DA        # () -> R1 = 1 if Dual Watch active
VA_SUBMUTE_HELPER1 = 0xFFEB5983     # (R1=band) -> R1 = 1 if Band Scope active on band
VA_SUBMUTE_HELPER2 = 0xFFE70D7B     # (R1=band) -> R1 = 1 if actively stepping scan (0 when paused/stopped)
VA_RAM_BAND_CTRL = 0x0003F1F0       # per-band control struct (stride 0x78; +0x3D bit2 = hold/TX preserve)
VA_RAM_SUBMUTE_STAT = 0x0004F0B8    # [+1+band] bit1=sub mute active, bit4=squelch open
VA_RAM_SUBMUTE_CFG = 0x0003D6B7     # 0x3BBD4 + 0x1AE3: Sub Band Mute setting (1 or 3 = mute on MAIN RX)

# Verified 1.27 #63a (PLUS 1.10 Digital Repeater Set ON (GW)) VAs
VA_DSTAR_ONGW_HOOK = 0xFFEDD621     # stock: CMP #0x47,R1; BNE.B 0xFFEDD64E (5 B)
VA_DSTAR_ONGW_IS_G = 0xFFEDD626     # stock: ADD #0x31F,R8,R8 -> compare & copy RPT2
VA_DSTAR_ONGW_SKIP = 0xFFEDD64E     # stock: no-change path
VA_DSTAR_ONGW_COMMIT = 0xFFEDD654   # stock: commit updated RPT2
VA_MEMCMP = 0xFFF8BB06              # stock memcmp(R1=a, R2=b, R3=len) -> R1

# Verified 1.27 #63b (PLUS 1.10 Faster Share Picture RX Display: 8 KiB FATFS chunks) VAs
VA_RXPIC_ZERO1_HOOK = 0xFFF36E7B    # stock: MOV.L #0x835,R8; MOV.L #0x200,R9 (8 B -> 0x106A00 B total)
VA_RXPIC_ZERO1_STOCK = 0xFFF36E83   # stock loop entry
VA_RXPIC_ZERO1_DONE = 0xFFF36E9F    # stock post-loop err check (checks R11)
VA_RXPIC_ZERO2_HOOK = 0xFFF36F9F    # stock: MOV.L #0x12C,R8; MOV.L #0x200,R9 (8 B -> 0x25800 B total)
VA_RXPIC_ZERO2_STOCK = 0xFFF36FA7   # stock loop entry
VA_RXPIC_ZERO2_DONE = 0xFFF36FC2    # stock post-loop err check (checks R1; expects R10=0xFFE07B4F)
VA_RXPIC_ZERO3_HOOK = 0xFFF37084    # stock: MOV.L #0x708,R8; MOV.L #0x200,R9 (8 B -> 0xE1000 B total)
VA_RXPIC_ZERO3_STOCK = 0xFFF3708C   # stock loop entry
VA_RXPIC_ZERO3_DONE = 0xFFF370A7    # stock post-loop err check (checks R1; expects R10=0xFFE07B4F)
VA_FATFS_WRITE = 0xFFF353C8         # stock f_write(fh=R1, buf=R2, len=R3, &written=R4) -> R1=err
VA_STOCK_ZERO_512 = 0xFFE07B4F      # stock 512 B zero buffer in ROM (used for trailing 8 B write)

# Verified 1.27 Language, Channel-Name Editor, GPS & Quick Menu addresses
VA_RAM_DISP_LANG = 0x0003D683       # Display Language (0=EN, 1=RU/JP slot)
VA_RAM_SYS_LANG = 0x0003D684        # System Language (0=EN, 1=RU/JP slot)
VA_RAM_BG_COLOR = 0x0003D686        # Background Color (0=Black/Night, 1=White/Daylight)
VA_RAM_GPS_SELECT = 0x0003D69A      # 0x3BBD4 + 0x1AC6: GPS Select (0=OFF, 1=Internal GPS, 2=Manual)
VA_QM1_STOCK_TABLE = 0xFFE09532     # 32 x u16 BE stock VFO/MR Quick Menu item IDs
VA_QM2_STOCK_TABLE = 0xFFE09572     # 25 x u16 BE stock DR Quick Menu item IDs

# Verified 1.27 Beta 7.1 Dial, Volume, Active MR Name, Program Edge & Scope Edge Force VAs
VA_MM_DIAL_HOOK = 0xFFEB281A        # stock: BSR.A 0xFFE9F713 (4 B; R1=3 CW, R1=2 CCW on screen 0x001)
VA_RAM_VOL_LEVEL = 0x00FF895F       # 0x00FF8000 + 0x95F: live volume level (0..39 = 0x00..0x27)
VA_RAM_ACTIVE_MR_NAME = 0x0004B84B  # 0x0004B524 + 0x327 (+ band*0x39): active 16-byte MR channel name (O(1))
VA_GET_BAND_FREQ_STEP = 0xFFE98A63  # (R1=&freq_out, R2=&step_out, R3=band) -> reads live freq & step_idx
VA_STEP_IDX_TO_HZ = 0xFFE6D68C      # (R1=step_idx, R2=0) -> R1 = step_hz (0xFFE1FCBC table)
VA_GET_FREQ_BAND = 0xFFE99689       # (R1=freq_hz) -> R1 = band_id
VA_SET_SCAN_DIR = 0xFFE9B141        # (R1=dir 0=UP/1=DN, R2=band) -> sets stock scan direction bit6 of 0x1B64
VA_READ_PROG_EDGE = 0xFFE9B246      # (R1=&freq, R2=&mode, R3=&step, R4=p_idx, [SP]=edge0/1, 1[SP]=band) -> valid
VA_RAM_GROUP_LINK_BASE = 0x0004B9A8 # 0x0004B524 + 0x484 (+ band*13): 13-byte stock MR Group Link bitmask
VA_SCOPE_EDGE_FORCE_HOOK = 0xFFF0B6B8  # stock: PUSHM R6-R13; SUB #0xC,SP (4 B)
VA_SCOPE_EDGE_FORCE_CONT = 0xFFF0B6BC  # stock: CMP #0,R1; MOV.L 0x30[SP],R6; ...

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
    (0xFFE7B09C, 2, 0xFFE53427, "-- Пусто --"),
    (0xFFE7BFEE, 2, 0xFFE53457, "Последн.(MAIN)"),
    (0xFFE7BFCD, 2, 0xFFE53462, "Последний"),
    (0xFFE7C825, 8, 0xFFE53499, "Радио-группа"),
    (0xFFE7ED1A, 2, 0xFFE534B0, "Прием"),
    (0xFFE7ED54, 2, 0xFFE534C2, "Вся память"),
    (0xFFEA2818, 11, 0xFFE53EC5, "Все"),
    (0xFFEA2937, 4, 0xFFE53ED7, "<<В конец>>"),
    (0xFFEA2BEB, 11, 0xFFE53ED7, "<<В конец>>"),
    (0xFFEA2E71, 1, 0xFFE53F36, "Список групп"),
    # Remaining Channel/Group Name Editor mode labels (eliminates residual Kanji/Kana badges in lang==1)
    (0xFFF0B10A, 1, 0xFFE597B2, "ABC"),
    (0xFFF0B12F, 1, 0xFFE597B7, "abc"),
    (0xFFF0B22F, 1, 0xFFE597DF, "АБВ"),
    (0xFFF0B25B, 1, 0xFFE597E3, "123"),
    (0xFFF1D22C, 1, 0xFFE5ACB0, "Код:"),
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

    def pop_l(self, rd: int) -> None:
        self.emit(0x7E, 0xB0 | (rd & 0xF))

    def pushm(self, reg_lo: int, reg_hi: int) -> None:
        if not (0 <= reg_lo < reg_hi <= 15):
            raise ValueError(f"Invalid PUSHM range R{reg_lo}-R{reg_hi}; use push_l for single reg")
        self.emit(0x6E, ((reg_lo & 0xF) << 4) | (reg_hi & 0xF))

    def popm(self, reg_lo: int, reg_hi: int) -> None:
        if not (0 <= reg_lo < reg_hi <= 15):
            raise ValueError(f"Invalid POPM range R{reg_lo}-R{reg_hi}; use pop_l for single reg")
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

    def and_reg(self, rs: int, rd: int) -> None:
        self.emit(0x53, ((rs & 0xF) << 4) | (rd & 0xF))

    def or_reg(self, rs: int, rd: int) -> None:
        self.emit(0x57, ((rs & 0xF) << 4) | (rd & 0xF))

    def xor_reg(self, rs: int, rd: int) -> None:
        self.emit(0xFC, 0x37, ((rs & 0xF) << 4) | (rd & 0xF))

    def shll_reg(self, rs: int, rd: int) -> None:
        self.emit(0xFD, 0x62, ((rs & 0xF) << 4) | (rd & 0xF))

    def shlr_reg(self, rs: int, rd: int) -> None:
        self.emit(0xFD, 0x60, ((rs & 0xF) << 4) | (rd & 0xF))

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
    """Render all 3 custom Main Menu Grid tiles (11=Scanner, 12=RF Log, 13=ID52Mod) in exact stock card style.

    Returns:
      - icon_rles:     12 PackBits-16 RLE 106x55 buffers (tile_idx*4 + bank*2 + is_sel)
      - label_rles:    24 PackBits-16 RLE 106x24 buffers (tile_idx*8 + bank*4 + lang*2 + is_sel)
      - preview_tiles: 12 combined 106x79 RGB images (4 per tile: [day_en, day_ru, night_en, night_ru])
    """
    mm_dir = _examples_root() / "main-menu"
    manifest = json.loads((mm_dir / "manifest.json").read_text(encoding="utf-8"))
    settings = manifest["rasterization"]
    geometry = manifest["geometry"]
    scale = settings["supersample"]
    fit_size = (settings["icon_fit"][0] * scale, settings["icon_fit"][1] * scale)
    icon_px = min(fit_size)
    vec_pal = (
        ("#0d7a7a", "#d7eceb", "#142024"),
        ("#f5a623", "#342714", "#f5e3c2"),
    )
    tile_specs = (
        ("scanner", "Scanner", "Сканер"),
        ("packs", "Freq Packs", "Частоты"),
        ("rflog", "RF Log", "RF Лог"),
        ("monitor", "Monitor A/B", "Монитор"),
        ("channels", "MR Ch", "Каналы MR"),
        ("freq_edit", "Freq Input", "Частота"),
        ("rx_diag", "RX Diag", "Диагн. RX"),
        ("id52mod", "ID52Mod", "Мод"),
    )
    font = ImageFont.truetype(str(font_path), settings["label_font_size"] * scale)

    def _make_label_mask(text: str) -> Image.Image:
        l, t, r, b = font.getbbox(text)
        m = Image.new("L", (r - l, b - t), 0)
        ImageDraw.Draw(m).text((-l, -t), text, fill=255, font=font)
        return m.crop(m.getbbox())

    icon_rles: list[bytes] = []
    label_rles: list[bytes] = []
    previews: list[Image.Image] = []

    for kind, en_lbl, ru_lbl in tile_specs:
        if kind == "id52mod":
            icons_rgba = (
                _render_svg_rgba(mm_dir / "rich" / "id52mod.svg", fit_size),
                _render_svg_rgba(mm_dir / "rich" / "id52mod-night.svg", fit_size),
            )
        else:
            icons_rgba = tuple(
                _draw_hub_icon(kind, icon_px, acc, soft, ink) for acc, soft, ink in vec_pal
            )
        label_masks = {
            "english": _make_label_mask(en_lbl),
            "russian": _make_label_mask(ru_lbl),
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

        def _rle4_to_image(blob: bytes, size: tuple[int, int]) -> Image.Image:
            raw = rle4_decode_rgb565(blob, expected_pixels=size[0] * size[1])
            px = []
            for i in range(0, len(raw), 2):
                w = (raw[i] << 8) | raw[i + 1]
                r5, g6, b5 = (w >> 11) & 0x1F, (w >> 5) & 0x3F, w & 0x1F
                px.append(((r5 << 3) | (r5 >> 2), (g6 << 2) | (g6 >> 4), (b5 << 3) | (b5 >> 2)))
            im_out = Image.new("RGB", size)
            im_out.putdata(px)
            return im_out

        for bank_idx in (0, 1):
            icons_b = [_render_part("icon", st, bank_idx) for st in ("normal", "selected")]
            icon_blobs_b = [rle4_encode_rgb565(im) for im in icons_b]
            icon_rles.extend(icon_blobs_b)
            for lang in ("english", "russian"):
                labels_bl = [_render_part("english", st, bank_idx, lang) for st in ("normal", "selected")]
                label_blobs_bl = [rle4_encode_rgb565(im) for im in labels_bl]
                label_rles.extend(label_blobs_bl)
                combo = Image.new("RGB", (106, 79))
                combo.paste(_rle4_to_image(icon_blobs_b[1], (106, 55)), (0, 0))
                combo.paste(_rle4_to_image(label_blobs_bl[1], (106, 24)), (0, 55))
                previews.append(combo)
    return icon_rles, label_rles, previews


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
        "fn_scope_edge_left",
        "bsr",
    ),
    HookSite(
        "scope_edge_right",
        VA_SCOPE_EDGE_RIGHT_HOOK,
        bytes.fromhex("c7 0a 04 3d 06 00"),  # MOV.B R10,0x4[SP]; MOV.W #0,0xc[SP]
        "fn_scope_edge_right",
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
        "mm_right_key",
        VA_MM_RIGHT_HOOK,
        bytes.fromhex("05 85 a0 02"),  # BSR.A 0xFFE9F713 (D-pad RIGHT only)
        "fn_mm_right_key",
        "bsr",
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
    # Beta 6.5 PLUS Quick Wins (#61 Scan / Sub Band Mute fix, #63a D-STAR ON (GW), #63b 8 KiB Share Pic RX)
    HookSite(
        "sub_mute_fix",
        VA_SUB_MUTE_HOOK,
        bytes.fromhex("6e 68 ef 16"),  # PUSHM R6-R8; MOV.L R1,R6
        "fn_sub_mute_fix",
        "bra",
    ),
    HookSite(
        "dstar_ongw_rpt2",
        VA_DSTAR_ONGW_HOOK,
        bytes.fromhex("75 51 47 21 2a"),  # CMP #0x47,R1; BNE.B 0xFFEDD64E
        "fn_dstar_ongw",
        "bra",
    ),
    HookSite(
        "rxpic_zero_create",
        VA_RXPIC_ZERO1_HOOK,
        bytes.fromhex("fb 8a 35 08 fb 9a 00 02"),  # MOV.L #0x835,R8; MOV.L #0x200,R9
        "fn_rxpic_zero1",
        "bra",
    ),
    HookSite(
        "rxpic_zero_thum",
        VA_RXPIC_ZERO2_HOOK,
        bytes.fromhex("fb 8a 2c 01 fb 9a 00 02"),  # MOV.L #0x12C,R8; MOV.L #0x200,R9
        "fn_rxpic_zero2",
        "bra",
    ),
    HookSite(
        "rxpic_zero_linr",
        VA_RXPIC_ZERO3_HOOK,
        bytes.fromhex("fb 8a 08 07 fb 9a 00 02"),  # MOV.L #0x708,R8; MOV.L #0x200,R9
        "fn_rxpic_zero3",
        "bra",
    ),
    # Beta 6.1 P0: Zero-mutation Scanner Pro Hold hooks (virtualize HOLD on getters without writing 0x3D669/0x3D66B!)
    HookSite(
        "scan_resume_timer_hold",
        VA_GET_RESUME_TIMER_HOOK,
        bytes.fromhex("fb e2 d4 bb 03 00"),  # MOV.L #0x3BBD4,R14
        "fn_scan_resume_timer_hook",
        "bra",
    ),
    HookSite(
        "scan_pause_timer_hold",
        VA_GET_PAUSE_TIMER_HOOK,
        bytes.fromhex("fb e2 d4 bb 03 00"),  # MOV.L #0x3BBD4,R14
        "fn_scan_pause_timer_hook",
        "bra",
    ),
    # Beta 7 (#62): Unified Sweep Coordinator (real MOD_OFF_SWEEP_LOCK) + MR/DR Memory Scope & Waterfall
    HookSite(
        "scope_sweep_lock",
        VA_SCOPE_SET_SWEEP_HOOK,
        bytes.fromhex("61 21 fb e2 d4 bb 03 00"),  # CMP #2,R1; MOV.L #0x3BBD4,R14
        "fn_scope_sweep_lock",
        "bra",
    ),
    HookSite(
        "memscope_on_tune",
        VA_SCOPE_ON_TUNE_HOOK,
        bytes.fromhex("6e 6d 71 00 dc"),  # PUSHM R6-R13; ADD #-0x24,SP,SP
        "fn_memscope_on_tune",
        "bra",
    ),
    HookSite(
        "memscope_get_freq",
        VA_SCOPE_GET_FREQ_HOOK,
        bytes.fromhex("6e 68 71 00 f0"),  # PUSHM R6-R8; ADD #-0x10,SP,SP
        "fn_memscope_get_freq",
        "bra",
    ),
    HookSite(
        "memscope_bin_valid",
        VA_SCOPE_BIN_VALID_HOOK,
        bytes.fromhex("7e a6 ef 16"),  # PUSH.L R6; MOV.L R1,R6
        "fn_memscope_bin_valid",
        "bra",
    ),
    HookSite(
        "memscope_get_mod",
        VA_SCOPE_GET_MOD_HOOK,
        bytes.fromhex("ef 1e fb f2 f0 f1 03 00"),  # MOV.L R1,R14; MOV.L #0x3F1F0,R15
        "fn_memscope_get_mod",
        "bra",
    ),
    # Beta 7.1: Dial control in Scanner Pro / Browser / Freq Editor + Memory Scope edge labels in Center/Fixed
    HookSite(
        "mm_dial_scanner",
        VA_MM_DIAL_HOOK,
        bytes.fromhex("05 f9 ce fe"),  # BSR.A 0xFFE9F713 (screen 0x001 dial event)
        "fn_mm_dial",
        "bsr",
    ),
    HookSite(
        "scope_edge_force",
        VA_SCOPE_EDGE_FORCE_HOOK,
        bytes.fromhex("6e 6d 60 c0"),  # PUSHM R6-R13; SUB #0xC,SP (0xFFF0B6B8)
        "fn_scope_edge_force",
        "bra",
    ),
    # Beta 7.2: Real physical VOL knob Screen-0x001 trigger + unified hardware-clocked UI pump tick
    HookSite(
        "phys_vol_knob",
        VA_PHYS_VOL_HOOK,
        bytes.fromhex("04 e8 6f fd"),  # BRA.A 0xFFE8A394 (tail of physical VOL handler 0xFFEB3359)
        "fn_phys_vol_hook",
        "bra",
    ),
    HookSite(
        "ui_pump_tick",
        VA_UI_PUMP_HOOK,
        bytes.fromhex("05 b3 e1 0e"),  # BSR.A 0xFFF786C3 (inside main UI loop 0xFFE8A50B)
        "fn_ui_pump_tick",
        "bsr",
    ),
)

# 4 x 18 Main Menu 3x3 Grid transition table (dir: 0=DOWN, 1=UP, 2=LEFT, 3=RIGHT)
# Exact 2 full 3x3 pages: Page 1 (0..8) + Page 2 (9=Memory, 10..16=7 Mod Apps, 17=ID52Mod Settings)
NAV_TABLE_18 = bytes(
    [(i + 3) % 18 for i in range(18)]
    + [(i - 3) % 18 for i in range(18)]
    + [(i - 1) % 18 for i in range(18)]
    + [(i + 1) % 18 for i in range(18)]
)
NAV_TABLE_13 = NAV_TABLE_18  # backwards-compatible alias for legacy imports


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
    b6_meta_va: int,
    b7_meta_va: int,
    zero_buf_8k_va: int,
    pk_meta_va: int,
    b8_meta_va: int,
) -> tuple[bytes, dict[str, int]]:
    """Assemble all Beta 7 RXv2 handlers at NATIVE_FLASH_VA (0xFFFA0000)."""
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
    a.mov_b_store(15, 14, MOD_OFF_SM_A_ACT)       # vfo_a_act = 0
    a.mov_b_store(15, 14, MOD_OFF_SM_B_ACT)       # vfo_b_act = 0
    a.mov_b_store(15, 14, MOD_OFF_SCAN_HOLD)      # scan_hold = 0
    a.mov_w_store(15, 14, MOD_OFF_LOG_COUNT)      # log_count = 0
    a.mov_w_store(15, 14, MOD_OFF_LOG_HEAD)       # log_head = 0
    a.mov_w_store(15, 14, MOD_OFF_LOG_SEL)        # log_sel = 0
    a.mov_w_store(15, 14, MOD_OFF_LOG_TOP)        # log_top = 0
    a.mov_b_store(15, 14, MOD_OFF_LOG_SORT)       # log_sort = 0 (Recent)
    a.mov_b_store(15, 14, MOD_OFF_LOG_CLR_ARM)    # log_clr_arm = 0
    a.mov_w_store(15, 14, MOD_OFF_SCAN_TICK)      # scan_tick = 0
    a.mov_b_store(15, 14, MOD_OFF_QM_LAUNCH)      # qm_launch = 0
    a.mov_b_store(15, 14, MOD_OFF_SWEEP_LOCK)     # sweep_lock = 0 (no active sweep)
    a.mov_b_store(15, 14, MOD_OFF_CFG_DSTAR_GW)   # dstar_gw = 0 (stock ON/OFF by default)
    a.mov_b_store(15, 14, MOD_OFF_DIRECT_APP)     # direct_app = 0
    a.mov_b_store(15, 14, MOD_OFF_RETURN_TO_SCAN) # return_to_scan = 0
    a.mov_b_store(15, 14, MOD_OFF_SCAN_PROG_IDX)  # scan_prog_idx = 0
    a.mov_l_imm(4, 15)
    a.mov_b_store(15, 14, MOD_OFF_SCAN_SAVED_PAUSE)  # default Pause Timer = 4 (10s)
    a.mov_l_imm(0xFFFF, 15)
    a.mov_w_store(15, 14, MOD_OFF_SM_LIVE_SIG)    # sm_live_sig = 0xFFFF (unseen)
    a.mov_w_store(15, 14, MOD_OFF_SCAN_SIG)       # scan_sig = 0xFFFF (unseen)
    a.mov_w_store(15, 14, MOD_OFF_SCAN_SIG2)      # scan_sig2 = 0xFFFF (unseen)
    a.mov_l_imm(0xFF, 15)
    a.mov_b_store(15, 14, MOD_OFF_BATT_MIN)       # batt_min = 0xFF (unseen)
    a.mov_b_store(15, 14, MOD_OFF_MM_DRAWN)       # mm_drawn = 0xFF (unseen)
    a.mov_b_store(15, 14, MOD_OFF_ACT_A_IDX)      # act_a_idx = 0xFF (none)
    a.mov_b_store(15, 14, MOD_OFF_ACT_B_IDX)      # act_b_idx = 0xFF (none)
    a.mov_b_store(15, 14, MOD_OFF_SCAN_ACT_SIG)   # scan_act_sig = 0xFF (unseen)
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
    a.mov_b_store(15, 14, MOD_OFF_CFG_FAST_PIC)   # Faster Share Picture RX (8 KiB FATFS) = ON
    emit_beta7_init(a, MOD_RAM_BASE)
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

    # 1e. fn_qm1_vis (0xFFE945E5): Smart Quick Menu UX-03 for VFO/MR (34 items; Scanner & RF Log stay in Main Menu!)
    # idx 0=Quick Save (0x01FD), 1..32=stock 0..31, 33=Theme (0x01FE, bottom).
    # In Normal Mode, hides GPS-requiring items (0x002B/0x002C/0x0051) when stock GPS Select (0x0003D69A) == 0 (OFF).
    a.align(4)
    a.label("fn_qm1_vis")
    a.cmp_imm(0, 1)
    a.beq_b("qm1_custom")
    a.cmp_imm(33, 1)
    a.beq_b("qm1_custom")
    a.sub_imm(1, 1)                       # map ext index 1..32 -> stock index 0..31
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("qm1_to_stock")
    a.mov_l_imm(VA_RAM_GPS_SELECT, 14)
    a.movu_b_ind(14, 15, 0)
    a.cmp_imm(0, 15)                      # 0 = GPS Select OFF; 1/2 = GPS ON (keep items even before fix!)
    a.bne_b("qm1_to_stock")
    a.mov_l_reg(1, 2)
    a.shll_imm(1, 2)
    a.mov_l_imm(VA_QM1_STOCK_TABLE, 14)
    a.add_reg(14, 2)
    a.movu_w_ind(2, 15, 0)                # R15 = stock item_id
    a.cmp_imm(0x002B, 15)                 # GPS Position
    a.beq_b("qm1_hide")
    a.cmp_imm(0x002C, 15)                 # GPS Information
    a.beq_b("qm1_hide")
    a.cmp_imm(0x0051, 15)                 # <<GPS Logger Only>>
    a.beq_b("qm1_hide")
    a.label("qm1_to_stock")
    a.pushm(6, 12)
    a.mov_l_reg(1, 6)
    a.bra_a(VA_QM1_VIS_CONT)
    a.label("qm1_custom")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("qm1_hide")
    a.mov_l_imm(0, 1)                     # 0 = VISIBLE in Normal Mode
    a.rts()
    a.label("qm1_hide")
    a.mov_l_imm(1, 1)                     # 1 = HIDDEN
    a.rts()

    # 1f. fn_qm2_vis (0xFFE947A8): Smart Quick Menu UX-03 for DR (27 items; Scanner & RF Log stay in Main Menu!)
    # idx 0=Quick Save (0x01FD), 1..25=stock 0..24, 26=Theme (0x01FE, bottom).
    # In Normal Mode, hides GPS-requiring items (0x002B/0x002C/0x0051) when stock GPS Select (0x0003D69A) == 0 (OFF).
    a.align(4)
    a.label("fn_qm2_vis")
    a.cmp_imm(0, 1)
    a.beq_b("qm2_custom")
    a.cmp_imm(26, 1)
    a.beq_b("qm2_custom")
    a.sub_imm(1, 1)                       # map ext index 1..25 -> stock index 0..24
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("qm2_to_stock")
    a.mov_l_imm(VA_RAM_GPS_SELECT, 14)
    a.movu_b_ind(14, 15, 0)
    a.cmp_imm(0, 15)
    a.bne_b("qm2_to_stock")
    a.mov_l_reg(1, 2)
    a.shll_imm(1, 2)
    a.mov_l_imm(VA_QM2_STOCK_TABLE, 14)
    a.add_reg(14, 2)
    a.movu_w_ind(2, 15, 0)
    a.cmp_imm(0x002B, 15)
    a.beq_b("qm2_hide")
    a.cmp_imm(0x002C, 15)
    a.beq_b("qm2_hide")
    a.cmp_imm(0x0051, 15)
    a.beq_b("qm2_hide")
    a.label("qm2_to_stock")
    a.pushm(6, 7)
    a.mov_l_imm(VA_QM2_STOCK_TABLE, 14)
    a.bra_a(VA_QM2_VIS_CONT)
    a.label("qm2_custom")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("qm2_hide")
    a.mov_l_imm(0, 1)
    a.rts()
    a.label("qm2_hide")
    a.mov_l_imm(1, 1)
    a.rts()

    # 1g. fn_qm_exec (0xFFE92BD3): execute Smart Quick Menu items 0x01FB..0x01FE
    a.align(4)
    a.label("fn_qm_exec")
    a.cmp_imm(MOD_QM_SCAN_ID, 7)
    a.bltu_b("qme_stock_near")
    a.cmp_imm(MOD_QM_THEME_ID, 7)
    a.bleu_b("qme_is_custom")
    a.label("qme_stock_near")
    a.mov_l_reg(7, 1)
    a.mul_imm(0x3C, 1)
    a.add_reg(6, 1)
    a.bra_a(VA_QM_EXEC_CONT)
    a.label("qme_is_custom")
    a.cmp_imm(MOD_QM_THEME_ID, 7)
    a.bne_b("qme_chk_save")
    # 0x01FE: Flip Background Color (0=Night <-> 1=Daylight), close Quick Menu, trigger instant full redraw!
    a.mov_l_imm(VA_RAM_BG_COLOR, 14)
    a.movu_b_ind(14, 15)
    a.mov_l_imm(1, 1)
    a.sub_reg(15, 1)
    a.and_imm(1, 1)
    a.mov_b_store(1, 14)
    a.bsr_a(VA_QM_CLOSE)
    a.bsr_a(VA_REQ_REDRAW)
    a.bra_b("qme_done5")
    a.label("qme_chk_save")
    a.cmp_imm(MOD_QM_SAVE_ID, 7)
    a.bne_b("qme_open_mod")
    # 0x01FD (UX-02 Quick Save): initialize stock Write-to-New-CH staging & push screen 0xD3 + close Quick Menu!
    a.mov_l_imm(0, 1)                     # override_freq_hz = 0 (use live active VFO/band)
    a.mov_l_imm(0, 2)
    a.bsr_a("fn_quick_save_channel")
    a.bsr_a(VA_QM_CLOSE)
    a.bra_b("qme_done5")
    a.label("qme_open_mod")
    # 0x01FB -> sub_page=7 (UX-01 Scan Screen); 0x01FC -> sub_page=8 (UX-04 RF Discovery)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_l_imm(7, 15)
    a.cmp_imm(MOD_QM_SCAN_ID, 7)
    a.beq_b("qme_pg_ok")
    a.mov_l_imm(8, 15)
    a.label("qme_pg_ok")
    a.mov_b_store(15, 14, MOD_OFF_SUB_PAGE)
    a.mov_l_imm(2, 15)
    a.mov_b_store(15, 14, MOD_OFF_STUB_OPEN)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, MOD_OFF_QM_LAUNCH)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_DIRECT_APP)
    a.mov_b_store(15, 14, MOD_OFF_OPT_SEL)
    a.mov_b_store(15, 14, MOD_OFF_LOG_CLR_ARM)
    a.mov_l_imm(MOD_COORD_BASE, 1)
    a.mov_b_store(15, 1, COORD_OFF_SCAN_TOP)
    a.mov_l_imm(0xFFFF, 15)
    a.mov_w_store(15, 14, MOD_OFF_SCAN_SIG)
    a.mov_w_store(15, 14, MOD_OFF_SCAN_SIG2)
    a.mov_l_imm(0xFF, 15)
    a.mov_b_store(15, 14, MOD_OFF_SCAN_ACT_SIG)
    # Point Main Menu cursor to slot 17 (MOD_LEAF_ID = 0x01FF) so stock 0xFFE778E9 ALWAYS routes [ENT] -> fn_mm_ent!
    a.mov_l_imm(VA_MM_CURSOR_RAM, 14)
    a.mov_l_imm(MAIN_MENU_COUNT - 1, 15)
    a.mov_w_store(15, 14)
    a.mov_l_imm(VA_MM_TOP_RAM, 14)
    a.mov_l_imm(0, 15)
    a.mov_w_store(15, 14)
    a.mov_l_imm(1, 1)                     # push Main Menu screen (0x001) -> renders our stub page cleanly!
    a.bsr_a(VA_PUSH_SCREEN)
    a.bsr_a(VA_QM_CLOSE)
    a.bsr_a(VA_REQ_REDRAW)
    a.label("qme_done5")
    a.mov_l_imm(5, 14)
    a.mov_b_store(14, 0, 3)               # 0x3[SP] = 5 (stock Quick Menu done code)
    a.bra_a(VA_QM_EXEC_DONE)

    # 1h. fn_qm_draw (0xFFF2A0D3): draw dynamic labels for Smart Quick Menu IDs 0x01FB..0x01FE
    a.align(4)
    a.label("fn_qm_draw")
    a.cmp_imm(MOD_QM_SCAN_ID, 14)
    a.bltu_b("qmd_stock")
    a.cmp_imm(MOD_QM_THEME_ID, 14)
    a.bgtu_b("qmd_stock")
    a.cmp_imm(MOD_QM_THEME_ID, 14)
    a.bne_b("qmd_b6_item")
    # 0x01FE: idx = (lang & 1) * 2 + (bg_color & 1)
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
    a.add_reg(1, 14)
    a.bra_a(VA_QM_DRAW_DEREF)
    a.label("qmd_b6_item")
    # 0x01FB..0x01FD: idx = (id - 0x01FB) * 2 + (lang & 1)
    a.mov_l_imm(MOD_QM_SCAN_ID, 1)
    a.sub_reg(1, 14)                      # 0, 1, or 2
    a.shll_imm(1, 14)                     # 0, 2, or 4
    a.movu_b_ind(8, 2, 3)
    a.and_imm(1, 2)
    a.add_reg(2, 14)                      # 0..5
    a.shll_imm(2, 14)
    a.mov_l_imm(b6_meta_va, 1)
    a.mov_l_ind(1, 1, 0x00)               # qm_b6_ptrs_va
    a.add_reg(1, 14)
    a.bra_a(VA_QM_DRAW_DEREF)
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

    # 2c. fn_scope_edge_left / fn_scope_edge_right (0xFFF0B718 / 0xFFF0B770):
    # Opaque edge freqs in Dual-Watch/No-Waterfall (R7!=0x21 & CFG_SCOPE_PILL==1)
    # PLUS Beta 7 (#62) Memory Scope channel/index edge labels ("MGG-CC "/"DR 001 "/"  ---  ") at [R9]!
    # Preserves caller's live R1..R5 (already loaded for stock VA_DRAW_TEXT at 0xFFF0B722 / 0xFFF0B778)!
    a.align(4)
    a.label("fn_scope_edge_left")
    a.mov_l_imm(0, 14)
    a.bra_b("fn_scope_edge_bg")
    a.align(4)
    a.label("fn_scope_edge_right")
    a.mov_l_imm(1, 14)
    a.label("fn_scope_edge_bg")
    a.pushm(1, 5)                         # preserve caller R1..R5 (+0x14 SP shift!)
    a.mov_l_reg(14, 1)                    # R1 = side (0=left, 1=right)
    a.mov_l_imm(0, 14)
    a.mov_w_store(14, 0, 0x24)            # stock: MOV.W #0, caller_0xc[SP] (0x10 + 0x14 = 0x24)
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.movu_b_ind(15, 14, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 14)
    a.bne_b("scope_edge_stock")
    # Fast-path: only call fn_scope_edge_memlabel when Memory Scope is actually active (0 overhead in VFO!)
    a.movu_b_ind(15, 14, MOD_OFF_MEMSCOPE_ACT)
    a.cmp_imm(0, 14)
    a.beq_b("scope_edge_pill_chk")
    a.bsr_a("fn_scope_edge_memlabel")
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.label("scope_edge_pill_chk")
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
    a.mov_b_store(14, 0, 0x1C)            # stock: MOV.B, caller_0x4[SP] (0x08 + 0x14 = 0x1C)
    a.popm(1, 5)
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

    # 4a-5b. Main Menu 13-tile hooks (10 stock + 11=Scanner, 12=RF Log, 13=ID52Mod; 100% Safe Mode gated)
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
    a.mov_l_imm(MAIN_MENU_COUNT, 12)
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
    a.mov_l_imm(MAIN_MENU_COUNT, 15)
    a.label("mm_sc_done")
    a.rts()

    a.align(4)
    a.label("fn_mm_leaf_icon")
    a.cmp_imm(MOD_SCAN_LEAF_ID, 7)
    a.bltu_b("mm_li_stock")
    a.cmp_imm(MOD_LEAF_ID, 7)
    a.bgtu_b("mm_li_stock")
    a.mov_l_imm(MOD_RAM_BASE, 8)
    a.movu_b_ind(8, 8, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 8)
    a.bne_b("mm_li_stock")
    a.mov_l_imm(MOD_SCAN_LEAF_ID, 8)
    a.sub_reg(8, 7)                       # R7 = 0 (Scanner), 1 (RF Log), 2 (ID52Mod)
    a.shll_imm(2, 7)
    a.mov_l_imm(icon11_ptr_va, 8)
    a.add_reg(8, 7)                       # R7 = &icon_custom_ptrs[idx]
    a.rts()
    a.label("mm_li_stock")
    a.mul_imm(0x14, 7)
    a.add_reg(3, 7)
    a.add_imm(0x0C, 7)
    a.rts()

    # 6a0. Helper: fn_ess_toggle_inline(R1=hub_sel) — Row 0: Main Menu Style (1=List <-> 0=Grid)
    a.align(4)
    a.label("fn_ess_toggle_inline")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.cmp_imm(0, 1)
    a.bne_b("eti_done")
    a.movu_b_ind(14, 2, MOD_OFF_CFG_MM_LIST)
    a.mov_l_imm(1, 3)
    a.sub_reg(2, 3)
    a.and_imm(1, 3)
    a.mov_b_store(3, 14, MOD_OFF_CFG_MM_LIST)
    a.mov_l_imm(0xFF, 3)
    a.mov_b_store(3, 14, MOD_OFF_MM_DRAWN)
    a.label("eti_done")
    a.rts()

    # 6a0a. Helper: fn_quick_save_channel(R1=override_freq_hz, R2=override_mode)
    # Initializes stock Write-to-New-CH staging buffer (0x0004B29F) via verified 0xFFE93693 flow,
    # optionally overrides freq_hz (+0x00) & mod_mode (+0x09) + normalizes band defaults (0xFFEA11E8)
    # for UX-04 RF Discovery selected-entry save (Codex #1!), syncs display staging (0xFFEA0FAA),
    # and pushes real stock Write-to-New-CH screen 0xD3 (zero Repeater Group 0x105 Japanese screen!).
    a.align(4)
    a.label("fn_quick_save_channel")
    a.pushm(6, 9)
    a.mov_l_reg(1, 6)                     # R6 = override_freq_hz (0 = keep active VFO/band)
    a.mov_l_reg(2, 7)                     # R7 = override_mode
    a.bsr_a(VA_GET_ACTIVE_BAND)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 8)                     # R8 = active band (0=A, 1=B)
    a.bsr_a(VA_GET_BAND_MEM_GRP)
    a.mov_l_reg(1, 9)                     # R9 = grp
    a.mov_l_reg(8, 1)
    a.bsr_a(VA_GET_BAND_MEM_CH)           # R1 = ch
    a.mov_l_reg(1, 2)                     # R2 = ch
    a.mov_l_reg(9, 1)                     # R1 = grp
    a.mov_l_imm(1, 3)                     # R3 = is_new = 1
    a.mov_l_reg(8, 4)                     # R4 = band
    a.bsr_a(VA_MW_INIT_STAGING)
    a.cmp_imm(0, 6)
    a.beq_b("qsc_sync")
    # Apply selected RF Discovery record's frequency & modulation mode to 0x0004B29F staging record!
    a.mov_l_imm(VA_RAM_MW_STAGING, 14)
    a.mov_l_store(6, 14, 0x00)            # staging.freq_hz = override_freq_hz
    a.mov_b_store(7, 14, 0x09)            # staging.mod_mode = override_mode
    a.mov_l_reg(14, 1)
    a.bsr_a(VA_MW_NORM_BAND)              # normalize band defaults (step/offset/duplex)
    a.label("qsc_sync")
    a.bsr_a(VA_MW_SYNC_DISPLAY)           # sync 0x0004B29F -> 0x00044E96 display struct
    a.mov_l_imm(SCREEN_WRITE_NEW_CH, 1)   # 0xD3 = Write to New CH!
    a.bsr_a(VA_PUSH_SCREEN)
    a.rtsd(0x10, 6, 9)

    # 6a0b. Hook #30: fn_mm_right_key (hooks BSR.A 0xFFE9F713 at 0xFFE7568E in D-pad RIGHT handler ONLY!)
    # The separate dial hook delegates normal List/Grid navigation to the menu dispatcher.
    # In Main Menu List mode (SAFE_MODE==0 && STUB_OPEN==0 && CFG_MM_LIST==1): RIGHT enters highlighted item!
    # In Grid mode or inside ID52Mod sub-screens: falls through to fn_mm_nav(3) as usual!
    a.align(4)
    a.label("fn_mm_right_key")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("mm_rk_nav")
    a.movu_b_ind(14, 15, MOD_OFF_STUB_OPEN)
    a.cmp_imm(0, 15)
    a.bne_b("mm_rk_nav")
    a.movu_b_ind(14, 15, MOD_OFF_CFG_MM_LIST)
    a.cmp_imm(0, 15)
    a.beq_b("mm_rk_nav")
    a.mov_l_imm(1, 1)                     # exact stock [ENT] arg (0xFFE7572C: MOV #1, R1; BRA 0xFFE9F661)
    a.bra_a(VA_MM_ENT_HANDLER)
    a.label("mm_rk_nav")
    a.bra_a(VA_MM_NAV_HOOK)

    # 6a0c0. Zero-Mutation Hold Hooks (0xFFE9BA3E Resume Timer & 0xFFE9BA4B Pause Timer)
    # When SAFE_MODE == 0 && MOD_OFF_SCAN_HOLD != 0: return HOLD index (6 for 0x1A97 table 0xFFE09778,
    # 10 for 0x1A95 table 0xFFE09786 -> both yield 0xFFFF ticks = infinite HOLD) WITHOUT EVER writing
    # user's persistent radio settings at 0x0003D669 / 0x0003D66B!
    a.align(4)
    a.label("fn_scan_resume_timer_hook")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("srt_stock")
    a.movu_b_ind(14, 15, MOD_OFF_SCAN_HOLD)
    a.cmp_imm(0, 15)
    a.beq_b("srt_stock")
    a.mov_l_imm(6, 1)                     # 0xFFE09778[6] == 0xFFFF (Resume Timer HOLD!)
    a.rts()
    a.label("srt_stock")
    a.mov_l_imm(VA_SETTINGS_BASE, 14)
    a.bra_a(VA_GET_RESUME_TIMER_CONT)

    a.align(4)
    a.label("fn_scan_pause_timer_hook")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("spt_stock")
    a.movu_b_ind(14, 15, MOD_OFF_SCAN_HOLD)
    a.cmp_imm(0, 15)
    a.beq_b("spt_stock")
    a.mov_l_imm(10, 1)                    # 0xFFE09786[10] == 0xFFFF (Pause Timer HOLD!)
    a.rts()
    a.label("spt_stock")
    a.mov_l_imm(VA_SETTINGS_BASE, 14)
    a.bra_a(VA_GET_PAUSE_TIMER_CONT)

    # 6a0c1. Helper: fn_fmt_freq_ascii(R1=freq_hz, R2=dst_buf_9b)
    # Calls stock VA_FMT_FREQ_HZ (0xFFF2DB76) which writes raw digit indices 0x00..0x09 (0x20 space, 0x2E '.'),
    # then converts every raw digit 0x00..0x09 -> ASCII '0'..'9' (+0x30) for safe VA_DRAW_TEXT rendering!
    a.align(4)
    a.label("fn_fmt_freq_ascii")
    a.push_l(6)
    a.mov_l_reg(2, 6)                     # R6 = dst_buf
    a.bsr_a(VA_FMT_FREQ_HZ)
    a.mov_l_imm(0, 14)
    a.label("ffa_loop")
    a.movu_b_indexed(14, 6, 15)
    a.cmp_imm(9, 15)
    a.bgtu_b("ffa_skip")
    a.add_simm8(0x30, 15, 15)
    a.mov_l_reg(6, 1)
    a.add_reg(14, 1)
    a.mov_b_store(15, 1, 0)
    a.label("ffa_skip")
    a.add_imm(1, 14)
    a.cmp_imm(9, 14)
    a.bltu_b("ffa_loop")
    a.rtsd(4, 6, 6)

    # 6a0c2. Helper: fn_scan_get_range_code(R1=band) -> R1=range_code(0..6), R2=prog_idx(0..24)
    # Exact verified opmode enum (0xFFE98693): 0=DR, 1=VFO, 2=MR, 3=CALL, 4=WX
    # range_code: 0=VFO ALL, 1=VFO BAND, 2=PROG P00..P24, 3=MR ALL, 4=MR GRP, 5=DR ALL, 6=CALL/WX
    a.align(4)
    a.label("fn_scan_get_range_code")
    a.push_l(6)
    a.mov_l_reg(1, 6)                     # R6 = band
    a.bsr_a(VA_GET_BAND_OPMODE)
    a.and_imm(7, 1)
    a.cmp_imm(1, 1)                       # 1 == VFO
    a.bne_b("sgr_chk_mr")
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_GET_VFO_SCAN_TYPE)
    a.cmp_imm(1, 1)
    a.bne_b("sgr_chk_prog")
    a.mov_l_imm(1, 1)                     # VFO BAND
    a.mov_l_imm(0, 2)
    a.rtsd(4, 6, 6)
    a.label("sgr_chk_prog")
    a.cmp_imm(0x0C, 1)
    a.bltu_b("sgr_vfo_all")
    a.cmp_imm(0x24, 1)
    a.bgtu_b("sgr_vfo_all")
    a.sub_imm(0x0C, 1)                    # prog_idx = vfo_type - 0x0C (0..24)
    a.mov_l_reg(1, 2)
    a.mov_l_imm(2, 1)                     # PROG P00..P24
    a.rtsd(4, 6, 6)
    a.label("sgr_vfo_all")
    a.mov_l_imm(0, 1)                     # VFO ALL
    a.mov_l_imm(0, 2)
    a.rtsd(4, 6, 6)
    a.label("sgr_chk_mr")
    a.cmp_imm(2, 1)                       # 2 == MR
    a.bne_b("sgr_chk_dr")
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_GET_MR_SCAN_TYPE)
    a.cmp_imm(0, 1)
    a.bne_b("sgr_mr_not_all")
    a.mov_l_imm(3, 1)                     # MR ALL
    a.mov_l_imm(0, 2)
    a.rtsd(4, 6, 6)
    a.label("sgr_mr_not_all")
    a.cmp_imm(3, 1)                       # 3 == stock MR GROUP LINK SCAN!
    a.bne_b("sgr_mr_grp")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 2, COORD_OFF_SMART_GRP)
    a.cmp_imm(0, 2)
    a.beq_b("sgr_mr_grp")
    a.mov_l_imm(7, 1)                     # 7 = MR GROUP LINK (R2 = preset 1..3)
    a.rtsd(4, 6, 6)
    a.label("sgr_mr_grp")
    a.mov_l_imm(4, 1)                     # MR GRP
    a.mov_l_imm(0, 2)
    a.rtsd(4, 6, 6)
    a.label("sgr_chk_dr")
    a.cmp_imm(0, 1)                       # 0 == DR
    a.bne_b("sgr_other")
    a.mov_l_imm(5, 1)                     # DR ALL
    a.mov_l_imm(0, 2)
    a.rtsd(4, 6, 6)
    a.label("sgr_other")
    a.mov_l_imm(6, 1)                     # CALL / WX
    a.mov_l_imm(0, 2)
    a.rtsd(4, 6, 6)

    # 6a0c. Helper: fn_scan_exec_action(R1=opt_sel 0..5) — Real Scanner Pro P0 Actions!
    # 0=Start/Stop Scan (0xFFE71C5E / 0xFFE6FA68), 1=Cycle Range (VFO ALL/BND/PROG P00..24/MR ALL/MR GRP),
    # 2=Hold/Resume (zero-mutation virtual HOLD + 0xFFE6FDE6 resume; blocked when idle),
    # 3=Temp Skip (gated by 0xFFE722A1; executes real 0xFFE722FE),
    # 4=Save Ch MW (blocked while actively stepping; sets RETURN_TO_SCAN=1 + auto-holds + pushes 0xD3),
    # 5=Open RF Discovery Log (sub_page 8).
    a.align(4)
    a.label("fn_scan_exec_action")
    a.pushm(6, 10)
    a.mov_l_reg(1, 6)                     # R6 = opt_sel (0..5)
    a.bsr_a(VA_GET_ACTIVE_BAND)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 7)                     # R7 = active band (0=A, 1=B)
    a.bsr_a(VA_IS_SCANNING)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 8)                     # R8 = is_scanning (0|1)

    # Row 0: Start Scan / Stop Scan (explicitly clears stale S-meter curr/peak on transition!)
    a.cmp_imm(0, 6)
    a.bne_b("sea_chk1")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_SCAN_HOLD)  # clear virtual HOLD on both Start & Stop
    a.mov_w_store(15, 14, MOD_OFF_SM_A_CURR)  # clear stale Band A curr/peak
    a.mov_w_store(15, 14, MOD_OFF_SM_B_CURR)  # clear stale Band B curr/peak
    a.cmp_imm(0, 8)
    a.bne_b("sea_do_stop")
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_SCAN_START_UI)             # exact stock UI scan launch (0xFFE71C5E)!
    a.bra_a("sea_ret")
    a.label("sea_do_stop")
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_SCAN_STOP)                 # exact stock scan stop (0xFFE6FA68)!
    a.bra_a("sea_ret")

    # Row 1: Cycle Scan Range (VFO ALL -> VFO BND -> PROG P00..24 -> MR ALL -> MR GRP -> VFO ALL)
    a.label("sea_chk1")
    a.cmp_imm(1, 6)
    a.beq_b("sea_do_range")
    a.bra_a("sea_chk2")
    a.label("sea_do_range")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_SCAN_HOLD)
    a.mov_l_reg(7, 1)
    a.bsr_a("fn_scan_get_range_code")     # R1 = cur_range (0..6), R2 = cur_prog (0..24)
    a.mov_l_reg(1, 9)                     # R9 = cur_range
    a.mov_l_reg(2, 10)                    # R10 = cur_prog
    # If already scanning, stop cleanly first so new mode/type initializes cleanly
    a.cmp_imm(0, 8)
    a.beq_b("sea_rng_stopped")
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_SCAN_STOP)
    a.label("sea_rng_stopped")
    # Transition: 0(VFO ALL)->1(VFO BND), 1(VFO BND)->2(PROG from 0), 2(PROG p)->next valid P or 3(MR ALL),
    # 3(MR ALL)->4(MR GRP), 4/5/6 -> 0(VFO ALL)
    a.cmp_imm(0, 9)
    a.beq_b("sea_set_vfo_bnd")
    a.cmp_imm(1, 9)
    a.beq_b("sea_try_prog0")
    a.cmp_imm(2, 9)
    a.beq_b("sea_try_prog_next")
    a.cmp_imm(3, 9)
    a.beq_b("sea_set_mr_grp")
    # Default -> VFO ALL (0)
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_GET_BAND_OPMODE)
    a.cmp_imm(1, 1)
    a.beq_b("sea_va_type")
    a.mov_l_imm(0, 1)                     # 0 = VFO
    a.mov_l_imm(0, 2)
    a.bsr_a(VA_SWITCH_OPMODE)
    a.label("sea_va_type")
    a.mov_l_imm(0, 1)                     # 0 = VFO ALL
    a.mov_l_reg(7, 2)
    a.bsr_a(VA_SET_VFO_SCAN_TYPE)
    a.bra_a("sea_rng_done")

    a.label("sea_set_vfo_bnd")
    a.mov_l_imm(1, 1)                     # 1 = VFO BAND
    a.mov_l_reg(7, 2)
    a.bsr_a(VA_SET_VFO_SCAN_TYPE)
    a.bra_a("sea_rng_done")

    a.label("sea_try_prog0")
    a.mov_l_imm(0, 10)                    # search P00..P24
    a.bra_b("sea_prog_loop")
    a.label("sea_try_prog_next")
    a.add_imm(1, 10)                      # search P(cur+1)..P24
    a.label("sea_prog_loop")
    a.cmp_imm(25, 10)
    a.bgeu_b("sea_set_mr_all")            # no (more) programmed edges -> MR ALL
    a.add_simm8(0x0C, 10, 1)              # vfo_type = 0x0C + p
    a.mov_l_reg(7, 2)
    a.bsr_a(VA_SCAN_CHECK_PEDGE)          # 0 == programmed & valid!
    a.cmp_imm(0, 1)
    a.beq_b("sea_prog_found")
    a.add_imm(1, 10)
    a.bra_b("sea_prog_loop")
    a.label("sea_prog_found")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_b_store(10, 14, MOD_OFF_SCAN_PROG_IDX)
    a.add_simm8(0x0C, 10, 1)
    a.mov_l_reg(7, 2)
    a.bsr_a(VA_SET_VFO_SCAN_TYPE)
    a.bra_a("sea_rng_done")

    a.label("sea_set_mr_all")
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_GET_BAND_OPMODE)
    a.cmp_imm(2, 1)                       # already MR?
    a.beq_b("sea_mra_type")
    a.mov_l_imm(1, 1)                     # 1 = MR
    a.mov_l_imm(0, 2)
    a.bsr_a(VA_SWITCH_OPMODE)
    a.label("sea_mra_type")
    a.mov_l_imm(0, 1)                     # 0 = MR ALL
    a.mov_l_reg(7, 2)
    a.bsr_a(VA_SET_MR_SCAN_TYPE)
    a.bra_b("sea_rng_done")

    a.label("sea_set_mr_grp")
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_GET_BAND_MEM_GRP)          # current group index (0..25)
    a.add_imm(4, 1)                       # stock MR group scan type = 4 + group_idx (verified 0xFFE6F97D!)
    a.mov_l_reg(7, 2)
    a.bsr_a(VA_SET_MR_SCAN_TYPE)

    a.label("sea_rng_done")
    # If scan was running before range change, seamlessly restart on new range!
    a.cmp_imm(0, 8)
    a.beq_b("sea_rng_exit")
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_SCAN_START_UI)
    a.label("sea_rng_exit")
    a.bra_a("sea_ret")

    # Row 2: True Hold / Resume (available ONLY while scanning; ZERO write to 0x3D669/0x3D66B!)
    a.label("sea_chk2")
    a.cmp_imm(2, 6)
    a.bne_b("sea_chk3")
    a.cmp_imm(0, 8)
    a.beq_b("sea_ret_tramp")              # blocked when idle!
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SCAN_HOLD)
    a.cmp_imm(0, 15)
    a.bne_b("sea_do_resume")
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, MOD_OFF_SCAN_HOLD)
    a.bra_b("sea_ret_tramp")
    a.label("sea_do_resume")
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_SCAN_HOLD)
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_SCAN_RESUME)               # immediate stock resume (0xFFE6FDE6)!
    a.label("sea_ret_tramp")
    a.bra_a("sea_ret")

    # Row 3: Real Stock Temp Skip Set (gated by 0xFFE722A1; executes 0xFFE722FE + tracks visible Avoid count!)
    a.label("sea_chk3")
    a.cmp_imm(3, 6)
    a.bne_b("sea_chk4")
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_TEMP_SKIP_CAN)
    a.cmp_imm(0, 1)
    a.beq_b("sea_ret_tramp")              # blocked when stock disallows Temp Skip!
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_SCAN_HOLD)
    # Increment visible session Temp Avoid count (cap 32) & record monotonic tick
    a.movu_w_ind(14, 1, MOD_OFF_SCAN_TICK)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_w_store(1, 14, COORD_OFF_AVOID_TICK)
    a.movu_b_ind(14, 15, COORD_OFF_TEMP_AVOID)
    a.cmp_imm(32, 15)
    a.bgeu_b("sea_ts_exec")
    a.add_imm(1, 15)
    a.mov_b_store(15, 14, COORD_OFF_TEMP_AVOID)
    a.label("sea_ts_exec")
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_TEMP_SKIP_EXEC)            # real Temp Skip Set + resume!
    a.bra_a("sea_ret")

    # Row 4: Save Ch (MW) -> blocked while actively stepping; auto-holds & returns right back to Scanner Pro!
    a.label("sea_chk4")
    a.cmp_imm(4, 6)
    a.bne_b("sea_chk5")
    a.cmp_imm(0, 8)
    a.beq_b("sea_save_ok")                # idle -> OK to save current freq
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_IS_SCAN_ACTIVE_RUN)
    a.cmp_imm(0, 1)
    a.bne_b("sea_ret_t2")                 # actively stepping -> block saving random mid-step freq!
    # Scanning & paused/held on signal: lock HOLD while user names/saves in 0xD3!
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, MOD_OFF_SCAN_HOLD)
    a.label("sea_save_ok")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, MOD_OFF_RETURN_TO_SCAN)  # pop of 0xD3 returns straight to Scanner Pro!
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_STUB_OPEN)       # let stock 0xD3 render normally (keep QM_LAUNCH/DIRECT_APP!)
    a.mov_l_imm(0, 1)                     # override_freq_hz = 0 (use active VFO/band)
    a.mov_l_imm(0, 2)
    a.bsr_a("fn_quick_save_channel")
    a.label("sea_ret_t2")
    a.bra_a("sea_ret")

    # Row 5: Open RF Discovery Log (sub_page = 8)
    a.label("sea_chk5")
    a.cmp_imm(5, 6)
    a.bne_b("sea_chk6")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_DIRECT_APP)
    a.cmp_imm(1, 15)
    a.bne_b("sea_act5_go")
    a.mov_l_imm(2, 15)
    a.mov_b_store(15, 14, MOD_OFF_DIRECT_APP)
    a.label("sea_act5_go")
    a.mov_l_imm(8, 15)
    a.mov_b_store(15, 14, MOD_OFF_SUB_PAGE)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_LOG_CLR_ARM)
    a.bra_b("sea_ret")

    # Row 6: UX-07 Tone & Squelch Panel (sub_page = 12)
    a.label("sea_chk6")
    a.cmp_imm(6, 6)
    a.bne_b("sea_act7")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_l_imm(SUB_PAGE_TONE_SQL, 15)
    a.mov_b_store(15, 14, MOD_OFF_SUB_PAGE)
    a.bra_b("sea_ret")

    # Row 7: SC-05 Instant Replay Lite (#32 -> stock Voice Player 0x14 with SD/recording guards!)
    a.label("sea_act7")
    a.bsr_a("fn_b7_instant_replay")

    a.label("sea_ret")
    a.rtsd(0x14, 6, 10)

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

    # Page 4: Scope & Display (0=Daylight waterfall, 1=DW edge pills, 2=Memory Scope MR/DR)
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
    a.cmp_imm(1, 2)
    a.bne_b("tog_p4_r2")
    a.movu_b_ind(14, 3, MOD_OFF_CFG_SCOPE_PILL)
    a.mov_l_imm(1, 4)
    a.sub_reg(3, 4)
    a.and_imm(1, 4)
    a.mov_b_store(4, 14, MOD_OFF_CFG_SCOPE_PILL)
    a.rts()
    a.label("tog_p4_r2")
    a.movu_b_ind(14, 3, MOD_OFF_CFG_MEMSCOPE)
    a.mov_l_imm(1, 4)
    a.sub_reg(3, 4)
    a.and_imm(1, 4)
    a.mov_b_store(4, 14, MOD_OFF_CFG_MEMSCOPE)
    # Reset Memory Scope state & waterfall history on BOTH bands whenever disabled or re-enabled!
    a.mov_l_imm(0, 1)
    a.bsr_a("fn_b7_reset_ms_band")
    a.mov_l_imm(1, 1)
    a.bsr_a("fn_b7_reset_ms_band")
    a.bra_a(VA_SCOPE_WF_CLEAR)

    # Page 5: Radio Profiles (0..3 -> instant apply via fn_apply_profile)
    a.label("tog_chk_p5")
    a.cmp_imm(5, 1)
    a.bne_b("tog_chk_p7")
    a.mov_l_reg(2, 1)
    a.bra_a("fn_apply_profile")
    # Page 7: UX-01 Dedicated Scan Screen (0..3 -> Hold/Skip/Save/RF Log)
    a.label("tog_chk_p7")
    a.cmp_imm(7, 1)
    a.bne_b("tog_chk_p9")
    a.mov_l_reg(2, 1)
    a.bra_a("fn_scan_exec_action")
    # Page 9: D-STAR & SD (#63a RPT2 Auto 'G' (GW), #63b Faster Share Picture RX 8 KiB)
    a.label("tog_chk_p9")
    a.cmp_imm(9, 1)
    a.bne_b("tog_done_noop")
    a.cmp_imm(0, 2)
    a.bne_b("tog_p9_r1")
    a.movu_b_ind(14, 3, MOD_OFF_CFG_DSTAR_GW)
    a.mov_l_imm(1, 4)
    a.sub_reg(3, 4)
    a.and_imm(1, 4)
    a.mov_b_store(4, 14, MOD_OFF_CFG_DSTAR_GW)
    a.rts()
    a.label("tog_p9_r1")
    a.movu_b_ind(14, 3, MOD_OFF_CFG_FAST_PIC)
    a.mov_l_imm(1, 4)
    a.sub_reg(3, 4)
    a.and_imm(1, 4)
    a.mov_b_store(4, 14, MOD_OFF_CFG_FAST_PIC)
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
    # Dial and volume can invalidate the menu snapshot without clearing the full LCD.
    a.label("fn_refresh_scanner")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_l_imm(0xFFFF, 15)
    a.mov_w_store(15, 14, MOD_OFF_SCAN_SIG)
    a.mov_w_store(15, 14, MOD_OFF_SCAN_SIG2)
    a.mov_l_imm(0xFF, 15)
    a.mov_b_store(15, 14, MOD_OFF_SCAN_ACT_SIG)
    a.mov_l_imm(VA_RAM_SNAP_PREV_B1, 1)
    a.movu_b_ind(1, 2)
    a.add_imm(1, 2)
    a.mov_b_store(2, 1)
    a.bra_a(VA_REQ_REDRAW)

    # 6c. fn_mm_nav: 13-item Main Menu (Scrollable List OR 3x3 Grid) + Scrollable 8-item Settings-Only ID52Mod List & Sub-Pages!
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
    a.cmp_imm(MAIN_MENU_COUNT, 5)
    a.bltu_b("mm_nav_ok_cur")
    a.mov_l_imm(0, 5)
    a.label("mm_nav_ok_cur")
    # Check Main Menu mode: CFG_MM_LIST==1 -> smooth 18-item vertical list; 0 -> classic 2-page 3x3 Grid
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 4, MOD_OFF_CFG_MM_LIST)
    a.cmp_imm(0, 4)
    a.beq_b("mm_nav_grid")
    # List navigation: dir 0(DOWN)/3(RIGHT) -> +1 mod 18; dir 1(UP)/2(LEFT) -> -1 mod 18
    a.mov_l_reg(5, 4)
    a.cmp_imm(0, 6)
    a.beq_b("mm_list_inc")
    a.cmp_imm(3, 6)
    a.beq_b("mm_list_inc")
    # Decrement with wrap (0 -> 17)
    a.cmp_imm(0, 4)
    a.bne_b("mm_list_dec")
    a.mov_l_imm(MAIN_MENU_COUNT, 4)
    a.label("mm_list_dec")
    a.sub_imm(1, 4)
    a.bra_b("mm_list_clamp_top")
    a.label("mm_list_inc")
    a.add_imm(1, 4)
    a.cmp_imm(MAIN_MENU_COUNT, 4)
    a.bltu_b("mm_list_clamp_top")
    a.mov_l_imm(0, 4)
    a.label("mm_list_clamp_top")
    # Clamp MOD_OFF_MM_TOP (0..12) so cursor R4 stays inside [top, top + 5]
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
    a.mul_imm(MAIN_MENU_COUNT, 14)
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

    # Interactive navigation while inside ID52Mod Settings / Scanner / RF Log (stub_open != 0)
    a.label("mm_nav_in_ess")
    a.cmp_imm(4, 6)
    a.bgeu_b("mm_nav_ret5")
    a.mov_l_imm(1, 1)
    a.bsr_a(VA_MM_NAV_SOUND)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SUB_PAGE)
    a.cmp_imm(0, 15)
    a.beq_b("mm_nav_hub_list")
    a.bra_a("mm_nav_ess_page")
    a.label("mm_nav_hub_list")
    # 8-item Settings-only ID52Mod List: UP/DOWN moves cursor 0..7;
    # Row 0 (Main Menu List/Grid) toggles inline on LEFT/RIGHT; RIGHT on rows 1..7 enters sub-page!
    # Mapping: 1->Batt(1), 2->SMeter(2), 3->FM(3), 4->Scope(4), 5->D-STAR&SD(9), 6->Profiles(5), 7->About(6)
    a.movu_b_ind(14, 4, MOD_OFF_HUB_SEL)
    a.cmp_imm(2, 6)
    a.bltu_b("mm_nav_hub_ud")
    # LEFT(2)/RIGHT(3): if hub_sel == 0 -> toggle Main Menu List/Grid inline!
    a.cmp_imm(0, 4)
    a.bne_b("mm_nav_hub_chk_r")
    a.mov_l_reg(4, 1)
    a.bsr_a("fn_ess_toggle_inline")
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a("mm_nav_ret5")
    a.label("mm_nav_hub_chk_r")
    # RIGHT (dir == 3) on non-inline row -> enter sub-page cleanly (consistent List UX!)
    a.cmp_imm(3, 6)
    a.bne_b("mm_nav_hub_ret_t")
    a.mov_l_imm(0, 5)
    a.mov_b_store(5, 14, MOD_OFF_QM_LAUNCH)
    a.mov_b_store(5, 14, MOD_OFF_DIRECT_APP)
    a.mov_b_store(5, 14, MOD_OFF_OPT_SEL)
    a.mov_b_store(5, 14, MOD_OFF_LOG_CLR_ARM)
    a.cmp_imm(5, 4)
    a.bne_b("mm_hub_r_not5")
    a.mov_l_imm(9, 5)                     # Row 5 -> D-STAR & SD (sub_page 9)
    a.bra_b("mm_hub_r_open")
    a.label("mm_hub_r_not5")
    a.mov_l_reg(4, 5)
    a.cmp_imm(5, 4)
    a.bltu_b("mm_hub_r_open")             # Rows 1..4 -> sub_page 1..4
    a.sub_imm(1, 5)                       # Row 6 -> 5 (Profiles), Row 7 -> 6 (About)
    a.label("mm_hub_r_open")
    a.mov_b_store(5, 14, MOD_OFF_SUB_PAGE)
    a.bsr_a("fn_trigger_ui_redraw")
    a.label("mm_nav_hub_ret_t")
    a.bra_a("mm_nav_ret5")
    a.label("mm_nav_hub_ud")
    a.cmp_imm(0, 6)                       # dir == 0 -> DOWN (+1)
    a.bne_b("mm_nav_hub_up")
    a.add_imm(1, 4)
    a.cmp_imm(8, 4)
    a.bltu_b("mm_nav_hub_clamp")
    a.mov_l_imm(0, 4)
    a.bra_b("mm_nav_hub_clamp")
    a.label("mm_nav_hub_up")
    a.cmp_imm(0, 4)
    a.bne_b("mm_nav_hub_dec")
    a.mov_l_imm(8, 4)
    a.label("mm_nav_hub_dec")
    a.sub_imm(1, 4)
    a.label("mm_nav_hub_clamp")
    a.mov_b_store(4, 14, MOD_OFF_HUB_SEL)
    # Clamp MOD_OFF_HUB_TOP (0..2) so hub_sel R4 stays inside [hub_top, hub_top + 5]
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

    # Module / Profile / Scan / RF Log / Beta 7 Tools page navigation (SUB_PAGE 1..12)
    a.label("mm_nav_ess_page")
    a.cmp_imm(6, 15)                      # Page 6 (About) is read-only info
    a.beq_b("mm_nav_ess_ret_top")
    a.cmp_imm(SUB_PAGE_TONE_SQL, 15)      # Page 12 (Tone & Squelch) is read-only RX status
    a.bne_b("mm_nav_not_ro")
    a.label("mm_nav_ess_ret_top")
    a.bra_a("mm_nav_ret5")
    a.label("mm_nav_not_ro")
    a.cmp_imm(8, 15)                      # Page 8 (UX-04 RF Discovery Log) has custom list scroll & L/R actions!
    a.bne_b("mm_nav_not_p8")
    a.bra_a("mm_nav_rflog_page")
    a.label("mm_nav_not_p8")
    a.cmp_imm(SUB_PAGE_CHANNEL_BROWSER, 15)
    a.bne_b("mm_nav_not_p10")
    a.mov_l_reg(6, 1)
    a.bsr_a("fn_b7_cb_nav")
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a("mm_nav_ret5")
    a.label("mm_nav_not_p10")
    a.cmp_imm(SUB_PAGE_FREQ_EDITOR, 15)
    a.bne_b("mm_nav_not_p11")
    a.mov_l_reg(6, 1)
    a.bsr_a("fn_b7_fe_nav")
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a("mm_nav_ret5")
    a.label("mm_nav_not_p11")
    a.cmp_imm(SUB_PAGE_FREQ_PACKS, 15)
    a.bne_b("mm_nav_not_p13")
    a.mov_l_reg(6, 1)
    a.bsr_a("fn_b7_pack_nav")
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a("mm_nav_ret5")
    a.label("mm_nav_not_p13")
    a.cmp_imm(SUB_PAGE_MONITOR, 15)       # UX-10 Monitor & UX-11 RX Diagnostics ignore D-pad arrows cleanly
    a.beq_b("mm_nav_ro_b8")
    a.cmp_imm(SUB_PAGE_RX_DIAG, 15)
    a.bne_b("mm_nav_not_b8")
    a.label("mm_nav_ro_b8")
    a.bra_a("mm_nav_ret5")
    a.label("mm_nav_not_b8")
    a.cmp_imm(2, 6)
    a.bltu_b("mm_nav_page_ud")
    # On Page 7 (UX-01 Scan Screen):
    # - Row 1: RIGHT cycles stock Scan Range; LEFT cycles SC-03 Smart Quick Group!
    # - Row 3: LEFT cancels active Temp Avoids via stock 0xFFE72333!
    # - Rows 5..8 and 10: RIGHT opens RF Log (5), Channel Browser (6), Freq Editor (7), Tone & SQL (8), Packs (10)!
    a.cmp_imm(7, 15)
    a.bne_b("mm_nav_do_tog")
    a.movu_b_ind(14, 4, MOD_OFF_OPT_SEL)
    a.cmp_imm(0, 4)
    a.bne_b("mm_nav_p7_source")
    a.bra_a("mm_nav_scanner_shortcut")
    a.label("mm_nav_p7_source")
    a.cmp_imm(1, 4)                       # Row 1 = Scan Range / Smart Group
    a.bne_b("mm_nav_p7_chk3")
    a.cmp_imm(2, 6)                       # LEFT -> Smart Quick Group cycle!
    a.bne_b("mm_nav_do_tog")
    a.bsr_a(VA_GET_ACTIVE_BAND)
    a.and_imm(1, 1)
    a.bsr_a("fn_b7_smart_grp_cycle")
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a("mm_nav_ret5")
    a.label("mm_nav_p7_chk3")
    a.cmp_imm(3, 4)                       # Row 3 = Temp Skip / LEFT = Temp Avoid Cancel!
    a.bne_b("mm_nav_p7_chkr")
    a.cmp_imm(2, 6)
    a.bne_b("mm_nav_ess_ret_tramp")
    a.bsr_a(VA_GET_ACTIVE_BAND)
    a.and_imm(1, 1)
    a.bsr_a("fn_b7_temp_avoid_cancel")
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a("mm_nav_ret5")
    a.label("mm_nav_p7_chkr")
    a.cmp_imm(3, 6)                       # RIGHT on Rows 5..6 (RF Log, RX Tone) opens sub-pages cleanly!
    a.bne_b("mm_nav_ess_ret_tramp")
    a.cmp_imm(5, 4)
    a.bltu_b("mm_nav_ess_ret_tramp")
    a.cmp_imm(6, 4)
    a.bgtu_b("mm_nav_ess_ret_tramp")
    a.label("mm_nav_do_tog")
    a.bsr_a("fn_essentials_toggle_opt")
    # If Save Ch (MW) / Instant Replay closed stub, do NOT re-open stub!
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_STUB_OPEN)
    a.cmp_imm(0, 15)
    a.beq_b("mm_nav_ess_ret_tramp")
    a.bsr_a("fn_trigger_ui_redraw")
    a.label("mm_nav_ess_ret_tramp")
    a.bra_a("mm_nav_ret5")
    a.label("mm_nav_page_ud")
    # max_rows: 8 for page 7 (clean Scanner Pro!), 4 for page 5, 3 for 1,2,4; 2 for 3,9
    a.mov_l_imm(8, 5)
    a.cmp_imm(7, 15)
    a.beq_b("mm_nav_rows_ok")
    a.mov_l_imm(4, 5)
    a.cmp_imm(5, 15)
    a.beq_b("mm_nav_rows_ok")
    a.mov_l_imm(3, 5)
    a.cmp_imm(4, 15)
    a.beq_b("mm_nav_rows_ok")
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
    # Clamp Page 7 scroll top (COORD_OFF_SCAN_TOP, 0..5) so cursor R4 stays inside [top, top+4] (5 visible rows)!
    a.cmp_imm(7, 15)
    a.bne_b("mm_nav_opt_rd")
    a.mov_l_imm(MOD_COORD_BASE, 1)
    a.movu_b_ind(1, 2, COORD_OFF_SCAN_TOP)
    a.cmp_reg(2, 4)
    a.bgeu_b("mm_nav_p7_thi")
    a.mov_l_reg(4, 2)
    a.bra_b("mm_nav_p7_tst")
    a.label("mm_nav_p7_thi")
    a.add_simm8(4, 2, 3)
    a.cmp_reg(3, 4)
    a.bleu_b("mm_nav_p7_tst")
    a.mov_l_reg(4, 2)
    a.sub_imm(4, 2)
    a.label("mm_nav_p7_tst")
    a.mov_b_store(2, 1, COORD_OFF_SCAN_TOP)
    a.label("mm_nav_opt_rd")
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a("mm_nav_ret5")

    # UX-04 RF Discovery Log navigation (SUB_PAGE == 8):
    # UP/DOWN: scroll 0..log_count-1 (5 visible); RIGHT: toggle Recent/Top Hits (preserving cursor); LEFT: 2-step Clear!
    a.label("mm_nav_rflog_page")
    a.cmp_imm(3, 6)                       # RIGHT -> toggle sort mode (0=Recent <-> 1=Top Hits)
    a.bne_b("rflog_chk_left")
    a.movu_b_ind(14, 4, MOD_OFF_LOG_SORT)
    a.mov_l_imm(1, 5)
    a.sub_reg(4, 5)
    a.and_imm(1, 5)
    a.mov_b_store(5, 14, MOD_OFF_LOG_SORT)
    a.mov_l_imm(0, 5)
    a.mov_b_store(5, 14, MOD_OFF_LOG_CLR_ARM)
    # Preserve user's selection index cleanly across sort toggle (clamp only if >= log_count)!
    a.movu_w_ind(14, 5, MOD_OFF_LOG_COUNT)
    a.cmp_imm(0, 5)
    a.bne_b("rflog_sort_has")
    a.mov_l_imm(0, 4)
    a.mov_w_store(4, 14, MOD_OFF_LOG_SEL)
    a.mov_w_store(4, 14, MOD_OFF_LOG_TOP)
    a.bra_b("rflog_sort_rd")
    a.label("rflog_sort_has")
    a.movu_w_ind(14, 4, MOD_OFF_LOG_SEL)
    a.cmp_reg(5, 4)
    a.bltu_b("rflog_sort_rd")
    a.sub_imm(1, 5)
    a.mov_w_store(5, 14, MOD_OFF_LOG_SEL)
    a.label("rflog_sort_rd")
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a("mm_nav_ret5")
    a.label("rflog_chk_left")
    a.cmp_imm(2, 6)                       # LEFT -> 2-step Clear Session Log
    a.bne_b("rflog_ud")
    a.movu_w_ind(14, 5, MOD_OFF_LOG_COUNT)
    a.cmp_imm(0, 5)
    a.bne_b("rflog_clr_has")
    a.bra_a("mm_nav_ret5")
    a.label("rflog_clr_has")
    a.movu_b_ind(14, 4, MOD_OFF_LOG_CLR_ARM)
    a.cmp_imm(0, 4)
    a.bne_b("rflog_do_clr")
    a.mov_l_imm(1, 4)
    a.mov_b_store(4, 14, MOD_OFF_LOG_CLR_ARM)
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a("mm_nav_ret5")
    a.label("rflog_do_clr")
    a.mov_l_imm(0, 4)
    a.mov_w_store(4, 14, MOD_OFF_LOG_COUNT)
    a.mov_w_store(4, 14, MOD_OFF_LOG_HEAD)
    a.mov_w_store(4, 14, MOD_OFF_LOG_SEL)
    a.mov_w_store(4, 14, MOD_OFF_LOG_TOP)
    a.mov_w_store(4, 14, MOD_OFF_SM_RX_HITS)
    a.mov_b_store(4, 14, MOD_OFF_LOG_CLR_ARM)
    a.mov_l_imm(0xFF, 4)
    a.mov_b_store(4, 14, MOD_OFF_ACT_A_IDX)
    a.mov_b_store(4, 14, MOD_OFF_ACT_B_IDX)
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a("mm_nav_ret5")
    a.label("rflog_ud")
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 14, MOD_OFF_LOG_CLR_ARM)
    a.movu_w_ind(14, 5, MOD_OFF_LOG_COUNT)
    a.cmp_imm(2, 5)
    a.bltu_b("rflog_ret5")
    a.movu_w_ind(14, 4, MOD_OFF_LOG_SEL)
    a.cmp_imm(0, 6)                       # DOWN (+1)
    a.bne_b("rflog_up")
    a.add_imm(1, 4)
    a.cmp_reg(5, 4)
    a.bltu_b("rflog_clamp")
    a.mov_l_imm(0, 4)
    a.bra_b("rflog_clamp")
    a.label("rflog_up")
    a.cmp_imm(0, 4)
    a.bne_b("rflog_dec")
    a.mov_l_reg(5, 4)
    a.label("rflog_dec")
    a.sub_imm(1, 4)
    a.label("rflog_clamp")
    a.mov_w_store(4, 14, MOD_OFF_LOG_SEL)
    # Clamp LOG_TOP so LOG_SEL R4 sits inside [LOG_TOP, LOG_TOP + 4] (5 visible rows)
    a.movu_w_ind(14, 5, MOD_OFF_LOG_TOP)
    a.cmp_reg(5, 4)
    a.bgeu_b("rflog_top_hi")
    a.mov_l_reg(4, 5)
    a.bra_b("rflog_top_st")
    a.label("rflog_top_hi")
    a.add_simm8(4, 5, 1)
    a.cmp_reg(1, 4)
    a.bleu_b("rflog_top_st")
    a.mov_l_reg(4, 5)
    a.sub_imm(4, 5)
    a.label("rflog_top_st")
    a.mov_w_store(5, 14, MOD_OFF_LOG_TOP)
    a.bsr_a("fn_trigger_ui_redraw")
    a.label("rflog_ret5")
    a.bra_a("mm_nav_ret5")

    # 7a. fn_mm_chk: treat custom Main Menu leaves 0x01FD (Scanner), 0x01FE (RF Log), 0x01FF (ID52Mod) as always enabled
    a.align(4)
    a.label("fn_mm_chk")
    a.movu_w_reg(7, 14)
    a.cmp_imm(MOD_SCAN_LEAF_ID, 14)
    a.bltu_b("mm_chk_stock")
    a.cmp_imm(MOD_LEAF_ID, 14)
    a.bgtu_b("mm_chk_stock")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 14, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 14)
    a.bne_b("mm_chk_stock")
    a.bra_a(VA_MM_CHK_ENABLED)
    a.label("mm_chk_stock")
    a.movu_b_reg(1, 14)
    a.cmp_imm(0, 14)
    a.bra_a(VA_MM_CHK_STOCK_CONT)

    # RIGHT on Start opens the relevant input without changing the tuned channel.
    # This shortcut is idle-only. ENT still starts/stops the stock scan.
    a.label("mm_nav_scanner_shortcut")
    a.cmp_imm(3, 6)
    a.bne_b("scanner_shortcut_done")
    a.bsr_a(VA_GET_ACTIVE_BAND)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 6)
    a.bsr_a(VA_IS_SCANNING)
    a.cmp_imm(0, 1)
    a.bne_b("scanner_shortcut_done")
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_GET_BAND_OPMODE)
    a.cmp_imm(1, 1)
    a.bne_b("scanner_shortcut_mr")
    a.bsr_a("fn_b7_fe_open")
    a.bra_b("scanner_shortcut_redraw")
    a.label("scanner_shortcut_mr")
    a.cmp_imm(2, 1)
    a.bne_b("scanner_shortcut_done")
    a.bsr_a("fn_b7_cb_open")
    a.label("scanner_shortcut_redraw")
    a.bsr_a("fn_trigger_ui_redraw")
    a.label("scanner_shortcut_done")
    a.bra_a("mm_nav_ret5")

    # 7b. fn_mm_ent: ENT opens Scanner (0x01FD), RF Log (0x01FE), or ID52Mod Settings (0x01FF), toggles row 0, opens Sub-Pages, or runs Action!
    a.align(4)
    a.label("fn_mm_ent")
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.movu_b_ind(15, 1, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 1)
    a.bne_b("mm_ent_stock")
    # If already inside ID52Mod / Scan Screen / RF Discovery (including [QUICK]-launched!), handle ENT directly!
    a.movu_b_ind(15, 1, MOD_OFF_STUB_OPEN)
    a.cmp_imm(0, 1)
    a.beq_b("mm_ent_chk_top")
    a.bra_a("mm_ent_already_open")
    a.label("mm_ent_chk_top")
    a.cmp_imm(MOD_SCAN_LEAF_ID, 14)
    a.bltu_b("mm_ent_stock")
    a.cmp_imm(MOD_LEAF_ID, 14)
    a.bleu_b("mm_ent_open_top")
    a.label("mm_ent_stock")
    a.mov_l_imm(VA_LEAF_TABLE, 15)
    a.bra_a(VA_MM_ENT_STOCK_CONT)
    a.label("mm_ent_open_top")
    # Dispatch top-level Main Menu custom items: 0x01FD=Scanner(p7), 0x01FE=RF Log(p8), 0x01FF=ID52Mod(p0)
    a.mov_l_imm(0, 2)
    a.mov_b_store(2, 15, MOD_OFF_OPT_SEL)
    a.mov_b_store(2, 15, MOD_OFF_QM_LAUNCH)
    a.mov_b_store(2, 15, MOD_OFF_LOG_CLR_ARM)
    a.mov_l_imm(MOD_COORD_BASE, 1)
    a.mov_b_store(2, 1, COORD_OFF_SCAN_TOP)
    a.mov_b_store(2, 1, COORD_OFF_VOL_TMR)
    a.push_l(14)
    a.bsr_a("fn_b7_get_live_vol")         # seed COORD_OFF_LAST_VOL from real Band A/B stock vol getter!
    a.mov_l_imm(MOD_COORD_BASE, 3)
    a.mov_b_store(1, 3, COORD_OFF_LAST_VOL)
    a.pop_l(14)
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.mov_l_imm(0, 2)
    a.cmp_imm(MOD_LEAF_ID, 14)
    a.bne_b("mm_ent_top_app")
    a.mov_b_store(2, 15, MOD_OFF_SUB_PAGE)
    a.mov_b_store(2, 15, MOD_OFF_DIRECT_APP)
    a.bra_b("mm_ent_top_go")
    a.label("mm_ent_top_app")
    # Dedicated top-level Main Menu apps (0x01F8..0x01FE) all set DIRECT_APP=1 so [CLR] returns straight to Main Menu!
    a.mov_l_imm(1, 2)
    a.mov_b_store(2, 15, MOD_OFF_DIRECT_APP)
    a.cmp_imm(MOD_SCAN_LEAF_ID, 14)
    a.bne_b("mm_ent_t_packs")
    a.mov_l_imm(7, 2)
    a.mov_b_store(2, 15, MOD_OFF_SUB_PAGE)
    a.bra_b("mm_ent_top_go")
    a.label("mm_ent_t_packs")
    a.cmp_imm(MOD_PACKS_LEAF_ID, 14)
    a.bne_b("mm_ent_t_rflog")
    a.bsr_a("fn_b7_pack_open")
    a.bra_b("mm_ent_top_go")
    a.label("mm_ent_t_rflog")
    a.cmp_imm(MOD_RFLOG_LEAF_ID, 14)
    a.bne_b("mm_ent_t_mon")
    a.mov_l_imm(8, 2)
    a.mov_b_store(2, 15, MOD_OFF_SUB_PAGE)
    a.bra_b("mm_ent_top_go")
    a.label("mm_ent_t_mon")
    a.cmp_imm(MOD_MON_LEAF_ID, 14)
    a.bne_b("mm_ent_t_ch")
    a.bsr_a("fn_b8_open_monitor")
    a.bra_b("mm_ent_top_go")
    a.label("mm_ent_t_ch")
    a.cmp_imm(MOD_CH_LEAF_ID, 14)
    a.bne_b("mm_ent_t_fe")
    a.bsr_a("fn_b7_cb_open")
    a.bra_b("mm_ent_top_go")
    a.label("mm_ent_t_fe")
    a.cmp_imm(MOD_FREQ_LEAF_ID, 14)
    a.bne_b("mm_ent_t_diag")
    a.bsr_a("fn_b7_fe_open")
    a.bra_b("mm_ent_top_go")
    a.label("mm_ent_t_diag")
    a.bsr_a("fn_b8_open_diag")
    a.label("mm_ent_top_go")
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a(VA_MM_ENT_EPILOGUE)
    a.label("mm_ent_already_open")
    a.movu_b_ind(15, 1, MOD_OFF_SUB_PAGE)
    a.cmp_imm(0, 1)
    a.bne_b("mm_ent_in_page")
    # 8-item Settings-only ID52Mod List: row 0=Main Menu toggle, 1..4=Sub-Pages 1..4, 5=D-STAR&SD(9), 6=Profiles(5), 7=About(6)
    a.movu_b_ind(15, 2, MOD_OFF_HUB_SEL)
    a.cmp_imm(0, 2)
    a.bne_b("mm_ent_open_sub")
    a.mov_l_reg(2, 1)
    a.bsr_a("fn_ess_toggle_inline")
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a(VA_MM_ENT_EPILOGUE)
    a.label("mm_ent_open_sub")
    a.cmp_imm(5, 2)
    a.bne_b("mm_ent_not5")
    a.mov_l_imm(9, 2)                     # Row 5 -> D-STAR & SD (sub_page 9)
    a.bra_b("mm_ent_set_sub")
    a.label("mm_ent_not5")
    a.cmp_imm(5, 2)
    a.bltu_b("mm_ent_set_sub")            # Rows 1..4 -> sub_page 1..4
    a.sub_imm(1, 2)                       # Row 6 -> 5 (Profiles), Row 7 -> 6 (About)
    a.label("mm_ent_set_sub")
    a.mov_b_store(2, 15, MOD_OFF_SUB_PAGE)
    a.mov_l_imm(0, 2)
    a.mov_b_store(2, 15, MOD_OFF_OPT_SEL)
    a.mov_b_store(2, 15, MOD_OFF_LOG_CLR_ARM)
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a(VA_MM_ENT_EPILOGUE)
    a.label("mm_ent_in_page")
    # Page 6 (About): ENT returns to ID52Mod Settings List
    a.cmp_imm(6, 1)
    a.bne_b("mm_ent_chk_p10")
    a.mov_l_imm(0, 2)
    a.mov_b_store(2, 15, MOD_OFF_SUB_PAGE)
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a(VA_MM_ENT_EPILOGUE)
    # Page 10 (UX-05 Channel Browser Pro): ENT tunes selected non-empty MR channel -> returns to Main Menu (if direct) or Scanner!
    a.label("mm_ent_chk_p10")
    a.cmp_imm(SUB_PAGE_CHANNEL_BROWSER, 1)
    a.bne_b("mm_ent_chk_p11")
    a.bsr_a("fn_b7_cb_ent")
    a.cmp_imm(0, 1)
    a.beq_b("mm_ent_b7_rd")
    a.bra_b("mm_ent_exit_tool")
    # Page 11 (UX-06 Frequency Editor): ENT validates & applies edited freq -> returns to Main Menu (if direct) or Scanner!
    a.label("mm_ent_chk_p11")
    a.cmp_imm(SUB_PAGE_FREQ_EDITOR, 1)
    a.bne_b("mm_ent_chk_p12")
    a.bsr_a("fn_b7_fe_ent")
    a.cmp_imm(0, 1)
    a.beq_b("mm_ent_b7_rd")
    a.label("mm_ent_exit_tool")
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.movu_b_ind(15, 2, MOD_OFF_DIRECT_APP)
    a.cmp_imm(1, 2)
    a.bne_b("mm_ent_exit_to_scan")
    a.mov_l_imm(0, 2)
    a.mov_b_store(2, 15, MOD_OFF_DIRECT_APP)
    a.mov_b_store(2, 15, MOD_OFF_SUB_PAGE)
    a.mov_b_store(2, 15, MOD_OFF_STUB_OPEN)
    a.mov_l_imm(1, 2)
    a.mov_b_store(2, 15, MOD_OFF_REDRAW_MM)
    a.mov_l_imm(0xFF, 2)
    a.mov_b_store(2, 15, MOD_OFF_MM_DRAWN)
    a.bsr_a(VA_REQ_REDRAW)
    a.bra_a(VA_MM_ENT_EPILOGUE)
    a.label("mm_ent_exit_to_scan")
    a.mov_l_imm(7, 2)
    a.mov_b_store(2, 15, MOD_OFF_SUB_PAGE)
    a.label("mm_ent_b7_rd")
    a.bsr_a("fn_trigger_ui_redraw")
    a.bra_a(VA_MM_ENT_EPILOGUE)
    # Page 12 (UX-07 Tone & Squelch): ENT returns to Scanner Pro
    a.label("mm_ent_chk_p12")
    a.cmp_imm(SUB_PAGE_TONE_SQL, 1)
    a.bne_b("mm_ent_chk_p13")
    a.bra_b("mm_ent_exit_to_scan")
    # Page 13 (Beta 8.1 Frequency Packs Live RX & MR Import): ENT opens/imports/scans!
    a.label("mm_ent_chk_p13")
    a.cmp_imm(SUB_PAGE_FREQ_PACKS, 1)
    a.bne_b("mm_ent_chk_p14")
    a.bsr_a("fn_b7_pack_ent")
    a.bra_b("mm_ent_b7_rd")
    # Page 14 (Beta 8.0 UX-10 Dual-VFO Monitor): ENT resets session S-Meter Peak Hold!
    a.label("mm_ent_chk_p14")
    a.cmp_imm(SUB_PAGE_MONITOR, 1)
    a.bne_b("mm_ent_chk_p15")
    a.bsr_a("fn_b8_mon_ent")
    a.bra_b("mm_ent_b7_rd")
    # Page 15 (Beta 8.0 UX-11 RX Diagnostics): ENT returns cleanly to Main Menu (if direct) or Scanner Pro (7)!
    a.label("mm_ent_chk_p15")
    a.cmp_imm(SUB_PAGE_RX_DIAG, 1)
    a.bne_b("mm_ent_chk_p8")
    a.bra_b("mm_ent_exit_tool")
    a.label("mm_ent_chk_p8")
    # Page 8 (UX-04 RF Discovery — Codex #1 fix!): ENT saves the SELECTED RF Log record's freq_hz & mod_mode via Write to New CH (0xD3)!
    a.cmp_imm(8, 1)
    a.bne_b("mm_ent_toggle_sub")
    a.movu_w_ind(15, 3, MOD_OFF_LOG_COUNT)  # R3 = log_count
    a.cmp_imm(0, 3)
    a.beq_b("mm_ent_p8_empty")
    a.movu_w_ind(15, 1, MOD_OFF_LOG_SEL)    # R1 = vis_idx (selected row)
    a.movu_b_ind(15, 2, MOD_OFF_LOG_SORT)   # R2 = sort_mode (0=Recent, 1=Top Hits)
    a.movu_w_ind(15, 4, MOD_OFF_LOG_HEAD)   # R4 = log_head
    a.bsr_a("fn_rflog_get_idx")             # R1 = ring_idx (0..127)
    a.shll_imm(5, 1)
    a.mov_l_imm(MOD_RFLOG_BASE, 14)
    a.add_reg(14, 1)                        # R1 = &ring[ring_idx]
    a.movu_b_ind(1, 2, 0x0B)                # flags = (mod_mode<<4) | (opmode<<1) | band
    a.shlr_imm(4, 2)
    a.and_imm(0x0F, 2)                      # R2 = record.mod_mode
    a.mov_l_ind(1, 1, 0x00)                 # R1 = record.freq_hz
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 15, MOD_OFF_STUB_OPEN)
    a.mov_b_store(14, 15, MOD_OFF_SUB_PAGE)
    a.mov_b_store(14, 15, MOD_OFF_QM_LAUNCH)
    a.mov_b_store(14, 15, MOD_OFF_DIRECT_APP)
    a.bsr_a("fn_quick_save_channel")
    a.label("mm_ent_p8_empty")
    a.bra_a(VA_MM_ENT_EPILOGUE)
    a.label("mm_ent_toggle_sub")
    a.bsr_a("fn_essentials_toggle_opt")
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.movu_b_ind(15, 1, MOD_OFF_STUB_OPEN)
    a.cmp_imm(0, 1)
    a.beq_b("mm_ent_done_no_rd")
    a.bsr_a("fn_trigger_ui_redraw")
    a.label("mm_ent_done_no_rd")
    a.bra_a(VA_MM_ENT_EPILOGUE)

    # 7c. fn_mm_back: CLR steps back respecting Write-to-New-CH return, [QUICK] launch, direct Main Menu apps, and ID52Mod!
    a.align(4)
    a.label("fn_mm_back")
    a.mov_l_imm(MOD_RAM_BASE, 6)
    a.movu_b_ind(6, 14, MOD_OFF_STUB_OPEN)
    a.cmp_imm(0, 14)
    a.bne_b("mm_back_is_open")
    # Seamless E2E return: if popping stock Write-to-New-CH (0xD3) launched from Scanner Pro,
    # restore Scanner Pro with cursor ready on Resume (row 2) if scanning, else Start (row 0)!
    a.movu_b_ind(6, 14, MOD_OFF_RETURN_TO_SCAN)
    a.cmp_imm(0, 14)
    a.beq_b("mm_back_stock_t")
    a.mov_l_imm(VA_RAM_TOP_SCREEN_ID, 14)
    a.movu_w_ind(14, 14)
    a.cmp_imm(SCREEN_WRITE_NEW_CH, 14)
    a.bne_b("mm_back_stock_t")
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 6, MOD_OFF_RETURN_TO_SCAN)
    a.mov_l_imm(2, 14)
    a.mov_b_store(14, 6, MOD_OFF_STUB_OPEN)
    a.mov_l_imm(7, 14)
    a.mov_b_store(14, 6, MOD_OFF_SUB_PAGE)
    a.mov_l_imm(0xFFFF, 14)
    a.mov_w_store(14, 6, MOD_OFF_SCAN_SIG)
    a.mov_w_store(14, 6, MOD_OFF_SCAN_SIG2)
    a.mov_l_imm(0xFF, 14)
    a.mov_b_store(14, 6, MOD_OFF_SCAN_ACT_SIG)
    a.bsr_a(VA_GET_ACTIVE_BAND)
    a.and_imm(1, 1)
    a.bsr_a(VA_IS_SCANNING)
    a.mov_l_imm(0, 14)
    a.cmp_imm(0, 1)
    a.beq_b("mm_back_rts_opt")
    a.mov_l_imm(2, 14)                    # cursor on Row 2 (Resume Scan) for 1-tap resume!
    a.label("mm_back_rts_opt")
    a.mov_b_store(14, 6, MOD_OFF_OPT_SEL)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, COORD_OFF_SCAN_TOP)
    a.label("mm_back_stock_t")
    a.bra_a("mm_back_stock")
    a.label("mm_back_is_open")
    # 0) Beta 7/8 Dedicated Tool & Pack sub-pages (10..15):
    # Packs Stage 1 -> Stage 0; Stage 0 & all other top-level apps return straight to Main Menu if DIRECT_APP==1!
    a.movu_b_ind(6, 14, MOD_OFF_SUB_PAGE)
    a.cmp_imm(SUB_PAGE_FREQ_PACKS, 14)
    a.bne_b("mm_back_chk_b7")
    a.bsr_a("fn_b7_pack_back")            # R1 = 1 -> return to Main Menu, 0 -> stay open & redraw!
    a.cmp_imm(0, 1)
    a.beq_b("mm_back_pk_rd")
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 6, MOD_OFF_DIRECT_APP)
    a.mov_b_store(14, 6, MOD_OFF_SUB_PAGE)
    a.bra_a("mm_back_to_main")
    a.label("mm_back_pk_rd")
    a.bsr_a("fn_trigger_ui_redraw")
    a.rtsd(0x10, 6, 9)
    a.label("mm_back_chk_b7")
    a.cmp_imm(SUB_PAGE_CHANNEL_BROWSER, 14)
    a.bltu_b("mm_back_chk_qm")
    a.movu_b_ind(6, 14, MOD_OFF_DIRECT_APP)
    a.cmp_imm(1, 14)
    a.beq_b("mm_back_chk_d1")             # opened directly from Main Menu -> return straight to Main Menu!
    a.mov_l_imm(7, 14)
    a.mov_b_store(14, 6, MOD_OFF_SUB_PAGE)
    a.bsr_a("fn_trigger_ui_redraw")
    a.rtsd(0x10, 6, 9)
    a.label("mm_back_chk_qm")
    # 1) If launched directly from [QUICK] menu (MOD_OFF_QM_LAUNCH == 1), pop straight back to operating screen!
    a.movu_b_ind(6, 14, MOD_OFF_QM_LAUNCH)
    a.cmp_imm(0, 14)
    a.beq_b("mm_back_not_qm")
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 6, MOD_OFF_STUB_OPEN)
    a.mov_b_store(14, 6, MOD_OFF_SUB_PAGE)
    a.mov_b_store(14, 6, MOD_OFF_QM_LAUNCH)
    a.mov_b_store(14, 6, MOD_OFF_DIRECT_APP)
    a.mov_b_store(14, 6, MOD_OFF_LOG_CLR_ARM)
    a.mov_b_store(14, 6, MOD_OFF_SCAN_HOLD)
    a.mov_b_store(14, 6, MOD_OFF_RETURN_TO_SCAN)
    a.bra_a("mm_back_stock")
    a.label("mm_back_not_qm")
    # 2) If opened directly from Main Menu Scanner -> RF Log (DIRECT_APP == 2), return to Scanner (sub_page 7)!
    a.movu_b_ind(6, 14, MOD_OFF_DIRECT_APP)
    a.cmp_imm(2, 14)
    a.bne_b("mm_back_chk_d1")
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 6, MOD_OFF_DIRECT_APP)
    a.mov_l_imm(7, 14)
    a.mov_b_store(14, 6, MOD_OFF_SUB_PAGE)
    a.mov_l_imm(0, 14)
    # Keep the originating Scanner cursor and its scroll window together.
    a.mov_b_store(14, 6, MOD_OFF_LOG_CLR_ARM)
    a.bsr_a("fn_trigger_ui_redraw")
    a.rtsd(0x10, 6, 9)
    a.label("mm_back_chk_d1")
    # 3) If opened directly from Main Menu (DIRECT_APP == 1), return straight to Main Menu & clear virtual HOLD!
    a.cmp_imm(1, 14)
    a.bne_b("mm_back_not_direct")
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 6, MOD_OFF_DIRECT_APP)
    a.mov_b_store(14, 6, MOD_OFF_SUB_PAGE)
    a.mov_b_store(14, 6, MOD_OFF_SCAN_HOLD)
    a.mov_b_store(14, 6, MOD_OFF_RETURN_TO_SCAN)
    a.bra_b("mm_back_to_main")
    a.label("mm_back_not_direct")
    a.movu_b_ind(6, 14, MOD_OFF_SUB_PAGE)
    a.cmp_imm(0, 14)
    a.beq_b("mm_back_to_main")
    # Sub-page -> return to 8-item ID52Mod Settings List
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 6, MOD_OFF_SUB_PAGE)
    a.mov_b_store(14, 6, MOD_OFF_OPT_SEL)
    a.mov_b_store(14, 6, MOD_OFF_LOG_CLR_ARM)
    a.mov_b_store(14, 6, MOD_OFF_SCAN_HOLD)
    a.mov_b_store(14, 6, MOD_OFF_RETURN_TO_SCAN)
    a.bsr_a("fn_trigger_ui_redraw")
    a.rtsd(0x10, 6, 9)
    a.label("mm_back_to_main")
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 6, MOD_OFF_STUB_OPEN)
    a.mov_b_store(14, 6, MOD_OFF_SCAN_HOLD)
    a.mov_b_store(14, 6, MOD_OFF_RETURN_TO_SCAN)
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

    # 7d. fn_mm_close_clear: clear all ID52Mod menu state, restore any live Frequency Pack VFO/MR/DR & clear HOLD
    a.align(4)
    a.label("fn_mm_close_clear")
    a.bsr_a("fn_b7_pack_restore")
    a.mov_l_imm(MOD_RAM_BASE, 6)
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 6, MOD_OFF_STUB_OPEN)
    a.mov_b_store(14, 6, MOD_OFF_REDRAW_MM)
    a.mov_b_store(14, 6, MOD_OFF_SUB_PAGE)
    a.mov_b_store(14, 6, MOD_OFF_QM_LAUNCH)
    a.mov_b_store(14, 6, MOD_OFF_DIRECT_APP)
    a.mov_b_store(14, 6, MOD_OFF_LOG_CLR_ARM)
    a.mov_b_store(14, 6, MOD_OFF_SCAN_HOLD)
    a.mov_b_store(14, 6, MOD_OFF_RETURN_TO_SCAN)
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

    # Page 4: Scope & Display (row0=DAYLIGHT WF, row1=DW PILLS, row2=MEMORY SCOPE MR/DR)
    a.label("ess_opts_p4")
    a.cmp_imm(4, 6)
    a.bne_b("ess_opts_p9")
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
    a.movu_b_ind(7, 14, MOD_OFF_CFG_MEMSCOPE)
    a.mov_l_ind(11, 1, 0x1C)
    a.cmp_imm(0, 14)
    a.bne_b("ess_p4_r2_ok")
    a.mov_l_ind(11, 1, 0x20)
    a.label("ess_p4_r2_ok")
    a.mov_l_imm(2, 2)
    a.bsr_a("fn_draw_opt_val")
    a.bra_b("ess_opts_done")

    # Page 9: D-STAR & SD (row0=RPT2 Auto 'G' (GW) ON/OFF, row1=Fast Share Pic RX 8 KiB ON/OFF)
    a.label("ess_opts_p9")
    a.movu_b_ind(7, 14, MOD_OFF_CFG_DSTAR_GW)
    a.mov_l_ind(11, 1, 0x1C)
    a.cmp_imm(0, 14)
    a.bne_b("ess_p9_r0_ok")
    a.mov_l_ind(11, 1, 0x20)
    a.label("ess_p9_r0_ok")
    a.mov_l_imm(0, 2)
    a.bsr_a("fn_draw_opt_val")
    a.movu_b_ind(7, 14, MOD_OFF_CFG_FAST_PIC)
    a.mov_l_ind(11, 1, 0x1C)
    a.cmp_imm(0, 14)
    a.bne_b("ess_p9_r1_ok")
    a.mov_l_ind(11, 1, 0x20)
    a.label("ess_p9_r1_ok")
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

    # 8a-helper5. fn_draw_mm_list(): procedural 13-item Scrollable Main Menu List (6 visible rows + scrollbar)!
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
    # Read cursor (0..17) & clamp mm_top (0..12)
    a.mov_l_imm(VA_MM_CURSOR_RAM, 14)
    a.movu_w_ind(14, 6)                   # R6 = cursor (0..17)
    a.cmp_imm(MAIN_MENU_COUNT, 6)
    a.bltu_b("mml_cur_ok")
    a.mov_l_imm(0, 6)
    a.label("mml_cur_ok")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 7, MOD_OFF_MM_TOP)   # R7 = mm_top (0..12)
    a.cmp_imm(MAIN_MENU_COUNT - 5, 7)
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
    # Draw header ("Main Menu" / "Главное меню" + "NN/18")
    a.mov_l_reg(10, 1)                    # hdr_idx = 0 (EN) or 1 (RU)
    a.add_simm8(1, 6, 2)                  # cur_1based = cursor + 1
    a.mov_l_imm(MAIN_MENU_COUNT, 3)
    a.bsr_a("fn_draw_list_hdr")
    # Loop R8 = 0..5 visible rows (Y = 38 + R8 * 39, height 39 px)
    a.mov_l_imm(0, 8)
    a.label("mml_row_loop")
    a.mov_l_reg(7, 12)
    a.add_reg(8, 12)                      # R12 = item_idx = mm_top + R8 (0..12)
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
    # Blit 28x28 icon at (10, ry + 5) using compact 16-color Nibble-RLE4!
    a.label("mml_row_icon")
    a.mov_l_reg(9, 14)
    a.mul_imm(MAIN_MENU_COUNT, 14)
    a.add_reg(12, 14)                     # bank*18 + item_idx
    a.mov_l_ind(11, 15, 0x00)             # mm_icons_va
    a.mov_l_indexed(14, 15, 1)            # rle4_ptr
    a.mov_l_imm(10, 2)
    a.add_simm8(5, 13, 3)
    a.mov_l_imm(28, 4)
    a.bsr_a("fn_rle4_blit_rect")
    # Draw title in Ramp 12 (selected) or Ramp 10 (normal)
    a.mov_l_reg(10, 1)
    a.mul_imm(MAIN_MENU_COUNT, 1)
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

    # Right scrollbar (X=306..319, Y=38..277; thumb height 80, y = 42 + mm_top * 12)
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
    a.mul_imm(12, 2)
    a.add_simm8(42, 2, 2)
    a.mov_l_imm(8, 3)
    a.mov_l_imm(80, 4)
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("mml_thb_ok")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.label("mml_thb_ok")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(rect_full_va, 1)
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.bra_a(VA_DRAW_MM_EPILOGUE)

    # 8a-helper6. fn_draw_ess_list(): procedural 8-item Settings-Only ID52Mod List (6 visible rows)!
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
    a.movu_b_ind(14, 6, MOD_OFF_HUB_SEL)  # R6 = hub_sel (0..7)
    a.cmp_imm(8, 6)
    a.bltu_b("esl_sel_ok")
    a.mov_l_imm(0, 6)
    a.label("esl_sel_ok")
    a.movu_b_ind(14, 7, MOD_OFF_HUB_TOP)  # R7 = hub_top (0..2)
    a.cmp_imm(3, 7)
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
    # Header ("ID52Mod" + "0N/08")
    a.add_simm8(2, 10, 1)                 # hdr_idx = 2 (EN) or 3 (RU)
    a.add_simm8(1, 6, 2)                  # cur_1based = hub_sel + 1
    a.mov_l_imm(8, 3)
    a.bsr_a("fn_draw_list_hdr")
    # Loop R8 = 0..5 visible rows (Y = 36 + R8 * 36, height 36 px)
    a.mov_l_imm(0, 8)
    a.label("esl_row_loop")
    a.mov_l_reg(7, 12)
    a.add_reg(8, 12)                      # R12 = item_idx = hub_top + R8 (0..7)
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
    a.mul_imm(8, 14)
    a.add_reg(12, 14)
    a.mov_l_ind(11, 15, 0x04)             # ess_icons_va
    a.mov_l_indexed(14, 15, 1)
    a.mov_l_imm(10, 2)
    a.add_simm8(6, 13, 3)
    a.mov_l_imm(24, 4)
    a.bsr_a("fn_rle4_blit_rect")
    # Draw title
    a.mov_l_reg(10, 1)
    a.mul_imm(8, 1)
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
    # Pick right-side value string index (R14) for item R12 (0..7)
    # Row 0 = Main Menu style (List/Grid); all other rows show ">"
    a.mov_l_imm(12, 14)                   # default: ">"
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.cmp_imm(0, 12)
    a.bne_b("esl_val_draw")
    # Item 0: Main Menu -> 4=List, 5=Grid (+2 if RU)
    a.mov_l_imm(4, 14)
    a.movu_b_ind(15, 1, MOD_OFF_CFG_MM_LIST)
    a.cmp_imm(0, 1)
    a.bne_b("esl_v2_lang")
    a.mov_l_imm(5, 14)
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

    # Right scrollbar (X=306..319, Y=36..251; thumb height 156, y = 40 + hub_top * 26) + Footer (Y=253..279)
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
    a.mul_imm(26, 2)
    a.add_simm8(40, 2, 2)
    a.mov_l_imm(8, 3)
    a.mov_l_imm(156, 4)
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

    # 8a-helper9. fn_draw_mod_page(): Procedural native Font 3 renderer for Module Pages 1..4!
    # Reclaims ~117 KiB Flash (replaces 16 static full-screen page_rles) and unifies crisp Font 3 typography!
    # On entry: R11=ess_meta_va, R12=sub_page (1..4); falls into draw_stub_live on return.
    a.align(4)
    a.label("fn_draw_mod_page")
    a.pushm(6, 10)
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 9)
    a.and_imm(1, 9)                       # R9 = theme (0=Day, 1=Night)
    a.mov_l_imm(VA_RAM_LANG, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)                      # R10 = lang (0=EN, 1=RU)
    a.mov_l_imm(b6_meta_va, 6)            # R6 = b6_meta_va
    a.mov_l_reg(12, 7)
    a.sub_imm(1, 7)                       # R7 = page_idx (0..3 for sub_page 1..4; 4 for sub_page 9)
    a.cmp_imm(9, 12)
    a.bne_b("dmp_pidx_ok")
    a.mov_l_imm(4, 7)                     # sub_page 9 (D-STAR & SD) -> page_idx = 4
    a.label("dmp_pidx_ok")
    # 1) Clear full screen to canvas paper (Ramp 0 / Ramp 10 seamless #FFFFFF / #000000)
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(280, 4)
    a.mov_l_imm(RGB565_LIST_BG_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dmp_bg_ok")
    a.mov_l_imm(RGB565_LIST_BG_NIGHT, 5)
    a.label("dmp_bg_ok")
    a.bsr_a("fn_fill_fb_rect")
    # 2) Header bar (Y=0..35) with crisp title from b6_meta.mod_hdr_strs[hdr_slot*2 + lang]
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(35, 4)
    a.mov_l_imm(RGB565_LIST_HDR_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dmp_hdr_ok")
    a.mov_l_imm(RGB565_LIST_HDR_NIGHT, 5)
    a.label("dmp_hdr_ok")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_reg(7, 1)
    a.cmp_imm(4, 1)
    a.bne_b("dmp_hdr_slot_ok")
    a.mov_l_imm(6, 1)                     # mod_hdr_strs[12/13] = D-STAR & SD
    a.label("dmp_hdr_slot_ok")
    a.shll_imm(1, 1)
    a.add_reg(10, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(6, 14, 0x04)              # mod_hdr_strs_va
    a.add_reg(14, 1)
    a.mov_l_imm(12, 2)                    # Ramp 12 (white/black on accent header)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x28)              # rect_hdr_title_va
    a.bsr_a("fn_draw_str_entry")
    # 3) Top summary card divider at Y=122 + subtitle line
    a.mov_l_imm(12, 1)
    a.mov_l_imm(122, 2)
    a.mov_l_imm(296, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dmp_div_ok")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("dmp_div_ok")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_reg(7, 1)
    a.shll_imm(1, 1)
    a.add_reg(10, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(6, 14, 0x08)              # mod_sub_strs_va
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)                    # Ramp 10
    a.mov_l_ind(6, 3, 0x20)               # rect_hero_sub_va
    a.bsr_a("fn_draw_str_entry")
    # 4) Interactive option rows (row_cnt = 3 for pages 0,1,3 [Batt, SMeter, Scope]; 2 for pages 2,4 [FM, D-STAR])
    a.mov_l_imm(3, 8)
    a.cmp_imm(3, 7)
    a.beq_b("dmp_rcnt_ok")
    a.cmp_imm(2, 7)
    a.bltu_b("dmp_rcnt_ok")
    a.mov_l_imm(2, 8)
    a.label("dmp_rcnt_ok")
    a.mov_l_imm(0, 13)                    # R13 = row idx 0..row_cnt-1
    a.label("dmp_row_loop")
    # Draw subtle 1px row bottom divider (Y = 162 + row*36)
    a.mov_l_imm(12, 1)
    a.mov_l_reg(13, 2)
    a.mul_imm(36, 2)
    a.add_simm8(162 - 64, 2, 2)
    a.add_simm8(64, 2, 2)                 # y = 162 + row * 36
    a.mov_l_imm(296, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dmp_rdiv_ok")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("dmp_rdiv_ok")
    a.bsr_a("fn_fill_fb_rect")
    # Draw option label string: mod_opt_strs[page_idx*6 + lang*3 + row]
    a.mov_l_reg(7, 1)
    a.mul_imm(6, 1)
    a.mov_l_reg(10, 14)
    a.mul_imm(3, 14)
    a.add_reg(14, 1)
    a.add_reg(13, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(6, 14, 0x0C)              # mod_opt_strs_va
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)                    # Ramp 10
    a.mov_l_reg(13, 3)
    a.shll_imm(3, 3)
    a.mov_l_ind(6, 14, 0x1C)              # mod_opt_rects_va
    a.add_reg(14, 3)
    a.bsr_a("fn_draw_str_entry")
    a.add_imm(1, 13)
    a.cmp_reg(8, 13)
    a.bltu_b("dmp_row_loop")
    # 5) Footer divider + hint strip (Y=252..279)
    a.mov_l_imm(0, 1)
    a.mov_l_imm(252, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dmp_fdiv_ok")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("dmp_fdiv_ok")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_reg(10, 1)
    a.shll_imm(3, 1)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 15, 0x14)             # ftr_strs_va[0/1]
    a.add_reg(15, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_ind(14, 3, 0x30)              # rect_ftr_va
    a.bsr_a("fn_draw_str_entry")
    # Draw selection frame & option values via existing fn_draw_ess_page_opts
    a.mov_l_reg(12, 1)
    a.bsr_a("fn_draw_ess_page_opts")
    a.popm(6, 10)
    a.rts()

    # 8a-helper10. fn_draw_scan_live(): Live delta refresh of UX-01 Dedicated Scan Screen (sub_page == 7)
    # Checks lossless dual signature (MOD_OFF_SCAN_SIG + bit-packed MOD_OFF_SCAN_SIG2) so idle ticks do
    # ZERO LCD redraws while EVERY state change (0-seg carrier drop, mod_mode, opmode, freq, hits, seg, hold)
    # triggers an immediate redraw (Codex #3 fix!). Preserves R11/R12.
    # Five visible rows, followed by a contextual footer.
    # Dynamically shows Start/Stop, live Range (VFO ALL/BND/PRG P00..24/MR ALL/MR GRP/DR ALL),
    # Hold/Resume ("--" when idle), Temp Skip ("--" when 0xFFE722A1==0), Save Ch ("--" while stepping), RF Log.
    a.align(4)
    a.label("fn_draw_scan_rows")
    a.pushm(6, 13)
    a.mov_l_imm(b6_meta_va, 11)           # R11 = b6_meta_va
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 9)
    a.and_imm(1, 9)                       # R9 = theme (0=Day, 1=Night)
    a.mov_l_imm(VA_RAM_LANG, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)                      # R10 = lang (0=EN, 1=RU)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 6, MOD_OFF_OPT_SEL)  # R6 = cursor (0..5)
    # Query live scanner availability flags into packed R12:
    # bit0=is_scanning, bit1=is_active_run, bit2=hold, bit3=temp_skip_can, bits4..7=range_code, bits8..15=prog_idx
    a.bsr_a(VA_GET_ACTIVE_BAND)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 7)                     # R7 = band
    a.bsr_a(VA_IS_SCANNING)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 12)                    # bit0 = is_scanning
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_IS_SCAN_ACTIVE_RUN)
    a.and_imm(1, 1)
    a.shll_imm(1, 1)
    a.add_reg(1, 12)                      # bit1 = is_active_run
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 1, MOD_OFF_SCAN_HOLD)
    a.and_imm(1, 1)
    a.shll_imm(2, 1)
    a.add_reg(1, 12)                      # bit2 = hold
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_TEMP_SKIP_CAN)
    a.cmp_imm(0, 1)
    a.beq_b("dsr_ts_0")
    a.add_imm(8, 12)                      # bit3 = temp_skip_can
    a.label("dsr_ts_0")
    a.mov_l_reg(7, 1)
    a.bsr_a("fn_scan_get_range_code")     # R1 = range_code(0..6), R2 = prog_idx(0..24)
    a.and_imm(0x0F, 1)
    a.shll_imm(4, 1)
    a.add_reg(1, 12)                      # bits4..7 = range_code
    a.and_imm(0x1F, 2)
    a.shll_imm(8, 2)
    a.add_reg(2, 12)                      # bits8..15 = prog_idx
    # Clear action-list region (0, 124, 320, 128) cleanly
    a.mov_l_imm(0, 1)
    a.mov_l_imm(124, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(128, 4)
    a.mov_l_imm(RGB565_LIST_BG_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dsr_bg_ok")
    a.mov_l_imm(RGB565_LIST_BG_NIGHT, 5)
    a.label("dsr_bg_ok")
    a.bsr_a("fn_fill_fb_rect")

    # Loop R8 = vis_row 0..4 (5 visible rows, ry = 124 + vis_row * 25, h=24); act_idx = scan_top + vis_row (0..7)!
    # Save scan_top on stack [SP] (-4 B) so we never clobber R6..R13!
    a.add_simm8(-4, 0, 0)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_SCAN_TOP)
    a.cmp_imm(3, 15)
    a.bleu_b("dsr_top_ok")
    a.mov_l_imm(0, 15)
    a.label("dsr_top_ok")
    a.mov_l_store(15, 0, 0)               # [SP] = scan_top (0..3)
    a.mov_l_imm(0, 8)                     # R8 = vis_row 0..4
    a.label("dsr_loop")
    a.mov_l_ind(0, 7, 0)                  # R7 = scan_top
    a.add_reg(8, 7)                       # R7 = act_idx = scan_top + vis_row (0..9)
    a.mov_l_reg(8, 13)
    a.mul_imm(25, 13)
    a.add_simm8(124, 13, 13)              # R13 = ry = 124 + vis_row*25
    a.cmp_reg(6, 7)                       # cursor == act_idx?
    a.bne_b("dsr_row_norm")
    a.mov_l_imm(6, 1)
    a.mov_l_reg(13, 2)
    a.mov_l_imm(302, 3)                   # leave X=312..316 clear for visible scrollbar!
    a.mov_l_imm(24, 4)
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dsr_scol")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.label("dsr_scol")
    a.bsr_a("fn_fill_fb_rect")
    a.bra_b("dsr_label")
    a.label("dsr_row_norm")
    a.mov_l_imm(6, 1)
    a.add_simm8(24, 13, 2)
    a.mov_l_imm(302, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dsr_dcol")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("dsr_dcol")
    a.bsr_a("fn_fill_fb_rect")

    # Determine left label index (0..12) -> + lang*13 in scan_act_strs_va (0x10[R11])
    # 0=Start, 1=Stop, 2=Range, 3=Hold, 4=Resume, 5=Temp Skip, 6=Save Ch, 7=RF Log,
    # 8=Channel Browser, 9=Freq Editor, 10=Tone & Squelch, 11=Instant Replay, 12=Freq Packs (RX)
    a.label("dsr_label")
    a.cmp_imm(0, 7)
    a.bne_b("dsr_l1")
    a.mov_l_reg(12, 1)
    a.and_imm(1, 1)                       # 0=Start Scan, 1=Stop Scan
    a.bra_b("dsr_l_draw")
    a.label("dsr_l1")
    a.cmp_imm(1, 7)
    a.bne_b("dsr_l2")
    a.mov_l_imm(2, 1)                     # Range
    a.bra_b("dsr_l_draw")
    a.label("dsr_l2")
    a.cmp_imm(2, 7)
    a.bne_b("dsr_l3")
    a.mov_l_imm(3, 1)                     # Hold Scan
    a.mov_l_reg(12, 14)
    a.and_imm(5, 14)                      # is_scanning(bit0) & hold(bit2) == 5?
    a.cmp_imm(5, 14)
    a.bne_b("dsr_l_draw")
    a.mov_l_imm(4, 1)                     # Resume Scan
    a.bra_b("dsr_l_draw")
    a.label("dsr_l3")
    a.add_simm8(2, 7, 1)                  # act3->5..act7->9
    a.label("dsr_l_draw")
    a.mov_l_reg(10, 14)
    a.mul_imm(10, 14)                     # lang * 10
    a.add_reg(14, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x10)             # scan_act_strs_va
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)
    a.cmp_reg(6, 7)
    a.bne_b("dsr_lramp")
    a.mov_l_imm(12, 2)
    a.label("dsr_lramp")
    a.mov_l_reg(8, 3)
    a.shll_imm(3, 3)
    a.mov_l_ind(11, 14, 0x34)             # scan_act_rects_va[vis_row]
    a.add_reg(14, 3)
    a.bsr_a("fn_draw_str_entry")

    # Right badge for act_idx R7: act 1 draws formatted ASCII Range (Font 2); other acts draw scan_val_strs_va
    a.cmp_imm(1, 7)
    a.beq_b("dsr_val_range")
    a.bra_a("dsr_val_badge")

    # Act 1 dynamic Range ASCII tag: "VFO ALL"/"VFO BND"/"PRG P00".."PRG P24"/"MR  ALL"/"MR  GRP"/"DR  ALL"
    # (or SC-03 Smart Quick Group "LNK 1"/"LNK 2"/"LNK 3"/"FAV" when active in MR!)
    a.label("dsr_val_range")
    a.add_simm8(-0x1C, 0, 0)              # [0x00..0x0F]=draw_text args, [0x10..0x17]=7-char ASCII buf
    for ci, ch in enumerate(b"VFO ALL"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.mov_l_reg(12, 14)
    a.shlr_imm(4, 14)
    a.and_imm(0x0F, 14)                   # R14 = range_code (0..6)
    a.cmp_imm(0, 14)
    a.bne_b("dsr_rc1")
    a.bra_a("dsr_rng_draw")
    a.label("dsr_rc1")
    a.cmp_imm(1, 14)
    a.bne_b("dsr_rc2")
    for ci, ch in enumerate(b"BND"):
        a.mov_l_imm(ch, 15)
        a.mov_b_store(15, 0, 0x14 + ci)
    a.bra_a("dsr_rng_draw")
    a.label("dsr_rc2")
    a.cmp_imm(2, 14)
    a.bne_b("dsr_rc3")
    for ci, ch in enumerate(b"PRG P00"):
        a.mov_l_imm(ch, 15)
        a.mov_b_store(15, 0, 0x10 + ci)
    a.mov_l_reg(12, 1)
    a.shlr_imm(8, 1)
    a.and_imm(0x1F, 1)                    # prog_idx 0..24
    a.mov_l_reg(1, 2)
    a.divu_imm(10, 2)
    a.mov_l_reg(2, 3)
    a.mul_imm(10, 3)
    a.sub_reg(3, 1)
    a.add_simm8(0x30, 2, 2)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(2, 0, 0x15)
    a.mov_b_store(1, 0, 0x16)
    a.bra_a("dsr_rng_draw")
    a.label("dsr_rc3")
    a.cmp_imm(3, 14)
    a.bne_b("dsr_rc4")
    for ci, ch in enumerate(b"MR  ALL"):
        a.mov_l_imm(ch, 15)
        a.mov_b_store(15, 0, 0x10 + ci)
    a.bra_a("dsr_rng_draw")
    a.label("dsr_rc4")
    a.cmp_imm(4, 14)
    a.bne_b("dsr_rc5")
    for ci, ch in enumerate(b"MR  GRP"):
        a.mov_l_imm(ch, 15)
        a.mov_b_store(15, 0, 0x10 + ci)
    a.bra_a("dsr_rng_draw")
    a.label("dsr_rc5")
    a.cmp_imm(7, 14)                      # 7 = MR GROUP LINK (LNK 1..3)
    a.bne_b("dsr_rc_dr")
    for ci, ch in enumerate(b"MR LNK1"):
        a.mov_l_imm(ch, 15)
        a.mov_b_store(15, 0, 0x10 + ci)
    a.mov_l_reg(12, 1)
    a.shlr_imm(8, 1)
    a.and_imm(0x03, 1)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(1, 0, 0x16)
    a.bra_a("dsr_rng_draw")
    a.label("dsr_rc_dr")
    for ci, ch in enumerate(b"DR  ALL"):
        a.mov_l_imm(ch, 15)
        a.mov_b_store(15, 0, 0x10 + ci)
    a.label("dsr_rng_draw")
    a.mov_l_imm(10, 14)
    a.cmp_reg(6, 7)
    a.bne_b("dsr_rramp")
    a.mov_l_imm(12, 14)
    a.label("dsr_rramp")
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_reg(8, 15)
    a.shll_imm(3, 15)
    a.mov_l_ind(11, 14, 0x38)             # scan_val_rects_va[vis_row]
    a.add_reg(15, 14)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(7, 2)
    a.mov_l_imm(2, 3)                     # Font 2
    a.bsr_a(VA_DRAW_TEXT)
    a.add_simm8(0x1C, 0, 0)
    a.bra_a("dsr_next")

    # Right column shows the available key, navigation, or an unavailable action.
    a.label("dsr_val_badge")
    a.mov_l_imm(0, 14)                    # ENT
    a.cmp_imm(0, 7)
    a.beq_b("dsr_vb_draw")
    a.mov_l_reg(12, 15)
    a.cmp_imm(2, 7)
    a.bne_b("dsr_vb_skip")
    a.and_imm(1, 15)                      # Hold / Resume while scanning
    a.bra_b("dsr_vb_available")
    a.label("dsr_vb_skip")
    a.cmp_imm(3, 7)
    a.bne_b("dsr_vb_save")
    a.and_imm(8, 15)                      # Temp Skip when stock permits
    a.label("dsr_vb_available")
    a.cmp_imm(0, 15)
    a.bne_b("dsr_vb_draw")
    a.bra_b("dsr_vb_disabled")
    a.label("dsr_vb_save")
    a.cmp_imm(4, 7)
    a.bne_b("dsr_vb_sub")
    a.mov_l_imm(1, 14)                    # MW >
    a.and_imm(3, 15)
    a.cmp_imm(3, 15)
    a.bne_b("dsr_vb_draw")
    a.label("dsr_vb_disabled")
    a.mov_l_imm(2, 14)                    # --
    a.bra_b("dsr_vb_draw")
    a.label("dsr_vb_sub")
    a.mov_l_imm(3, 14)                    # >
    a.cmp_imm(7, 7)                       # Row 7 = Voice Player (Instant Replay status!)
    a.bne_b("dsr_vb_draw")
    a.mov_l_imm(MOD_COORD_BASE, 15)
    a.movu_b_ind(15, 14, COORD_OFF_REPLAY_ST)
    a.add_imm(3, 14)
    a.label("dsr_vb_draw")
    a.shll_imm(3, 14)
    a.mov_l_ind(11, 1, 0x4C)              # scan_val_strs_va
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)
    a.cmp_reg(6, 7)
    a.bne_b("dsr_vramp")
    a.mov_l_imm(12, 2)
    a.label("dsr_vramp")
    a.mov_l_reg(8, 3)
    a.shll_imm(3, 3)
    a.mov_l_ind(11, 14, 0x38)             # scan_val_rects_va[vis_row]
    a.add_reg(14, 3)
    a.bsr_a("fn_draw_str_entry")

    a.label("dsr_next")
    a.add_imm(1, 8)
    a.cmp_imm(5, 8)                       # 5 visible rows (0..4)
    a.bgeu_b("dsr_scrollbar")
    a.bra_a("dsr_loop")

    # Visible right-edge scrollbar (X=312..316, Y=124..246) + footer hint/counter or volume overlay!
    a.label("dsr_scrollbar")
    a.mov_l_imm(312, 1)
    a.mov_l_imm(124, 2)
    a.mov_l_imm(5, 3)
    a.mov_l_imm(122, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dsr_sbt")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("dsr_sbt")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_ind(0, 2, 0)                  # R2 = scan_top (0..3)
    a.mul_imm(15, 2)
    a.add_simm8(124, 2, 2)                # thumb_y = 124 + scan_top * 15
    a.mov_l_imm(312, 1)
    a.mov_l_imm(5, 3)
    a.mov_l_imm(76, 4)                    # thumb_h = 76 (5/8 visible)
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dsr_sbh")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.label("dsr_sbh")
    a.bsr_a("fn_fill_fb_rect")
    # Footer strip: if COORD_OFF_VOL_TMR > 0 -> draw volume overlay; else draw hint + "01/10 v" counter!
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_VOL_TMR)
    a.cmp_imm(0, 15)
    a.beq_b("dsr_footer_norm")
    a.mov_l_reg(9, 1)
    a.mov_l_reg(10, 2)
    a.bsr_a("fn_b7_draw_vol_overlay")
    a.bra_a("dsr_done")
    a.label("dsr_footer_norm")
    a.mov_l_imm(0, 1)
    a.mov_l_imm(254, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dsr_fdiv")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("dsr_fdiv")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(0, 1)
    a.mov_l_imm(255, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(25, 4)
    a.mov_l_imm(RGB565_LIST_BG_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dsr_fbg")
    a.mov_l_imm(RGB565_LIST_BG_NIGHT, 5)
    a.label("dsr_fbg")
    a.bsr_a("fn_fill_fb_rect")
    # Show the action for the focused row. DIAL behavior depends on scan state.
    a.mov_l_imm(0, 1)                     # ENT select, CLR back
    a.cmp_imm(1, 6)
    a.bne_b("dsr_hint_skip")
    a.mov_l_imm(2, 1)
    a.bra_b("dsr_hint_draw")
    a.label("dsr_hint_skip")
    a.cmp_imm(3, 6)
    a.bne_b("dsr_hint_dial")
    a.mov_l_imm(4, 1)
    a.bra_b("dsr_hint_draw")
    a.label("dsr_hint_dial")
    a.cmp_imm(0, 6)
    a.bne_b("dsr_hint_draw")
    a.mov_l_reg(12, 14)
    a.and_imm(7, 14)
    a.cmp_imm(0, 14)
    a.bne_b("dsr_hint_running")
    a.mov_l_reg(12, 14)
    a.shlr_imm(4, 14)
    a.and_imm(0xF, 14)
    a.cmp_imm(5, 14)                     # DR, CALL, WX have no ready dial binding
    a.beq_b("dsr_hint_draw")
    a.cmp_imm(6, 14)
    a.beq_b("dsr_hint_draw")
    a.mov_l_imm(6, 1)
    a.cmp_imm(3, 14)
    a.bltu_b("dsr_hint_draw")
    a.mov_l_imm(12, 1)
    a.bra_b("dsr_hint_draw")
    a.label("dsr_hint_running")
    a.mov_l_imm(8, 1)
    a.cmp_imm(3, 14)
    a.beq_b("dsr_hint_draw")
    a.mov_l_imm(10, 1)
    a.label("dsr_hint_draw")
    a.add_reg(10, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x50)
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)
    a.mov_l_ind(11, 3, 0x54)
    a.bsr_a("fn_draw_str_entry")
    # Right scroll counter: " 1/8  v" (7 ASCII chars at X=252..314, Y=259..276, Font 2)
    a.add_simm8(-0x24, 0, 0)
    for ci, ch in enumerate(b" 1/8  v"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x18 + ci)
    a.add_simm8(1, 6, 1)                  # 1-based cursor (1..8)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(1, 0, 0x19)
    a.mov_l_ind(0, 15, 0x24)              # saved scan_top (0..3)
    a.cmp_imm(0, 15)
    a.beq_b("dsr_sc_draw")                # top==0 -> " v" (more below!)
    a.mov_l_imm(ord("^"), 14)
    a.cmp_imm(3, 15)
    a.beq_b("dsr_sc_up")                  # top==3 -> " ^" (at bottom)
    a.mov_l_imm(ord(":"), 14)             # middle -> " :" (scroll both ways)
    a.label("dsr_sc_up")
    a.mov_b_store(14, 0, 0x1E)
    a.label("dsr_sc_draw")
    a.mov_l_imm(252, 14)
    a.mov_w_store(14, 0, 0x10)
    a.mov_l_imm(259, 14)
    a.mov_w_store(14, 0, 0x12)
    a.mov_l_imm(314, 14)
    a.mov_w_store(14, 0, 0x14)
    a.mov_l_imm(276, 14)
    a.mov_w_store(14, 0, 0x16)
    a.mov_l_imm(10, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.add_simm8(0x10, 0, 14)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.add_simm8(0x18, 0, 1)
    a.mov_l_imm(7, 2)
    a.mov_l_imm(2, 3)
    a.bsr_a(VA_DRAW_TEXT)
    a.add_simm8(0x24, 0, 0)
    a.label("dsr_done")
    a.add_simm8(4, 0, 0)
    a.rtsd(0x20, 6, 13)

    # 8a-helper10. fn_draw_scan_live(): Live telemetry + hardware S-meter/squelch polling + big stock freq digits!
    # Polls live hardware S-meter (0x0004BD81+band) & live squelch (0xFFEFAA4A), feeds real non-stepping RX events
    # into fn_rflog_on_rx even while Scanner Pro is open, renders big 24x31 stock digits via VA_DRAW_FREQ_DIGITS,
    # and repaints action rows dynamically whenever scan/pause/hold/skip/range availability changes!
    a.align(4)
    a.label("fn_draw_scan_live")
    a.pushm(6, 12)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    # NOTE: MOD_OFF_SCAN_TICK is now driven exclusively by Hook #46 fn_ui_pump_tick (single hw-clocked timebase!).
    a.bsr_a(VA_GET_ACTIVE_BAND)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 6)                     # R6 = active band (0=A, 1=B)
    a.bsr_a(VA_GET_BAND_FREQ)
    a.mov_l_reg(1, 7)                     # R7 = live freq_hz
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_IS_SCANNING)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 8)                     # R8 = is_scanning
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_IS_SCAN_ACTIVE_RUN)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 9)                     # R9 = is_active_run
    # Poll LIVE squelch (0xFFEFAA4A) & hardware S-meter (0x0004BD81 + band)!
    # Honest S-meter fix: while actively stepping (is_scanning==1 && is_active_run==1) OR squelch closed,
    # live_seg & peak are explicitly cleared to 0 so the bar NEVER appears frozen at stale S:03 / PK:14!
    a.mov_l_imm(0, 2)                     # R2 = is_real_rx (0|1)
    a.mov_l_imm(0, 12)                    # R12 = live_seg (0..14)
    a.cmp_imm(0, 8)
    a.beq_b("dsl_chk_sql")                # idle -> check live squelch
    a.cmp_imm(0, 9)
    a.bne_b("dsl_clear_sm_store")         # actively stepping -> force seg=0, is_real_rx=0!
    a.label("dsl_chk_sql")
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_IS_SQUELCH_OPEN)
    a.cmp_imm(0, 1)
    a.beq_b("dsl_clear_sm_store")         # squelch closed -> force seg=0, is_real_rx=0!
    a.mov_l_imm(1, 2)                     # real carrier / squelch open!
    a.mov_l_imm(VA_RAM_LIVE_SMETER_BASE, 14)
    a.movu_b_indexed(6, 14, 12)
    a.and_imm(0x0F, 12)
    a.cmp_imm(14, 12)
    a.bleu_b("dsl_sm_store_open")
    a.mov_l_imm(14, 12)
    a.label("dsl_sm_store_open")
    a.mov_l_imm(MOD_RAM_BASE + MOD_OFF_SM_A_CURR, 14)
    a.cmp_imm(0, 6)
    a.beq_b("dsl_sm_ptr_ok")
    a.mov_l_imm(MOD_RAM_BASE + MOD_OFF_SM_B_CURR, 14)
    a.label("dsl_sm_ptr_ok")
    a.mov_b_store(12, 14, 0)              # curr = live_seg
    a.movu_b_ind(14, 15, 1)               # old peak
    a.cmp_reg(15, 12)
    a.bleu_b("dsl_feed_rflog")
    a.mov_b_store(12, 14, 1)
    a.bra_b("dsl_feed_rflog")
    a.label("dsl_clear_sm_store")
    a.mov_l_imm(MOD_RAM_BASE + MOD_OFF_SM_A_CURR, 14)
    a.cmp_imm(0, 6)
    a.beq_b("dsl_sm_clr_ok")
    a.mov_l_imm(MOD_RAM_BASE + MOD_OFF_SM_B_CURR, 14)
    a.label("dsl_sm_clr_ok")
    a.mov_l_imm(0, 15)
    a.mov_w_store(15, 14, 0)              # clear both curr & peak to 0 (no stale bar!)
    a.label("dsl_feed_rflog")
    a.mov_l_reg(6, 1)                     # R1 = band
    a.mov_l_reg(12, 3)                    # R3 = live_seg
    a.bsr_a("fn_rflog_on_rx")             # updates RF Event Log & MOD_OFF_SM_A/B_ACT!

    a.mov_l_reg(6, 1)
    a.bsr_a(VA_GET_BAND_MODE)
    a.and_imm(0x0F, 1)
    a.mov_l_reg(1, 11)                    # R11[3:0] = mod_mode
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_GET_BAND_OPMODE)
    a.and_imm(0x07, 1)
    a.shll_imm(4, 1)
    a.add_reg(1, 11)                      # R11 = (opmode << 4) | mod_mode
    # Compute live action-row signature (R12[15:8] = act_sig):
    # bit0=scan | bit1=run | bit2=hold | bit3=skip_can | bits4..7=(range_code ^ prog_idx)
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_TEMP_SKIP_CAN)
    a.mov_l_imm(0, 12)                    # Keep skip availability across stock calls.
    a.cmp_imm(0, 1)
    a.beq_b("dsl_sk_ok")
    a.mov_l_imm(8, 12)
    a.label("dsl_sk_ok")
    a.mov_l_reg(6, 1)
    a.bsr_a("fn_scan_get_range_code")     # R1 = range_code, R2 = prog_idx
    a.add_reg(2, 1)
    a.and_imm(0x0F, 1)
    a.shll_imm(4, 1)
    a.add_reg(12, 1)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SCAN_HOLD)
    a.and_imm(1, 15)
    a.shll_imm(2, 15)
    a.add_reg(15, 1)
    a.mov_l_reg(9, 15)
    a.shll_imm(1, 15)
    a.add_reg(15, 1)
    a.add_reg(8, 1)
    a.and_imm(0xFF, 1)
    a.mov_l_reg(1, 12)                    # R12 = act_sig (0..255; compare against MOD_OFF_SCAN_ACT_SIG!)

    # SIG1 (R10) = ((freq_hz >> 8) + (hits << 4) + (sweep_ph << 1)) & 0xFFFE  (0xFFFF = unseen sentinel)
    a.mov_l_reg(7, 10)
    a.shlr_imm(8, 10)
    a.movu_w_ind(14, 15, MOD_OFF_SM_RX_HITS)
    a.shll_imm(4, 15)
    a.add_reg(15, 10)
    a.mov_l_imm(MOD_COORD_BASE, 15)
    a.movu_b_ind(15, 15, COORD_OFF_SWEEP_PH)
    a.shll_imm(1, 15)
    a.add_reg(15, 10)
    a.and_imm(0xFFFE, 10)
    # SIG2 (R5) = bit-packed (opmode[15:13] | mod_mode[12:9] | band[8] | run[7] | scan[6] | hold[5] | act[4] | seg[3:0])
    a.mov_l_reg(11, 5)
    a.shll_imm(9, 5)
    a.mov_l_reg(6, 15)
    a.shll_imm(8, 15)
    a.add_reg(15, 5)
    a.mov_l_reg(9, 15)
    a.shll_imm(7, 15)
    a.add_reg(15, 5)
    a.mov_l_reg(8, 15)
    a.shll_imm(6, 15)
    a.add_reg(15, 5)
    a.movu_b_ind(14, 15, MOD_OFF_SCAN_HOLD)
    a.and_imm(1, 15)
    a.shll_imm(5, 15)
    a.add_reg(15, 5)
    a.movu_b_ind(14, 15, MOD_OFF_SM_A_ACT)
    a.cmp_imm(0, 6)
    a.beq_b("dsl_act_ok")
    a.movu_b_ind(14, 15, MOD_OFF_SM_B_ACT)
    a.label("dsl_act_ok")
    a.and_imm(1, 15)
    a.shll_imm(4, 15)
    a.add_reg(15, 5)
    a.movu_b_ind(14, 15, MOD_OFF_SM_A_CURR)
    a.cmp_imm(0, 6)
    a.beq_b("dsl_sc_ok")
    a.movu_b_ind(14, 15, MOD_OFF_SM_B_CURR)
    a.label("dsl_sc_ok")
    a.and_imm(0x0F, 15)
    a.add_reg(15, 5)
    a.and_imm(0xFFFF, 5)
    a.movu_w_ind(14, 15, MOD_OFF_SCAN_SIG)
    a.cmp_reg(15, 10)
    a.bne_b("dsl_redraw")
    a.movu_w_ind(14, 15, MOD_OFF_SCAN_SIG2)
    a.cmp_reg(15, 5)
    a.bne_b("dsl_redraw")
    a.movu_b_ind(14, 15, MOD_OFF_SCAN_ACT_SIG)
    a.cmp_reg(15, 12)
    a.bne_b("dsl_redraw")
    # Compare REAL live volume (Band A/B via 0xFFE8BBA2) against COORD_OFF_PAINTED_VOL!
    a.bsr_a("fn_b7_get_live_vol")
    a.mov_l_reg(1, 2)
    a.mov_l_imm(MOD_COORD_BASE, 1)
    a.movu_b_ind(1, 3, COORD_OFF_PAINTED_VOL)
    a.cmp_reg(2, 3)
    a.bne_b("dsl_redraw")
    a.rtsd(0x1C, 6, 12)

    a.label("dsl_redraw")
    a.mov_w_store(10, 14, MOD_OFF_SCAN_SIG)
    a.mov_w_store(5, 14, MOD_OFF_SCAN_SIG2)
    a.mov_l_imm(b6_meta_va, 10)           # R10 = b6_meta_va
    a.mov_l_imm(VA_RAM_LANG, 15)
    a.movu_b_ind(15, 5)
    a.and_imm(1, 5)                       # R5 = lang (0=EN, 1=RU)
    # Wipe header-right status pill region (194, 4, 120, 24) with header bg!
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 15)
    a.and_imm(1, 15)
    a.mov_l_imm(RGB565_LIST_HDR_DAY, 4)
    a.cmp_imm(0, 15)
    a.beq_b("dsl_hbg_ok")
    a.mov_l_imm(RGB565_LIST_HDR_NIGHT, 4)
    a.label("dsl_hbg_ok")
    a.mov_l_imm(194, 1)
    a.mov_l_imm(4, 2)
    a.mov_l_imm(120, 3)
    a.mov_l_reg(4, 15)
    a.mov_l_imm(24, 4)
    a.push_l(5)
    a.mov_l_reg(15, 5)
    a.bsr_a("fn_fill_fb_rect")
    a.pop_l(5)
    # 1) Determine actionable status 0..4: 3=HOLD, 1=SCAN, 2=RX, 4=RX, 0=READY (NO "ОЖИДАНИЕ" banner!)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.cmp_imm(0, 8)
    a.beq_b("dsl_st_noscan")
    a.movu_b_ind(14, 4, MOD_OFF_SCAN_HOLD)
    a.cmp_imm(0, 4)
    a.beq_b("dsl_st_nohold")
    a.mov_l_imm(3, 4)                     # HOLD / ПАУЗА
    a.bra_b("dsl_st_draw")
    a.label("dsl_st_nohold")
    a.cmp_imm(0, 9)
    a.beq_b("dsl_st_paused")
    # Direction bit written by the stock scan-direction setter (0xFFE9B141).
    a.mov_l_imm(VA_SETTINGS_BASE + 0x1B64, 14)
    a.movu_b_indexed(6, 14, 15)
    a.and_imm(0x40, 15)
    a.mov_l_imm(1, 4)
    a.cmp_imm(0, 15)
    a.beq_b("dsl_st_draw")
    a.mov_l_imm(5, 4)
    a.bra_b("dsl_st_draw")
    a.label("dsl_st_paused")
    a.mov_l_imm(2, 4)                     # RX / ПРИЁМ
    a.bra_b("dsl_st_draw")
    a.label("dsl_st_noscan")
    a.movu_b_ind(14, 4, MOD_OFF_SM_A_ACT)
    a.cmp_imm(0, 6)
    a.beq_b("dsl_st_act_ok")
    a.movu_b_ind(14, 4, MOD_OFF_SM_B_ACT)
    a.label("dsl_st_act_ok")
    a.cmp_imm(0, 4)
    a.beq_b("dsl_st_ready_src")           # Ready -> show compact source tag instead of "ОЖИДАНИЕ"!
    a.mov_l_imm(4, 4)                     # RX / ПРИЁМ
    a.label("dsl_st_draw")
    # Draw short actionable status pill in top-right header (rect_scan_badge_va = 198, 6, 310, 26)
    a.mov_l_reg(4, 1)
    a.shll_imm(1, 1)
    a.add_reg(5, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(10, 14, 0x14)             # scan_st_strs_va
    a.add_reg(14, 1)
    a.mov_l_imm(12, 2)                    # Ramp 12 pill
    a.mov_l_ind(10, 3, 0x24)              # rect_scan_badge_va (198, 6, 310, 26)
    a.bsr_a("fn_draw_str_entry")
    a.bra_a("dsl_meta_line")

    a.label("dsl_st_ready_src")
    # Ready state: show active source ("VFO ALL"/"VFO BND"/"PRG P00"/"MR ALL"/"MR GRP"/"MR LNK1"/"DR ALL") in top-right!
    a.mov_l_reg(6, 1)
    a.bsr_a("fn_scan_get_range_code")     # R1=rc(0..7), R2=prog/lnk
    a.add_simm8(-0x1C, 0, 0)
    for ci, ch in enumerate(b"VFO ALL"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.cmp_imm(0, 1)
    a.bne_b("dsl_sr_c1")
    a.bra_a("dsl_sr_draw")
    a.label("dsl_sr_c1")
    a.cmp_imm(1, 1)
    a.bne_b("dsl_sr_c2")
    for ci, ch in enumerate(b"BND"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x14 + ci)
    a.bra_a("dsl_sr_draw")
    a.label("dsl_sr_c2")
    a.cmp_imm(2, 1)
    a.bne_b("dsl_sr_c3")
    for ci, ch in enumerate(b"PRG P00"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.mov_l_reg(2, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 2)
    a.add_simm8(0x30, 14, 14)
    a.add_simm8(0x30, 2, 2)
    a.mov_b_store(14, 0, 0x15)
    a.mov_b_store(2, 0, 0x16)
    a.bra_a("dsl_sr_draw")
    a.label("dsl_sr_c3")
    a.cmp_imm(3, 1)
    a.bne_b("dsl_sr_c4")
    for ci, ch in enumerate(b"MR  ALL"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.bra_a("dsl_sr_draw")
    a.label("dsl_sr_c4")
    a.cmp_imm(4, 1)
    a.bne_b("dsl_sr_c7")
    for ci, ch in enumerate(b"MR  GRP"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.bra_a("dsl_sr_draw")
    a.label("dsl_sr_c7")
    a.cmp_imm(7, 1)
    a.bne_b("dsl_sr_dr")
    for ci, ch in enumerate(b"MR LNK1"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.and_imm(3, 2)
    a.add_simm8(0x30, 2, 2)
    a.mov_b_store(2, 0, 0x16)
    a.bra_a("dsl_sr_draw")
    a.label("dsl_sr_dr")
    for ci, ch in enumerate(b"DR  ALL"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.label("dsl_sr_draw")
    a.mov_l_imm(12, 14)                   # Ramp 12 header pill
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(10, 14, 0x24)             # rect_scan_badge_va
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(7, 2)
    a.mov_l_imm(2, 3)                     # Font 2
    a.bsr_a(VA_DRAW_TEXT)
    a.add_simm8(0x1C, 0, 0)

    # 2) Metadata and volume (24 ASCII characters, Font 2)
    a.label("dsl_meta_line")
    a.add_simm8(-0x28, 0, 0)              # [0x00..0x0F]=draw_text args, [0x10..0x27]=text buf (24 B)
    a.mov_l_reg(11, 8)
    a.and_imm(0x0F, 8)                    # R8 = mod_mode (0=FM,1=FMN,2=AM,3=AMN,4/5=DV)
    a.mov_l_reg(11, 9)
    a.shlr_imm(4, 9)
    a.and_imm(0x07, 9)                    # R9 = opmode (0=DR,1=VFO,2=MR,3=CALL,4=WX)
    for idx_c, ch in enumerate(b"MAIN A  FM   VFO"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + idx_c)
    a.cmp_imm(0, 6)
    a.beq_b("dsl_ba_ok")
    a.mov_l_imm(ord("B"), 14)
    a.mov_b_store(14, 0, 0x15)
    a.label("dsl_ba_ok")
    # Mode tag at 0x18..0x1A ("FM ", "FMN", "AM ", "AMN", "DV ")
    a.cmp_imm(1, 8)
    a.bne_b("dsl_m_chk2")
    a.mov_l_imm(ord("N"), 14)
    a.mov_b_store(14, 0, 0x1A)
    a.bra_b("dsl_m_done")
    a.label("dsl_m_chk2")
    a.cmp_imm(2, 8)
    a.bne_b("dsl_m_chk3")
    a.mov_l_imm(ord("A"), 14)
    a.mov_b_store(14, 0, 0x18)
    a.bra_b("dsl_m_done")
    a.label("dsl_m_chk3")
    a.cmp_imm(3, 8)
    a.bne_b("dsl_m_chk4")
    a.mov_l_imm(ord("A"), 14)
    a.mov_b_store(14, 0, 0x18)
    a.mov_l_imm(ord("N"), 14)
    a.mov_b_store(14, 0, 0x1A)
    a.bra_b("dsl_m_done")
    a.label("dsl_m_chk4")
    a.cmp_imm(4, 8)
    a.bltu_b("dsl_m_done")
    a.mov_l_imm(ord("D"), 14)
    a.mov_b_store(14, 0, 0x18)
    a.mov_l_imm(ord("V"), 14)
    a.mov_b_store(14, 0, 0x19)
    a.label("dsl_m_done")
    # EXACT verified 0xFFE98693 opmode tag at 0x1D..0x1F: 0=DR, 1=VFO, 2=MR, 3=CAL, 4=WX!
    a.cmp_imm(1, 9)
    a.beq_b("dsl_op_done")
    a.cmp_imm(2, 9)
    a.bne_b("dsl_op_chk0")
    a.mov_l_imm(ord("M"), 14)
    a.mov_b_store(14, 0, 0x1D)
    a.mov_l_imm(ord("R"), 14)
    a.mov_b_store(14, 0, 0x1E)
    a.mov_l_imm(ord(" "), 14)
    a.mov_b_store(14, 0, 0x1F)
    a.bra_b("dsl_op_done")
    a.label("dsl_op_chk0")
    a.cmp_imm(0, 9)
    a.bne_b("dsl_op_chk3")
    a.mov_l_imm(ord("D"), 14)
    a.mov_b_store(14, 0, 0x1D)
    a.mov_l_imm(ord("R"), 14)
    a.mov_b_store(14, 0, 0x1E)
    a.mov_l_imm(ord(" "), 14)
    a.mov_b_store(14, 0, 0x1F)
    a.bra_b("dsl_op_done")
    a.label("dsl_op_chk3")
    a.cmp_imm(3, 9)
    a.bne_b("dsl_op_wx")
    a.mov_l_imm(ord("C"), 14)
    a.mov_b_store(14, 0, 0x1D)
    a.mov_l_imm(ord("A"), 14)
    a.mov_b_store(14, 0, 0x1E)
    a.mov_l_imm(ord("L"), 14)
    a.mov_b_store(14, 0, 0x1F)
    a.bra_b("dsl_op_done")
    a.label("dsl_op_wx")
    a.mov_l_imm(ord("W"), 14)
    a.mov_b_store(14, 0, 0x1D)
    a.mov_l_imm(ord("X"), 14)
    a.mov_b_store(14, 0, 0x1E)
    a.mov_l_imm(ord(" "), 14)
    a.mov_b_store(14, 0, 0x1F)
    a.label("dsl_op_done")
    # Keep a compact permanent volume readout using real Band A/B stock getter (0xFFE8BBA2)!
    for ci, ch in enumerate(b"  VOL --"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x20 + ci)
    a.bsr_a("fn_b7_get_live_vol")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_b_store(1, 14, COORD_OFF_PAINTED_VOL)
    a.cmp_imm(39, 1)
    a.bgtu_b("dsl_volume_done")
    a.mov_l_reg(1, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 1)
    a.add_simm8(0x30, 14, 14)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(14, 0, 0x26)
    a.mov_b_store(1, 0, 0x27)
    a.label("dsl_volume_done")
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(24, 2)
    a.mov_l_imm(2, 3)                     # Font 2
    a.mov_l_imm(0, 4)
    a.mov_l_imm(10, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(10, 14, 0x28)             # rect_scan_mode_va (14, 35, 306, 52)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)

    # 3) BIG LIVE FREQUENCY via exact stock VA_FMT_FREQ_HZ + VA_DRAW_FREQ_DIGITS (24x31!) + "MHz"!
    # Wipe the frequency and subtitle strip before rendering the new measurement.
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 15)
    a.and_imm(1, 15)
    a.mov_l_imm(RGB565_LIST_BG_DAY, 5)
    a.cmp_imm(0, 15)
    a.beq_b("dsl_fbg_ok")
    a.mov_l_imm(RGB565_LIST_BG_NIGHT, 5)
    a.label("dsl_fbg_ok")
    a.mov_l_imm(8, 1)
    a.mov_l_imm(53, 2)
    a.mov_l_imm(304, 3)
    a.mov_l_imm(54, 4)
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(0x20202020, 14)
    a.mov_l_store(14, 0, 0x10)
    a.mov_l_store(14, 0, 0x14)
    a.mov_l_store(14, 0, 0x18)
    a.mov_l_reg(7, 1)                     # live freq_hz
    a.add_simm8(0x10, 0, 2)
    a.bsr_a(VA_FMT_FREQ_HZ)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(8, 2)
    a.movu_b_ind(0, 14, 0x10)
    a.cmp_imm(0x20, 14)
    a.bne_b("dsl_fd_go")
    a.add_imm(1, 1)
    a.sub_imm(1, 2)
    a.label("dsl_fd_go")
    a.mov_l_imm(0, 3)
    a.mov_l_imm(3, 4)                     # freq_font_id = 3 (24x31 Inter numerals)
    a.mov_l_ind(10, 15, 0x2C)             # rect_scan_freq_va (14, 54, 214, 86)
    a.add_simm8(-0x14, 0, 0)
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 0, 0x00)
    a.mov_l_store(14, 0, 0x04)
    a.mov_b_store(14, 0, 0x08)
    a.mov_l_store(15, 0, 0x0C)
    a.mov_w_store(14, 0, 0x10)
    a.bsr_a(VA_DRAW_FREQ_DIGITS)
    a.add_simm8(0x14, 0, 0)
    # "MHz" label (Font 4) at rect_scan_mhz_va (220, 60, 304, 86)
    a.mov_l_imm(VA_STR_MHZ, 1)
    a.mov_l_imm(3, 2)
    a.mov_l_imm(4, 3)
    a.mov_l_imm(0, 4)
    a.mov_l_store(4, 0, 0x00)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(10, 14, 0x48)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)

    # 4) Subtitle row (Y=89..105, NO S:xx PK:xx!):
    #    - MR (opmode==2): "MGG-CC  <16-char active MR name from 0x0004B84B+band*0x39>"
    #    - VFO (opmode==1): tuning step in kHz
    #    - Other modes are already identified in the metadata line.
    for ci in range(0, 24, 4):
        a.mov_l_imm(0x20202020, 14)
        a.mov_l_store(14, 0, 0x10 + ci)
    a.cmp_imm(2, 9)                       # MR?
    a.beq_b("dsl_sub_is_mr")
    a.bra_a("dsl_sub_vfo")
    a.label("dsl_sub_is_mr")
    a.mov_l_imm(ord("M"), 14)
    a.mov_b_store(14, 0, 0x10)
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_GET_BAND_MEM_GRP)
    a.mov_l_reg(1, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 1)
    a.add_simm8(0x30, 14, 14)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(14, 0, 0x11)
    a.mov_b_store(1, 0, 0x12)
    a.mov_l_imm(ord("-"), 14)
    a.mov_b_store(14, 0, 0x13)
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_GET_BAND_MEM_CH)
    a.mov_l_reg(1, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 1)
    a.add_simm8(0x30, 14, 14)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(14, 0, 0x14)
    a.mov_b_store(1, 0, 0x15)
    # Copy up to 16 chars of real MR channel name from VA_RAM_ACTIVE_MR_NAME + band*0x39 -> 0x18[SP]
    a.mov_l_imm(VA_RAM_ACTIVE_MR_NAME, 2)
    a.cmp_imm(0, 6)
    a.beq_b("dsl_mrn_b")
    a.add_simm8(0x39, 2, 2)
    a.label("dsl_mrn_b")
    a.mov_l_imm(0, 3)
    a.label("dsl_mrn_lp")
    a.movu_b_indexed(3, 2, 14)
    a.cmp_imm(0x20, 14)
    a.bltu_b("dsl_mrn_sp")
    a.cmp_imm(0x7E, 14)
    a.bleu_b("dsl_mrn_st")
    a.label("dsl_mrn_sp")
    a.mov_l_imm(0x20, 14)
    a.label("dsl_mrn_st")
    a.add_simm8(0x18, 0, 15)
    a.add_reg(3, 15)
    a.mov_b_store(14, 15, 0)
    a.add_imm(1, 3)
    a.cmp_imm(16, 3)
    a.bltu_b("dsl_mrn_lp")
    a.bra_a("dsl_sub_draw")

    a.label("dsl_sub_vfo")
    a.cmp_imm(1, 9)                       # VFO?
    a.beq_b("dsl_sub_is_vfo")
    a.bra_a("dsl_sub_draw")
    a.label("dsl_sub_is_vfo")
    # The low nibble selects the stock 1.27 step table at 0xFFE1FCBC.
    # Preserve fractional channel spacing, including 6.25, 8.33 and 12.5 kHz.
    a.mov_l_imm(0x0004B524 + 0x306, 14)
    a.cmp_imm(0, 6)
    a.beq_b("dsl_vst_b")
    a.add_simm8(0x39, 14, 14)
    a.label("dsl_vst_b")
    a.movu_b_ind(14, 1)
    a.and_imm(0x0F, 1)
    a.shll_imm(4, 1)
    a.mov_l_ind(10, 14, 0x58)
    a.add_reg(1, 14)
    for offset in range(0, 16, 4):
        a.mov_l_ind(14, 15, offset)
        a.mov_l_store(15, 0, 0x10 + offset)
    a.bra_a("dsl_sub_draw")

    a.label("dsl_sub_draw")
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(24, 2)
    a.mov_l_imm(2, 3)                     # Font 2
    a.mov_l_imm(0, 4)
    a.mov_l_imm(10, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(10, 14, 0x30)             # rect_scan_stat_va (14, 88, 306, 105)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)

    # 5) Operator UX (operator.html / P0.2): Separate moving Sweep indicator vs honest live RX signal bar (Y=106..122)!
    # While actively stepping (is_scanning && is_active_run && !hold): show "SWP" + single moving cue cell (NEVER fake S-meter!).
    # Otherwise (Ready / RX / Hold): show "RX " + honest 14-segment live S-meter (0 when idle or squelch closed!).
    # NOTE: R10 (old b6_meta_va) is no longer needed below -> reuse R10 cleanly for is_sweeping_cue (0|1)!
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SCAN_HOLD)
    a.mov_l_imm(0, 10)                    # R10 = is_sweeping_cue (0|1)
    a.cmp_imm(0, 15)
    a.bne_b("dsl_swp_chk_done")           # Hold -> RX meter (not sweep cue!)
    a.mov_l_reg(12, 15)                   # R12 = act_sig (bit0=is_scanning, bit1=is_active_run)
    a.and_imm(3, 15)
    a.cmp_imm(3, 15)
    a.bne_b("dsl_swp_chk_done")
    a.mov_l_imm(1, 10)                    # actively stepping -> render separate Sweep cue!
    a.label("dsl_swp_chk_done")
    a.cmp_imm(0, 10)
    a.bne_b("dsl_lbl_swp")
    for ci, ch in enumerate(b"RX "):
        a.mov_l_imm(ch, 15)
        a.mov_b_store(15, 0, 0x10 + ci)
    a.bra_b("dsl_lbl_draw")
    a.label("dsl_lbl_swp")
    for ci, ch in enumerate(b"SWP"):
        a.mov_l_imm(ch, 15)
        a.mov_b_store(15, 0, 0x10 + ci)
    a.label("dsl_lbl_draw")
    a.mov_l_imm(10, 15)
    a.mov_w_store(15, 0, 0x18)
    a.mov_l_imm(106, 15)
    a.mov_w_store(15, 0, 0x1A)
    a.mov_l_imm(36, 15)
    a.mov_w_store(15, 0, 0x1C)
    a.mov_l_imm(123, 15)
    a.mov_w_store(15, 0, 0x1E)
    a.mov_l_imm(10, 15)
    a.mov_l_store(15, 0, 0x00)
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.add_simm8(0x18, 0, 15)
    a.mov_l_store(15, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(3, 2)
    a.mov_l_imm(2, 3)
    a.bsr_a(VA_DRAW_TEXT)

    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 8, MOD_OFF_SM_A_CURR)
    a.movu_b_ind(14, 9, MOD_OFF_SM_A_PEAK)
    a.cmp_imm(0, 6)
    a.beq_b("dsl_sm_ok")
    a.movu_b_ind(14, 8, MOD_OFF_SM_B_CURR)
    a.movu_b_ind(14, 9, MOD_OFF_SM_B_PEAK)
    a.label("dsl_sm_ok")
    a.cmp_imm(0, 10)
    a.beq_b("dsl_bar_theme")
    # Sweeping mode: R8 = sweep_phase (0..13), R9 = 0xFF sentinel (highlights single moving cell!)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 8, COORD_OFF_SWEEP_PH)
    a.label("dsl_bar_theme")
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 7)
    a.and_imm(1, 7)                       # R7 = theme (0=Day, 1=Night)
    a.mov_l_imm(0, 6)                     # R6 = seg idx 0..13
    a.label("dsl_bar_loop")
    a.mov_l_reg(6, 1)
    a.mul_imm(19, 1)
    a.add_simm8(38, 1, 1)                 # X = 38 + i*19 (ends at 300)
    a.mov_l_imm(109, 2)
    a.mov_l_imm(15, 3)
    a.mov_l_imm(9, 4)
    a.cmp_imm(0, 10)
    a.beq_b("dsl_bar_rx_mode")
    # Separate moving sweep cue: ONLY cell idx == R8 (sweep_phase) lights up!
    a.cmp_reg(8, 6)
    a.bne_b("dsl_bar_off")
    a.mov_l_imm(RGB565_FM_DAY_BAR_ON, 5)
    a.cmp_imm(0, 7)
    a.beq_b("dsl_bar_fill")
    a.mov_l_imm(RGB565_FM_NIGHT_BAR_ON, 5)
    a.bra_b("dsl_bar_fill")
    a.label("dsl_bar_rx_mode")
    a.cmp_reg(8, 6)
    a.bgeu_b("dsl_bar_chk_pk")
    a.mov_l_imm(RGB565_FM_DAY_BAR_ON, 5)
    a.cmp_imm(0, 7)
    a.beq_b("dsl_bar_fill")
    a.mov_l_imm(RGB565_FM_NIGHT_BAR_ON, 5)
    a.bra_b("dsl_bar_fill")
    a.label("dsl_bar_chk_pk")
    a.add_simm8(1, 6, 14)
    a.cmp_reg(9, 14)
    a.bne_b("dsl_bar_off")
    a.cmp_imm(0, 9)
    a.beq_b("dsl_bar_off")
    a.mov_l_imm(RGB565_SM_PEAK_DAY, 5)
    a.cmp_imm(0, 7)
    a.beq_b("dsl_bar_fill")
    a.mov_l_imm(RGB565_SM_PEAK_NIGHT, 5)
    a.bra_b("dsl_bar_fill")
    a.label("dsl_bar_off")
    a.mov_l_imm(RGB565_FM_DAY_BAR_OFF, 5)
    a.cmp_imm(0, 7)
    a.beq_b("dsl_bar_fill")
    a.mov_l_imm(RGB565_FM_NIGHT_BAR_OFF, 5)
    a.label("dsl_bar_fill")
    a.bsr_a("fn_fill_fb_rect")
    a.add_imm(1, 6)
    a.cmp_imm(14, 6)
    a.bltu_b("dsl_bar_loop")
    a.add_simm8(0x28, 0, 0)

    # 6) Dynamically repaint the 5 action rows + scrollbar + footer/volume overlay whenever act_sig or vol_tmr changed!
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_VOL_TMR)
    a.cmp_imm(0, 15)
    a.bne_b("dsl_do_rows")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SCAN_ACT_SIG)
    a.cmp_reg(15, 12)
    a.beq_b("dsl_skip_rows")
    a.label("dsl_do_rows")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_b_store(12, 14, MOD_OFF_SCAN_ACT_SIG)
    a.bsr_a("fn_draw_scan_rows")
    a.label("dsl_skip_rows")
    a.mov_l_imm(rect_full_va, 1)
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.rtsd(0x1C, 6, 12)

    # 8a-helper11. fn_draw_scan_screen(): Full paint of UX-01 Dedicated Scan Screen (sub_page == 7)
    a.align(4)
    a.label("fn_draw_scan_screen")
    a.mov_l_imm(b6_meta_va, 11)
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 9)
    a.and_imm(1, 9)
    a.mov_l_imm(VA_RAM_LANG, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)
    # 1) Clear full screen
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(280, 4)
    a.mov_l_imm(RGB565_LIST_BG_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dss_bg_ok")
    a.mov_l_imm(RGB565_LIST_BG_NIGHT, 5)
    a.label("dss_bg_ok")
    a.bsr_a("fn_fill_fb_rect")
    # 2) Header ("Scan Screen" / "Экран сканера", Y=0..32)
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(33, 4)
    a.mov_l_imm(RGB565_LIST_HDR_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dss_hdr_ok")
    a.mov_l_imm(RGB565_LIST_HDR_NIGHT, 5)
    a.label("dss_hdr_ok")
    a.bsr_a("fn_fill_fb_rect")
    a.add_simm8(8, 10, 1)                 # mod_hdr_strs[8/9]
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x04)
    a.add_reg(14, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x28)
    a.bsr_a("fn_draw_str_entry")
    # The row renderer owns the footer, including its volume overlay.
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_l_imm(0xFF, 15)
    a.mov_b_store(15, 14, MOD_OFF_SCAN_ACT_SIG)
    a.bsr_a("fn_draw_scan_live")
    a.bra_a(VA_DRAW_MM_EPILOGUE)

    # 8a-helper12. fn_rflog_get_idx(R1=vis_idx, R2=sort_mode, R3=log_count, R4=log_head) -> R1=ring_idx (0..127)
    # sort_mode==0 (Recent): (log_head - 1 - vis_idx) & 127
    # sort_mode==1 (Top Hits): deterministic (vis_idx)-th highest ((hit_count << 16) | idx), 0 extra RAM!
    a.align(4)
    a.label("fn_rflog_get_idx")
    a.cmp_imm(0, 2)
    a.bne_b("rgi_top")
    a.sub_imm(1, 4)
    a.sub_reg(1, 4)
    a.and_imm(127, 4)
    a.mov_l_reg(4, 1)
    a.rts()
    a.label("rgi_top")
    a.pushm(6, 10)
    a.mov_l_reg(1, 6)                     # R6 = remaining steps (vis_idx)
    a.mov_l_reg(3, 7)                     # R7 = log_count
    a.mov_l_imm(0xFFFFFFFF, 8)            # R8 = prev_key ceiling
    a.label("rgi_outer")
    a.mov_l_imm(0, 9)                     # R9 = best_key
    a.mov_l_imm(0, 10)                    # R10 = best_idx
    a.mov_l_imm(0, 4)                     # R4 = i (0..log_count-1)
    a.mov_l_imm(MOD_RFLOG_BASE, 5)        # R5 = entry ptr
    a.label("rgi_inner")
    a.movu_w_ind(5, 14, 0x08)             # hit_count (u16)
    a.shll_imm(8, 14)
    a.shll_imm(8, 14)                     # hit_count << 16
    a.add_reg(4, 14)                      # key = (hit_count << 16) | i (strictly unique!)
    a.cmp_reg(8, 14)                      # key < prev_key?
    a.bgeu_b("rgi_next_i")
    a.cmp_reg(9, 14)                      # key >= best_key?
    a.bltu_b("rgi_next_i")
    a.mov_l_reg(14, 9)
    a.mov_l_reg(4, 10)
    a.label("rgi_next_i")
    a.add_simm8(32, 5, 5)
    a.add_imm(1, 4)
    a.cmp_reg(7, 4)
    a.bltu_b("rgi_inner")
    a.mov_l_reg(9, 8)                     # prev_key = best_key
    a.cmp_imm(0, 6)
    a.beq_b("rgi_done")
    a.sub_imm(1, 6)
    a.bra_b("rgi_outer")
    a.label("rgi_done")
    a.mov_l_reg(10, 1)
    a.rtsd(0x14, 6, 10)

    # 8a-helper13. fn_draw_rflog_page(): UX-04 Discovery / Recent Activity Viewer (sub_page == 8)
    a.align(4)
    a.label("fn_draw_rflog_page")
    a.mov_l_imm(b6_meta_va, 11)
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 9)
    a.and_imm(1, 9)                       # R9 = theme
    a.mov_l_imm(VA_RAM_LANG, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)                      # R10 = lang
    # Clear screen
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(280, 4)
    a.mov_l_imm(RGB565_LIST_BG_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("drl_bg_ok")
    a.mov_l_imm(RGB565_LIST_BG_NIGHT, 5)
    a.label("drl_bg_ok")
    a.bsr_a("fn_fill_fb_rect")
    # Header bar ("RF Discovery" / "RF Лог" + "REC"/"TOP" + count)
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(35, 4)
    a.mov_l_imm(RGB565_LIST_HDR_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("drl_hdr_ok")
    a.mov_l_imm(RGB565_LIST_HDR_NIGHT, 5)
    a.label("drl_hdr_ok")
    a.bsr_a("fn_fill_fb_rect")
    a.add_simm8(10, 10, 1)                # mod_hdr_strs[10/11]
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x04)
    a.add_reg(14, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x28)
    a.bsr_a("fn_draw_str_entry")
    # Header right badge: localized "NEW"/"TOP" (EN) or "НОВ"/"ТОП" (RU) — never ambiguous "REC"!
    # rflog_misc_strs[10 + lang*2 + sort]
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 1, MOD_OFF_LOG_SORT)
    a.and_imm(1, 1)
    a.mov_l_reg(10, 15)
    a.shll_imm(1, 15)
    a.add_reg(15, 1)
    a.add_simm8(10, 1, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 15, 0x18)             # rflog_misc_strs_va
    a.add_reg(15, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_imm(list_meta_va, 15)
    a.mov_l_ind(15, 3, 0x2C)              # rect_hdr_cnt_va
    a.bsr_a("fn_draw_str_entry")

    # Check empty state (log_count == 0)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_w_ind(14, 6, MOD_OFF_LOG_COUNT)  # R6 = log_count
    a.cmp_imm(0, 6)
    a.bne_b("drl_has_rows")
    a.mov_l_reg(10, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 15, 0x18)             # rflog_misc_strs[0/1]
    a.add_reg(15, 1)
    a.mov_l_imm(10, 2)
    a.mov_l_ind(11, 3, 0x40)              # rect_rflog_empty1_va
    a.bsr_a("fn_draw_str_entry")
    a.add_simm8(2, 10, 1)                 # rflog_misc_strs[2/3]
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 15, 0x18)
    a.add_reg(15, 1)
    a.mov_l_imm(10, 2)
    a.mov_l_ind(11, 3, 0x44)              # rect_rflog_empty2_va
    a.bsr_a("fn_draw_str_entry")
    a.bra_a("drl_footer")

    # Draw up to 5 visible rows (Y = 42 + row * 40, height 39 px)
    a.label("drl_has_rows")
    a.movu_w_ind(14, 7, MOD_OFF_LOG_TOP)  # R7 = log_top
    a.mov_l_imm(0, 8)                     # R8 = vis row 0..4
    a.label("drl_row_loop")
    a.mov_l_reg(7, 12)
    a.add_reg(8, 12)                      # R12 = vis_idx = log_top + row
    a.cmp_reg(6, 12)                      # vis_idx < log_count?
    a.bltu_b("drl_row_valid")
    a.bra_a("drl_footer")
    a.label("drl_row_valid")
    a.mov_l_reg(8, 13)
    a.mul_imm(40, 13)
    a.add_simm8(42, 13, 13)               # R13 = ry = 42 + row*40
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_w_ind(14, 15, MOD_OFF_LOG_SEL)
    a.cmp_reg(15, 12)
    a.bne_b("drl_row_norm")
    a.mov_l_imm(4, 1)
    a.mov_l_reg(13, 2)
    a.mov_l_imm(312, 3)
    a.mov_l_imm(38, 4)
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("drl_scol")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.label("drl_scol")
    a.bsr_a("fn_fill_fb_rect")
    a.bra_b("drl_fmt_row")
    a.label("drl_row_norm")
    a.mov_l_imm(4, 1)
    a.add_simm8(38, 13, 2)
    a.mov_l_imm(312, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("drl_dcol")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("drl_dcol")
    a.bsr_a("fn_fill_fb_rect")

    a.label("drl_fmt_row")
    # Lookup ring entry pointer -> R5
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_l_reg(12, 1)
    a.movu_b_ind(14, 2, MOD_OFF_LOG_SORT)
    a.mov_l_reg(6, 3)
    a.movu_w_ind(14, 4, MOD_OFF_LOG_HEAD)
    a.bsr_a("fn_rflog_get_idx")
    a.shll_imm(5, 1)                      # ring_idx * 32
    a.mov_l_imm(MOD_RFLOG_BASE, 5)
    a.add_reg(1, 5)                       # R5 = &ring[ring_idx]
    # Format 29-char row onto stack: "145.500 A FM MR S09 x005 012s"
    a.add_simm8(-0x34, 0, 0)              # [0x00..0x0F]=draw_text args, [0x10..0x30]=29-char buf + pad
    a.mov_l_store(5, 0, 0x30)             # save entry ptr across VA_FMT_FREQ_HZ!
    a.mov_l_imm(0x20202020, 14)
    for off_sp in range(0x10, 0x30, 4):
        a.mov_l_store(14, 0, off_sp)
    a.mov_l_ind(5, 1, 0x00)               # freq_hz
    a.add_simm8(0x10, 0, 2)
    a.bsr_a("fn_fmt_freq_ascii")          # converts raw 0..9 -> ASCII '0'..'9' ("145.50000" / " 88.50000")!
    a.mov_l_imm(ord(" "), 14)
    a.mov_b_store(14, 0, 0x17)
    a.mov_b_store(14, 0, 0x18)
    a.mov_l_ind(0, 5, 0x30)               # restore R5 = entry ptr
    a.movu_b_ind(5, 4, 0x0B)              # R4 = flags
    # Band 'A'/'B' at 0x18
    a.mov_l_imm(ord("A"), 14)
    a.mov_l_reg(4, 15)
    a.and_imm(1, 15)
    a.cmp_imm(0, 15)
    a.beq_b("drl_ba")
    a.mov_l_imm(ord("B"), 14)
    a.label("drl_ba")
    a.mov_b_store(14, 0, 0x18)
    # Mode 2 chars at 0x1A..0x1B ("FM"/"FN"/"AM"/"AN"/"DV")
    a.mov_l_reg(4, 15)
    a.shlr_imm(4, 15)
    a.mov_l_imm(ord("F"), 14)
    a.mov_l_imm(ord("M"), 1)
    a.cmp_imm(0, 15)
    a.beq_b("drl_m_st")
    a.cmp_imm(1, 15)
    a.bne_b("drl_m_am")
    a.mov_l_imm(ord("N"), 1)
    a.bra_b("drl_m_st")
    a.label("drl_m_am")
    a.cmp_imm(2, 15)
    a.bne_b("drl_m_an")
    a.mov_l_imm(ord("A"), 14)
    a.bra_b("drl_m_st")
    a.label("drl_m_an")
    a.cmp_imm(3, 15)
    a.bne_b("drl_m_dv")
    a.mov_l_imm(ord("A"), 14)
    a.mov_l_imm(ord("N"), 1)
    a.bra_b("drl_m_st")
    a.label("drl_m_dv")
    a.mov_l_imm(ord("D"), 14)
    a.mov_l_imm(ord("V"), 1)
    a.label("drl_m_st")
    a.mov_b_store(14, 0, 0x1A)
    a.mov_b_store(1, 0, 0x1B)
    # Known/Unknown tag at 0x1D..0x1E using EXACT verified 0xFFE98693 enum: 0=DR, 1=VFO("??"), 2=MR, 3=CL, 4=WX!
    a.mov_l_reg(4, 15)
    a.shlr_imm(1, 15)
    a.and_imm(7, 15)
    a.mov_l_imm(ord("?"), 14)
    a.mov_l_imm(ord("?"), 1)
    a.cmp_imm(2, 15)                      # 2 == MR (known memory channel)
    a.bne_b("drl_op_dr")
    a.mov_l_imm(ord("M"), 14)
    a.mov_l_imm(ord("R"), 1)
    a.bra_b("drl_op_st")
    a.label("drl_op_dr")
    a.cmp_imm(0, 15)                      # 0 == DR (D-STAR repeater)
    a.bne_b("drl_op_cl")
    a.mov_l_imm(ord("D"), 14)
    a.mov_l_imm(ord("R"), 1)
    a.bra_b("drl_op_st")
    a.label("drl_op_cl")
    a.cmp_imm(3, 15)                      # 3 == CALL
    a.bne_b("drl_op_wx")
    a.mov_l_imm(ord("C"), 14)
    a.mov_l_imm(ord("L"), 1)
    a.bra_b("drl_op_st")
    a.label("drl_op_wx")
    a.cmp_imm(4, 15)                      # 4 == WX
    a.bne_b("drl_op_st")
    a.mov_l_imm(ord("W"), 14)
    a.mov_l_imm(ord("X"), 1)
    a.label("drl_op_st")
    a.mov_b_store(14, 0, 0x1D)
    a.mov_b_store(1, 0, 0x1E)
    # Peak S-meter "S09" at 0x20..0x22
    a.mov_l_imm(ord("S"), 14)
    a.mov_b_store(14, 0, 0x20)
    a.movu_b_ind(5, 1, 0x0A)
    a.mov_l_reg(1, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 1)
    a.add_simm8(0x30, 14, 14)
    a.mov_b_store(14, 0, 0x21)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(1, 0, 0x22)
    # Hit count "x005" at 0x24..0x27
    a.mov_l_imm(ord("x"), 14)
    a.mov_b_store(14, 0, 0x24)
    a.movu_w_ind(5, 1, 0x08)
    a.mov_l_reg(1, 14)
    a.divu_imm(100, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(100, 15)
    a.sub_reg(15, 1)
    a.add_simm8(0x30, 14, 14)
    a.mov_b_store(14, 0, 0x25)
    a.mov_l_reg(1, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 1)
    a.add_simm8(0x30, 14, 14)
    a.mov_b_store(14, 0, 0x26)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(1, 0, 0x27)
    # Duration "012s" (duration_ticks >> 2, capped 999) at 0x29..0x2C
    a.movu_w_ind(5, 1, 0x06)
    a.shlr_imm(2, 1)
    a.cmp_imm(999, 1)
    a.bleu_b("drl_dur_ok")
    a.mov_l_imm(999, 1)
    a.label("drl_dur_ok")
    a.mov_l_reg(1, 14)
    a.divu_imm(100, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(100, 15)
    a.sub_reg(15, 1)
    a.add_simm8(0x30, 14, 14)
    a.mov_b_store(14, 0, 0x29)
    a.mov_l_reg(1, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 1)
    a.add_simm8(0x30, 14, 14)
    a.mov_b_store(14, 0, 0x2A)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(1, 0, 0x2B)
    a.mov_l_imm(ord("s"), 14)
    a.mov_b_store(14, 0, 0x2C)
    # Draw 29-char row in Font 2 using Ramp 12 (selected) or Ramp 10 (normal)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_w_ind(14, 15, MOD_OFF_LOG_SEL)
    a.mov_l_imm(10, 14)
    a.cmp_reg(15, 12)
    a.bne_b("drl_ramp_ok")
    a.mov_l_imm(12, 14)
    a.label("drl_ramp_ok")
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_reg(8, 14)
    a.shll_imm(3, 14)
    a.mov_l_ind(11, 15, 0x3C)             # rflog_row_rects_va
    a.add_reg(15, 14)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(29, 2)
    a.mov_l_imm(2, 3)                     # Font 2
    a.bsr_a(VA_DRAW_TEXT)
    a.add_simm8(0x34, 0, 0)
    a.add_imm(1, 8)
    a.cmp_imm(5, 8)
    a.bltu_b("drl_row_tramp")
    a.bra_b("drl_footer")
    a.label("drl_row_tramp")
    a.bra_a("drl_row_loop")

    # Footer: shows 2-step CLEAR warning when MOD_OFF_LOG_CLR_ARM == 1, else standard shortcut hint
    a.label("drl_footer")
    a.mov_l_imm(0, 1)
    a.mov_l_imm(252, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("drl_fdiv")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("drl_fdiv")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_LOG_CLR_ARM)
    a.add_simm8(4, 10, 1)                 # rflog_misc_strs[4/5] normal hint
    a.cmp_imm(0, 15)
    a.beq_b("drl_ftr_ok")
    a.add_simm8(6, 10, 1)                 # rflog_misc_strs[6/7] 2-step Clear confirmation!
    a.label("drl_ftr_ok")
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x18)
    a.add_reg(14, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x30)
    a.bsr_a("fn_draw_str_entry")
    a.mov_l_imm(rect_full_va, 1)
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.bra_a(VA_DRAW_MM_EPILOGUE)

    # 8a. fn_draw_stub_check: Renders Scrollable Main Menu List, 9-item ID52Mod List, or Sub-Pages 1..8!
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
    a.mov_w_store(15, 14, MOD_OFF_SCAN_SIG)
    a.mov_w_store(15, 14, MOD_OFF_SCAN_SIG2)
    a.mov_l_imm(0xFF, 15)
    a.mov_b_store(15, 14, MOD_OFF_SCAN_ACT_SIG)
    # All Beta 6.5 screens are 100% procedural native Font 3 (zero static full-screen page RLEs!):
    # 0=ID52Mod Settings, 1..4/9=Module Pages, 5=Profiles, 6=About, 7=UX-01 Scan Screen, 8=UX-04 RF Discovery
    a.cmp_imm(0, 12)
    a.bne_b("dsp_chk5")
    a.bra_a("fn_draw_ess_list")
    a.label("dsp_chk5")
    a.cmp_imm(5, 12)
    a.bne_b("dsp_chk6")
    a.bra_a("fn_draw_profiles_page")
    a.label("dsp_chk6")
    a.cmp_imm(6, 12)
    a.bne_b("dsp_chk7")
    a.bra_a("fn_draw_about_page")
    a.label("dsp_chk7")
    a.cmp_imm(7, 12)
    a.bne_b("dsp_chk8")
    a.bra_a("fn_draw_scan_screen")
    a.label("dsp_chk8")
    a.cmp_imm(8, 12)
    a.bne_b("dsp_chk10")
    a.bra_a("fn_draw_rflog_page")
    a.label("dsp_chk10")
    a.cmp_imm(SUB_PAGE_CHANNEL_BROWSER, 12)
    a.bne_b("dsp_chk11")
    a.bra_a("fn_draw_channel_browser")
    a.label("dsp_chk11")
    a.cmp_imm(SUB_PAGE_FREQ_EDITOR, 12)
    a.bne_b("dsp_chk12")
    a.bra_a("fn_draw_freq_editor")
    a.label("dsp_chk12")
    a.cmp_imm(SUB_PAGE_TONE_SQL, 12)
    a.bne_b("dsp_chk13")
    a.bra_a("fn_draw_tone_panel")
    a.label("dsp_chk13")
    a.cmp_imm(SUB_PAGE_FREQ_PACKS, 12)
    a.bne_b("dsp_chk14")
    a.bra_a("fn_draw_freq_packs")
    a.label("dsp_chk14")
    a.cmp_imm(SUB_PAGE_MONITOR, 12)
    a.bne_b("dsp_chk15")
    a.bra_a("fn_draw_monitor")
    a.label("dsp_chk15")
    a.cmp_imm(SUB_PAGE_RX_DIAG, 12)
    a.bne_b("dsp_mod_proc")
    a.bra_a("fn_draw_rx_diag")

    a.label("dsp_mod_proc")
    a.bsr_a("fn_draw_mod_page")

    # Live telemetry update on Page 1 (Battery Pro), Page 2 (S-Meter Pro), and Page 7 (UX-01 Scan Screen)!
    a.label("draw_stub_live")
    a.cmp_imm(1, 12)
    a.beq_b("draw_live_batt")
    a.cmp_imm(7, 12)
    a.bne_b("draw_live_chk2")
    a.bsr_a("fn_draw_scan_live")
    a.bra_a(VA_DRAW_MM_EPILOGUE)
    a.label("draw_live_chk2")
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
    # NOTE: MOD_OFF_SCAN_TICK, physical VOL updates, and Scanner Pro polling are now driven cleanly by
    # Hook #45 (fn_phys_vol_hook) and Hook #46 (fn_ui_pump_tick) across ALL screens!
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

    # 8e0. Unified SC-02 RF Event Log Recorder & Codex PR #56 P2 RX-Hit Tracker!
    # fn_rflog_on_rx(R1=band 0|1, R2=is_active 0|1 from [R6]&0x06, R3=curr_seg 0..14)
    # Driven strictly by true per-VFO RX carrier/squelch-active state ([R6] & 0x06), NEVER segment flutter!
    # - 0 -> 1 carrier open: increments MOD_OFF_SM_RX_HITS (cap 999), logs/merges by freq_hz in 128x32B ring!
    # - 1 -> 1 carrier held: updates peak_smeter & increments duration_ticks (NEVER double-counts hits!)
    # - 1 -> 0 carrier drop: clears per-VFO active state & active ring index (0xFF)
    a.align(4)
    a.label("fn_rflog_on_rx")
    a.pushm(6, 11)
    a.mov_l_reg(1, 6)                     # R6 = band (0=A, 1=B)
    a.mov_l_reg(2, 7)                     # R7 = is_active (0|1)
    a.mov_l_reg(3, 8)                     # R8 = curr_seg (0..14)
    a.cmp_imm(14, 8)
    a.bleu_b("rfrx_seg_ok")
    a.mov_l_imm(14, 8)
    a.label("rfrx_seg_ok")
    a.mov_l_imm(MOD_RAM_BASE, 9)          # R9 = MOD_RAM_BASE
    # SC-02 Sweep-Exclusion Guard: never log internal Band/Memory Scope RSSI sweep probes as RX events!
    a.movu_b_ind(9, 14, MOD_OFF_SWEEP_LOCK)
    a.cmp_imm(0, 14)
    a.beq_b("rfrx_no_lock")
    a.mov_l_reg(14, 15)
    a.and_imm(0x04, 15)                   # bit2 = global scope sweep lock
    a.cmp_imm(0, 15)
    a.bne_b("rfrx_locked_ret")
    a.cmp_imm(0, 6)
    a.bne_b("rfrx_chk_lock_b")
    a.and_imm(0x01, 14)                   # bit0 = Band A sweep lock
    a.cmp_imm(0, 14)
    a.bne_b("rfrx_locked_ret")
    a.bra_b("rfrx_no_lock")
    a.label("rfrx_chk_lock_b")
    a.and_imm(0x02, 14)                   # bit1 = Band B sweep lock
    a.cmp_imm(0, 14)
    a.beq_b("rfrx_no_lock")
    a.label("rfrx_locked_ret")
    a.rtsd(0x18, 6, 11)
    a.label("rfrx_no_lock")
    # Also check real stock Band/Memory Scope sweep mode byte at 0x0003D738 + band (0x3BBD4 + 0x1B64)!
    # Verified 0xFFEB59A0 encoding: 0=off, 1=single-sweep active, 2=continuous-STOPPED, 3=continuous-ACTIVE.
    # Bit 0 (val & 1) == 1 iff sweep is ACTIVELY running; stopped scope (0 or 2) ALLOWS real RX logging!
    a.mov_l_imm(VA_SETTINGS_BASE + 0x1B64, 14)
    a.movu_b_indexed(6, 14, 15)
    a.and_imm(0x01, 15)
    a.cmp_imm(0, 15)
    a.bne_b("rfrx_locked_ret")
    # Read previous per-VFO active state (MOD_OFF_SM_A_ACT + band) -> R10
    a.mov_l_reg(9, 14)
    a.add_reg(6, 14)
    a.movu_b_ind(14, 10, MOD_OFF_SM_A_ACT)
    a.cmp_imm(0, 7)
    a.bne_b("rfrx_is_open")
    # Carrier INACTIVE (0): clear active flag & active ring index
    a.mov_b_store(7, 14, MOD_OFF_SM_A_ACT)
    a.mov_l_imm(0xFF, 15)
    a.mov_b_store(15, 14, MOD_OFF_ACT_A_IDX)
    a.rtsd(0x18, 6, 11)

    a.label("rfrx_is_open")
    a.cmp_imm(0, 10)
    a.beq_b("rfrx_rising")
    # Already active (1 -> 1): update active ring entry's peak_smeter & duration_ticks (no hit increment!)
    a.movu_b_ind(14, 11, MOD_OFF_ACT_A_IDX)
    a.cmp_imm(MOD_RFLOG_CAPACITY, 11)
    a.bgeu_b("rfrx_done")
    a.shll_imm(5, 11)
    a.mov_l_imm(MOD_RFLOG_BASE, 15)
    a.add_reg(11, 15)                     # R15 = &ring[act_idx]
    a.movu_b_ind(15, 14, 0x0A)            # peak_smeter
    a.cmp_reg(14, 8)                      # curr_seg > peak?
    a.bleu_b("rfrx_inc_dur")
    a.mov_b_store(8, 15, 0x0A)
    a.label("rfrx_inc_dur")
    a.movu_w_ind(15, 14, 0x06)            # duration_ticks
    a.cmp_imm(0x7FFF, 14)
    a.bgeu_b("rfrx_done")
    a.add_imm(1, 14)
    a.mov_w_store(14, 15, 0x06)
    a.label("rfrx_done")
    a.rtsd(0x18, 6, 11)

    # Rising edge (0 -> 1): carrier opened on VFO R6!
    # False-trigger suppression: ignore transients while actively stepping scan (is_scanning==1 && is_active_run==1)!
    a.label("rfrx_rising")
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_IS_SCANNING)
    a.cmp_imm(0, 1)
    a.beq_b("rfrx_step_ok")
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_IS_SCAN_ACTIVE_RUN)
    a.cmp_imm(0, 1)
    a.beq_b("rfrx_step_ok")
    a.rtsd(0x18, 6, 11)                   # actively stepping scan -> do NOT log retune transient!
    a.label("rfrx_step_ok")
    a.mov_l_reg(9, 14)
    a.add_reg(6, 14)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, MOD_OFF_SM_A_ACT)
    # Increment session RX Hits (cap 999)
    a.movu_w_ind(9, 15, MOD_OFF_SM_RX_HITS)
    a.cmp_imm(999, 15)
    a.bgeu_b("rfrx_hits_ok")
    a.add_imm(1, 15)
    a.mov_w_store(15, 9, MOD_OFF_SM_RX_HITS)
    a.label("rfrx_hits_ok")
    # Query live frequency (Hz), modulation mode, and opmode from verified stock getters!
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_GET_BAND_FREQ)
    a.mov_l_reg(1, 10)                    # R10 = freq_hz
    a.cmp_imm(0, 10)
    a.beq_b("rfrx_done")                  # skip uninitialized 0 Hz
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_GET_BAND_MODE)
    a.and_imm(0x0F, 1)
    a.shll_imm(4, 1)
    a.mov_l_reg(1, 11)                    # R11 = (mod_mode << 4)
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_GET_BAND_OPMODE)
    a.and_imm(0x07, 1)
    a.shll_imm(1, 1)
    a.add_reg(1, 11)
    a.add_reg(6, 11)                      # R11 = packed flags: (mod_mode<<4) | (opmode<<1) | band
    # Search existing ring[0..log_count-1] for matching freq_hz (aggregate / deduplicate!)
    a.movu_w_ind(9, 3, MOD_OFF_LOG_COUNT) # R3 = log_count
    a.mov_l_imm(0, 4)                     # R4 = i
    a.mov_l_imm(MOD_RFLOG_BASE, 5)        # R5 = &ring[i]
    a.label("rfrx_find")
    a.cmp_reg(3, 4)
    a.bgeu_b("rfrx_alloc")
    a.mov_l_ind(5, 14, 0x00)
    a.cmp_reg(10, 14)
    a.beq_b("rfrx_merge")
    a.add_simm8(32, 5, 5)
    a.add_imm(1, 4)
    a.bra_b("rfrx_find")

    # Merge into existing slot R4 / ptr R5
    a.label("rfrx_merge")
    a.movu_w_ind(5, 14, 0x08)             # hit_count
    a.cmp_imm(999, 14)
    a.bgeu_b("rfrx_m_pk")
    a.add_imm(1, 14)
    a.mov_w_store(14, 5, 0x08)
    a.label("rfrx_m_pk")
    a.movu_b_ind(5, 14, 0x0A)
    a.cmp_reg(14, 8)
    a.bleu_b("rfrx_m_flg")
    a.mov_b_store(8, 5, 0x0A)
    a.label("rfrx_m_flg")
    a.mov_b_store(11, 5, 0x0B)
    a.mov_l_reg(9, 14)
    a.add_reg(6, 14)
    a.mov_b_store(4, 14, MOD_OFF_ACT_A_IDX)
    a.rtsd(0x18, 6, 11)

    # Allocate new circular slot at log_head (0..127)
    a.label("rfrx_alloc")
    a.movu_w_ind(9, 4, MOD_OFF_LOG_HEAD)  # R4 = new_idx (0..127)
    # Codex #2 fix: if either VFO's active slot points to evicted new_idx, invalidate it to 0xFF!
    a.mov_l_imm(0xFF, 15)
    a.movu_b_ind(9, 14, MOD_OFF_ACT_A_IDX)
    a.cmp_reg(4, 14)
    a.bne_b("rfrx_ev_b")
    a.mov_b_store(15, 9, MOD_OFF_ACT_A_IDX)
    a.label("rfrx_ev_b")
    a.movu_b_ind(9, 14, MOD_OFF_ACT_B_IDX)
    a.cmp_reg(4, 14)
    a.bne_b("rfrx_ev_ok")
    a.mov_b_store(15, 9, MOD_OFF_ACT_B_IDX)
    a.label("rfrx_ev_ok")
    a.mov_l_reg(4, 5)
    a.shll_imm(5, 5)
    a.mov_l_imm(MOD_RFLOG_BASE, 14)
    a.add_reg(14, 5)                      # R5 = &ring[new_idx]
    a.mov_l_store(10, 5, 0x00)            # freq_hz
    a.movu_w_ind(9, 14, MOD_OFF_SCAN_TICK)
    a.mov_w_store(14, 5, 0x04)            # first_tick
    a.mov_l_imm(1, 14)
    a.mov_w_store(14, 5, 0x06)            # duration_ticks = 1
    a.mov_w_store(14, 5, 0x08)            # hit_count = 1
    a.mov_b_store(8, 5, 0x0A)             # peak_smeter = curr_seg
    a.mov_b_store(11, 5, 0x0B)            # flags
    a.mov_l_imm(0, 14)
    for zoff in (0x0C, 0x10, 0x14, 0x18, 0x1C):
        a.mov_l_store(14, 5, zoff)
    # Store active idx, advance log_head = (head + 1) & 127, log_count = min(128, count + 1)
    a.mov_l_reg(9, 14)
    a.add_reg(6, 14)
    a.mov_b_store(4, 14, MOD_OFF_ACT_A_IDX)
    a.add_imm(1, 4)
    a.and_imm(127, 4)
    a.mov_w_store(4, 9, MOD_OFF_LOG_HEAD)
    a.cmp_imm(MOD_RFLOG_CAPACITY, 3)
    a.bgeu_b("rfrx_alloc_done")
    a.add_imm(1, 3)
    a.mov_w_store(3, 9, MOD_OFF_LOG_COUNT)
    a.label("rfrx_alloc_done")
    a.rtsd(0x18, 6, 11)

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
    # Unconditionally called on every S-meter cycle -> drives true [R6]&0x06 RX-hit & SC-02 RF Event Log!
    a.align(4)
    a.label("fn_smeter_pro_clear")
    a.bsr_a(VA_FILL_RECT_THEME)           # stock clear
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("sm_clr_ret")
    # Extract band (0=A if y0<140 else 1=B), is_active=([R6]&0x06 != 0), curr_seg=([R6]>>4 if active else 0)
    a.mov_l_imm(0, 1)
    a.movu_w_ind(7, 14, 2)
    a.cmp_imm(140, 14)
    a.bltu_b("sm_clr_band_ok")
    a.mov_l_imm(1, 1)
    a.label("sm_clr_band_ok")
    a.movu_b_ind(6, 15)                   # R15 = stock S-meter status byte [R6]
    a.mov_l_reg(15, 2)
    a.and_imm(0x06, 2)
    a.cmp_imm(0, 2)
    a.beq_b("sm_clr_inact")
    a.mov_l_imm(1, 2)                     # is_active = 1
    a.mov_l_reg(15, 3)
    a.shlr_imm(4, 3)
    a.and_imm(0x0F, 3)                    # curr_seg = 0..14
    a.bra_b("sm_clr_log")
    a.label("sm_clr_inact")
    a.mov_l_imm(0, 2)                     # is_active = 0
    a.mov_l_imm(0, 3)                     # curr_seg = 0
    a.label("sm_clr_log")
    a.bsr_a("fn_rflog_on_rx")
    # Now check S-Meter Pro Peak-Hold display enable
    a.mov_l_imm(MOD_RAM_BASE, 14)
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

    # 8b. fn_draw_tile11: render custom Main Menu Grid tiles 0x0B (Scanner), 0x0C (RF Log), 0x0D (ID52Mod)
    a.align(4)
    a.label("fn_draw_tile11")
    a.movu_b_reg(14, 15)
    a.cmp_imm(MOD_SCAN_ICON_ID, 15)
    a.bltu_b("tile11_stock")
    a.cmp_imm(MOD_ICON_ID, 15)
    a.bgtu_b("tile11_stock")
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
    a.movu_b_reg(14, 7)
    a.sub_imm(MOD_SCAN_ICON_ID, 7)        # tile_idx: 0=Scanner, 1=RF Log, 2=ID52Mod
    a.shll_imm(1, 7)                      # R7 = tile_idx * 2
    a.mov_l_ind(0, 2)
    a.cmp_reg(2, 10)
    a.sceq_l(9)
    a.mov_l_imm(VA_RAM_THEME_BANK, 15)
    a.movu_b_ind(15, 15)
    a.and_imm(1, 15)
    a.add_reg(15, 7)                      # R7 = tile_idx * 2 + theme (0..5)
    a.mov_l_ind(6, 8)
    a.shll_imm(3, 8)
    a.add_reg(13, 8)
    a.mov_l_reg(8, 1)
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.mov_l_reg(7, 14)
    a.shll_imm(1, 14)
    a.add_reg(9, 14)                      # tile_idx*4 + theme*2 + is_sel
    a.mov_l_imm(tile11_icons_va, 15)
    a.mov_l_indexed(14, 15, 1)            # R1 = 16-color Nibble-RLE4 icon sprite
    a.movu_w_ind(8, 2, 0)                 # R2 = x0 from rect[R8]
    a.movu_w_ind(8, 3, 2)                 # R3 = y0 from rect[R8]
    a.mov_l_imm(106, 4)                   # R4 = w = 106
    a.bsr_a("fn_rle4_blit_rect")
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
    a.add_reg(9, 14)                      # tile_idx*8 + theme*4 + lang*2 + is_sel
    a.mov_l_imm(tile11_labels_va, 15)
    a.mov_l_indexed(14, 15, 1)            # R1 = 16-color Nibble-RLE4 label sprite
    a.movu_w_ind(8, 2, 0)                 # R2 = x0
    a.movu_w_ind(8, 3, 2)                 # R3 = y0
    a.mov_l_imm(106, 4)                   # R4 = w = 106
    a.bsr_a("fn_rle4_blit_rect")
    a.bra_a(VA_DRAW_MM_TILE_NEXT)

    # 9a0. Helper: fn_rle4_blit_rect(R1=rle4_src, R2=x0, R3=y0, R4=w)
    # Decodes compact 16-color Nibble-RLE4 RGB565 sprites directly into a w-wide framebuffer rect!
    a.align(4)
    a.label("fn_rle4_blit_rect")
    a.pushm(6, 9)
    a.mov_l_reg(3, 6)
    a.mul_imm(10, 6)
    a.shll_imm(6, 6)
    a.shll_imm(1, 2)
    a.add_reg(2, 6)
    a.mov_l_imm(VA_FRAMEBUFFER, 14)
    a.add_reg(14, 6)
    a.mov_l_reg(4, 8)                     # R8 = w
    a.mov_l_reg(4, 7)                     # R7 = col_rem
    a.mov_l_imm(640, 9)
    a.mov_l_reg(4, 14)
    a.shll_imm(1, 14)
    a.sub_reg(14, 9)                      # R9 = row stride pad (640 - w*2)
    a.mov_l_reg(1, 3)                     # R3 = 16-entry RGB565BE palette base
    a.add_simm8(32, 1, 1)                 # R1 = nibble-RLE stream
    a.label("rle4r_next")
    a.movu_b_ind(1, 2)
    a.add_imm(1, 1)
    a.mov_l_reg(2, 5)
    a.and_imm(0x0F, 2)
    a.cmp_imm(0, 2)
    a.bne_b("rle4r_cnt_ok")
    a.movu_b_ind(1, 2)
    a.add_imm(1, 1)
    a.cmp_imm(0, 2)
    a.beq_b("rle4r_done")
    a.label("rle4r_cnt_ok")
    a.shlr_imm(4, 5)
    a.shll_imm(1, 5)
    a.add_reg(3, 5)
    a.movu_w_ind(5, 5)
    a.label("rle4r_fill")
    a.mov_w_store(5, 6)
    a.add_imm(2, 6)
    a.sub_imm(1, 7)
    a.bne_b("rle4r_col_ok")
    a.add_reg(9, 6)
    a.mov_l_reg(8, 7)
    a.label("rle4r_col_ok")
    a.sub_imm(1, 2)
    a.bne_b("rle4r_fill")
    a.bra_b("rle4r_next")
    a.label("rle4r_done")
    a.rtsd(0x10, 6, 9)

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
    a.bsr_a("fn_rle4_blit_rect")
    a.mov_l_ind(11, 15, 0x00)
    a.mov_l_indexed(9, 15, 1)
    a.mov_l_imm(62, 2)
    a.mov_l_imm(50, 3)
    a.mov_l_imm(196, 4)
    a.bsr_a("fn_rle4_blit_rect")
    a.mov_l_reg(9, 14)
    a.shll_imm(1, 14)
    a.mov_l_ind(11, 15, 0x2C)
    a.mov_l_indexed(14, 15, 1)
    a.mov_l_imm(26, 2)
    a.mov_l_imm(158, 3)
    a.mov_l_imm(12, 4)
    a.bsr_a("fn_rle4_blit_rect")
    a.mov_l_reg(9, 14)
    a.shll_imm(1, 14)
    a.add_imm(1, 14)
    a.mov_l_ind(11, 15, 0x2C)
    a.mov_l_indexed(14, 15, 1)
    a.mov_l_imm(282, 2)
    a.mov_l_imm(158, 3)
    a.mov_l_imm(12, 4)
    a.bsr_a("fn_rle4_blit_rect")
    a.bsr_a("fn_fm_draw_console_base")
    a.mov_l_reg(9, 14)
    a.shll_imm(1, 14)                     # theme * 2 -> FM badge (0=Day FM, 2=Night FM)
    a.mov_l_ind(11, 15, 0x30)             # fm_badges_va
    a.mov_l_indexed(14, 15, 1)
    a.mov_l_imm(244, 2)
    a.mov_l_imm(245, 3)
    a.mov_l_imm(56, 4)
    a.bsr_a("fn_rle4_blit_rect")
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
    a.bsr_a("fn_rle4_blit_rect")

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

    # 11. #61 Scan / Sub Band Mute Fix (PLUS 1.12/1.13 fix ported to 1.27 0xFFEFAC60, Safe Mode gated!)
    # Fixes stock 1.27 bug where 0xFFEFACAD overwrote R7 (MAIN) with R6 (SUB) before calling 0xFFE70D7B
    # AND adds PLUS 1.13's 0x3D[MAIN] & 0x04 hold/TX preserve check. Reuses stock MUTE/UNMUTE commit tails!
    a.align(4)
    a.label("fn_sub_mute_fix")
    a.pushm(6, 8)
    a.mov_l_reg(1, 6)                     # R6 = target_band
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.beq_b("smf_active")
    a.bra_a(VA_SUB_MUTE_STOCK_CONT)       # Safe Mode -> 100% stock 1.27
    a.label("smf_active")
    a.bsr_a(VA_GET_ACTIVE_BAND)
    a.movu_b_reg(1, 7)                    # R7 = MAIN (0 or 1)
    a.mov_l_imm(VA_RAM_SUBMUTE_STAT, 8)   # R8 = 0x0004F0B8
    a.movu_b_reg(6, 14)                   # R14 = target_band
    a.cmp_reg(7, 14)                      # target == MAIN? -> never mute MAIN!
    a.beq_b("smf_unmute")
    # Check hold/TX preserve bit: BTST #2, 0x3D[0x3F1F0 + MAIN * 0x78]
    a.mov_l_reg(7, 14)
    a.mul_imm(0x78, 14)
    a.mov_l_imm(VA_RAM_BAND_CTRL, 15)
    a.add_reg(15, 14)
    a.movu_b_ind(14, 15, 0x3D)
    a.and_imm(0x04, 15)
    a.cmp_imm(0, 15)
    a.beq_b("smf_chk_dw")
    a.rtsd(0x0C, 6, 8)                    # preserve current Sub Band Mute state!
    a.label("smf_chk_dw")
    a.bsr_a(VA_IS_DUALWATCH)
    a.cmp_imm(0, 1)
    a.beq_b("smf_unmute")
    a.mov_l_imm(VA_RAM_SUBMUTE_CFG, 14)   # 0x3BBD4 + 0x1AE3 (Sub Band Mute setting)
    a.movu_b_ind(14, 14)
    a.cmp_imm(1, 14)
    a.beq_b("smf_chk_sq")
    a.cmp_imm(3, 14)
    a.bne_b("smf_unmute")
    a.label("smf_chk_sq")
    # MAIN squelch open check: bit 4 of [0x4F0B8 + MAIN + 1]
    a.mov_l_reg(8, 14)
    a.add_reg(7, 14)
    a.movu_b_ind(14, 15, 1)
    a.and_imm(0x10, 15)
    a.cmp_imm(0, 15)
    a.beq_b("smf_unmute")
    # MAIN scanning OR Scope OFF check
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_IS_SCANNING)
    a.cmp_imm(0, 1)
    a.bne_b("smf_chk_step")
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_SUBMUTE_HELPER1)           # Band Scope active on MAIN?
    a.cmp_imm(0, 1)
    a.bne_b("smf_unmute")
    a.label("smf_chk_step")
    # THE FIX: evaluate is_actively_scanning_unpaused(MAIN), NOT SUB!
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_SUBMUTE_HELPER2)
    a.cmp_imm(0, 1)
    a.bne_b("smf_unmute")
    # Mute SUB target (R6): stock tail 0xFFEFACB9 expects R7 = target, R8 = 0x4F0B8
    a.movu_b_reg(6, 7)
    a.bra_a(VA_SUB_MUTE_MUTE_TAIL)
    a.label("smf_unmute")
    a.bra_a(VA_SUB_MUTE_UNMUTE_TAIL)

    # 12. #63a Digital Repeater Set ON (GW) (PLUS 1.10 extension ported to 1.27 0xFFEDD621, Safe Mode gated!)
    # When enabled (MOD_OFF_CFG_DSTAR_GW==1) and received RPT2[7] != 'G', forces RPT2[7] = 'G' (0x47)
    # on a stack copy before comparing/storing to 0x31F[R8] and committing via stock 0xFFEDD654!
    a.align(4)
    a.label("fn_dstar_ongw")
    a.cmp_imm(0x47, 1)                    # stock: RPT2[7] == 'G'?
    a.bne_b("dstar_not_g")
    a.bra_a(VA_DSTAR_ONGW_IS_G)
    a.label("dstar_not_g")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("dstar_skip")
    a.movu_b_ind(14, 15, MOD_OFF_CFG_DSTAR_GW)
    a.cmp_imm(0, 15)
    a.beq_b("dstar_skip")
    # Sanity guard: ignore empty/simplex RPT2 starting with 0x00 or ' '
    a.movu_b_ind(10, 15, 0)
    a.cmp_imm(0, 15)
    a.beq_b("dstar_skip")
    a.cmp_imm(0x20, 15)
    a.beq_b("dstar_skip")
    # Copy 8-byte RPT2 from [R10] to [SP..SP+7] and overwrite byte 7 with 'G' (0x47)
    a.add_simm8(-8, 0, 0)
    a.mov_l_ind(10, 14, 0)
    a.mov_l_store(14, 0, 0)
    a.mov_l_ind(10, 14, 4)
    a.mov_l_store(14, 0, 4)
    a.mov_l_imm(0x47, 14)
    a.mov_b_store(14, 0, 7)
    # Compare stack copy vs destination R8 + 0x31F (identical to stock 0xFFEDD626..0xFFEDD63E!)
    a.mov_l_imm(0x31F, 14)
    a.add_reg(14, 8)
    a.mov_l_reg(8, 1)
    a.mov_l_reg(0, 2)
    a.mov_l_imm(8, 3)
    a.bsr_a(VA_MEMCMP)
    a.cmp_imm(0, 1)
    a.beq_b("dstar_same")
    a.mov_l_ind(0, 14, 0)
    a.mov_l_store(14, 8, 0)
    a.mov_l_ind(0, 14, 4)
    a.mov_l_store(14, 8, 4)
    a.add_simm8(8, 0, 0)
    a.bra_a(VA_DSTAR_ONGW_COMMIT)
    a.label("dstar_same")
    a.add_simm8(8, 0, 0)
    a.label("dstar_skip")
    a.bra_a(VA_DSTAR_ONGW_SKIP)

    # 13. #63b Faster Share Picture RX Display (8 KiB FATFS zero-fill chunks, Safe Mode & setting gated!)
    # Shared helper: fn_rxpic_zerofill(R1=fh, R2=written_ptr, R3=total_bytes) -> R1=fatfs_err
    a.align(4)
    a.label("fn_rxpic_zerofill")
    a.pushm(6, 9)
    a.mov_l_reg(1, 6)                     # R6 = fh
    a.mov_l_reg(2, 7)                     # R7 = written_ptr
    a.mov_l_reg(3, 8)                     # R8 = remaining bytes
    a.mov_l_imm(zero_buf_8k_va, 9)        # R9 = 8 KiB zero buffer in .rodata
    a.mov_l_imm(0, 1)                     # default err = 0 (OK)
    a.label("rxp_loop")
    a.cmp_imm(0, 8)
    a.beq_b("rxp_done")
    a.mov_l_imm(0x2000, 3)                # 8,192 B chunk (16x stock 512 B!)
    a.cmp_reg(3, 8)                       # remaining >= 0x2000?
    a.bgeu_b("rxp_full")
    a.mov_l_reg(8, 3)                     # tail chunk = remaining
    a.mov_l_imm(0, 8)
    a.bra_b("rxp_call")
    a.label("rxp_full")
    a.sub_reg(3, 8)
    a.label("rxp_call")
    a.mov_l_reg(6, 1)
    a.mov_l_reg(9, 2)
    a.mov_l_reg(7, 4)
    a.bsr_a(VA_FATFS_WRITE)
    a.cmp_imm(0, 1)
    a.bne_b("rxp_done")
    a.bra_b("rxp_loop")
    a.label("rxp_done")
    a.rtsd(0x10, 6, 9)

    # Site 1 (0xFFF36E7B): RxHistNNN.dat creation (0x835 * 0x200 = 0x106A00 B; result in R11)
    a.align(4)
    a.label("fn_rxpic_zero1")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("rxp1_stock")
    a.movu_b_ind(14, 15, MOD_OFF_CFG_FAST_PIC)
    a.cmp_imm(0, 15)
    a.beq_b("rxp1_stock")
    a.mov_l_ind(0, 1, 0x2C)               # fh = 0x2C[SP]
    a.add_simm8(0x30, 0, 2)               # written_ptr = &0x30[SP]
    a.mov_l_imm(0x106A00, 3)              # 1,075,712 B (131 x 8 KiB + 0xA00)
    a.bsr_a("fn_rxpic_zerofill")
    a.mov_l_reg(1, 11)                    # 0xFFF36E9F checks R11
    a.bra_a(VA_RXPIC_ZERO1_DONE)
    a.label("rxp1_stock")
    a.mov_l_imm(0x835, 8)
    a.mov_l_imm(0x200, 9)
    a.bra_a(VA_RXPIC_ZERO1_STOCK)

    # Site 2 (0xFFF36F9F): THUM clear (0x12C * 0x200 = 0x25800 B; result in R1, R10=0xFFE07B4F)
    a.align(4)
    a.label("fn_rxpic_zero2")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("rxp2_stock")
    a.movu_b_ind(14, 15, MOD_OFF_CFG_FAST_PIC)
    a.cmp_imm(0, 15)
    a.beq_b("rxp2_stock")
    a.mov_l_ind(0, 1, 0x2C)
    a.add_simm8(0x30, 0, 2)
    a.mov_l_imm(0x25800, 3)               # 153,600 B (18 x 8 KiB + 0x1800)
    a.bsr_a("fn_rxpic_zerofill")
    a.mov_l_imm(VA_STOCK_ZERO_512, 10)    # 0xFFF36FC2 expects R10 = stock zero buffer for trailing 8 B!
    a.bra_a(VA_RXPIC_ZERO2_DONE)
    a.label("rxp2_stock")
    a.mov_l_imm(0x12C, 8)
    a.mov_l_imm(0x200, 9)
    a.bra_a(VA_RXPIC_ZERO2_STOCK)

    # Site 3 (0xFFF37084): LINR clear (0x708 * 0x200 = 0xE1000 B; result in R1, R10=0xFFE07B4F)
    a.align(4)
    a.label("fn_rxpic_zero3")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("rxp3_stock")
    a.movu_b_ind(14, 15, MOD_OFF_CFG_FAST_PIC)
    a.cmp_imm(0, 15)
    a.beq_b("rxp3_stock")
    a.mov_l_ind(0, 1, 0x2C)
    a.add_simm8(0x30, 0, 2)
    a.mov_l_imm(0xE1000, 3)               # 921,600 B (112 x 8 KiB + 0x1000)
    a.bsr_a("fn_rxpic_zerofill")
    a.mov_l_imm(VA_STOCK_ZERO_512, 10)    # 0xFFF370A7 expects R10 = stock zero buffer for trailing 8 B!
    a.bra_a(VA_RXPIC_ZERO3_DONE)
    a.label("rxp3_stock")
    a.mov_l_imm(0x708, 8)
    a.mov_l_imm(0x200, 9)
    a.bra_a(VA_RXPIC_ZERO3_STOCK)

    # 14. Beta 7 (#62): Unified Sweep Coordinator, MR/DR Memory Scope & Waterfall, and Scanner Productivity Tools
    emit_beta7_scope_and_coordinator(
        a,
        mod_ram_base=MOD_RAM_BASE,
        mod_off_safe_mode=MOD_OFF_SAFE_MODE,
        mod_off_sweep_lock=MOD_OFF_SWEEP_LOCK,
        va_settings_base=VA_SETTINGS_BASE,
        va_get_active_band=VA_GET_ACTIVE_BAND,
        va_get_band_freq=VA_GET_BAND_FREQ,
        va_get_band_opmode=VA_GET_BAND_OPMODE,
        va_get_band_mem_grp=VA_GET_BAND_MEM_GRP,
        va_get_band_mem_ch=VA_GET_BAND_MEM_CH,
        va_scope_sweep_mode=VA_SUBMUTE_HELPER1,
    )
    emit_beta7_productivity_pages(
        a,
        mod_ram_base=MOD_RAM_BASE,
        mod_off_stub_open=MOD_OFF_STUB_OPEN,
        mod_off_sub_page=MOD_OFF_SUB_PAGE,
        mod_off_opt_sel=MOD_OFF_OPT_SEL,
        mod_off_qm_launch=MOD_OFF_QM_LAUNCH,
        mod_off_direct_app=MOD_OFF_DIRECT_APP,
        mod_off_scan_hold=MOD_OFF_SCAN_HOLD,
        mod_off_scan_tick=MOD_OFF_SCAN_TICK,
        va_ram_theme_bank=VA_RAM_THEME_BANK,
        va_ram_lang=VA_RAM_LANG,
        va_draw_text=VA_DRAW_TEXT,
        va_dirty_rect_mark=VA_DIRTY_RECT_MARK,
        va_draw_mm_epilogue=VA_DRAW_MM_EPILOGUE,
        va_req_redraw=VA_REQ_REDRAW,
        va_get_active_band=VA_GET_ACTIVE_BAND,
        va_get_band_freq=VA_GET_BAND_FREQ,
        va_get_band_opmode=VA_GET_BAND_OPMODE,
        va_get_band_mem_grp=VA_GET_BAND_MEM_GRP,
        va_get_band_mem_ch=VA_GET_BAND_MEM_CH,
        va_switch_opmode=VA_SWITCH_OPMODE,
        va_is_squelch_open=VA_IS_SQUELCH_OPEN,
        va_set_mr_scan_type=VA_SET_MR_SCAN_TYPE,
        va_get_vfo_scan_type=VA_GET_VFO_SCAN_TYPE,
        va_is_scanning=VA_IS_SCANNING,
        va_is_scan_active_run=VA_IS_SCAN_ACTIVE_RUN,
        va_mm_nav_stock=VA_MM_NAV_HOOK,
        mod_off_safe_mode=MOD_OFF_SAFE_MODE,
        mod_off_sm_a_curr=MOD_OFF_SM_A_CURR,
        mod_off_sm_b_curr=MOD_OFF_SM_B_CURR,
        list_meta_va=list_meta_va,
        b7_meta_va=b7_meta_va,
        rect_full_va=rect_full_va,
    )
    emit_beta7_packs_code(
        a,
        mod_ram_base=MOD_RAM_BASE,
        mod_off_safe_mode=MOD_OFF_SAFE_MODE,
        mod_off_sub_page=MOD_OFF_SUB_PAGE,
        mod_off_direct_app=MOD_OFF_DIRECT_APP,
        va_ram_mw_staging=VA_RAM_MW_STAGING,
        va_get_active_band=VA_GET_ACTIVE_BAND,
        va_get_band_freq=VA_GET_BAND_FREQ,
        va_get_band_opmode=VA_GET_BAND_OPMODE,
        va_get_band_mod=VA_GET_BAND_MODE,
        va_switch_opmode=VA_SWITCH_OPMODE,
        va_is_squelch_open=VA_IS_SQUELCH_OPEN,
        va_ram_smeter_a=VA_RAM_LIVE_SMETER_BASE,
        va_req_redraw=VA_REQ_REDRAW,
        va_ram_theme_bank=VA_RAM_THEME_BANK,
        va_ram_lang=VA_RAM_LANG,
        va_draw_text=VA_DRAW_TEXT,
        va_fmt_freq_hz=VA_FMT_FREQ_HZ,
        va_draw_freq_digits=VA_DRAW_FREQ_DIGITS,
        va_str_mhz=VA_STR_MHZ,
        va_dirty_rect_mark=VA_DIRTY_RECT_MARK,
        va_draw_mm_epilogue=VA_DRAW_MM_EPILOGUE,
        rect_full_va=rect_full_va,
        list_meta_va=list_meta_va,
        b6_meta_va=b6_meta_va,
        pk_meta_va=pk_meta_va,
    )
    emit_beta8_monitor_and_diag_code(
        a,
        mod_ram_base=MOD_RAM_BASE,
        mod_rflog_base=MOD_RFLOG_BASE,
        mod_off_sub_page=MOD_OFF_SUB_PAGE,
        mod_off_sm_a_cur=MOD_OFF_SM_A_CURR,
        mod_off_sm_a_peak=MOD_OFF_SM_A_PEAK,
        mod_off_sm_a_rx_hits=MOD_OFF_SM_RX_HITS,
        mod_off_sm_b_cur=MOD_OFF_SM_B_CURR,
        mod_off_sm_b_peak=MOD_OFF_SM_B_PEAK,
        mod_off_sm_b_rx_hits=MOD_OFF_SM_RX_HITS,
        mod_off_scan_hold=MOD_OFF_SCAN_HOLD,
        mod_off_rflog_head=MOD_OFF_LOG_HEAD,
        mod_off_rflog_count=MOD_OFF_LOG_COUNT,
        mod_off_sweep_lock=MOD_OFF_SWEEP_LOCK,
        mod_off_bat_last_dv=MOD_OFF_BATT_DV,
        va_get_active_band=VA_GET_ACTIVE_BAND,
        va_get_band_freq=VA_GET_BAND_FREQ,
        va_get_band_opmode=VA_GET_BAND_OPMODE,
        va_get_band_mod=VA_GET_BAND_MODE,
        va_is_squelch_open=VA_IS_SQUELCH_OPEN,
        va_is_scanning=VA_IS_SCANNING,
        va_get_raw_bat_adc=VA_GET_BATT_ADC,
        va_adc_to_decivolt=VA_ADC_TO_DV,
        va_ram_smeter_a=VA_RAM_LIVE_SMETER_BASE,
        va_ram_scope_sweep_mode=0x0003D738,
        va_ram_gps_select=VA_RAM_GPS_SELECT,
        va_ram_theme_bank=VA_RAM_THEME_BANK,
        va_ram_lang=VA_RAM_LANG,
        va_draw_text=VA_DRAW_TEXT,
        va_dirty_rect_mark=VA_DIRTY_RECT_MARK,
        va_draw_mm_epilogue=VA_DRAW_MM_EPILOGUE,
        rect_full_va=rect_full_va,
        list_meta_va=list_meta_va,
        b8_meta_va=b8_meta_va,
    )

    return a.finish()


def build_beta4_native_overlay(
    orig_c1: bytes,
    ui_patched_c1: bytes,
    font_path: Path,
    *,
    release: str,
    beta_label: str = "beta 5",
    preload_packs_mr: bool = False,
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
    mm_list_rles, ess_list_rles, _, _ = render_list_icons_beta5(rle4_encode_rgb565)
    fm_radio_rles, fm_pill_rles, fm_dial_rles, fm_arrow_rles, fm_badge_rles, fm_previews = (
        render_fm_radio_beta5_assets(font_path, rle4_encode_rgb565)
    )

    # 3. Lay out .rodata + RLE assets at fixed offsets inside 0x1A4000..0x1EFFFF
    # (.text occupies 0x1A0000..0x1A3FFF, 16 KiB slot; reclaimed ~186 KiB leaves ~180+ KiB free!)
    ro_offset = NATIVE_FLASH_OFFSET + MOD_FLASH_TEXT_SLOT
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
    custom_mm_leaves = (
        (MOD_SCAN_LEAF_ID, MOD_SCAN_ICON_ID),
        (MOD_PACKS_LEAF_ID, MOD_PACKS_ICON_ID),
        (MOD_RFLOG_LEAF_ID, MOD_RFLOG_ICON_ID),
        (MOD_MON_LEAF_ID, MOD_MON_ICON_ID),
        (MOD_CH_LEAF_ID, MOD_CH_ICON_ID),
        (MOD_FREQ_LEAF_ID, MOD_FREQ_ICON_ID),
        (MOD_DIAG_LEAF_ID, MOD_DIAG_ICON_ID),
        (MOD_LEAF_ID, MOD_ICON_ID),
    )
    mm_children_va = _alloc(
        stock_10
        + b"".join(bytes([0x03, (lid >> 8) & 0xFF, lid & 0xFF]) for lid, _ in custom_mm_leaves)
    )
    icon_byte_vas = [_alloc(bytes([iid, 0x00, 0x00, 0x00])) for _, iid in custom_mm_leaves]
    icon11_ptr_va = _alloc(struct.pack(f">{len(icon_byte_vas)}I", *icon_byte_vas))
    nav_table_va = _alloc(NAV_TABLE_18)
    rect_full_va = _alloc(struct.pack(">4H", 0, 0, 319, 279))
    zero_buf_8k_va = _alloc(bytes(8192), align=4)  # 8 KiB zero buffer in .rodata for #63b Share Picture RX!

    # Extended Smart Quick Menu ID tables (UX-03) for QM[1] (VFO/MR: 34) and QM[2] (DR: 27):
    # Top 1: Quick Save (0x01FD); Bottom: Theme (0x01FE). Scanner & RF Log stay dedicated in Main Menu (11 & 12)!
    stock_qm1_ids = orig_c1[0x9532:0x9532 + 64]
    stock_qm2_ids = orig_c1[0x9572:0x9572 + 50]
    if orig_c1[0x1B931] != 0x1F or struct.unpack_from(">I", orig_c1, 0x1B968)[0] != 0xFFE09532:
        raise ValueError("Unexpected QM[1] header bytes at 0x1B931/0x1B968")
    if orig_c1[0x1B96D] != 0x18 or struct.unpack_from(">I", orig_c1, 0x1B9A4)[0] != 0xFFE09572:
        raise ValueError("Unexpected QM[2] header bytes at 0x1B96D/0x1B9A4")
    qm_top1 = struct.pack(">H", MOD_QM_SAVE_ID)
    qm_bot1 = struct.pack(">H", MOD_QM_THEME_ID)
    qm1_ext_ids_va = _alloc(qm_top1 + stock_qm1_ids + qm_bot1, align=4)
    qm2_ext_ids_va = _alloc(qm_top1 + stock_qm2_ids + qm_bot1, align=4)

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
    page_rles_va = _alloc(b"".join(struct.pack(">I", va) for va in page_rle_vas)) if page_rle_vas else _alloc(b"\x00\x00\x00\x00")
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
            "MENU  Scanner / RF Log",
            "QUICK  Save / Theme",
            f"ID52Mod 1.27 {beta_label}",
            "Safe Mode  SQL при старте",
            "MENU  Сканер / RF Лог",
            "QUICK  Память / Тема",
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

    # Beta 6 Scanner Pro Alpha (UX-01..UX-04) & Procedural Module Pages metadata (18 x u32 = 72 B)
    qm_b6_vas = [
        _alloc_ui_str(t, f"qm_b6[{i}]")[0]
        for i, t in enumerate((
            "<<Scan Screen>>",
            "<<Экран сканера>>",
            "<<RF Discovery>>",
            "<<RF Лог>>",
            "<<Quick Save Ch>>",
            "<<В память (MW)>>",
        ))
    ]
    qm_b6_ptrs_va = _alloc(b"".join(struct.pack(">I", va) for va in qm_b6_vas))
    mod_hdr_strs_va = _pack_str_table(
        [
            "Battery Pro", "Батарея Pro",
            "S-Meter Pro", "S-Метр Pro",
            "FM Radio Pro", "FM-радио Pro",
            "Scope & UI", "Спектр и UI",
            "Scanner Pro", "Сканер Pro",
            "RF Log", "RF Лог",
            "D-STAR & SD", "D-STAR и SD",
        ],
        "mod_hdr",
    )
    mod_sub_strs_va = _pack_str_table(
        [
            "Live Battery & Min/Max", "Заряд и Мин/Макс",
            "Peak Hold & RX Counter", "Пик S-метра и RX",
            "FM Mode=Retro / ON=Stock", "FM Mode=Ретро / ON=Сток",
            "Band Scope & DW Display", "Спектр и Dual-Watch",
            "D-STAR GW & Fast Pic RX", "Шлюз D-STAR и быстр. фото",
        ],
        "mod_sub",
    )
    mod_opt_strs_va = _pack_str_table(
        [
            # Page 1: Battery Pro (EN x3, RU x3)
            "Status Bar Volt", "Refresh Rate", "Reset Min/Max",
            "Вольтаж в шапке", "Частота обновл.", "Сброс Мин/Макс",
            # Page 2: S-Meter Pro (EN x3, RU x3)
            "Peak Hold Marker", "Peak Decay Time", "Reset VFO Peaks",
            "Удержание пика", "Затухание пика", "Сбросить пики",
            # Page 3: FM Radio Pro (EN x3, RU x3)
            "Retro FM Mode UI", "Dial Scale Range", " ",
            "Ретро FM Mode", "Шкала частот", " ",
            # Page 4: Scope & UI (EN x3, RU x3)
            "Daylight Waterfall", "Dual-Watch Pills", "Memory Scope MR/DR",
            "Светлый водопад", "Фон частот DW", "Спектр памяти",
            # Page 9 (page_idx=4): D-STAR & SD (EN x3, RU x3)
            "RPT2 Auto G (GW)", "Fast Share Pic RX", " ",
            "Авто G шлюз RPT2", "Быстрый RX фото", " ",
        ],
        "mod_opt",
    )
    scan_act_strs_va = _pack_str_table(
        [
            # EN (0..9): Start, Stop, Source, Hold, Resume, Temp Skip, Save Ch, RF Log, RX Tone, Voice Player
            "Start Scan", "Stop Scan", "Scan Source", "Hold Signal",
            "Resume Scan", "Temp Skip", "Save Ch (MW)", "RF Discovery",
            "RX Tone / SQL", "Voice Player",
            # RU (10..19)
            "Начать поиск", "Остановить", "Источник", "Удержать",
            "Продолжить", "Врем. пропуск", "В память (MW)", "RF Лог",
            "Тон / ШП (RX)", "Плеер записей",
        ],
        "scan_act",
    )
    scan_val_strs_va = _pack_str_table(["ENT", "MW >", "--", ">", "NO SD", "REC", "RX >"], "scan_val")
    scan_st_strs_va = _pack_str_table(
        [
            " ", " ",
            "SCAN +", "ПОИСК +",
            "RX", "ПРИЕМ",
            "HOLD", "ПАУЗА",
            "RX", "ПРИЕМ",
            "SCAN -", "ПОИСК -",
        ],
        "scan_st",
    )
    rflog_misc_strs_va = _pack_str_table(
        [
            "No RX signals yet", "Сигналов пока нет",
            "Scan or listen on VFO/MR", "Примите сигнал на VFO/MR",
            "[ENT] Save [R] Sort [L] Clr", "[ENT] Сохр [R] Вид [L] Сбр",
            "Press [LEFT] again to CLEAR", "[ВЛЕВО] еще раз для СБРОСА",
            " ", " ",  # Reserved to keep the RF Log sort indices stable.
            "NEW", "TOP",
            "НОВ", "ТОП",
        ],
        "rflog_misc",
    )
    mod_opt_rects_va = _alloc(
        struct.pack(">4H", 20, 136, 210, 157)
        + struct.pack(">4H", 20, 172, 210, 193)
        + struct.pack(">4H", 20, 208, 210, 229)
    )
    rect_hero_sub_va = _alloc(struct.pack(">4H", 16, 48, 214, 70))
    rect_scan_badge_va = _alloc(struct.pack(">4H", 198, 6, 310, 26))
    rect_scan_mode_va = _alloc(struct.pack(">4H", 14, 35, 306, 52))
    rect_scan_freq_va = _alloc(struct.pack(">4H", 14, 54, 214, 86))
    rect_scan_mhz_va = _alloc(struct.pack(">4H", 220, 60, 304, 86))
    rect_scan_stat_va = _alloc(struct.pack(">4H", 14, 88, 306, 105))
    scan_act_rects_va = _alloc(b"".join(struct.pack(">4H", 12, 126 + r * 25, 204, 126 + r * 25 + 20) for r in range(5)))
    scan_val_rects_va = _alloc(b"".join(struct.pack(">4H", 206, 126 + r * 25, 304, 126 + r * 25 + 20) for r in range(5)))
    rflog_row_rects_va = _alloc(b"".join(struct.pack(">4H", 10, 42 + r * 40 + 9, 306, 42 + r * 40 + 31) for r in range(5)))
    rect_rflog_empty1_va = _alloc(struct.pack(">4H", 24, 104, 296, 128))
    rect_rflog_empty2_va = _alloc(struct.pack(">4H", 24, 136, 296, 160))
    scan_hints_va = _pack_str_table(
        [
            "ENT Select  CLR Back", "ENT Выбор  CLR Назад",
            "< Link   > Source", "< Связи   > Источник",
            "< Clear skips", "< Снять пропуски",
            "DIAL Tune  > Input", "DIAL Шаг  > Ввод",
            "DIAL Dir.  ENT Stop", "DIAL Напр.  ENT Стоп",
            "DIAL locked  ENT Stop", "DIAL Блок  ENT Стоп",
            "DIAL Ch.  > List", "DIAL Канал  > Список",
        ],
        "scan_hint",
    )
    rect_scan_hint_va = _alloc(struct.pack(">4H", 10, 257, 246, 277))
    step_labels = ("5", "6.25", "8.33", "9", "10", "12.5", "15", "20",
                   "25", "30", "50", "100", "125", "200", "--", "--")
    scan_steps_va = _alloc(b"".join(f"TS  {step} kHz".encode().ljust(16) for step in step_labels))
    b6_meta_va = _alloc(
        struct.pack(
            ">23I",
            qm_b6_ptrs_va,
            mod_hdr_strs_va,
            mod_sub_strs_va,
            mod_opt_strs_va,
            scan_act_strs_va,
            scan_st_strs_va,
            rflog_misc_strs_va,
            mod_opt_rects_va,
            rect_hero_sub_va,
            rect_scan_badge_va,
            rect_scan_mode_va,
            rect_scan_freq_va,
            rect_scan_stat_va,
            scan_act_rects_va,
            scan_val_rects_va,
            rflog_row_rects_va,
            rect_rflog_empty1_va,
            rect_rflog_empty2_va,
            rect_scan_mhz_va,
            scan_val_strs_va,
            scan_hints_va,
            rect_scan_hint_va,
            scan_steps_va,
        )
    )

    # Beta 7 (#62) Scanner Pro productivity tools metadata (6 x u32 = 24 B)
    b7_hdr_strs_va = _pack_str_table(
        [
            "Channel Browser", "Каналы MR",
            "Freq Input", "Ввод частоты",
            "RX Tone / SQL", "Тон / ШП (RX)",
        ],
        "b7_hdr",
    )
    b7_misc_strs_va = _pack_str_table(
        [
            "ENT Tune   < > Group", "ENT Выбор   < > Группа",
            "Range OK - [ENT] Apply", "Диапазон OK - [ENT] Прим.",
            "OUT OF BAND RANGE!", "ВНЕ ДИАПАЗОНА!",
            "[ENT] Apply  [CLR] Cancel", "[ENT] Прим.  [CLR] Отмена",
            "CLR Back", "CLR Назад",
        ],
        "b7_misc",
    )
    fe_steps_va = _alloc(
        struct.pack(">7I", 100_000_000, 10_000_000, 1_000_000, 100_000, 10_000, 1_000, 100)
    )
    b7_row_rects_va = _alloc(b"".join(struct.pack(">4H", 10, 42 + r * 40 + 9, 308, 42 + r * 40 + 31) for r in range(5)))
    rect_fe_freq_va = _alloc(struct.pack(">4H", 44, 96, 296, 128))
    rect_fe_stat_va = _alloc(struct.pack(">4H", 24, 162, 296, 188))
    b7_meta_va = _alloc(
        struct.pack(
            ">6I",
            b7_hdr_strs_va,
            b7_misc_strs_va,
            fe_steps_va,
            b7_row_rects_va,
            rect_fe_freq_va,
            rect_fe_stat_va,
        )
    )
    # Beta 8.1 Frequency Packs (I52F v1 RU + RU-MOW + RU-MOS live RX + safe MR preload/import) & UX-10/UX-11 Monitor/Diagnostics
    pk_meta_va, freq_packs_info = pack_freq_packs_rodata(
        _alloc,
        _pack_str_table,
        preload_packs_mr=preload_packs_mr,
    )
    b8_meta_va = pack_beta8_rodata(_alloc, _pack_str_table)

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
        b6_meta_va=b6_meta_va,
        b7_meta_va=b7_meta_va,
        zero_buf_8k_va=zero_buf_8k_va,
        pk_meta_va=pk_meta_va,
        b8_meta_va=b8_meta_va,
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

    # Wire QM[1] (VFO/MR: 34 items, max=0x21) & QM[2] (DR: 27 items, max=0x1A) extended Smart Quick Menu arrays!
    # Safe Mode hides index 0 and last via fn_qm1_vis / fn_qm2_vis!
    raw_out[0x1B931] = 0x21
    struct.pack_into(">I", raw_out, 0x1B968, qm1_ext_ids_va)
    raw_out[0x1B96D] = 0x1A
    struct.pack_into(">I", raw_out, 0x1B9A4, qm2_ext_ids_va)

    # Hard safety invariant: boot block 0x1FE000..0x1FFFFF MUST remain untouched!
    if raw_out[0x1FE000:] != orig_c1[0x1FE000:]:
        raise RuntimeError("SAFETY VIOLATION: boot block modified by native overlay")

    # Dedicated Resource Budget computation & hard ceilings (Flash, SRAM, Stack, Redraw cost)
    flash_window_bytes = NATIVE_FLASH_LIMIT - NATIVE_FLASH_OFFSET  # 327,680 B (320 KiB)
    flash_text_slot_bytes = ro_offset - NATIVE_FLASH_OFFSET        # 16,384 B (16 KiB)
    flash_total_used_bytes = total_end - NATIVE_FLASH_OFFSET
    flash_free_bytes = NATIVE_FLASH_LIMIT - total_end
    flash_beta5_used_bytes = 0x1EF6F8 - NATIVE_FLASH_OFFSET        # 325,368 B (Beta 5 Final baseline)
    flash_reclaimed_vs_beta5 = flash_beta5_used_bytes - flash_total_used_bytes
    rflog_ring_bytes = MOD_RFLOG_CAPACITY * MOD_RFLOG_STRIDE       # 4,096 B
    sram_used_bytes = MOD_RAM_CTRL_SIZE + MOD_COORD_SIZE + rflog_ring_bytes + MOD_MEMSCOPE_SIZE  # 5,120 B
    sram_free_bytes = MOD_SRAM_FREE_WINDOW - sram_used_bytes       # 64,512 B (63.0 KiB > 60 KiB guard)
    if flash_free_bytes < 128 * 1024:
        raise ValueError(
            f"Resource budget violation: free native flash ({flash_free_bytes} B) dropped below 128 KiB guard"
        )
    if sram_free_bytes < 60 * 1024:
        raise ValueError(
            f"Resource budget violation: free static SRAM ({sram_free_bytes} B) dropped below 60 KiB guard"
        )

    resource_budget = {
        "flash": {
            "window_va": f"0x{NATIVE_FLASH_VA:08x}..0x{RX_FLASH_BASE + NATIVE_FLASH_LIMIT - 1:08x}",
            "window_bytes": flash_window_bytes,
            "boot_block_guard_bytes": 0x1FE000 - NATIVE_FLASH_LIMIT,
            "text_bytes": len(text_logical),
            "text_slot_bytes": flash_text_slot_bytes,
            "text_slot_free_bytes": flash_text_slot_bytes - len(text_logical),
            "rodata_bytes": len(ro),
            "tile11_rle_bytes": sum(len(b) for b in icon_rgb565) + sum(len(b) for b in label_rgb565),
            "list_icons_rle_bytes": sum(len(b) for b in mm_list_rles) + sum(len(b) for b in ess_list_rles),
            "fm_assets_rle_bytes": (
                sum(len(b) for b in fm_radio_rles)
                + sum(len(b) for b in fm_pill_rles)
                + sum(len(b) for b in fm_dial_rles)
                + sum(len(b) for b in fm_arrow_rles)
                + sum(len(b) for b in fm_badge_rles)
            ),
            "static_page_rle_bytes": sum(len(b) for b in page_rles),
            "rxpic_zero_buf_bytes": 8192,
            "total_used_bytes": flash_total_used_bytes,
            "free_bytes": flash_free_bytes,
            "reclaimed_vs_beta5_bytes": flash_reclaimed_vs_beta5,
        },
        "sram": {
            "window_va": f"0x{MOD_RAM_BASE:08x}..0x0006ffff",
            "window_bytes": MOD_SRAM_FREE_WINDOW,
            "control_block_va": f"0x{MOD_RAM_BASE:08x}..0x{MOD_RAM_BASE + MOD_RAM_CTRL_SIZE - 1:08x}",
            "control_block_bytes": MOD_RAM_CTRL_SIZE,
            "coordinator_va": f"0x{MOD_COORD_BASE:08x}..0x{MOD_COORD_BASE + MOD_COORD_SIZE - 1:08x}",
            "coordinator_bytes": MOD_COORD_SIZE,
            "rflog_ring_va": f"0x{MOD_RFLOG_BASE:08x}..0x{MOD_RFLOG_BASE + rflog_ring_bytes - 1:08x}",
            "rflog_ring_capacity": MOD_RFLOG_CAPACITY,
            "rflog_record_bytes": MOD_RFLOG_STRIDE,
            "rflog_ring_bytes": rflog_ring_bytes,
            "memscope_va": f"0x{MOD_MEMSCOPE_BASE:08x}..0x{MOD_MEMSCOPE_BASE + MOD_MEMSCOPE_SIZE - 1:08x}",
            "memscope_bytes": MOD_MEMSCOPE_SIZE,
            "heap_bytes": 0,
            "total_used_bytes": sram_used_bytes,
            "free_bytes": sram_free_bytes,
        },
        "stack_max_bytes_by_hook": {
            "fn_boot_init": 0,
            "fn_mm_right_key": 0,
            "fn_qm_exec": 8,
            "fn_smeter_pro_clear_with_rflog": 40,
            "fn_smeter_pro_draw": 32,
            "fn_battery_pro_status": 40,
            "fn_draw_mod_page": 48,
            "fn_draw_scan_live": 88,
            "fn_draw_scan_rows": 64,
            "fn_draw_rflog_page": 80,
            "fn_quick_save_channel": 16,
            "fn_sub_mute_fix": 12,
            "fn_dstar_ongw": 12,
            "fn_rxpic_zerofill": 16,
            "fn_scan_resume_timer_hook": 0,
            "fn_scan_pause_timer_hook": 0,
            "fn_scope_sweep_lock": 0,
            "fn_memscope_on_tune": 64,
            "fn_memscope_get_freq": 0,
            "fn_memscope_bin_valid": 0,
            "fn_memscope_get_mod": 4,
            "fn_mm_dial": 52,
            "fn_scope_edge_force": 0,
            "fn_phys_vol_hook": 16,
            "fn_ui_pump_tick": 16,
            "fn_b7_pack_validate": 36,
            "fn_b7_pack_tune_cur": 32,
            "fn_b7_pack_tick": 24,
            "fn_draw_freq_packs": 80,
            "fn_b8_live_tick": 16,
            "fn_draw_monitor": 80,
            "fn_draw_rx_diag": 72,
            "fn_b7_draw_vol_overlay": 52,
            "fn_draw_channel_browser": 80,
            "fn_draw_freq_editor": 64,
            "fn_draw_tone_panel": 72,
            "worst_case_native_frame_bytes": 88,
            "budget_ceiling_bytes": 128,
        },
        "frequency_packs": freq_packs_info,
        "redraw_cost": {
            "status_bar_idle_tick_px": 0,
            "status_bar_active_tick_px": 46 * 17,
            "smeter_idle_tick_px": 0,
            "smeter_peak_bar_max_px": 8 * 12,
            "scan_screen_idle_tick_px": 0,
            "scan_screen_live_delta_draw_text_calls": 4,
            "scan_screen_full_paint_px": 320 * 280,
            "rflog_page_full_paint_draw_text_calls": 8,
            "fm_radio_idle_tick_px": 0,
            "blocking_sd_io_during_rx": False,
        },
    }

    audit = {
        "schema": 2,
        "release": release,
        "safe_mode_key": "SQL (key_code 0x01 / 0x0004BE1E bit 0 at boot)",
        "ram_control_block": f"0x{MOD_RAM_BASE:08x}..0x{MOD_RAM_BASE + MOD_RAM_CTRL_SIZE - 1:08x}",
        "ram_rflog_ring": f"0x{MOD_RFLOG_BASE:08x}..0x{MOD_RFLOG_BASE + rflog_ring_bytes - 1:08x}",
        "flash_text_va": f"0x{NATIVE_FLASH_VA:08x}",
        "flash_text_size": len(text_logical),
        "flash_rodata_va": f"0x{ro_base_va:08x}",
        "flash_rodata_size": len(ro),
        "flash_total_end": f"0x{total_end:06x}",
        "flash_free_bytes": flash_free_bytes,
        "resource_budget": resource_budget,
        "stub_rle_sizes": [len(r) for r in hub_rles],
        "tile11_icon_rle_sizes": [len(r) for r in icon_rgb565],
        "tile11_label_rle_sizes": [len(r) for r in label_rgb565],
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
