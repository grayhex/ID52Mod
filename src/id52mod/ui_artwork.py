"""Convert local PNG artwork and color ramps to native resource bytes."""

import re
import struct
from pathlib import Path

from .ui_patch import MAX_EDITS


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


def waterfall_palette(stops, size):
    if not isinstance(stops, list) or not 2 <= len(stops) <= size:
        raise ValueError("Waterfall requires a list of RGB color stops")
    colors = []
    for stop in stops:
        if (not isinstance(stop, list) or len(stop) != 2 or type(stop[0]) is not int
                or not 0 <= stop[0] < size or (colors and stop[0] <= colors[-1][0])):
            raise ValueError("Waterfall color stops must have strictly increasing indices")
        colors.append((stop[0], color(stop[1])))
    if colors[0][0] != 0 or colors[-1][0] != size - 1:
        raise ValueError("Waterfall color stops must cover the full palette")
    words = []
    for (left, start), (right, end) in zip(colors, colors[1:]):
        span = right - left
        for step in range(span):
            channels = ((a * (span - step) + b * step + span // 2) // span for a, b in zip(start, end))
            words.append(rgb565(channels))
    words.append(rgb565(colors[-1][1]))
    return struct.pack(f">{size}H", *words)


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
    if not isinstance(edits, list) or not 1 <= len(edits) <= MAX_EDITS:
        raise ValueError(f"A UI recipe requires 1–{MAX_EDITS} edits")
    for edit in edits:
        if not isinstance(edit, dict) or not isinstance(edit.get("selector"), dict):
            raise ValueError("Recipe edit requires a selector object")
        selector = edit["selector"]
        target = layout.resolve(selector)
        if selector["kind"] == "label":
            if set(edit) != {"selector", "text"}:
                raise ValueError("A Japanese label edit requires replacement text")
            yield selector, target.encode(edit["text"])
        elif selector["kind"] == "language-option-table":
            if set(edit) != {"selector", "options"}:
                raise ValueError("A language option table edit requires options")
            yield selector, target.encode(edit["options"])
        elif selector["kind"] == "language-option-pointer":
            if set(edit) != {"selector", "target"}:
                raise ValueError("A language option pointer edit requires target table ID")
            yield selector, target.encode(edit["target"])
        elif selector["kind"] == "string-pool":
            if set(edit) != {"selector", "bin"} or not isinstance(edit["bin"], str):
                raise ValueError("A string pool edit requires a binary file path")
            yield selector, target.encode((Path(directory) / edit["bin"]).read_bytes())
        elif selector["kind"] == "string-pointer":
            if set(edit) not in ({"selector", "va"}, {"selector", "va", "length"}):
                raise ValueError("A string pointer edit requires a target VA")
            yield selector, target.encode(edit["va"], edit.get("length"))
        elif selector["kind"] == "glyph-width":
            if set(edit) != {"selector", "width"}:
                raise ValueError("A glyph-width edit requires an integer width")
            yield selector, target.encode(edit["width"])
        elif selector["kind"] == "ramp":
            if set(edit) != {"selector", "ink", "paper"}:
                raise ValueError("A text ramp requires ink and paper colors")
            yield selector, rgb565_ramp(color(edit["ink"]), color(edit["paper"]))
        elif selector["kind"] == "palette-color":
            if set(edit) != {"selector", "color"}:
                raise ValueError("A palette color edit requires one RGB color")
            yield selector, struct.pack(">H", rgb565(color(edit["color"])))
        elif selector["kind"] == "waterfall":
            if set(edit) != {"selector", "stops"}:
                raise ValueError("A waterfall edit requires RGB color stops")
            yield selector, waterfall_palette(edit["stops"], target.raster.width)
        else:
            if set(edit) != {"selector", "png"} or not isinstance(edit["png"], str):
                raise ValueError("An image or glyph edit requires a PNG path")
            before = layout.originals[target.component][target.offset:target.offset + target.size]
            yield selector, import_png(Path(directory) / edit["png"], target, before)
