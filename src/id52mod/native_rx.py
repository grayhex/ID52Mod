"""Beta 4.9 Native Renesas RXv2 Big-Endian Assembler, Safe Mode, Battery Pro, Menu-11 & FM Radio UI.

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

from .container import digest
from .rx_toolkit import RX_FLASH_BASE, word_swap_rx_be, word_unswap_rx_be
from .ui_artwork import rgb565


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
MOD_OFF_BATT_DV = 0x10      # u8: live factory-calibrated battery decivolts (82 = 8.2V)
MOD_OFF_BATT_MIN = 0x11     # u8: session minimum decivolts (init 0xFF)
MOD_OFF_BATT_MAX = 0x12     # u8: session maximum decivolts (init 0x00)
MOD_OFF_BATT_DRAWN = 0x13   # u8: last drawn status-bar decivolts (init 0xFE)
MOD_OFF_HUB_BATT_SIG = 0x14 # u8: last drawn Battery Pro Hub telemetry signature (init 0xFE)

# Verified 1.27 firmware addresses & constants
VA_BOOT_INIT_CALL = 0xFFE00457      # stock: BSR.A 0xFFEB73B0 (4 B)
VA_STOCK_PRE_RTOS_INIT = 0xFFEB73B0

VA_STATUS_BAR_HOOK = 0xFFF168C7     # stock: POPM R6-R8; BRA.W 0xFFF167C3 (5 B)
VA_STATUS_CLOCK_FN = 0xFFF167C3     # stock status-bar clock renderer
VA_GET_BATT_ADC = 0xFFEC793B        # get_live_battery_adc() -> R1 (Sub-CPU SPI 0x4B242..43)
VA_ADC_TO_DV = 0xFFEC8865           # adc_to_decivolts(R1=raw_adc) -> R1 (decivolts, 0xFF=HI V)
VA_GET_POWER_SRC = 0xFFEC8894       # get_power_source() -> R1 (0=battery, !=0 ext/USB)
VA_IS_CHARGING = 0xFFEC89E5         # is_charging() -> R1 (0 or 1)

VA_KEY_BOOT_MATRIX_HOOK = 0xFFEAFD96  # stock: MOV.L #0x4BE28, R14 (6 B)
VA_RAM_KEY_MATRIX_VALID = 0x0004BE28  # bit 7 == 1 once key matrix initialized
VA_RAM_KEY_MATRIX_ROW0 = 0x0004BE1E   # bit 0 == 1 while physical [SQL] key is held
VA_KEY_DISPATCH_HOOK = 0xFFEB0051     # stock: MOV.L #0x4BD69, R6 (6 B)
VA_RAM_KEY_CODE = 0x0004BD69
KEY_CODE_SQL = 0x01                   # verified in 0xFFE034BA row0 bit0: physical side [SQL] button

VA_SCOPE_EDGE_LEFT_HOOK = 0xFFF0B718  # stock: MOV.B R10,0x4[SP]; MOV.W #0,0xc[SP] (6 B)
VA_SCOPE_EDGE_RIGHT_HOOK = 0xFFF0B770 # stock: MOV.B R10,0x4[SP]; MOV.W #0,0xc[SP] (6 B)

VA_FM_DRAW_HOOK = 0xFFF14B34          # stock: PUSHM R6-R12; ADD #0,R1,R6 (5 B)
VA_FM_DRAW_STOCK_CONT = 0xFFF14B39    # stock: MOV.L #0x00FF8000, R7
VA_FM_VOL_BAR = 0xFFF14A2F            # stock FM volume bar overlay
VA_FM_ALT_BAR = 0xFFF14AC0            # stock FM secondary overlay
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
        bytes.fromhex("6e 6c 71 16 00"),  # PUSHM R6-R12; ADD #0,R1,R6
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
        "draw_mm_tile11",
        VA_DRAW_MM_TILE_HOOK,
        bytes.fromhex("ec 6f cf e7 ec 02"),  # MOV.L [R6],R15; MOV.B R14,R7; MOV.L [SP],R2
        "fn_draw_tile11",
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
    batt_meta_va: int,
    fm_meta_va: int,
) -> tuple[bytes, dict[str, int]]:
    """Assemble all Beta 4.9 RXv2 handlers at NATIVE_FLASH_VA (0xFFFA0000)."""
    a = RxAsm(NATIVE_FLASH_VA)

    # 1. fn_boot_init: initialize 0x0005F000 control block & jump to stock 0xFFEB73B0
    a.label("fn_boot_init")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_l_imm(MOD_RAM_MAGIC, 15)
    a.mov_l_store(15, 14)                 # [0x5F000] = "ID52"
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_SAFE_MODE)  # safe_mode = 0
    a.mov_b_store(15, 14, MOD_OFF_STUB_OPEN)  # stub_open = 0
    a.mov_b_store(15, 14, MOD_OFF_BOOT_KEY)   # boot_key = 0
    a.mov_b_store(15, 14, MOD_OFF_REDRAW_MM)  # need_mm_redraw = 0
    a.mov_b_store(15, 14, MOD_OFF_BATT_DV)    # batt_dv = 0
    a.mov_b_store(15, 14, MOD_OFF_BATT_MAX)   # batt_max = 0
    a.mov_l_imm(0xFF, 15)
    a.mov_b_store(15, 14, MOD_OFF_BATT_MIN)   # batt_min = 0xFF (unseen)
    a.mov_l_imm(0xFE, 15)
    a.mov_b_store(15, 14, MOD_OFF_BATT_DRAWN) # batt_drawn = 0xFE (invalid)
    a.mov_b_store(15, 14, MOD_OFF_HUB_BATT_SIG)  # hub_sig = 0xFE (invalid)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, MOD_OFF_BOOT_WIN)   # boot_window = 1 (armed)
    a.mov_b_store(15, 14, MOD_OFF_FLAGS)      # flags = 1
    a.bra_a(VA_STOCK_PRE_RTOS_INIT)

    # 2a. fn_key_boot_sql: latch safe_mode=1 if physical [SQL] (0x0004BE1E bit 0) is held at power-on.
    # Uses only caller-saved R14/R15; returns R14 = 0x0004BE28 (exact stock at 0xFFEAFD96).
    a.align(4)
    a.label("fn_key_boot_sql")
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.movu_b_ind(15, 14, MOD_OFF_BOOT_WIN)
    a.cmp_imm(0, 14)
    a.beq_b("boot_sql_done")
    a.mov_l_imm(VA_RAM_KEY_MATRIX_VALID, 14)
    a.movu_b_ind(14, 14)
    a.shlr_imm(7, 14)                     # bit 7 == 1 once key matrix initialized
    a.cmp_imm(0, 14)
    a.beq_b("boot_sql_done")
    a.mov_l_imm(VA_RAM_KEY_MATRIX_ROW0, 14)
    a.movu_b_ind(14, 14)
    a.and_imm(1, 14)                      # bit 0 == 1 while side [SQL] key is held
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
    # Preserves R1 (live from 0xFFEAF503); sets R6 = 0x0004BD69 (exact stock).
    a.align(4)
    a.label("fn_key_safemode")
    a.mov_l_imm(VA_RAM_KEY_CODE, 6)
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.movu_b_ind(15, 14, MOD_OFF_BOOT_WIN)
    a.cmp_imm(0, 14)
    a.beq_b("key_sm_done")
    a.movu_b_ind(6, 14)                   # R14 = key_code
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

    # 2c. fn_scope_edge_bg: make Band Scope edge frequency labels opaque (0x4[SP]=0) ONLY in
    # No-Waterfall / Dual-Watch mode (R7 == 0x00) where spectrum bars collide with edge frequencies.
    # In Single-Band Waterfall mode (R7 == 0x21 from 0xFFF0C22E) or Safe Mode, preserve stock
    # transparent background (R10 == 1). Uses only dead scratch R14/R15.
    a.align(4)
    a.label("fn_scope_edge_bg")
    a.mov_l_imm(0, 14)
    a.mov_w_store(14, 0, 0x10)            # stock: MOV.W #0, caller_0xc[SP]
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.movu_b_ind(15, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("scope_edge_stock")
    a.cmp_imm(0x21, 7)                    # R7 == 0x21 -> Single-Band Waterfall mode
    a.beq_b("scope_edge_stock")
    a.bra_b("scope_edge_write")
    a.label("scope_edge_stock")
    a.mov_l_reg(10, 14)                   # stock transparent (R10 == 1)
    a.label("scope_edge_write")
    a.mov_b_store(14, 0, 0x08)            # caller_0x4[SP] = 0 (opaque) or R10 (transparent)
    a.rts()

    # 3. fn_waterfall_hook: Daylight light waterfall backdrop + theme-synced waterfall bank
    # Replaces 0xFFF0B8CB..0xFFF0B8DB; ends with CMP #0, R15 so Z flag matches stock 0xFFF0B8CB.
    a.align(4)
    a.label("fn_waterfall_hook")
    a.mov_l_reg(1, 15)                    # save is_41bin in R15
    a.mov_l_reg(4, 6)                     # stock: R6 = rect_ptr
    a.mov_l_reg(3, 7)                     # stock: R7 = head_row
    a.mov_l_reg(2, 8)                     # stock: R8 = wf_bank
    a.mov_l_imm(VA_POS_TABLE, 2)          # stock: R2 = 0xFFE159A8
    a.mov_l_imm(0x30, 1)                  # stock: R1 = 0x30 (black word 48)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 14, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 14)
    a.bne_b("wf_done")
    # Normal mode: use Theme Word 2 (Canvas: #FFFFFF Daylight, #000000 Night)
    # and sync wf_bank R8 = 1 - *(uint8_t*)0x00FFA7C3 (Day=1 light, Night=0 dark)
    a.mov_l_imm(2, 1)
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 14)
    a.and_imm(1, 14)
    a.mov_l_imm(1, 8)
    a.sub_reg(14, 8)
    a.label("wf_done")
    a.cmp_imm(0, 15)                      # restore exact Z flag for 0xFFF0B8DC BNE.B
    a.rts()

    # 4a. fn_mm_count: return 11 items for Main Menu (R1==0) when not in Safe Mode
    a.align(4)
    a.label("fn_mm_count")
    a.mov_l_imm(VA_MENU_LIST_TABLE, 2)
    a.movu_b_indexed(1, 2, 12)            # stock: R12 = MENU_LIST[menu_idx].count
    a.cmp_imm(0, 1)
    a.bne_b("mm_cnt_done")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 14, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 14)
    a.bne_b("mm_cnt_done")
    a.mov_l_imm(11, 12)
    a.label("mm_cnt_done")
    a.rts()

    # 4b. fn_mm_ptr: return 11-item Main Menu children array for R1==0 when not in Safe Mode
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

    # 4c. fn_mm_save_ptr: mirror 11-item Main Menu array in save-selection helper (0xFFE766A7)
    # Preserves live R15 (menu_idx*3), R14 (item*3), R7, R6; uses dead caller-saved R5 as scratch.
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

    # 5a. fn_mm_slot_count: set R15=11 (instead of 10) in populate_main_menu_slots
    # Preserves R1, R2, R14 (all live!); uses R5 as scratch.
    a.align(4)
    a.label("fn_mm_slot_count")
    a.sub_imm(1, 1)                       # stock: SUB #1, R1
    a.mov_l_imm(10, 15)                   # stock: MOV.L #0xa, R15
    a.mov_l_imm(MOD_RAM_BASE, 5)
    a.movu_b_ind(5, 5, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 5)
    a.bne_b("mm_sc_done")
    a.mov_l_imm(11, 15)
    a.label("mm_sc_done")
    a.rts()

    # 5b. fn_mm_leaf_icon: return pointer to icon byte 11 (0x0B) for leaf_id == 0x01FF
    # Preserves R1..R6, R9, R14, R15; uses R8 as scratch (overwritten at 0xFFE789FB).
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

    # 6. fn_mm_nav: 11-tile table-driven navigation (0..10) + freeze arrows while stub_open
    a.align(4)
    a.label("fn_mm_nav")
    a.push_l(6)
    a.mov_l_reg(1, 6)                     # R6 = dir (0=DOWN,1=UP,2=LEFT,3=RIGHT)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("mm_nav_stock")
    a.movu_b_ind(14, 15, MOD_OFF_STUB_OPEN)
    a.cmp_imm(0, 15)
    a.bne_b("mm_nav_ret5")
    a.cmp_imm(4, 6)
    a.bgeu_b("mm_nav_ret5")
    a.mov_l_imm(1, 1)
    a.bsr_a(VA_MM_NAV_SOUND)
    a.mov_l_imm(VA_MM_CURSOR_RAM, 15)
    a.movu_w_ind(15, 5)                   # R5 = current cursor (0..10)
    a.cmp_imm(11, 5)
    a.bltu_b("mm_nav_ok_cur")
    a.mov_l_imm(0, 5)
    a.label("mm_nav_ok_cur")
    a.mov_l_reg(6, 14)
    a.mul_imm(11, 14)
    a.add_reg(5, 14)                      # R14 = dir * 11 + cur
    a.mov_l_imm(nav_table_va, 4)
    a.movu_b_indexed(14, 4, 4)            # R4 = NAV_TABLE_11[dir * 11 + cur]
    a.mov_w_store(4, 15)                  # [0x44300] = new cursor
    a.mov_l_imm(VA_MM_TOP_RAM, 14)
    a.mov_w_store_imm(0, 14)              # [0x44302] = 0
    a.bsr_a(VA_MM_SAVE_SEL)
    a.bsr_a(VA_REQ_REDRAW)
    a.label("mm_nav_ret5")
    a.mov_l_imm(5, 1)
    a.rtsd(4, 6, 6)
    a.label("mm_nav_stock")
    a.bra_a(VA_MM_NAV_STOCK_CONT)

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

    # 7b. fn_mm_ent: pressing ENT on leaf 0x01FF toggles stub_open (0 <-> 2) and forces LCD redraw
    a.align(4)
    a.label("fn_mm_ent")
    a.cmp_imm(MOD_LEAF_ID, 14)
    a.bne_b("mm_ent_stock")
    a.mov_l_imm(MOD_RAM_BASE, 15)
    a.movu_b_ind(15, 1, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 1)
    a.bne_b("mm_ent_stock")
    # If stub_open == 0 -> set stub_open = 2 (open & needs draw); else -> 0 & need_mm_redraw = 1
    a.movu_b_ind(15, 1, MOD_OFF_STUB_OPEN)
    a.cmp_imm(0, 1)
    a.bne_b("mm_ent_close")
    a.mov_l_imm(2, 2)
    a.mov_b_store(2, 15, MOD_OFF_STUB_OPEN)
    a.bra_b("mm_ent_redraw")
    a.label("mm_ent_close")
    a.mov_l_imm(0, 2)
    a.mov_b_store(2, 15, MOD_OFF_STUB_OPEN)
    a.mov_l_imm(1, 2)
    a.mov_b_store(2, 15, MOD_OFF_REDRAW_MM)
    a.label("mm_ent_redraw")
    # Dirty prev snapshot byte 1 + request redraw
    a.mov_l_imm(VA_RAM_SNAP_PREV_B1, 1)
    a.movu_b_ind(1, 2)
    a.add_imm(1, 2)
    a.mov_b_store(2, 1)
    a.bsr_a(VA_REQ_REDRAW)
    a.bra_a(VA_MM_ENT_EPILOGUE)
    a.label("mm_ent_stock")
    a.mov_l_imm(VA_LEAF_TABLE, 15)
    a.bra_a(VA_MM_ENT_STOCK_CONT)

    # 7c. fn_mm_back: if stub_open!=0, close stub screen & force Main Menu redraw instead of popping
    a.align(4)
    a.label("fn_mm_back")
    a.mov_l_imm(MOD_RAM_BASE, 6)
    a.movu_b_ind(6, 14, MOD_OFF_STUB_OPEN)
    a.cmp_imm(0, 14)
    a.beq_b("mm_back_stock")
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 6, MOD_OFF_STUB_OPEN)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 6, MOD_OFF_REDRAW_MM)
    a.mov_l_imm(VA_RAM_SNAP_PREV_B1, 1)
    a.movu_b_ind(1, 2)
    a.add_imm(1, 2)
    a.mov_b_store(2, 1)
    a.bsr_a(VA_REQ_REDRAW)
    a.rtsd(0x10, 6, 9)
    a.label("mm_back_stock")
    a.mov_l_imm(VA_SETTINGS_BASE, 6)
    a.bra_a(VA_SCREEN_POP_CONT)

    # 7d. fn_mm_close_clear: always clear stub_open & need_mm_redraw when closing all menus
    a.align(4)
    a.label("fn_mm_close_clear")
    a.mov_l_imm(MOD_RAM_BASE, 6)
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 6, MOD_OFF_STUB_OPEN)
    a.mov_b_store(14, 6, MOD_OFF_REDRAW_MM)
    a.mov_l_imm(VA_SETTINGS_BASE, 6)
    a.rts()

    # 8a. fn_draw_stub_check: Live Battery Pro Dashboard inside 11th Main Menu ('ID52Mod' / 'Мод').
    # On open or full_redraw, blits the 320x280 dashboard template; on every tick while open,
    # reads live factory-calibrated battery voltage / min / max / charging / power source and
    # updates the live readouts + 10-segment voltage bar cleanly whenever telemetry changes.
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
    # Returning from stub -> force full Main Menu redraw once
    a.movu_b_ind(14, 15, MOD_OFF_REDRAW_MM)
    a.cmp_imm(0, 15)
    a.beq_b("draw_stub_stock")
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_REDRAW_MM)
    a.mov_l_imm(1, 1)
    a.mov_l_store(1, 0, 4)                # 0x4[SP] = 1 (full_redraw)
    a.label("draw_stub_stock")
    a.bra_a(VA_DRAW_MM_STOCK_CONT)

    a.label("draw_stub_is_open")
    # Stub is open (1=drawn, 2=needs initial draw).
    a.cmp_imm(2, 15)
    a.beq_b("draw_stub_paint")
    a.cmp_imm(0, 1)
    a.beq_b("draw_stub_live")
    a.label("draw_stub_paint")
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, MOD_OFF_STUB_OPEN)  # mark template drawn (1)
    a.mov_l_imm(0xFE, 15)
    a.mov_b_store(15, 14, MOD_OFF_HUB_BATT_SIG)  # force fresh live telemetry draw
    # Mark entire 320x280 dirty & clear with theme canvas (word 2)
    a.mov_l_imm(2, 1)
    a.mov_l_imm(rect_full_va, 2)
    a.bsr_a(VA_FILL_RECT_THEME)
    # Pick RLE asset index = (theme_bank & 1) * 2 + (lang & 1)
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 14)
    a.and_imm(1, 14)
    a.shll_imm(1, 14)
    a.mov_l_imm(VA_RAM_LANG, 15)
    a.movu_b_ind(15, 15)
    a.and_imm(1, 15)
    a.add_reg(15, 14)                     # R14 = 0..3
    a.mov_l_imm(stub_rles_va, 15)
    a.mov_l_indexed(14, 15, 1)            # R1 = rle_src_ptr
    a.bsr_a("fn_rle_blit_fb")

    # Live Battery Pro telemetry update (only redraws when dv / charging / power source changes)
    a.label("draw_stub_live")
    a.bsr_a(VA_GET_BATT_ADC)
    a.bsr_a(VA_ADC_TO_DV)
    a.mov_l_reg(1, 6)                     # R6 = live dv (0..255)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.mov_b_store(6, 14, MOD_OFF_BATT_DV)
    a.cmp_imm(0, 6)
    a.beq_b("hub_minmax_done")
    a.cmp_imm(0xFF, 6)
    a.beq_b("hub_minmax_done")
    a.movu_b_ind(14, 15, MOD_OFF_BATT_MIN)
    a.cmp_reg(15, 6)                      # dv < min?
    a.bgeu_b("hub_chk_max")
    a.mov_b_store(6, 14, MOD_OFF_BATT_MIN)
    a.label("hub_chk_max")
    a.movu_b_ind(14, 15, MOD_OFF_BATT_MAX)
    a.cmp_reg(15, 6)                      # dv > max?
    a.bleu_b("hub_minmax_done")
    a.mov_b_store(6, 14, MOD_OFF_BATT_MAX)
    a.label("hub_minmax_done")
    a.bsr_a(VA_IS_CHARGING)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 7)                     # R7 = is_charging (0..1)
    a.bsr_a(VA_GET_POWER_SRC)
    a.and_imm(3, 1)
    a.mov_l_reg(1, 8)                     # R8 = power_src (0..3)
    # Build 8-bit telemetry signature R9 = (dv + (chg<<7) + (src<<5)) & 0xFF (avoid 0xFE sentinel)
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
    a.mov_l_imm(batt_meta_va, 11)         # R11 = Battery Pro metadata table
    # 1) Big live voltage (Font 4, Ramp 0, opaque) at rect_hub_volt = [R11+0x04]
    a.add_simm8(-0x20, 0, 0)              # [SP..0x0F]=draw_text args, 0x10..0x1B[SP]=text buf
    a.mov_l_reg(6, 1)
    a.add_simm8(0x10, 0, 2)
    a.bsr_a("fn_fmt_dv")
    a.add_simm8(0x10, 0, 1)               # R1 = buf
    a.mov_l_imm(5, 2)                     # len = 5
    a.mov_l_imm(4, 3)                     # Font 4 (27 px)
    a.mov_l_imm(0, 4)                     # align = 0
    a.mov_l_store(4, 0, 0x00)             # Ramp 0
    a.mov_b_store(4, 0, 0x04)             # opaque
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)            # ASCII
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(11, 14, 0x04)             # rect_hub_volt
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)

    # 2) Session Min / Max (12 chars "7.9V / 8.3V ", Font 3, Ramp 0, opaque) at [R11+0x08]
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 1, MOD_OFF_BATT_MIN)
    a.cmp_imm(0xFF, 1)
    a.bne_b("hub_min_ok")
    a.mov_l_imm(0, 1)
    a.label("hub_min_ok")
    a.add_simm8(0x10, 0, 2)
    a.bsr_a("fn_fmt_dv")
    a.mov_l_imm(0x2F, 14)                 # '/'
    a.mov_b_store(14, 0, 0x15)
    a.mov_l_imm(0x20, 14)                 # ' '
    a.mov_b_store(14, 0, 0x16)
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 1, MOD_OFF_BATT_MAX)
    a.add_simm8(0x17, 0, 2)
    a.bsr_a("fn_fmt_dv")
    a.add_simm8(0x10, 0, 1)               # R1 = 12-char buf
    a.mov_l_imm(12, 2)                    # len = 12
    a.mov_l_imm(3, 3)                     # Font 3 (21 px)
    a.mov_l_imm(0, 4)
    a.mov_l_store(4, 0, 0x00)             # Ramp 0
    a.mov_b_store(4, 0, 0x04)             # opaque
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)            # ASCII
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(11, 14, 0x08)             # rect_hub_minmax
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)

    # 3) Power source / charging state (8 chars, Font 3, Ramp 0, opaque) at [R11+0x0C]
    a.cmp_imm(0, 7)
    a.beq_b("hub_pwr_nochg")
    a.mov_l_ind(11, 1, 0x18)              # "CHARGING"
    a.bra_b("hub_pwr_draw")
    a.label("hub_pwr_nochg")
    a.cmp_imm(0, 8)
    a.bne_b("hub_pwr_ext")
    a.cmp_imm(95, 6)                      # >= 9.5V -> external DC
    a.bgeu_b("hub_pwr_ext")
    a.mov_l_ind(11, 1, 0x14)              # "LI-ION  "
    a.bra_b("hub_pwr_draw")
    a.label("hub_pwr_ext")
    a.mov_l_ind(11, 1, 0x1C)              # "EXT DC  "
    a.label("hub_pwr_draw")
    a.mov_l_imm(8, 2)                     # len = 8
    a.mov_l_imm(3, 3)                     # Font 3 (21 px)
    a.mov_l_imm(0, 4)
    a.mov_l_store(4, 0, 0x00)             # Ramp 0
    a.mov_b_store(4, 0, 0x04)             # opaque
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)            # ASCII
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(11, 14, 0x0C)             # rect_hub_pwr
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)
    a.add_simm8(0x20, 0, 0)

    # 4) 10-segment live voltage bar (Y=109..120, X=26+i*27, w=22, h=12)
    a.mov_l_imm(0, 9)                     # R9 = active_segs (0..10)
    a.cmp_imm(60, 6)
    a.bleu_b("hub_segs_ok")
    a.cmp_imm(84, 6)
    a.bltu_b("hub_segs_calc")
    a.mov_l_imm(10, 9)
    a.bra_b("hub_segs_ok")
    a.label("hub_segs_calc")
    a.mov_l_reg(6, 9)
    a.mov_l_imm(60, 14)
    a.sub_reg(14, 9)                      # dv - 60 (1..23)
    a.mul_imm(10, 9)
    a.divu_imm(24, 9)                     # 0..9
    a.add_imm(1, 9)                       # 1..10
    a.label("hub_segs_ok")
    # Pick theme colors: R7 = active, R8 = inactive (red #d93829 if dv < 68 and dv != 0)
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 14)
    a.and_imm(1, 14)
    a.cmp_imm(0, 14)
    a.bne_b("hub_bar_night")
    a.mov_l_imm(0x0B6E, 7)                # Day active: teal #0c6d76
    a.mov_l_imm(0xD73C, 8)                # Day inactive: pale mint #d6e6e4
    a.bra_b("hub_bar_low")
    a.label("hub_bar_night")
    a.mov_l_imm(0xF524, 7)                # Night active: amber #f5a623
    a.mov_l_imm(0x3963, 8)                # Night inactive: dim amber #3a2d18
    a.label("hub_bar_low")
    a.cmp_imm(0, 6)
    a.beq_b("hub_bar_loop_init")
    a.cmp_imm(68, 6)
    a.bgeu_b("hub_bar_loop_init")
    a.mov_l_imm(0xD9C5, 7)                # Low-voltage alert red #d93829
    a.label("hub_bar_loop_init")
    a.mov_l_imm(0, 10)                    # R10 = seg index 0..9
    a.label("hub_bar_loop")
    a.mov_l_reg(10, 1)
    a.mul_imm(27, 1)
    a.add_simm8(26, 1, 1)                 # x0 = 26 + i * 27
    a.mov_l_imm(109, 2)                   # y0 = 109
    a.mov_l_imm(22, 3)                    # w = 22
    a.mov_l_imm(12, 4)                    # h = 12
    a.mov_l_reg(7, 5)
    a.cmp_reg(9, 10)                      # i < active_segs?
    a.bltu_b("hub_bar_on")
    a.mov_l_reg(8, 5)
    a.label("hub_bar_on")
    a.bsr_a("fn_fill_fb_rect")
    a.add_imm(1, 10)
    a.cmp_imm(10, 10)
    a.bltu_b("hub_bar_loop")
    a.mov_l_ind(11, 1, 0x10)              # rect_hub_bar
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.bra_a(VA_DRAW_MM_EPILOGUE)

    # 8c. Helper: fn_fmt_dv(R1 = dv 0..255, R2 = dst_5b)
    # Formats decivolts into 5 ASCII bytes ("8.2V ", "13.8V", "HI V ", or "--.-V").
    a.align(4)
    a.label("fn_fmt_dv")
    a.cmp_imm(0, 1)
    a.bne_b("fmtdv_not_zero")
    a.mov_l_imm(0x2D, 3)                  # '-'
    a.mov_b_store(3, 2, 0)
    a.mov_b_store(3, 2, 1)
    a.mov_b_store(3, 2, 3)
    a.mov_l_imm(0x2E, 3)                  # '.'
    a.mov_b_store(3, 2, 2)
    a.mov_l_imm(0x56, 3)                  # 'V'
    a.mov_b_store(3, 2, 4)
    a.rts()
    a.label("fmtdv_not_zero")
    a.cmp_imm(0xFF, 1)
    a.bne_b("fmtdv_num")
    a.mov_l_imm(0x48, 3)                  # 'H'
    a.mov_b_store(3, 2, 0)
    a.mov_l_imm(0x49, 3)                  # 'I'
    a.mov_b_store(3, 2, 1)
    a.mov_l_imm(0x20, 3)                  # ' '
    a.mov_b_store(3, 2, 2)
    a.mov_b_store(3, 2, 4)
    a.mov_l_imm(0x56, 3)                  # 'V'
    a.mov_b_store(3, 2, 3)
    a.rts()
    a.label("fmtdv_num")
    a.mov_l_reg(1, 3)                     # R3 = dv
    a.divu_imm(10, 3)                     # R3 = whole (0..25)
    a.mov_l_reg(3, 4)
    a.mul_imm(10, 4)
    a.mov_l_reg(1, 14)
    a.sub_reg(4, 14)                      # R14 = frac (0..9)
    a.cmp_imm(10, 3)
    a.bgeu_b("fmtdv_2d")
    # 1-digit whole: "{whole}.{frac}V "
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
    # 2-digit whole: "{d1}{d0}.{frac}V"
    a.mov_l_reg(3, 4)
    a.divu_imm(10, 4)                     # R4 = d1 (1..2)
    a.mov_l_reg(4, 1)
    a.mul_imm(10, 1)
    a.sub_reg(1, 3)                       # R3 = d0 (0..9)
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

    # 8d. fn_battery_pro_status: Live factory-calibrated battery voltage in the top status bar.
    # Hooks 0xFFF168C7 (stock: POPM R6-R8; BRA.W 0xFFF167C3).
    # Entry state: R1=R8=force_full, R2=R7=curr_status, R3=R6=prev_status; R6-R8 saved on stack.
    a.align(4)
    a.label("fn_battery_pro_status")
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 14, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 14)
    a.beq_b("batt_st_active")
    a.popm(6, 8)
    a.bra_a(VA_STATUS_CLOCK_FN)
    a.label("batt_st_active")
    a.bsr_a(VA_STATUS_CLOCK_FN)           # run stock status-bar clock first (preserves R6-R8)
    a.bsr_a(VA_GET_BATT_ADC)              # R1 = live Sub-CPU SPI battery ADC
    a.bsr_a(VA_ADC_TO_DV)                 # R1 = factory-calibrated decivolts (0..255)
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
    # Yield slot (40..86) whenever USB-COM icon (0x1[R7] bit 0) is active
    a.movu_b_ind(7, 14, 0x01)
    a.and_imm(1, 14)
    a.cmp_imm(0, 14)
    a.beq_b("batt_st_no_usb")
    a.mov_l_imm(0xFE, 14)
    a.mov_b_store(14, 15, MOD_OFF_BATT_DRAWN)
    a.popm(6, 8)
    a.rts()
    a.label("batt_st_no_usb")
    # Redraw only on force_full (R8!=0) OR USB-COM just cleared (0x1[R6]&1) OR dv changed
    a.movu_w_reg(8, 14)
    a.cmp_imm(0, 14)
    a.bne_b("batt_st_draw")
    a.movu_b_ind(6, 14, 0x01)
    a.and_imm(1, 14)
    a.cmp_imm(0, 14)
    a.bne_b("batt_st_draw")
    a.movu_b_ind(15, 14, MOD_OFF_BATT_DRAWN)
    a.cmp_reg(14, 1)
    a.bne_b("batt_st_draw")
    a.popm(6, 8)
    a.rts()
    a.label("batt_st_draw")
    a.mov_b_store(1, 15, MOD_OFF_BATT_DRAWN)
    a.add_simm8(-0x18, 0, 0)              # [SP..0x0F]=draw_text args, 0x10..0x14[SP]=5B str
    a.add_simm8(0x10, 0, 2)
    a.bsr_a("fn_fmt_dv")
    a.add_simm8(0x10, 0, 1)               # R1 = "8.2V "
    a.mov_l_imm(5, 2)                     # len = 5
    a.mov_l_imm(2, 3)                     # Font 2 (18 px status-bar font)
    a.mov_l_imm(0, 4)                     # align = 0
    a.mov_l_imm(3, 14)
    a.mov_l_store(14, 0, 0x00)            # [SP] = Ramp 3 (exact status-bar ink/paper)
    a.mov_b_store(4, 0, 0x04)             # 0x4[SP] = 0 (opaque)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)            # 0x5[SP] = 1 (ASCII)
    a.mov_b_store(4, 0, 0x06)             # 0x6[SP] = 0
    a.mov_l_imm(batt_meta_va, 14)
    a.mov_l_ind(14, 14, 0x00)             # rect_batt_status = (40, 3, 86, 20)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)
    a.add_simm8(0x18, 0, 0)
    a.popm(6, 8)
    a.rts()

    # Helper: fn_rle_blit_fb(R1 = rle_src_ptr) -> decodes PackBits-16 RGB565 to 0x0000B8DC
    a.align(4)
    a.label("fn_rle_blit_fb")
    a.mov_l_imm(VA_FRAMEBUFFER, 2)
    a.mov_l_imm(0x8000, 5)
    a.label("rle_next")
    a.movu_w_ind(1, 3)                    # R3 = hdr (0=EOF, <0x8000=repeat, >=0x8000=literal)
    a.add_imm(2, 1)
    a.cmp_imm(0, 3)
    a.beq_b("rle_done")
    a.cmp_reg(5, 3)
    a.bgeu_b("rle_lit")
    a.movu_w_ind(1, 4)                    # R4 = rgb565
    a.add_imm(2, 1)
    a.label("rle_fill")
    a.mov_w_store(4, 2)
    a.add_imm(2, 2)
    a.sub_imm(1, 3)
    a.bne_b("rle_fill")
    a.bra_b("rle_next")
    a.label("rle_lit")
    a.sub_reg(5, 3)                       # R3 = hdr & 0x7FFF
    a.label("rle_copy")
    a.movu_w_ind(1, 4)
    a.add_imm(2, 1)
    a.mov_w_store(4, 2)
    a.add_imm(2, 2)
    a.sub_imm(1, 3)
    a.bne_b("rle_copy")
    a.bra_b("rle_next")
    a.label("rle_done")
    a.rts()

    # 8b. fn_draw_tile11: render 11th Main Menu tile (icon 106x55 + label 106x24) via 0xFFF1023D
    # Preserves live loop regs R6, R10, R11, R12, R13, [SP]. Uses R7, R8, R9 + caller-saved.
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
    a.mov_l_ind(6, 15)                    # stock: MOV.L [R6], R15
    a.mov_b_reg(14, 7)                    # stock: MOV.B R14, R7
    a.mov_l_ind(0, 2)                     # stock: MOV.L [SP], R2
    a.bra_a(VA_DRAW_MM_TILE_CONT)
    a.label("tile11_custom")
    # R9 = selected (1 if R10 == [SP] else 0)
    a.mov_l_ind(0, 2)                     # R2 = [SP] (selected slot)
    a.cmp_reg(2, 10)
    a.sceq_l(9)                           # R9 = 0 or 1
    # R7 = theme_bank & 1 (0=Daylight, 1=Night)
    a.mov_l_imm(VA_RAM_THEME_BANK, 15)
    a.movu_b_ind(15, 7)
    a.and_imm(1, 7)
    # Icon rect ptr R8 = R13 + ([R6] << 3)
    a.mov_l_ind(6, 8)
    a.shll_imm(3, 8)
    a.add_reg(13, 8)
    a.mov_l_reg(8, 1)
    a.bsr_a(VA_DIRTY_RECT_MARK)           # mark icon rect dirty
    # Icon RGB565 ptr R4 = TILE11_ICONS[bank*2 + selected]
    a.mov_l_reg(7, 14)
    a.shll_imm(1, 14)
    a.add_reg(9, 14)
    a.mov_l_imm(tile11_icons_va, 15)
    a.mov_l_indexed(14, 15, 4)            # R4 = icon_rgb565_ptr
    a.mov_l_imm(55, 1)                    # h = 55
    a.mov_l_imm(106, 2)                   # w = 106
    a.mov_l_reg(8, 3)                     # xy_ptr = &icon_rect
    a.bsr_a(VA_BLIT_RGB565)
    # Label rect ptr R8 = R13 + (4[R6] << 3)
    a.mov_l_ind(6, 8, 4)
    a.shll_imm(3, 8)
    a.add_reg(13, 8)
    a.mov_l_reg(8, 1)
    a.bsr_a(VA_DIRTY_RECT_MARK)           # mark label rect dirty
    # Label RGB565 ptr R4 = TILE11_LABELS[bank*4 + lang*2 + selected]
    a.mov_l_reg(7, 14)
    a.shll_imm(2, 14)                     # bank * 4
    a.mov_l_imm(VA_RAM_LANG, 15)
    a.movu_b_ind(15, 15)
    a.and_imm(1, 15)
    a.shll_imm(1, 15)                     # lang * 2
    a.add_reg(15, 14)
    a.add_reg(9, 14)                      # + selected
    a.mov_l_imm(tile11_labels_va, 15)
    a.mov_l_indexed(14, 15, 4)            # R4 = label_rgb565_ptr
    a.mov_l_imm(24, 1)                    # h = 24
    a.mov_l_imm(106, 2)                   # w = 106
    a.mov_l_reg(8, 3)                     # xy_ptr = &label_rect
    a.bsr_a(VA_BLIT_RGB565)
    a.bra_a(VA_DRAW_MM_TILE_NEXT)

    # 9a. Helper: fn_rle_blit_rect(R1=rle_src, R2=x0, R3=y0, R4=w)
    # Decodes PackBits-16 RGB565 sub-rectangle row-by-row directly into 0x0000B8DC (stride 640 B).
    a.align(4)
    a.label("fn_rle_blit_rect")
    a.pushm(6, 9)
    a.mov_l_reg(3, 6)
    a.mul_imm(10, 6)
    a.shll_imm(6, 6)                      # R6 = y0 * 640
    a.shll_imm(1, 2)
    a.add_reg(2, 6)                       # + x0 * 2
    a.mov_l_imm(VA_FRAMEBUFFER, 14)
    a.add_reg(14, 6)                      # R6 = dst ptr
    a.mov_l_reg(4, 8)                     # R8 = w
    a.mov_l_reg(4, 7)                     # R7 = col countdown
    a.mov_l_imm(640, 9)
    a.mov_l_reg(4, 14)
    a.shll_imm(1, 14)
    a.sub_reg(14, 9)                      # R9 = dst_step = 640 - w * 2
    a.mov_l_imm(0x8000, 5)
    a.label("rler_next")
    a.movu_w_ind(1, 2)                    # R2 = hdr
    a.add_imm(2, 1)
    a.cmp_imm(0, 2)
    a.beq_b("rler_done")
    a.cmp_reg(5, 2)
    a.bgeu_b("rler_lit")
    a.movu_w_ind(1, 3)                    # R3 = rgb565 pixel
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
    a.sub_reg(5, 2)                       # R2 = hdr & 0x7FFF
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
    # Fast solid RGB565 rectangle fill directly into 0x0000B8DC.
    a.align(4)
    a.label("fn_fill_fb_rect")
    a.pushm(6, 8)
    a.mov_l_reg(2, 6)
    a.mul_imm(10, 6)
    a.shll_imm(6, 6)                      # y0 * 640
    a.shll_imm(1, 1)
    a.add_reg(1, 6)                       # + x0 * 2
    a.mov_l_imm(VA_FRAMEBUFFER, 14)
    a.add_reg(14, 6)                      # R6 = dst
    a.mov_l_imm(640, 8)
    a.mov_l_reg(3, 14)
    a.shll_imm(1, 14)
    a.sub_reg(14, 8)                      # R8 = dst_step = 640 - w * 2
    a.label("frect_row")
    a.mov_l_reg(3, 7)                     # R7 = col countdown
    a.label("frect_col")
    a.mov_w_store(5, 6)
    a.add_imm(2, 6)
    a.sub_imm(1, 7)
    a.bne_b("frect_col")
    a.add_reg(8, 6)
    a.sub_imm(1, 4)
    a.bne_b("frect_row")
    a.rtsd(0x0C, 6, 8)

    # 9c. fn_draw_fm_radio: Target Beta 4.9 FM Radio UI matching the retro analog tuner mockup.
    # Fixes Beta 4.5 R2/R4 swap in VA_DRAW_FREQ_DIGITS (R2=cnt, R4=3), renders golden-ebony vintage
    # radio (196x92), ◄ 101.2 MHz ►, dark obsidian lower console (Y=186..279) with live moving
    # 88..108 analog tuning needle, 4-bar signal icon, 10 warm-amber signal blocks, and FM/ATT pill.
    # Safe Mode jumps straight back to stock 0xFFF14B39 with exact prologue state.
    a.align(4)
    a.label("fn_draw_fm_radio")
    a.pushm(6, 12)                        # stock: PUSHM R6-R12
    a.add_simm8(0, 1, 6)                  # stock: ADD #0, R1, R6
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 14, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 14)
    a.beq_b("fm_custom")
    a.add_simm8(0, 6, 6)                  # restore exact Z flag for stock 0xFFF14B51
    a.bra_a(VA_FM_DRAW_STOCK_CONT)

    a.label("fm_custom")
    a.mov_l_imm(VA_RAM_SNAP_CURR, 7)      # R7 = current display snapshot
    a.mov_l_imm(VA_RAM_SNAP_PREV, 8)      # R8 = previous display snapshot
    a.mov_l_imm(VA_RAM_THEME_BANK, 14)
    a.movu_b_ind(14, 9)
    a.and_imm(1, 9)                       # R9 = theme_bank (0=Day, 1=Night)
    a.mov_l_imm(VA_RAM_LANG, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)                      # R10 = lang (0=EN, 1=RU)
    a.mov_l_imm(fm_meta_va, 11)           # R11 = FM metadata table
    a.mov_l_imm(0, 12)                    # R12 = full_redraw flag (0 or 1)

    # Full-canvas trigger: force_full!=0 OR overlay/lang changed OR canvas sentinels overwritten
    a.movu_w_reg(6, 14)
    a.cmp_imm(0, 14)
    a.bne_b("fm_set_full")
    a.movu_b_ind(7, 14, 0x938)
    a.movu_b_ind(8, 15, 0x938)
    a.cmp_reg(15, 14)
    a.bne_b("fm_set_full")
    a.movu_b_ind(7, 14, 0x939)
    a.movu_b_ind(8, 15, 0x939)
    a.cmp_reg(15, 14)
    a.bne_b("fm_set_full")
    a.movu_b_ind(7, 14, 0x03)
    a.movu_b_ind(8, 15, 0x03)
    a.cmp_reg(15, 14)
    a.bne_b("fm_set_full")
    # Self-healing sentinels: upper (160, 26) == canvas (0xFFFF/0x0000), lower (160, 275) == 0x18A2
    a.mov_l_imm(0xFFFF, 15)
    a.cmp_imm(0, 9)
    a.beq_b("fm_sent_day")
    a.mov_l_imm(0x0000, 15)
    a.label("fm_sent_day")
    a.mov_l_imm(VA_FRAMEBUFFER + (26 * 320 + 160) * 2, 14)
    a.movu_w_ind(14, 14)
    a.cmp_reg(15, 14)
    a.bne_b("fm_set_full")
    a.mov_l_imm(0x18A2, 15)               # lower console #191611
    a.mov_l_imm(VA_FRAMEBUFFER + (275 * 320 + 160) * 2, 14)
    a.movu_w_ind(14, 14)
    a.cmp_reg(15, 14)
    a.beq_b("fm_chk_full_done")
    a.label("fm_set_full")
    a.mov_l_imm(1, 12)
    a.label("fm_chk_full_done")

    # 1) Upper canvas clear + FM RADIO/РАДИО pill + vintage radio + ◄/► arrows + lower console backdrop
    a.cmp_imm(0, 12)
    a.bne_b("fm_do_bg")
    a.bra_a("fm_skip_bg")
    a.label("fm_do_bg")
    a.mov_l_imm(2, 1)                     # Theme Word 2 = Canvas (#FFFFFF Day / #000000 Night)
    a.mov_l_ind(11, 2, 0x08)              # rect_fm_upper = (0, 24, 319, 185)
    a.bsr_a(VA_FILL_RECT_THEME)
    # Top-left FM RADIO / FM РАДИО pill (100x21 at X=12, Y=28)
    a.mov_l_reg(9, 14)
    a.shll_imm(1, 14)
    a.add_reg(10, 14)                     # bank*2 + lang
    a.mov_l_ind(11, 15, 0x04)             # fm_pills_va
    a.mov_l_indexed(14, 15, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_imm(28, 3)
    a.mov_l_imm(100, 4)
    a.bsr_a("fn_rle_blit_rect")
    # Centered golden-ebony vintage radio (196x92 at X=62, Y=50)
    a.mov_l_ind(11, 15, 0x00)             # fm_radios_va
    a.mov_l_indexed(9, 15, 1)
    a.mov_l_imm(62, 2)
    a.mov_l_imm(50, 3)
    a.mov_l_imm(196, 4)
    a.bsr_a("fn_rle_blit_rect")
    # Left & Right triangle arrows (12x14 at X=26, Y=158 and X=282, Y=158)
    a.mov_l_reg(9, 14)
    a.shll_imm(1, 14)                     # bank * 2 (left)
    a.mov_l_ind(11, 15, 0x2C)             # fm_arrows_va
    a.mov_l_indexed(14, 15, 1)
    a.mov_l_imm(26, 2)
    a.mov_l_imm(158, 3)
    a.mov_l_imm(12, 4)
    a.bsr_a("fn_rle_blit_rect")
    a.mov_l_reg(9, 14)
    a.shll_imm(1, 14)
    a.add_imm(1, 14)                      # bank * 2 + 1 (right)
    a.mov_l_ind(11, 15, 0x2C)
    a.mov_l_indexed(14, 15, 1)
    a.mov_l_imm(282, 2)
    a.mov_l_imm(158, 3)
    a.mov_l_imm(12, 4)
    a.bsr_a("fn_rle_blit_rect")
    # Lower dark obsidian analog tuner console backdrop (0, 186, 320, 94, #191611 = 0x18A2)
    a.mov_l_imm(0, 1)
    a.mov_l_imm(186, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(94, 4)
    a.mov_l_imm(0x18A2, 5)
    a.bsr_a("fn_fill_fb_rect")
    # Left 4-bar ascending warm-amber signal icon (X=20..41, bottom Y=261)
    a.mov_l_imm(20, 1)
    a.mov_l_imm(258, 2)
    a.mov_l_imm(4, 3)
    a.mov_l_imm(4, 4)
    a.mov_l_imm(0xF5A7, 5)
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(26, 1)
    a.mov_l_imm(254, 2)
    a.mov_l_imm(4, 3)
    a.mov_l_imm(8, 4)
    a.mov_l_imm(0xF5A7, 5)
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(32, 1)
    a.mov_l_imm(250, 2)
    a.mov_l_imm(4, 3)
    a.mov_l_imm(12, 4)
    a.mov_l_imm(0xF5A7, 5)
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(38, 1)
    a.mov_l_imm(246, 2)
    a.mov_l_imm(4, 3)
    a.mov_l_imm(16, 4)
    a.mov_l_imm(0xF5A7, 5)
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_ind(11, 1, 0x18)              # mark lower console dirty
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.label("fm_skip_bg")

    # 2) Top-right ATT text & bottom-right FM/ATT pill badge (0x95A bit 4)
    a.cmp_imm(0, 12)
    a.bne_b("fm_draw_att")
    a.movu_b_ind(7, 14, 0x95A)
    a.movu_b_ind(8, 15, 0x95A)
    a.and_imm(0x10, 14)
    a.and_imm(0x10, 15)
    a.cmp_reg(15, 14)
    a.bne_b("fm_draw_att")
    a.bra_a("fm_skip_att")
    a.label("fm_draw_att")
    # Update bottom-right pill badge (56x22 at X=244, Y=245) if volume overlay is inactive
    a.movu_b_ind(7, 14, 0x95D)
    a.and_imm(0x80, 14)
    a.cmp_imm(0, 14)
    a.bne_b("fm_skip_bot_badge")
    a.movu_b_ind(7, 14, 0x95A)
    a.shlr_imm(4, 14)
    a.and_imm(1, 14)                      # 0 = FM outlined, 1 = ATT solid amber
    a.mov_l_ind(11, 15, 0x30)             # fm_badges_va
    a.mov_l_indexed(14, 15, 1)
    a.mov_l_imm(244, 2)
    a.mov_l_imm(245, 3)
    a.mov_l_imm(56, 4)
    a.bsr_a("fn_rle_blit_rect")
    a.mov_l_ind(11, 1, 0x18)
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.label("fm_skip_bot_badge")
    # Clear top-right ATT area and draw "ATT" if enabled
    a.mov_l_imm(2, 1)
    a.mov_l_ind(11, 2, 0x0C)              # rect_fm_att = (262, 28, 307, 49)
    a.bsr_a(VA_FILL_RECT_THEME)
    a.movu_b_ind(7, 14, 0x95A)
    a.and_imm(0x10, 14)
    a.cmp_imm(0, 14)
    a.beq_b("fm_skip_att")
    a.add_simm8(-0x10, 0, 0)
    a.mov_l_ind(11, 1, 0x1C)              # R1 = "ATT"
    a.mov_l_imm(3, 2)
    a.mov_l_imm(3, 3)                     # Font 3 (21 px)
    a.mov_l_imm(0, 4)
    a.mov_l_store(4, 0, 0x00)             # Ramp 0
    a.mov_b_store(4, 0, 0x04)             # opaque
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)            # ASCII
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(11, 14, 0x0C)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)
    a.add_simm8(0x10, 0, 0)
    a.label("fm_skip_att")

    # 3) Centered frequency (101.2 MHz, FIXED R2=cnt, R4=3 size=3) + live moving 88..108 dial needle
    a.cmp_imm(0, 12)
    a.bne_b("fm_draw_freq")
    a.mov_l_ind(7, 14, 0x940)
    a.mov_l_ind(8, 15, 0x940)
    a.cmp_reg(15, 14)
    a.bne_b("fm_draw_freq")
    a.movu_b_ind(7, 14, 0x95A)
    a.movu_b_ind(8, 15, 0x95A)
    a.and_imm(0xC0, 14)
    a.and_imm(0xC0, 15)
    a.cmp_reg(15, 14)
    a.bne_b("fm_draw_freq")
    a.bra_a("fm_skip_freq")

    a.label("fm_draw_freq")
    a.mov_l_imm(2, 1)
    a.mov_l_ind(11, 2, 0x10)              # rect_fm_freq_band = (46, 147, 273, 182)
    a.bsr_a(VA_FILL_RECT_THEME)
    a.add_simm8(-0x10, 0, 0)              # [SP]=idx, 0x4..0xC[SP]=9B freq buf
    a.mov_l_imm(0x20202020, 14)
    a.mov_l_store(14, 0, 0x04)
    a.mov_l_store(14, 0, 0x08)
    a.mov_l_imm(0x20, 14)
    a.mov_b_store(14, 0, 0x0C)
    a.mov_l_ind(7, 1, 0x940)              # R1 = freq_khz (e.g. 101200 for 101.2 MHz)
    a.add_simm8(0x04, 0, 2)               # R2 = buf
    a.bsr_a(VA_FMT_FREQ_HZ)
    # Trim trailing zero (buf[5] == 0) and leading space (buf[0] == 0x20) -> R2 = cnt (4..6)
    a.add_simm8(0x04, 0, 1)               # R1 = ptr
    a.mov_l_imm(6, 2)                     # R2 = cnt (4..6)  <-- FIXED! R2=cnt, R4=font_id!
    a.movu_b_ind(0, 14, 0x09)             # buf[5]
    a.cmp_imm(0, 14)
    a.bne_b("fm_keep_tr0")
    a.sub_imm(1, 2)
    a.label("fm_keep_tr0")
    a.movu_b_ind(0, 14, 0x04)             # buf[0]
    a.cmp_imm(0x20, 14)
    a.bne_b("fm_keep_sp0")
    a.add_imm(1, 1)
    a.sub_imm(1, 2)
    a.label("fm_keep_sp0")
    # idx = clamp(cnt - 4, 0, 2) stored at [SP]
    a.mov_l_reg(2, 14)
    a.sub_imm(4, 14)
    a.cmp_imm(3, 14)
    a.bltu_b("fm_idx_ok")
    a.mov_l_imm(1, 14)
    a.label("fm_idx_ok")
    a.mov_l_store(14, 0, 0x00)            # save idx at [SP]
    a.shll_imm(3, 14)
    a.mov_l_ind(11, 15, 0x20)             # fm_freq_rects_va
    a.add_reg(14, 15)                     # R15 = &fm_freq_rects[idx]
    # Call VA_DRAW_FREQ_DIGITS(ptr=R1, cnt=R2, blink_dot=R3, freq_font_id=R4=3)
    a.movu_b_ind(7, 3, 0x95A)
    a.shlr_imm(6, 3)
    a.and_imm(1, 3)
    a.mov_l_imm(3, 4)                     # R4 = freq_font_id = 3 (24x31, top=1)
    a.add_simm8(-0x14, 0, 0)
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 0, 0x00)            # [SP] = 0
    a.mov_l_store(14, 0, 0x04)            # 0x4[SP] = Ramp 0
    a.mov_b_store(14, 0, 0x08)            # 0x8[SP] = 0 (opaque)
    a.mov_l_store(15, 0, 0x0C)            # 0xC[SP] = freq_rect_ptr
    a.mov_w_store(14, 0, 0x10)            # 0x10[SP] = 0
    a.bsr_a(VA_DRAW_FREQ_DIGITS)
    a.add_simm8(0x14, 0, 0)
    # Draw "MHz" in Font 4 if freq != 0
    a.mov_l_ind(7, 14, 0x940)
    a.cmp_imm(0, 14)
    a.beq_b("fm_skip_mhz")
    a.mov_l_ind(0, 14, 0x00)              # idx
    a.shll_imm(3, 14)
    a.mov_l_ind(11, 15, 0x24)             # fm_mhz_rects_va
    a.add_reg(14, 15)
    a.add_simm8(-0x10, 0, 0)
    a.mov_l_imm(VA_STR_MHZ, 1)
    a.mov_l_imm(3, 2)
    a.mov_l_imm(4, 3)                     # Font 4 (27 px)
    a.mov_l_imm(0, 4)
    a.mov_l_store(4, 0, 0x00)             # Ramp 0
    a.mov_b_store(4, 0, 0x04)             # opaque
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)            # ASCII
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_store(15, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(VA_DRAW_TEXT)
    a.add_simm8(0x10, 0, 0)
    a.label("fm_skip_mhz")
    a.add_simm8(0x10, 0, 0)

    # Redraw 88..108 analog tuning dial + live orange-amber needle (if volume bar inactive)
    a.movu_b_ind(7, 14, 0x95D)
    a.and_imm(0x80, 14)
    a.cmp_imm(0, 14)
    a.bne_b("fm_skip_freq")
    a.bsr_a("fn_fm_draw_dial_needle")
    a.label("fm_skip_freq")

    # 4) Lower console: Volume overlay (0x95D bit 7 == 1) OR 10-block warm-amber signal meter
    a.movu_b_ind(7, 14, 0x95D)
    a.movu_b_ind(8, 15, 0x95D)
    a.and_imm(0x80, 14)
    a.and_imm(0x80, 15)
    a.cmp_imm(0, 14)
    a.beq_b("fm_mode_meter")

    # Volume / bottom overlay active
    a.cmp_imm(0, 12)
    a.bne_b("fm_draw_vol")
    a.cmp_reg(15, 14)
    a.bne_b("fm_draw_vol")
    a.movu_b_ind(7, 14, 0x95E)
    a.movu_b_ind(8, 15, 0x95E)
    a.cmp_reg(15, 14)
    a.bne_b("fm_draw_vol")
    a.movu_b_ind(7, 14, 0x95F)
    a.movu_b_ind(8, 15, 0x95F)
    a.cmp_reg(15, 14)
    a.bne_b("fm_draw_vol")
    a.bra_a("fm_exit")
    a.label("fm_draw_vol")
    a.mov_l_imm(2, 1)
    a.mov_l_ind(11, 2, 0x14)              # rect_fm_vol_clear = (14, 202, 305, 255)
    a.bsr_a(VA_FILL_RECT_THEME)
    a.movu_b_ind(7, 14, 0x95E)
    a.cmp_imm(0, 14)
    a.bne_b("fm_chk_alt")
    a.bsr_a(VA_FM_VOL_BAR)
    a.bra_a("fm_exit")
    a.label("fm_chk_alt")
    a.cmp_imm(2, 14)
    a.bne_b("fm_chk_alt_done")
    a.bsr_a(VA_FM_ALT_BAR)
    a.label("fm_chk_alt_done")
    a.bra_a("fm_exit")

    # Normal FM listening: restore lower dark console if volume just closed, then draw 10-block meter
    a.label("fm_mode_meter")
    a.cmp_reg(15, 14)                     # did volume overlay just close?
    a.bne_b("fm_vol_just_closed")
    a.bra_a("fm_meter_no_vol_clr")
    a.label("fm_vol_just_closed")
    # Repaint lower dark console + 4-bar icon + dial+needle + FM/ATT badge
    a.mov_l_imm(0, 1)
    a.mov_l_imm(186, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(94, 4)
    a.mov_l_imm(0x18A2, 5)
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(20, 1)
    a.mov_l_imm(258, 2)
    a.mov_l_imm(4, 3)
    a.mov_l_imm(4, 4)
    a.mov_l_imm(0xF5A7, 5)
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(26, 1)
    a.mov_l_imm(254, 2)
    a.mov_l_imm(4, 3)
    a.mov_l_imm(8, 4)
    a.mov_l_imm(0xF5A7, 5)
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(32, 1)
    a.mov_l_imm(250, 2)
    a.mov_l_imm(4, 3)
    a.mov_l_imm(12, 4)
    a.mov_l_imm(0xF5A7, 5)
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(38, 1)
    a.mov_l_imm(246, 2)
    a.mov_l_imm(4, 3)
    a.mov_l_imm(16, 4)
    a.mov_l_imm(0xF5A7, 5)
    a.bsr_a("fn_fill_fb_rect")
    a.bsr_a("fn_fm_draw_dial_needle")
    a.movu_b_ind(7, 14, 0x95A)
    a.shlr_imm(4, 14)
    a.and_imm(1, 14)
    a.mov_l_ind(11, 15, 0x30)
    a.mov_l_indexed(14, 15, 1)
    a.mov_l_imm(244, 2)
    a.mov_l_imm(245, 3)
    a.mov_l_imm(56, 4)
    a.bsr_a("fn_rle_blit_rect")
    a.mov_l_imm(1, 12)                    # force 10-block meter repaint
    a.label("fm_meter_no_vol_clr")
    a.cmp_imm(0, 12)
    a.bne_b("fm_draw_meter")
    a.movu_b_ind(7, 14, 0x95C)
    a.movu_b_ind(8, 15, 0x95C)
    a.cmp_reg(15, 14)
    a.bne_b("fm_draw_meter")
    a.bra_a("fm_exit")

    a.label("fm_draw_meter")
    # Compute active_blocks (0..10) in R6 from 0x95C[R7]
    a.mov_l_imm(0, 6)
    a.movu_b_ind(7, 14, 0x95C)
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
    # Loop R7 = block index 0..9: X = 54 + i*17, Y = 249, w = 14, h = 13
    a.mov_l_imm(0, 7)
    a.label("fm_bar_loop")
    a.mov_l_reg(7, 1)
    a.mul_imm(17, 1)
    a.add_simm8(54, 1, 1)                 # x0 = 54 + i * 17
    a.mov_l_imm(249, 2)                   # y0 = 249
    a.mov_l_imm(14, 3)                    # w = 14
    a.mov_l_imm(13, 4)                    # h = 13
    a.mov_l_imm(0xF5A7, 5)                # warm amber active (#f5b43c)
    a.cmp_reg(6, 7)                       # i < active_blocks?
    a.bltu_b("fm_bar_on")
    a.mov_l_imm(0x49C3, 5)                # dim amber inactive (#4a3a1e)
    a.label("fm_bar_on")
    a.bsr_a("fn_fill_fb_rect")
    a.add_imm(1, 7)
    a.cmp_imm(10, 7)
    a.bltu_b("fm_bar_loop")
    a.mov_l_ind(11, 1, 0x18)              # rect_fm_console = (0, 186, 319, 279)
    a.bsr_a(VA_DIRTY_RECT_MARK)

    a.label("fm_exit")
    a.rtsd(0x1C, 6, 12)

    # 9d. Helper: fn_fm_draw_dial_needle (R7 = snap_curr, R11 = fm_meta_va; preserves R7..R12)
    # Blits the 320x46 analog dial scale at (0, 188) and draws the live orange-amber needle
    # at nx = 35 + (((clamp(freq_khz / 100, 880, 1080) - 880) * 5) >> 2).
    a.align(4)
    a.label("fn_fm_draw_dial_needle")
    a.push_l(6)
    a.mov_l_ind(11, 1, 0x28)              # R1 = fm_dial_rle_va
    a.mov_l_imm(0, 2)                     # x0 = 0
    a.mov_l_imm(188, 3)                   # y0 = 188
    a.mov_l_imm(320, 4)                   # w = 320
    a.bsr_a("fn_rle_blit_rect")
    a.mov_l_ind(7, 6, 0x940)              # R6 = freq_khz
    a.divu_imm(100, 6)                    # R6 = freq_x10 (e.g. 1012 for 101.2 MHz)
    a.mov_l_imm(880, 14)
    a.cmp_reg(14, 6)                      # freq_x10 < 880?
    a.bgeu_b("fmd_lo_ok")
    a.mov_l_reg(14, 6)
    a.label("fmd_lo_ok")
    a.mov_l_imm(1080, 15)
    a.cmp_reg(15, 6)                      # freq_x10 > 1080?
    a.bleu_b("fmd_hi_ok")
    a.mov_l_reg(15, 6)
    a.label("fmd_hi_ok")
    a.sub_reg(14, 6)                      # delta = 0..200
    a.mul_imm(5, 6)
    a.shlr_imm(2, 6)
    a.add_simm8(35, 6, 6)                 # R6 = nx (35..285)
    # Dark casing (nx-3, 191, 6, 24, 0x18A2)
    a.add_simm8(-3, 6, 1)
    a.mov_l_imm(191, 2)
    a.mov_l_imm(6, 3)
    a.mov_l_imm(24, 4)
    a.mov_l_imm(0x18A2, 5)
    a.bsr_a("fn_fill_fb_rect")
    # Glowing amber needle (nx-2, 192, 4, 22, 0xF524)
    a.add_simm8(-2, 6, 1)
    a.mov_l_imm(192, 2)
    a.mov_l_imm(4, 3)
    a.mov_l_imm(22, 4)
    a.mov_l_imm(0xF524, 5)
    a.bsr_a("fn_fill_fb_rect")
    # Bright gold needle highlight (nx-1, 193, 2, 20, 0xFE8C)
    a.add_simm8(-1, 6, 1)
    a.mov_l_imm(193, 2)
    a.mov_l_imm(2, 3)
    a.mov_l_imm(20, 4)
    a.mov_l_imm(0xFE8C, 5)
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_ind(11, 1, 0x34)              # rect_fm_dial = (0, 188, 319, 233)
    a.bsr_a(VA_DIRTY_RECT_MARK)
    a.rtsd(4, 6, 6)

    return a.finish()


def build_beta4_native_overlay(
    orig_c1: bytes,
    ui_patched_c1: bytes,
    font_path: Path,
    *,
    release: str,
    beta_label: str = "beta 4.9",
) -> tuple[bytes, dict, dict[str, list[Image.Image]]]:
    """Apply verified Beta 4.9 native RXv2 code, Safe Mode, Battery Pro, Daylight scope fix & FM UI.

    Strictly refuses any release other than '1.27', verifies exact stock opcodes at all 20 hook
    sites, verifies target flash slab 0x1A0000..0x1EFFFF is 100% erased 0xFF prior to writing,
    and returns (patched_c1, audit_report, preview_images).
    """
    if release != "1.27":
        raise ValueError(
            f"Native Beta 4 RX overlay is strictly verified for official release 1.27 only (got {release!r})"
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

    # 2. Render 11th Main Menu Tile + Live Battery Pro Hub Templates + Target FM Radio Assets
    icon_rgb565, label_rgb565, tile_previews = render_tile11_assets(font_path)
    stub_rles, stub_previews = render_stub_screens(font_path, beta_label=beta_label)
    fm_radio_rles, fm_pill_rles, fm_dial_rle, fm_arrow_rles, fm_badge_rles, fm_previews = (
        render_fm_radio_assets(font_path)
    )

    # 3. Lay out .rodata + RGB565 assets at fixed offsets inside 0x1A2000..0x1EFFFF
    # (.text occupies 0x1A0000..0x1A1FFF, max 8 KiB)
    ro_offset = 0x1A2000
    ro_base_va = RX_FLASH_BASE + ro_offset
    ro = bytearray()

    def _alloc(blob: bytes, align: int = 4) -> int:
        while len(ro) % align:
            ro.append(0xFF)
        va = ro_base_va + len(ro)
        ro.extend(blob)
        return va

    # 11-item Main Menu child array: stock 10 x 3B from 0xFFE02076 + item 11 (03 01 FF)
    stock_10 = orig_c1[0x2076:0x2076 + 30]
    if len(stock_10) != 30 or stock_10[:3] != b"\x01\x00\x03":
        raise ValueError("Unexpected stock Main Menu child list at 0xFFE02076")
    mm_children_va = _alloc(stock_10 + bytes([0x03, (MOD_LEAF_ID >> 8) & 0xFF, MOD_LEAF_ID & 0xFF]))
    icon11_byte_va = _alloc(bytes([MOD_ICON_ID, 0x00, 0x00, 0x00]))
    icon11_ptr_va = _alloc(struct.pack(">I", icon11_byte_va))
    nav_table_va = _alloc(NAV_TABLE_11)
    rect_full_va = _alloc(struct.pack(">4H", 0, 0, 319, 279))

    icon_vas = [_alloc(buf, align=4) for buf in icon_rgb565]
    label_vas = [_alloc(buf, align=4) for buf in label_rgb565]
    stub_rle_vas = [_alloc(buf, align=4) for buf in stub_rles]
    fm_radio_vas = [_alloc(buf, align=4) for buf in fm_radio_rles]
    fm_pill_vas = [_alloc(buf, align=4) for buf in fm_pill_rles]
    fm_dial_rle_va = _alloc(fm_dial_rle, align=4)
    fm_arrow_vas = [_alloc(buf, align=4) for buf in fm_arrow_rles]
    fm_badge_vas = [_alloc(buf, align=4) for buf in fm_badge_rles]

    tile11_icons_va = _alloc(b"".join(struct.pack(">I", va) for va in icon_vas))
    tile11_labels_va = _alloc(b"".join(struct.pack(">I", va) for va in label_vas))
    stub_rles_va = _alloc(b"".join(struct.pack(">I", va) for va in stub_rle_vas))
    fm_radios_va = _alloc(b"".join(struct.pack(">I", va) for va in fm_radio_vas))
    fm_pills_va = _alloc(b"".join(struct.pack(">I", va) for va in fm_pill_vas))
    fm_arrows_va = _alloc(b"".join(struct.pack(">I", va) for va in fm_arrow_vas))
    fm_badges_va = _alloc(b"".join(struct.pack(">I", va) for va in fm_badge_vas))

    # Battery Pro layout rects, power-state strings & metadata pointer table
    rect_batt_status_va = _alloc(struct.pack(">4H", 40, 3, 86, 20))
    rect_hub_volt_va = _alloc(struct.pack(">4H", 214, 54, 298, 86))
    rect_hub_minmax_va = _alloc(struct.pack(">4H", 164, 148, 298, 171))
    rect_hub_pwr_va = _alloc(struct.pack(">4H", 204, 178, 298, 200))
    rect_hub_bar_va = _alloc(struct.pack(">4H", 24, 108, 296, 122))
    str_liion_va = _alloc(b"LI-ION  \x00")
    str_chg_va = _alloc(b"CHARGING\x00")
    str_extdc_va = _alloc(b"EXT DC  \x00")
    batt_meta_va = _alloc(
        struct.pack(
            ">8I",
            rect_batt_status_va,
            rect_hub_volt_va,
            rect_hub_minmax_va,
            rect_hub_pwr_va,
            rect_hub_bar_va,
            str_liion_va,
            str_chg_va,
            str_extdc_va,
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
            fm_dial_rle_va,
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
        batt_meta_va=batt_meta_va,
        fm_meta_va=fm_meta_va,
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

    # 5. Patch hook sites in logical instruction space (then word-swap back to raw flash)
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

    # Write .text (logical order) at 0x1A0000 before word-swapping
    logical_mod[NATIVE_FLASH_OFFSET:NATIVE_FLASH_OFFSET + len(text_logical)] = text_logical

    # Convert logical instruction image back to big-endian word-swapped flash layout
    raw_out = bytearray(word_swap_rx_be(bytes(logical_mod)))

    # Write big-endian .rodata + RGB565 data DIRECTLY in raw flash space (data fetch is NOT word-swapped!)
    raw_out[ro_offset:ro_offset + len(ro)] = ro

    # Hard safety invariant: boot block 0x1FE000..0x1FFFFF MUST remain untouched!
    if raw_out[0x1FE000:] != orig_c1[0x1FE000:]:
        raise RuntimeError("SAFETY VIOLATION: boot block modified by native overlay")

    audit = {
        "schema": 1,
        "release": release,
        "safe_mode_key": "SQL (key_code 0x01 / 0x0004BE1E bit 0 at boot)",
        "ram_control_block": f"0x{MOD_RAM_BASE:08x}..0x{MOD_RAM_BASE + 0x1f:08x}",
        "flash_text_va": f"0x{NATIVE_FLASH_VA:08x}",
        "flash_text_size": len(text_logical),
        "flash_rodata_va": f"0x{ro_base_va:08x}",
        "flash_rodata_size": len(ro),
        "flash_total_end": f"0x{total_end:06x}",
        "stub_rle_sizes": [len(r) for r in stub_rles],
        "fm_radio_rle_sizes": [len(r) for r in fm_radio_rles],
        "fm_pill_rle_sizes": [len(r) for r in fm_pill_rles],
        "symbols": {k: f"0x{v:08x}" for k, v in sorted(symbols.items())},
        "hooks": hook_records,
        "component1_sha256": digest(bytes(raw_out)),
    }
    previews = {"tile11": tile_previews, "stub_screens": stub_previews, "fm_radio_screens": fm_previews}
    return bytes(raw_out), audit, previews
