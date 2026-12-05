"""Author the native operator widgets and spectrum palettes for Night Amber."""

import json
from pathlib import Path
import struct

from PIL import Image, ImageDraw, ImageFont

from id52mod.localization import measure
from id52mod.ui_artwork import compile_artwork
from id52mod.ui_patch import Layout, THEME_BASE, THEME_STRIDE, create_patch, checked_patch

from operator_preview import comparisons


GEOMETRY_TABLE = 0x159A8
THEME_ROLES = 0x4CC
BATTERIES = ((121, "empty"), (122, "one"), (123, "two"), (124, "three"),
             (126, "blue"), (127, "bolt"), (125, "low"))
CHANNELS = ("MAIN", "A", "B", "AP", "TM", None, "MAIN", "A", "B", "TM")
MODES = ("DR", "VFO", "MR", "CALL", "WX")
STYLES = (
    {"matte": "#ffffff", "rim": "#997d57", "case": "#fcf3e4", "well": "#e6d5b9",
     "active": "#edc284", "active_edge": "#9b571b", "idle": "#f7ead5", "ink": "#49331c",
     "bars": "#926018", "low": "#b5362a", "blue": "#307699"},
    {"matte": "#000000", "rim": "#947752", "case": "#2b2017", "well": "#0b0907",
     "active": "#533319", "active_edge": "#ffba55", "idle": "#281f17", "ink": "#ffebc5",
     "bars": "#ffba55", "low": "#ff6959", "blue": "#63bfeb"},
)


def rect(component, offset):
    return struct.unpack_from(">4H", component, GEOMETRY_TABLE + offset)


def image_id(component, bank, role):
    return struct.unpack_from(">I", component, THEME_BASE + bank * THEME_STRIDE + THEME_ROLES + 4 * role)[0]


def native_widgets(component):
    """Read role groups consumed by the opaque widget dispatcher."""
    result = []
    for index, (expected, state) in enumerate(BATTERIES, 1):
        role, x, y = struct.unpack_from(">I2H", component, 0x3D94C + 8 * index)
        if (role, x, y) != (expected, 0, 0):
            raise ValueError("Unexpected battery widget record")
        result.append((role, state, (34, 22), "battery"))

    channel_roles = (247, 248, 249, 250, 251, 445, 252, 253, 254, 255)
    for index, (expected, label) in enumerate(zip(channel_roles, CHANNELS), 1):
        role, x, y = struct.unpack_from(">I2H", component, 0x40A00 + 8 * index)
        if (role, x, y) != (expected, 0, 0):
            raise ValueError("Unexpected channel widget record")
        if label:
            result.append((role, label, (49, 16), "active" if index <= 5 else "idle"))

    for mode, offset, size in ((0, 0x40D58, (50, 18)), (1, 0x40D88, (43, 16))):
        for index, label in enumerate(MODES):
            expected = (177, 424, 388, 129, 442)[index] + mode
            role, x, y = struct.unpack_from(">I2H", component, offset + 8 * index)
            if (role, x, y) != (expected, 0, 0):
                raise ValueError("Unexpected mode widget record")
            result.append((role, label, size, "mode"))
    return result


def battery(state, style, size):
    image = Image.new("RGB", size, style["matte"])
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((1, 4, 29, 17), radius=3, fill=style["case"], outline=style["rim"])
    draw.rounded_rectangle((30, 8, 32, 13), radius=1, fill=style["rim"])
    draw.rounded_rectangle((3, 6, 27, 15), radius=2, fill=style["well"])
    if state == "blue":
        draw.rounded_rectangle((5, 7, 25, 14), radius=1, fill=style["blue"])
    elif state == "bolt":
        draw.polygon(((17, 5), (12, 11), (16, 11), (14, 17), (21, 9), (17, 9)),
                     fill=style["bars"])
    elif state == "low":
        draw.rounded_rectangle((20, 7, 25, 14), radius=1, fill=style["low"])
    else:
        count = {"empty": 0, "one": 1, "two": 2, "three": 3}[state]
        for segment in range(count):
            right = 25 - segment * 7
            draw.rounded_rectangle((right - 5, 7, right, 14), radius=1, fill=style["bars"])
    return image


def chip(label, state, style, size, font):
    width, height = size
    image = Image.new("RGB", size, style["matte"])
    draw = ImageDraw.Draw(image)
    active = state == "active"
    bounds = (1, 1, width - 2, height - 2)
    draw.rounded_rectangle(bounds, radius=4, fill=style["active" if active else "idle"],
                           outline=style["active_edge" if active else "rim"])
    if active:
        draw.line((5, 5, 5, height - 6), fill=style["active_edge"], width=2)
    draw.text((width // 2, height // 2), label, font=font, anchor="mm", fill=style["ink"])
    return image


def generate(outdir, font_path, component1, component4):
    config = json.loads(Path(__file__).with_name("operator.json").read_text(encoding="utf-8"))
    originals = {"component1": component1.read_bytes(), "component4": component4.read_bytes()}
    layout = Layout(originals)
    c1, c4 = originals["component1"], originals["component4"]
    widgets = native_widgets(c1)
    small = ImageFont.truetype(str(font_path), 11)
    large = ImageFont.truetype(str(font_path), 31)
    outdir.mkdir(parents=True)

    edits = []
    for bank, style in enumerate(STYLES):
        for role, label, size, state in widgets:
            selector = {"kind": "image", "id": image_id(c1, bank, role), "preserve": []}
            target = layout.resolve(selector)
            if (target.raster.width, target.raster.height) != size:
                raise ValueError(f"Unexpected geometry for {target.label}")
            image = battery(label, style, size) if state == "battery" else chip(label, state, style, size, small)
            name = f'image-{selector["id"]:03d}.png'
            image.save(outdir / name)
            edits.append({"selector": selector, "png": name})

    for bank, colors in enumerate(config["scope_palettes"]):
        for key, rgb in colors.items():
            edits.append({"selector": {"kind": "palette-color", "theme": bank, "id": key}, "color": rgb})
    for bank, stops in enumerate(config["waterfall_palettes"]):
        edits.append({"selector": {"kind": "waterfall", "bank": bank}, "stops": stops})
    for key, russian in config["labels"].items():
        for font_id in (3, 4):
            glyphs, _ = measure(layout.fonts[font_id], c4, russian)
            if None in glyphs:
                raise ValueError(f"Font {font_id} has missing glyphs for {key}")
        edits.append({"selector": {"kind": "label", "id": key}, "text": russian})

    recipe = {"edits": edits}
    patch = create_patch(layout, compile_artwork(layout, recipe, outdir))
    _, modified, _ = checked_patch(originals, patch)
    (outdir / "recipe.json").write_text(json.dumps(recipe, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    cells = [rect(c1, offset) for offset in (0x120, 0x178, 0x398)]
    ids = [{name: image_id(c1, bank, role) for name, role in (
        ("battery", 124), ("active", 248), ("idle", 254), ("vfo", 425),
    )} for bank in range(2)]
    comparisons(outdir / "comparison", layout, modified, ids, cells, small, large)
