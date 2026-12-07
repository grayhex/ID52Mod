"""Read ID-52 native font metrics and measure candidate UI translations."""

from dataclasses import dataclass
import struct

from .component4 import GLYPH_PIXELS, GLYPH_TABLE, RESOURCE_BASE, verify_component
from .container import digest
from .resources import Raster


COMPONENT1_RELEASES = {
    "0f79d26ad3f407f67f7f6624cc4c5509bcf39a7a301bf24eff2e6e4fc858a5c9": "1.26",
    "75bee0f8cd4ee512d83a22c27ad9d9881ac40e5c4abab40137bcb2902783a1ad": "1.27",
}
FONT_DIRECTORY = 0x4D010
FONT_RECORD = struct.Struct(">BBBBHHHHIII")
GLYPH_RECORD = struct.Struct(">BBBBI")
RUSSIAN = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя"


@dataclass(frozen=True)
class Glyph:
    advance: int
    top: int
    bottom: int
    raster: Raster | None


@dataclass(frozen=True)
class Font:
    line_height: int
    pixel_format: str
    groups: tuple[tuple[int, int, int], ...]

    def descriptor_offset(self, character):
        try:
            code = int.from_bytes(character.encode("shift_jis"), "big")
        except UnicodeEncodeError:
            return None
        for first, last, start in self.groups:
            if first <= code <= last:
                return start + (code - first) * GLYPH_RECORD.size
        return None

    def glyph(self, component, character):
        descriptor = self.descriptor_offset(character)
        if descriptor is None:
            return None
        width, top, bottom, height, pointer = GLYPH_RECORD.unpack_from(component, descriptor)
        if pointer == 0:
            return Glyph(width, top, bottom, None) if width and height == 0 else None
        raster = Raster(pointer - RESOURCE_BASE, width, height, self.pixel_format)
        end = raster.offset + raster.row_size * height
        if (not width or not height or top + height + bottom != self.line_height
                or raster.offset < GLYPH_PIXELS.start or end > GLYPH_PIXELS.stop):
            raise ValueError(f"Invalid glyph geometry or pixel interval at descriptor 0x{descriptor:x}")
        return Glyph(width, top, bottom, raster)


def read_fonts(component1, component4):
    release = COMPONENT1_RELEASES.get(digest(component1))
    if release is None:
        raise ValueError("Component 1 SHA-256 does not match ID-52 1.26 or 1.27")
    verify_component(component4)
    fonts = []
    for index in range(9):
        offset = FONT_DIRECTORY + FONT_RECORD.size * index
        height, mode, lo, hi, lo2, lo3, hi2, hi3, p1, p2, p3 = FONT_RECORD.unpack_from(component1, offset)
        groups = tuple((first, last, pointer - RESOURCE_BASE)
                       for first, last, pointer in ((lo, hi, p1), (lo2, hi2, p2), (lo3, hi3, p3))
                       if pointer)
        for first, last, start in groups:
            end = start + (last - first) * GLYPH_RECORD.size
            if first > last or start not in GLYPH_TABLE or end not in GLYPH_TABLE:
                raise ValueError(f"Invalid glyph table range in font {index}")
        fonts.append(Font(height, {0: "gray2", 1: "gray4"}[mode], groups))
    return release, fonts


def font_inventory(component1, component4):
    release, fonts = read_fonts(component1, component4)
    return {
        "release": release,
        "fonts": [
            {
                "index": index,
                "line_height": font.line_height,
                "format": font.pixel_format,
                "ranges": [{"first": f"{lo:04x}", "last": f"{hi:04x}", "descriptor_offset": offset}
                           for lo, hi, offset in font.groups],
                "russian_missing": "".join(c for c in RUSSIAN if font.glyph(component4, c) is None),
            }
            for index, font in enumerate(fonts)
        ],
    }


def measure(font, component4, text):
    glyphs = [font.glyph(component4, char) for char in text]
    missing = sorted({char for char, glyph in zip(text, glyphs) if glyph is None})
    try:
        # Both lengths include the NUL terminator used by the source labels.
        encoded_size = len(text.encode("shift_jis")) + 1
    except UnicodeEncodeError:
        encoded_size = None
    return glyphs, {
        "missing_glyphs": missing,
        "advance_px": None if missing else sum(glyph.advance for glyph in glyphs),
        "shift_jis_bytes_with_nul": encoded_size,
    }
