"""Locate and render candidate graphics in decoded component bytes."""

from dataclasses import dataclass
from itertools import islice
import binascii
import re
import struct
import zlib

from .container import digest


COLOR_FORMATS = {
    "rgb565be": (">H", 6, False),
    "rgb565le": ("<H", 6, False),
    "bgr565be": (">H", 6, True),
    "rgb555be": (">H", 5, False),
}
GRAYSCALE_BITS = {"gray2": 2, "gray4": 4, "gray8": 8}
PIXEL_FORMATS = (*COLOR_FORMATS, *GRAYSCALE_BITS)
SIGNATURES = {
    "PNG": rb"\x89PNG\r\n\x1a\n",
    "JFIF JPEG": rb"\xff\xd8\xff\xe0..JFIF\x00",
    "GIF": rb"GIF8[79]a",
    "BMP": rb"BM",
    "WebP": rb"RIFF....WEBP",
}


@dataclass(frozen=True)
class Raster:
    offset: int
    width: int
    height: int
    pixel_format: str = "rgb565be"
    stride: int | None = None

    @property
    def row_size(self):
        bits = GRAYSCALE_BITS.get(self.pixel_format, 16)
        return (self.width * bits + 7) // 8

    @property
    def row_stride(self):
        return self.stride if self.stride is not None else self.row_size

    def rows(self, data):
        row_size = self.row_size
        stride = self.row_stride
        if not (1 <= self.width <= 2048 and 1 <= self.height <= 2048):
            raise ValueError("Raster dimensions must be in 1..2048")
        if stride < row_size or self.offset < 0:
            raise ValueError("Invalid raster offset or stride")
        end = self.offset + (self.height - 1) * stride + row_size
        if end > len(data):
            raise ValueError("Raster extends beyond the component")
        return [data[start:start + row_size]
                for start in range(self.offset, self.offset + self.height * stride, stride)]

    def png(self, data):
        return rgb_png(self.width, self.height, (
            rgb_row(row, self.pixel_format, self.width) for row in self.rows(data)
        ))


def rgb_png(width, height, rows):
    def chunk(name, content):
        crc = binascii.crc32(name + content)
        return struct.pack(">I", len(content)) + name + content + struct.pack(">I", crc)

    pixels = b"".join(b"\0" + row for row in rows)
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))


def gray_levels(row, pixel_format, width=None):
    bits = GRAYSCALE_BITS[pixel_format]
    mask = (1 << bits) - 1
    levels = ((byte >> shift & mask) * 255 // mask
              for byte in row for shift in range(8 - bits, -1, -bits))
    return levels if width is None else islice(levels, width)


def rgb_row(row, pixel_format, width=None):
    if pixel_format in GRAYSCALE_BITS:
        return bytes(channel for level in gray_levels(row, pixel_format, width)
                     for channel in (level, level, level))

    word_format, green_bits, reverse = COLOR_FORMATS[pixel_format]
    green_mask = (1 << green_bits) - 1
    rgb = bytearray()
    for (pixel,) in struct.iter_unpack(word_format, row):
        red = ((pixel >> (green_bits + 5)) & 31) * 255 // 31
        green = ((pixel >> 5) & green_mask) * 255 // green_mask
        blue = (pixel & 31) * 255 // 31
        rgb.extend((blue, green, red) if reverse else (red, green, blue))
    return rgb


def signature_hits(data):
    report = {}
    for name, signature in SIGNATURES.items():
        first = []
        count = 0
        for match in re.finditer(signature, data, re.DOTALL):
            count += 1
            if len(first) < 32:
                first.append(match.start())
        if count:
            report[name] = {"count": count, "first_offsets": first}
    return report


def rank_row_widths(data, offset, min_width, max_width, sample_words=4096):
    """Rank 16-bit pixel lags by exact agreement excluding blank pairs."""
    if not (0 <= offset < len(data) and 2 <= min_width <= max_width <= 1024
            and 1 <= sample_words <= 65536):
        raise ValueError("Invalid offset, width range, or sample size")
    end = offset + min((len(data) - offset) // 2, sample_words) * 2
    words = [value for (value,) in struct.iter_unpack(">H", data[offset:end])]
    if len(words) < max_width * 2:
        raise ValueError("Width search needs at least two rows at the maximum width")
    scores = []
    for width in range(min_width, max_width + 1):
        active = 0
        matches = 0
        for above, below in zip(words, words[width:]):
            if above not in (0, 0xFFFF) or below not in (0, 0xFFFF):
                active += 1
                matches += above == below
        if active and matches:
            scores.append({"width": width, "matches": matches, "compared": active,
                           "score": matches / active})
    return sorted(scores, key=lambda score: (-score["score"], score["width"]))


def catalog_rasters(data, catalog):
    if digest(data) != catalog["component_sha256"]:
        raise ValueError("Component SHA-256 does not match the catalog")
    for item in catalog["resources"]:
        raster = Raster(item["offset"], item["width"], item["height"], item["format"])
        if digest(b"".join(raster.rows(data))) != item["pixel_sha256"]:
            raise ValueError(f"Pixel SHA-256 mismatch at 0x{raster.offset:x}")
        yield raster, item
