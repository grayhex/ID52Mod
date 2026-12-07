"""Beta 4 Native Renesas RXv2 Big-Endian Assembler, Safe Mode Kill-Switch, and Menu-11 Builder.

Strictly targets official original Icom ID-52A/E release 1.27 (non-RF, non-TX, non-calibration,
non-boot-block UI/system hooks only). Every hook site's exact stock bytes are verified before
patching; every assembled routine checks the Safe Mode flag at 0x0005F004 first so holding/pressing
[BACK] (key 0x0E) at power-on bypasses all custom native code and runs 100% pure stock logic.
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
NATIVE_FLASH_LIMIT = 0x1E0000  # 256 KiB pure 0xFF window, well below boot block 0x1FE000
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

# Verified 1.27 firmware addresses & constants
VA_BOOT_INIT_CALL = 0xFFE00457      # stock: BSR.A 0xFFEB73B0 (4 B)
VA_STOCK_PRE_RTOS_INIT = 0xFFEB73B0

VA_KEY_DISPATCH_HOOK = 0xFFEB0051   # stock: MOV.L #0x4BD69, R6 (6 B)
VA_RAM_KEY_CODE = 0x0004BD69
KEY_CODE_BACK = 0x0E                # verified in 0xFFE034F2 -> idx 24 -> 0xFFE75732 (BACK)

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

    def mov_w_store(self, rs: int, rd: int) -> None:
        self.emit(0xD3, ((rd & 0xF) << 4) | (rs & 0xF))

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

    def sub_reg(self, rs: int, rd: int) -> None:
        self.emit(0x43, ((rs & 0xF) << 4) | (rd & 0xF))

    def sub_imm(self, imm4: int, rd: int) -> None:
        if not 0 <= imm4 <= 15:
            raise ValueError(f"SUB #imm4 out of range: {imm4}")
        self.emit(0x60, (imm4 << 4) | (rd & 0xF))

    def and_imm(self, imm4: int, rd: int) -> None:
        if not 0 <= imm4 <= 15:
            raise ValueError(f"AND #imm4 out of range: {imm4}")
        self.emit(0x64, (imm4 << 4) | (rd & 0xF))

    def mul_imm(self, imm: int, rd: int) -> None:
        rd &= 0xF
        if 0 <= imm <= 15:
            self.emit(0x63, (imm << 4) | rd)
        elif -128 <= imm <= 127:
            self.emit(0x75, 0x10 | rd, imm & 0xFF)
        else:
            raise ValueError(f"MUL #imm out of range: {imm}")

    def shll_imm(self, count: int, rd: int) -> None:
        if not 0 <= count <= 15:
            raise ValueError(f"SHLL #imm out of range: {count}")
        self.emit(0x6C, (count << 4) | (rd & 0xF))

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


def render_stub_screens(font_path: Path, beta_label: str = "beta 4") -> tuple[list[bytes], list[Image.Image]]:
    """Render 4 full-screen 320x280 Native RX Stub Screens [day_en, day_ru, night_en, night_ru]."""
    mm_dir = _examples_root() / "main-menu"
    icons = (
        _render_svg_rgba(mm_dir / "rich" / "id52mod.svg", (44, 44)),
        _render_svg_rgba(mm_dir / "rich" / "id52mod-night.svg", (44, 44)),
    )
    f_head = ImageFont.truetype(str(font_path), 17)
    f_title = ImageFont.truetype(str(font_path), 16)
    f_body = ImageFont.truetype(str(font_path), 13)
    f_small = ImageFont.truetype(str(font_path), 12)

    palettes = (
        {
            "bg": "#f4f7f5", "hdr": "#0c6d76", "hdr_ink": "#ffffff",
            "card": "#ffffff", "edge": "#c2d4d3", "accent": "#0d7a7a",
            "ink": "#142024", "muted": "#4b6064", "pill_bg": "#e4f4f4",
            "pill_edge": "#0d7a7a", "pill_ink": "#0a4c52", "ok": "#0c6d3e",
        },
        {
            "bg": "#0e1012", "hdr": "#2a2013", "hdr_ink": "#f7b32b",
            "card": "#191c21", "edge": "#3c352a", "accent": "#f5a623",
            "ink": "#f0e6d2", "muted": "#a89b86", "pill_bg": "#362714",
            "pill_edge": "#ee9e1f", "pill_ink": "#ffebc2", "ok": "#48d483",
        },
    )
    title_ver = f"ID52Mod 1.27 {beta_label}"
    copy = {
        "english": {
            "hdr": "ID52Mod  ·  Native Apps Hub",
            "badge": "NATIVE RX CODE: ACTIVE",
            "rows": [
                ("Runtime", "Renesas RXv2 BE  ·  1.27"),
                ("Flash .text", "0xFFFA0000  (256 KiB)"),
                ("RAM state", "0x0005F000  (Safe)"),
                ("Safe Mode", "Press [BACK] at boot"),
                ("Next step", "Battery Pro & Essentials"),
            ],
            "footer": "[BACK] or [ENT]  —  Return to Menu",
        },
        "russian": {
            "hdr": "ID52Mod  ·  Центр приложений",
            "badge": "НАТИВНЫЙ КОД RX: АКТИВЕН",
            "rows": [
                ("Среда", "Renesas RXv2 BE  ·  1.27"),
                ("Флеш .text", "0xFFFA0000  (256 КБ)"),
                ("ОЗУ статус", "0x0005F000  (Своб.)"),
                ("Сейф-режим", "[BACK] при включении"),
                ("Далее", "Battery Pro и Essentials"),
            ],
            "footer": "[BACK] или [ENT]  —  Назад в меню",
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

            # Hero card with glossy 3D icon + build version + active pill
            d.rounded_rectangle((12, 46, 307, 108), radius=8, fill=pal["card"], outline=pal["edge"], width=1)
            im.paste(icons[bank_idx], (22, 55), icons[bank_idx])
            d.text((78, 63), title_ver, font=f_title, fill=pal["ink"], anchor="lm")
            d.rounded_rectangle((78, 78, 294, 98), radius=5, fill=pal["pill_bg"], outline=pal["pill_edge"], width=1)
            d.ellipse((86, 84, 94, 92), fill=pal["ok"])
            d.text((100, 88), text["badge"], font=f_small, fill=pal["pill_ink"], anchor="lm")

            # Telemetry / foundation rows card
            d.rounded_rectangle((12, 116, 307, 236), radius=8, fill=pal["card"], outline=pal["edge"], width=1)
            y = 132
            for key, val in text["rows"]:
                d.text((24, y), key, font=f_body, fill=pal["muted"], anchor="lm")
                d.text((295, y), val, font=f_body, fill=pal["ink"], anchor="rm")
                if y < 218:
                    d.line((22, y + 12, 297, y + 12), fill=pal["edge"], width=1)
                y += 22

            # Footer pill
            d.rounded_rectangle((12, 245, 307, 270), radius=6, fill=pal["pill_bg"], outline=pal["pill_edge"], width=1)
            d.text((160, 257), text["footer"], font=f_body, fill=pal["pill_ink"], anchor="mm")

            rles.append(rle_encode_rgb565(im))
            images.append(im)
    return rles, images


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
        "key_safemode",
        VA_KEY_DISPATCH_HOOK,
        bytes.fromhex("fb 62 69 bd 04 00"),  # MOV.L #0x4BD69, R6
        "fn_key_safemode",
        "bsr",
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
) -> tuple[bytes, dict[str, int]]:
    """Assemble all Beta 4 RXv2 handlers at NATIVE_FLASH_VA (0xFFFA0000)."""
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
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, MOD_OFF_BOOT_WIN)   # boot_window = 1 (armed)
    a.mov_b_store(15, 14, MOD_OFF_FLAGS)      # flags = 1
    a.bra_a(VA_STOCK_PRE_RTOS_INIT)

    # 2. fn_key_safemode: latch safe_mode=1 if first key at boot is [BACK] (0x0E)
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
    a.cmp_imm(KEY_CODE_BACK, 14)
    a.bne_b("key_sm_done")
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 15, MOD_OFF_SAFE_MODE)
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 15, MOD_OFF_FLAGS)
    a.label("key_sm_done")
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

    # 8a. fn_draw_stub_check: if stub_open!=0, decode RLE-RGB565 stub screen (once on open or full_redraw);
    # if returning to Main Menu (need_mm_redraw!=0), force R1=1 and 0x4[SP]=1 so all 9 tiles repaint.
    a.align(4)
    a.label("fn_draw_stub_check")
    a.mov_l_imm(VA_POS_TABLE, 13)         # stock: R13 = 0xFFE159A8
    a.mov_l_imm(MOD_RAM_BASE, 14)
    a.movu_b_ind(14, 15, MOD_OFF_SAFE_MODE)
    a.cmp_imm(0, 15)
    a.bne_b("draw_stub_stock")
    a.movu_b_ind(14, 15, MOD_OFF_STUB_OPEN)
    a.cmp_imm(0, 15)
    a.beq_b("draw_stub_check_mm_redraw")
    # Stub is open (1=drawn, 2=needs initial draw). Skip redundant blit if already drawn & full_redraw==0.
    a.cmp_imm(2, 15)
    a.beq_b("draw_stub_paint")
    a.cmp_imm(0, 1)
    a.beq_b("draw_stub_skip")
    a.label("draw_stub_paint")
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, MOD_OFF_STUB_OPEN)  # mark drawn (1)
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
    a.label("draw_stub_skip")
    a.bra_a(VA_DRAW_MM_EPILOGUE)
    a.label("draw_stub_check_mm_redraw")
    a.movu_b_ind(14, 15, MOD_OFF_REDRAW_MM)
    a.cmp_imm(0, 15)
    a.beq_b("draw_stub_stock")
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_REDRAW_MM)
    a.mov_l_imm(1, 1)
    a.mov_l_store(1, 0, 4)                # 0x4[SP] = 1 (full_redraw)
    a.label("draw_stub_stock")
    a.bra_a(VA_DRAW_MM_STOCK_CONT)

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

    return a.finish()


def build_beta4_native_overlay(
    orig_c1: bytes,
    ui_patched_c1: bytes,
    font_path: Path,
    *,
    release: str,
    beta_label: str = "beta 4",
) -> tuple[bytes, dict, dict[str, list[Image.Image]]]:
    """Apply verified Beta 4 native RXv2 code, Safe Mode kill-switch, Daylight scope fix & Menu-11.

    Strictly refuses any release other than '1.27', verifies exact stock opcodes at all 15 hook
    sites, verifies target flash slab 0x1A0000..0x1DFFFF is 100% erased 0xFF prior to writing,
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

    # 2. Render 11th Main Menu Tile + 4 full-screen 320x280 Native Stub Screens
    icon_rgb565, label_rgb565, tile_previews = render_tile11_assets(font_path)
    stub_rles, stub_previews = render_stub_screens(font_path, beta_label=beta_label)

    # 3. Lay out .rodata + RGB565 assets at fixed offsets inside 0x1A1000..0x1DFFFF
    # (.text occupies 0x1A0000..0x1A0FFF, max 4 KiB)
    ro_offset = 0x1A1000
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

    tile11_icons_va = _alloc(b"".join(struct.pack(">I", va) for va in icon_vas))
    tile11_labels_va = _alloc(b"".join(struct.pack(">I", va) for va in label_vas))
    stub_rles_va = _alloc(b"".join(struct.pack(">I", va) for va in stub_rle_vas))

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
    )
    if len(text_logical) > (ro_offset - NATIVE_FLASH_OFFSET):
        raise ValueError(f"Native .text ({len(text_logical)} B) overflowed 4 KiB code slot")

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
        "safe_mode_key": "BACK (key_code 0x0E at boot)",
        "ram_control_block": f"0x{MOD_RAM_BASE:08x}..0x{MOD_RAM_BASE + 0x1f:08x}",
        "flash_text_va": f"0x{NATIVE_FLASH_VA:08x}",
        "flash_text_size": len(text_logical),
        "flash_rodata_va": f"0x{ro_base_va:08x}",
        "flash_rodata_size": len(ro),
        "flash_total_end": f"0x{total_end:06x}",
        "stub_rle_sizes": [len(r) for r in stub_rles],
        "symbols": {k: f"0x{v:08x}" for k, v in sorted(symbols.items())},
        "hooks": hook_records,
        "component1_sha256": digest(bytes(raw_out)),
    }
    previews = {"tile11": tile_previews, "stub_screens": stub_previews}
    return bytes(raw_out), audit, previews
