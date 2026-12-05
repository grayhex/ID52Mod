"""Convert local PNG artwork and color ramps to native resource bytes."""

import re
import struct
from pathlib import Path


def color(value):
    if not isinstance(value, str) or not re.fullmatch(r"#[\da-fA-F]{6}", value, re.ASCII):
        raise ValueError("Colors must be six-digit #RRGGBB values")
    return bytes.fromhex(value[1:])


def rgb565(pixel):
    red, green, blue = pixel
    return ((red * 31 + 127) // 255 << 11
            | (green * 63 + 127) // 255 << 5
            | (blue * 31 + 127) // 255)


def rgb565_ramp(start, end):
    return b"".join(struct.pack(">H", rgb565(
        ((a * (15 - i) + b * i + 7) // 15 for a, b in zip(start, end))
    )) for i in range(16))


def pack_grayscale(values, raster, original):
    """Replace active samples in MSB-first order while preserving padding."""
    output = bytearray(original)
    bits = int(raster.pixel_format[-1])
    maximum = (1 << bits) - 1
    for y in range(raster.height):
        for x in range(raster.width):
            byte = y * raster.row_size + x * bits // 8
            shift = 8 - bits - x * bits % 8
            sample = (values[y * raster.width + x] * maximum + 127) // 255
            output[byte] = (output[byte] & ~(maximum << shift)) | (sample << shift)
    return bytes(output)


def import_png(path, target, original):
    try:
        from PIL import Image
    except ImportError as error:
        raise ValueError("Install Pillow to import PNG artwork") from error

    raster = target.raster
    with Image.open(path) as image:
        if image.format != "PNG" or image.size != (raster.width, raster.height):
            raise ValueError(f"{target.label}: expected a {raster.width} × {raster.height} PNG")
        rgba = image.convert("RGBA")
        if rgba.getchannel("A").getextrema() != (255, 255):
            raise ValueError(f"{target.label}: PNG must be opaque; use explicit RGB565 key colors")
        rgb = rgba.convert("RGB")
        if raster.pixel_format in ("gray2", "gray4"):
            from PIL import ImageChops

            r, g, b = rgb.split()
            if ImageChops.difference(r, g).getbbox() or ImageChops.difference(r, b).getbbox():
                raise ValueError(f"{target.label}: glyph artwork must be grayscale")
            return pack_grayscale(r.tobytes(), raster, original)

        pixels = rgb.tobytes()
        words = (rgb565(pixels[i:i + 3]) for i in range(0, len(pixels), 3))
        return b"".join(struct.pack(">H", old if old in target.preserve else new)
                        for (old,), new in zip(struct.iter_unpack(">H", original), words))


def compile_artwork(layout, recipe, directory):
    if not isinstance(recipe, dict) or set(recipe) != {"edits"}:
        raise ValueError("A UI recipe must contain an edits array")
    edits = recipe["edits"]
    if not isinstance(edits, list) or not 1 <= len(edits) <= 1024:
        raise ValueError("A UI recipe requires 1–1024 edits")
    for edit in edits:
        if not isinstance(edit, dict) or not isinstance(edit.get("selector"), dict):
            raise ValueError("Recipe edit requires a selector object")
        selector = edit["selector"]
        target = layout.resolve(selector)
        if selector["kind"] == "label":
            if set(edit) != {"selector", "text"}:
                raise ValueError("A Japanese label edit requires replacement text")
            yield selector, target.encode(edit["text"])
        elif selector["kind"] == "ramp":
            if set(edit) != {"selector", "ink", "paper"}:
                raise ValueError("A text ramp requires ink and paper colors")
            yield selector, rgb565_ramp(color(edit["ink"]), color(edit["paper"]))
        else:
            if set(edit) != {"selector", "png"} or not isinstance(edit["png"], str):
                raise ValueError("An image or glyph edit requires a PNG path")
            before = layout.originals[target.component][target.offset:target.offset + target.size]
            yield selector, import_png(Path(directory) / edit["png"], target, before)
