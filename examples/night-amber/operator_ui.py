"""Author the native operator widgets and spectrum palettes for Night Amber."""

import json
from pathlib import Path
import struct

from PIL import Image, ImageDraw, ImageFont

from id52mod.localization import measure
from id52mod.resources import rgb_row
from id52mod.status_widgets import STATUS_WIDGETS
from id52mod.ui_artwork import compile_artwork
from id52mod.ui_patch import Layout, THEME_BASE, THEME_STRIDE, create_patch, checked_patch

from operator_preview import comparisons, widget_comparisons
from typography import frequency_edits


GEOMETRY_TABLE = 0x159A8
THEME_ROLES = 0x4CC
BATTERIES = ((121, "empty"), (122, "one"), (123, "two"), (124, "three"),
             (126, "blue"), (127, "bolt"), (125, "low"))
CHANNELS = ("MAIN", "A", "B", "AP", "TM", None, "MAIN", "A", "B", "TM")
MODES = ("DR", "VFO", "MR", "CALL", "WX")

STYLES = (
    {"matte": "#ffffff", "rim": "#547175", "well": "#d7e5e5",
     "active": "#007982", "active_edge": "#006e80", "active_ink": "#ffffff",
     "idle": "#d6e2e3", "ink": "#112a35", "bars": "#006e80", "low": "#a52525", "blue": "#265ca5"},
    {"matte": "#000000", "rim": "#947752", "well": "#2b2117",
     "active": "#72491f", "active_edge": "#ffba55", "active_ink": "#fff0ce",
     "idle": "#42362a", "ink": "#ffebc5", "bars": "#ffba55", "low": "#ff6959", "blue": "#63bfeb"},
)


def rect(component, offset):
    return struct.unpack_from(">4H", component, GEOMETRY_TABLE + offset)


def proof_geometry(component):
    """Resolve the normal-size Dual Watch sample and the 14-segment meter."""
    shift, = struct.unpack_from(">H", component, GEOMETRY_TABLE + 0x1E2)
    frequencies = []
    for row, y_shift in ((0, 0), (3, shift)):
        record = 0x3DE20 + row * 28
        slot, = struct.unpack_from(">I", component, record + 4)
        size, = struct.unpack_from(">I", component, record + 0x10)
        ramp, = struct.unpack_from(">I", component, record + 0x14)
        frequencies.append((rect(component, slot * 8), size, y_shift, ramp))
    x, y = rect(component, 0x248)[:2]
    widths_and_heights = component[0x73E4:0x73EA]
    meters = []
    for index in (0, 5):
        slot, = struct.unpack_from(">I", component, 0x5A960 + index * 4)
        _, y_shift, _, _ = rect(component, slot * 8)
        meters.append((x, y + y_shift))
    return frequencies, meters, widths_and_heights, shift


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
    for widget in STATUS_WIDGETS:
        if struct.unpack_from(">I2H", component, widget.table_offset) != (widget.role, 0, 0):
            raise ValueError("Unexpected status-strip widget record")
        result.append((widget.role, widget.name, widget.size, "status"))
    return result


def battery(state, style, size):
    image = Image.new("RGB", size, style["status_matte"])
    draw = ImageDraw.Draw(image)
    outline = style["low"] if state == "low" else style["active_edge"]
    draw.rounded_rectangle((1, 5, 28, 16), radius=4, fill=style["well"], outline=outline)
    draw.rounded_rectangle((28, 8, 31, 13), radius=1, fill=outline)
    if state == "blue":
        draw.rounded_rectangle((5, 8, 24, 13), radius=1, fill=style["blue"])
    elif state == "bolt":
        draw.polygon(((17, 6), (12, 11), (16, 11), (14, 15), (21, 9), (17, 9)),
                     fill=style["bars"])
    elif state == "low":
        draw.rounded_rectangle((19, 8, 24, 13), radius=1, fill=style["low"])
    else:
        count = {"empty": 0, "one": 1, "two": 2, "three": 3}[state]
        for segment in range(count):
            right = 24 - segment * 7
            draw.rounded_rectangle((right - 5, 8, right, 13), radius=1, fill=style["bars"])
    return image


def status_icon(label, style, size):
    image = Image.new("RGB", size, style["status_matte"])
    draw = ImageDraw.Draw(image)
    ink, accent = style["ink"], style["active_edge"]
    if label == "bt":
        draw.line(((8, 2), (8, 19), (13, 15), (4, 6)), fill=accent, width=2)
        draw.line(((8, 2), (13, 7), (4, 16)), fill=accent, width=2)
    elif label.startswith("gps"):
        draw.line(((3, 4), (15, 16)), fill=ink, width=2)
        draw.polygon(((6, 2), (10, 6), (6, 10), (2, 6)), outline=ink)
        draw.polygon(((13, 9), (17, 13), (13, 17), (9, 13)), outline=ink)
        if label != "gps-search":
            draw.arc((7, 7, 15, 17), 30, 150, fill=accent, width=2)
        if label == "gps-fix":
            draw.arc((5, 8, 17, 20), 30, 150, fill=accent, width=2)
    elif label.startswith("sd"):
        stroke = style["rim"] if label == "sd-idle" else ink
        draw.polygon(((4, 3), (11, 3), (14, 6), (14, 18), (4, 18)), outline=stroke, width=2)
        for x in (6, 8, 10):
            draw.line((x, 6, x, 9), fill=stroke)
        if label == "sd":
            draw.line((7, 14, 11, 14), fill=accent, width=2)
    elif label == "clock":
        draw.ellipse((3, 5, 16, 18), outline=ink, width=2)
        draw.line(((10, 7), (10, 12), (13, 14)), fill=accent, width=1)
    elif label == "picture":
        draw.rounded_rectangle((2, 5, 18, 17), radius=2, outline=ink)
        draw.ellipse((12, 7, 14, 9), fill=accent)
        draw.polygon(((4, 15), (8, 10), (11, 13), (13, 11), (16, 15)), fill=accent)
    elif label == "radio":
        draw.line((4, 6, 16, 2), fill=ink)
        draw.rounded_rectangle((2, 7, 18, 18), radius=2, outline=ink)
        draw.ellipse((4, 10, 9, 15), outline=accent)
        draw.line((12, 10, 16, 10), fill=accent)
        draw.line((12, 13, 16, 13), fill=ink)
        draw.line((12, 16, 16, 16), fill=ink)
    elif label == "sound":
        draw.arc((0, 5, 9, 17), 285, 75, fill=ink, width=1)
        draw.arc((0, 8, 5, 14), 285, 75, fill=accent, width=1)
        draw.rectangle((0, 10, 1, 12), fill=accent)
    else:
        raise ValueError(f"Status label needs the badge renderer: {label}")
    return image


def status_badge(label, style, size, font):
    image = Image.new("RGB", size, style["status_matte"])
    draw = ImageDraw.Draw(image)
    width, height = size
    draw.rounded_rectangle((1, 3, width - 2, height - 4), radius=4,
                           fill=style["well"], outline=style["rim"])
    if label == "usb-com":
        compact = font.font_variant(size=8)
        draw.text((width // 2, 7), "USB", font=compact, anchor="mm", fill=style["active_edge"])
        draw.text((width // 2, 15), "COM", font=compact, anchor="mm", fill=style["ink"])
    else:
        draw.text((width // 2, height // 2), "VOX", font=font, anchor="mm", fill=style["active_edge"])
    return image


def chip(label, state, style, size, font):
    width, height = size
    image = Image.new("RGB", size, style["matte"])
    draw = ImageDraw.Draw(image)
    active = state == "active"
    bounds = (3, 1, width - 4, height - 2)
    draw.rounded_rectangle(
        bounds, radius=(height - 2) // 2, fill=style["active"] if active else style["idle"],
        outline=style["active_edge"] if active else None,
    )
    draw.text((width // 2, height // 2), label, font=font, anchor="mm",
              fill=style["active_ink"] if active else style["ink"])
    return image


def generate(outdir, font_path, component1, component4, *, compare=True):
    config = json.loads(Path(__file__).with_name("operator.json").read_text(encoding="utf-8"))
    originals = {"component1": component1.read_bytes(), "component4": component4.read_bytes()}
    layout = Layout(originals)
    c1, c4 = originals["component1"], originals["component4"]
    widgets = native_widgets(c1)
    small = ImageFont.truetype(str(font_path), 11)
    outdir.mkdir(parents=True)

    edits = []
    for bank, colors in enumerate(STYLES):
        offset = THEME_BASE + bank * THEME_STRIDE
        style = colors | {"status_matte": tuple(rgb_row(c1[offset:offset + 2], "rgb565be"))}
        for role, label, size, state in widgets:
            selector = {"kind": "image", "id": image_id(c1, bank, role), "preserve": []}
            target = layout.resolve(selector)
            if (target.raster.width, target.raster.height) != size:
                raise ValueError(f"Unexpected geometry for {target.label}")
            if state == "battery":
                image = battery(label, style, size)
            elif label in ("usb-com", "vox"):
                image = status_badge(label, style, size, small)
            elif state == "status":
                image = status_icon(label, style, size)
            else:
                image = chip(label, state, style, size, small)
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
    edits.extend(frequency_edits(outdir, layout, font_path))

    recipe = {"edits": edits}
    (outdir / "recipe.json").write_text(json.dumps(recipe, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    if compare:
        patch = create_patch(layout, compile_artwork(layout, recipe, outdir))
        _, modified, _ = checked_patch(originals, patch)
        write_comparisons(outdir, font_path, layout, modified)


def write_comparisons(outdir, font_path, layout, modified):
    c1 = layout.originals["component1"]
    cells = [rect(c1, offset) for offset in (0x120, 0x178, 0x370, 0x978, 0x138, 0x150, 0x160)]
    ids = [{name: image_id(c1, bank, role) for name, role in (
        ("battery", 124), ("active", 248), ("idle", 254), ("vfo", 424),
        ("bt", 128), ("gps", 238), ("sd", 419),
    )} for bank in range(2)]
    small = ImageFont.truetype(str(font_path), 11)
    comparisons(outdir / "comparison", layout, modified, ids, cells, proof_geometry(c1), small)
    widget_comparisons(outdir / "comparison", layout, modified, native_widgets(c1), small)
