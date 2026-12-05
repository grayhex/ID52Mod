"""Resolve native operating-screen frequency masks and their shared descriptors."""

from collections import defaultdict
import struct

from .component4 import GLYPH_TABLE, RESOURCE_BASE
from .localization import GLYPH_RECORD, Glyph
from .resources import Raster


FREQUENCY_DIRECTORY = 0x4D0E8
FREQUENCY_RECORD = struct.Struct(">BBHI")
FREQUENCY_CHARACTERS = "0123456789."
# Descriptor start, first packed sample and exclusive end of each native size.
BANKS = (
    (0xCCD294, 0x33F8F8, 0x33FDD8),
    (0xCCD31C, 0x33FDD8, 0x34059C),
    (0x3B20, 0x319C, 0x3B20),
    (0xCCD3A4, 0x34059C, 0x3417DE),
    (0xCCD42C, 0x3417DE, 0x343786),
    (0xCCD4B4, 0x343786, 0x344AC3),
    (0xCCD53C, 0x344AC3, 0x347D59),
)
FONT5_DIGITS = 0xD0C85C


def read_frequency_glyphs(component1, component4):
    """Read only digits and decimal points, checking the entire packed bank."""
    aliases = defaultdict(list)
    for record in GLYPH_TABLE:
        pointer, = struct.unpack_from(">I", component4, record + 4)
        if pointer:
            aliases[pointer].append(record)

    sizes = []
    for size, (first, start, end) in enumerate(BANKS):
        height, mode, reserved, pointer = FREQUENCY_RECORD.unpack_from(
            component1, FREQUENCY_DIRECTORY + size * FREQUENCY_RECORD.size,
        )
        if (mode, reserved, pointer) != (1, 0, RESOURCE_BASE + first):
            raise ValueError(f"Unexpected frequency font record {size}")

        glyphs = {}
        offset = start
        for index in range(16):
            record = first + index * GLYPH_RECORD.size
            width, top, bottom, rows, pointer = GLYPH_RECORD.unpack_from(component4, record)
            raster = Raster(offset, width, rows, "gray4")
            limit = offset + raster.row_size * rows
            if (pointer != RESOURCE_BASE + offset or not width or not rows
                    or top + rows + bottom != height or limit > end):
                raise ValueError(f"Unexpected frequency glyph geometry at 0x{record:x}")
            if index < len(FREQUENCY_CHARACTERS):
                expected = [record] if record in GLYPH_TABLE else []
                if size == 3 and index < 10:
                    alternate = FONT5_DIGITS + index * GLYPH_RECORD.size
                    if GLYPH_RECORD.unpack_from(component4, alternate) != (width, top, bottom, rows, pointer):
                        raise ValueError(f"Unexpected font 5 alias at 0x{alternate:x}")
                    expected.append(alternate)
                if aliases[pointer] != expected:
                    raise ValueError(f"Unexpected frequency glyph aliases at 0x{record:x}")
                glyphs[FREQUENCY_CHARACTERS[index]] = Glyph(width, top, bottom, raster)
            offset = limit
        if offset != end:
            raise ValueError(f"Unexpected end of frequency font record {size}")
        sizes.append(glyphs)
    return sizes
