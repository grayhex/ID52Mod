"""Native image and glyph tables in the shared ID-52 1.26/1.27 component 4."""

import struct

from .container import digest
from .resources import Raster


COMPONENT_SHA256 = "ab2e0c1535faffc23d36bc49a85c07a7a96ad037ead93fbffe2b9fb5f754ff94"
RESOURCE_BASE = 0x05000000
SMALL_IMAGE_TABLE = range(0x3BA8, 0x3CD8, 8)
IMAGE_TABLE = range(0xD3676C, 0xD3808C, 8)
GLYPH_TABLE = range(0xCCD294, IMAGE_TABLE.start, 8)
IMAGE_COUNT = len(SMALL_IMAGE_TABLE) + len(IMAGE_TABLE)
SMALL_IMAGE_PIXELS = range(0, 0x319C)
IMAGE_PIXELS = range(0x20000, 0x33F8F8)
GLYPH_PIXELS = range(IMAGE_PIXELS.stop, GLYPH_TABLE.start)


def verify_component(data):
    if digest(data) != COMPONENT_SHA256:
        raise ValueError("Component SHA-256 does not match ID-52 1.26/1.27 component 4")


def image_entries(data, *, directory, pixels, first_index=0):
    """Read BE width, height and mapped pixel pointer from each record."""
    if directory.stop > len(data) or pixels.stop > len(data):
        raise ValueError("Truncated image directory or pixel bank")

    expected = pixels.start
    for index, record in enumerate(directory, first_index):
        width, height, address = struct.unpack_from(">HHI", data, record)
        offset = address - RESOURCE_BASE
        end = offset + width * height * 2
        if not (1 <= width <= 2048 and 1 <= height <= 2048
                and offset == expected and end <= pixels.stop):
            raise ValueError(f"Invalid image geometry or pixel extent at record 0x{record:x}")
        expected = end
        yield Raster(offset, width, height), {
            "index": index,
            "descriptor_offset": record,
            "mapped_address": address,
            "pixel_end": end,
            "label": f"Image {index:03d}",
            "confidence": "native image record",
            "evidence": f"Descriptor 0x{record:x} gives width, height, and mapped RGB565 pointer 0x{address:x}.",
        }
    if expected != pixels.stop:
        raise ValueError("Image records do not cover the expected pixel bank")


def native_images(data):
    yield from image_entries(data, directory=SMALL_IMAGE_TABLE, pixels=SMALL_IMAGE_PIXELS)
    yield from image_entries(data, directory=IMAGE_TABLE, pixels=IMAGE_PIXELS,
                             first_index=len(SMALL_IMAGE_TABLE))


def glyph_entries(data, *, directory=GLYPH_TABLE, pixels=GLYPH_PIXELS):
    """Infer packing from adjacent distinct pointers in physical pixel order."""
    if directory.stop > len(data) or pixels.stop > len(data):
        raise ValueError("Truncated glyph directory or pixel bank")

    entries = [struct.unpack_from(">BBBBI", data, record) for record in directory]
    offsets = sorted({address - RESOURCE_BASE for *_, address in entries if address})
    if any(offset not in pixels for offset in offsets):
        raise ValueError("Glyph descriptor points outside the pixel bank")
    next_offset = dict(zip(offsets, offsets[1:] + [pixels.stop]))

    for index, (width, metric1, metric2, height, address) in enumerate(entries):
        record = directory[index]
        evidence = {"index": index, "descriptor_offset": record}
        if not address:
            yield None, {**evidence, "reason": "zero pixel pointer"}
            continue

        offset = address - RESOURCE_BASE
        end = next_offset[offset]
        rasters = [Raster(offset, width, height, fmt) for fmt in ("gray2", "gray4")]
        matches = [raster for raster in rasters if raster.row_size * height == end - offset]
        if len(matches) != 1:
            yield None, {**evidence, "reason": "pixel interval does not uniquely determine packing"}
            continue

        raster, = matches
        yield raster, {
            **evidence,
            "mapped_address": address,
            "pixel_end": end,
            "metric_bytes": [metric1, metric2],
            "label": f"Glyph {index:05d}",
            "confidence": "native glyph record with inferred packing",
            "evidence": f"Descriptor 0x{record:x} gives the bitmap dimensions and pointer. "
                        f"The interval to the next distinct pixel address fits {raster.pixel_format} only.",
        }
