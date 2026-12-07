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

from operator_preview import comparisons, verify_gallery_links, widget_comparisons
from ru_localization import ru_string_pool_edits
from typography import frequency_edits
from ui03_chrome import ui03_edits, write_ui03_comparisons
from ui05_scope import ui05_edits, write_ui05_comparisons


GEOMETRY_TABLE = 0x159A8
THEME_ROLES = 0x4CC
BATTERIES = ((121, "empty"), (122, "one"), (123, "two"), (124, "three"),
             (126, "blue"), (127, "bolt"), (125, "low"))
CHANNELS = ("MAIN", "A", "B", "AP", "TM", None, "MAIN", "A", "B", "TM")
MODES = ("DR", "VFO", "MR", "CALL", "WX")

STYLES = (
    {"matte": "#ffffff", "rim": "#495d63", "well": "#f4f6f5",
     "active": "#0b4e59", "active_edge": "#083e47", "active_ink": "#ffffff",
     "idle": "#6f8286", "idle_edge": "#5d7074", "idle_ink": "#f4f6f5",
     "mode": "#ffffff", "mode_edge": "#1f3138", "mode_ink": "#1b2b32",
     "accent": "#0b5e65", "status_accent": "#223036", "ink": "#1d2930",
     "muted": "#5c6f73", "status_muted": "#36464a",
     "bars": "#223036", "low": "#c93b32", "status_low": "#9e1f19", "blue": "#2468b2"},
    {"matte": "#000000", "rim": "#7d6033", "well": "#141619",
     "active": "#f5a615", "active_edge": "#f5a615", "active_ink": "#0c0e11",
     "idle": "#1f1b15", "idle_edge": "#4d3e28", "idle_ink": "#a68e6d",
     "mode": "#000000", "mode_edge": "#c89428", "mode_ink": "#e8bd60",
     "accent": "#f5a615", "status_accent": "#f5a615", "ink": "#e6d8c0",
     "muted": "#82735f", "status_muted": "#a08e74",
     "bars": "#f5a615", "low": "#e85444", "blue": "#5bb4e8"},
)


def rect(component, offset):
    return struct.unpack_from(">4H", component, GEOMETRY_TABLE + offset)


def rect_slot(component, table_offset):
    slot, = struct.unpack_from(">I", component, table_offset)
    return rect(component, slot * 8)


def operating_layouts(component):
    """Extract traced 1.26/1.27 coordinates for all five operating screen states."""
    shift, = struct.unpack_from(">H", component, GEOMETRY_TABLE + 0x1E2)
    meter_x, meter_y = rect(component, 0x248)[:2]
    segments = component[0x73E4:0x73EA]

    def meter_pos(layout_bank, case):
        _, y_shift, _, _ = rect_slot(component, 0x5A960 + layout_bank * 0x30 + case * 4)
        return (meter_x, meter_y + y_shift)

    def mode_pos(layout_bank, case):
        va, flags = struct.unpack_from(">2I", component, 0x5A9F0 + layout_bank * 0x60 + case * 8)
        compact = bool((flags >> 24) & 0xFF)
        _, y_shift, _, _ = struct.unpack_from(">4H", component, va - 0xFFE00000)
        base = rect(component, 0x398 if compact else 0x370)
        return (base[0], base[1] + y_shift), compact, y_shift

    def freq_row(table, row):
        record = table + row * 28
        bounds = rect_slot(component, record + 4)
        size, ramp = struct.unpack_from(">2I", component, record + 0x10)
        return bounds, size, ramp

    single_mode_pos, _, single_mode_shift = mode_pos(0, 2)
    dual_a_mode_pos, _, _ = mode_pos(0, 0)
    dual_b_mode_pos, _, _ = mode_pos(0, 5)
    dual_b_main_mode_pos, _, dual_b_main_shift = mode_pos(0, 1)
    dual_a_sub_mode_pos, _, _ = mode_pos(0, 4)
    scope_mode_pos, _, _ = mode_pos(2, 2)
    ch_base = rect(component, 0x378)
    mem_name_rect = rect_slot(component, 0x3E9F0 + 4)
    mem_name_font, mem_name_ramp = struct.unpack_from(">2I", component, 0x3E9F0 + 0x10)
    skip_rect = rect_slot(component, 0x3FFE0 + 4)
    skip_font, skip_ramp = struct.unpack_from(">2I", component, 0x3FFE0 + 8)
    dr_to_name_font, = struct.unpack_from(">I", component, 0x3C040 + 0x0C)
    dr_to_call_font, = struct.unpack_from(">I", component, 0x3BFC0 + 0x0C)
    dr_from_name_font, = struct.unpack_from(">I", component, 0x3C740 + 0x0C)
    dr_from_freq_font, = struct.unpack_from(">I", component, 0x3C8E0 + 0x0C)
    dr_from_call_font, = struct.unpack_from(">I", component, 0x3C640 + 0x0C)
    meter_left_base = rect(component, 0x240)
    single_meter_shift = rect_slot(component, 0x5A960 + 2 * 4)[1]

    return {
        "status_bar": rect(component, 0x08),
        "canvas": rect(component, 0x30),
        "battery": rect(component, 0x120)[:2],
        "bt": rect(component, 0x138)[:2],
        "gps": rect(component, 0x150)[:2],
        "sd": rect(component, 0x160)[:2],
        "band_chip": rect(component, 0x178),
        "rf_mode": rect(component, 0x188),
        "dup": rect(component, 0x198),
        "tone": rect(component, 0x1A0),
        "top_extra": rect(component, 0x1A8),
        "att": rect(component, 0x1B0),
        "rec_slot": rect(component, 0x1B8),
        "dual_shift": shift,
        "dual_divider_a": rect_slot(component, 0x40E9C),
        "dual_divider_b": rect_slot(component, 0x40EA0),
        "segments": segments,
        "single": {
            "freq": freq_row(0x3DE20, 1),
            "meter": meter_pos(0, 2),
            "meter_left": (meter_left_base[0], meter_left_base[1] + single_meter_shift),
            "mode_chip": single_mode_pos,
            "bottom_clock": rect(component, 0x1738),
        },
        "dual_watch": {
            "freq_a": freq_row(0x3DE20, 0),
            "freq_b": freq_row(0x3DE20, 3),
            "meter_a": meter_pos(0, 0),
            "meter_b": meter_pos(0, 5),
            "mode_a": dual_a_mode_pos,
            "mode_b": dual_b_mode_pos,
        },
        "dual_watch_b": {
            "freq_a": freq_row(0x3DE20, 3),
            "freq_b": freq_row(0x3DE20, 0),
            "b_shift": dual_b_main_shift,
            "meter_a": meter_pos(0, 4),
            "meter_b": meter_pos(0, 1),
            "mode_a": dual_a_sub_mode_pos,
            "mode_b": dual_b_main_mode_pos,
        },
        "memory": {
            "freq": freq_row(0x3DE20, 0),
            "name_rect": mem_name_rect,
            "name_font": mem_name_font,
            "name_ramp": mem_name_ramp,
            "meter": meter_pos(0, 2),
            "meter_left": (meter_left_base[0], meter_left_base[1] + single_meter_shift),
            "mode_chip": single_mode_pos,
            "ch_rect": (ch_base[0], ch_base[1] + single_mode_shift,
                        ch_base[2], ch_base[3] + single_mode_shift),
            "skip_rect": skip_rect,
            "skip_font": skip_font,
            "skip_ramp": skip_ramp,
        },
        "dr": {
            "frame": rect_slot(component, 0x3B700),
            "h_divider": rect_slot(component, 0x3B6C0),
            "v_divider": rect_slot(component, 0x3B6E0),
            "to_bg": rect_slot(component, 0x3BD60),
            "to_icon": rect_slot(component, 0x3BD40),
            "to_name": rect_slot(component, 0x3C040 + 4),
            "to_name_font": dr_to_name_font,
            "to_call": rect_slot(component, 0x3BFC0 + 4),
            "to_call_font": dr_to_call_font,
            "from_bg": rect_slot(component, 0x3C180),
            "from_icon": rect_slot(component, 0x3C160),
            "from_name": rect_slot(component, 0x3C740 + 4),
            "from_name_font": dr_from_name_font,
            "from_freq": rect_slot(component, 0x3C8E0 + 4),
            "from_freq_font": dr_from_freq_font,
            "from_call": rect_slot(component, 0x3C640 + 4),
            "from_call_font": dr_from_call_font,
            "meter": meter_pos(0, 2),
            "mode_chip": single_mode_pos,
        },
        "scope": {
            "freq": freq_row(0x3E600, 0),
            "meter": meter_pos(2, 2),
            "mode_chip": scope_mode_pos,
            "waterfall": rect(component, 0x1A18),
            "center": rect(component, 0x18C8),
            "bar0": rect(component, 0x1918),
            "sweep": rect(component, 0x1A50),
            "arrow_up": rect(component, 0x1920),
            "arrow_left": rect(component, 0x1928),
            "arrow_right": rect(component, 0x1930),
            "border": tuple(rect(component, 0x1938 + i * 8) for i in range(4)),
            "edge_left": rect(component, 0x1958),
            "edge_right": rect(component, 0x1960),
            "badge_f": rect(component, 0x1AC8),
            "badge_s": rect(component, 0x1AD0),
            "wf_tick_left": rect(component, 0x1A70),
            "wf_tick_right": rect(component, 0x1A80),
        },
        "scope_nowf": {
            "center": rect(component, 0x1778),
            "bar0": rect(component, 0x17C8),
            "sweep": rect(component, 0x1A38),
            "arrow_up": rect(component, 0x17D0),
            "arrow_left": rect(component, 0x17D8),
            "arrow_right": rect(component, 0x17E0),
            "border": tuple(rect(component, 0x17E8 + i * 8) for i in range(4)),
            "edge_left": rect(component, 0x1808),
            "edge_right": rect(component, 0x1810),
            "badge_f": rect(component, 0x1AA8),
            "badge_s": rect(component, 0x1AB0),
        },
    }


def proof_geometry(component):
    """Resolve the normal-size Dual Watch sample and the 14-segment meter."""
    layouts = operating_layouts(component)
    shift = layouts["dual_shift"]
    freq_a = layouts["dual_watch"]["freq_a"]
    freq_b = layouts["dual_watch"]["freq_b"]
    frequencies = [
        (freq_a[0], freq_a[1], 0, freq_a[2]),
        (freq_b[0], freq_b[1], shift, freq_b[2]),
    ]
    meters = [layouts["dual_watch"]["meter_a"], layouts["dual_watch"]["meter_b"]]
    return frequencies, meters, layouts["segments"], shift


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
    # Qualified channel-detail compact badges (roles 174 MR and 148 CALL),
    # pixel-identical in stock firmware to operating compact-mode roles 389 and 130.
    result.extend(((174, "MR", (43, 16), "mode"), (148, "CALL", (43, 16), "mode")))
    # Qualified D-STAR / DR TO and FROM widgets (roles 179-190, 201-210, 221-230).
    dr_to_variants = ("group", "person", "local", "reply", "server")
    dr_tables = (
        (0x3AD48, (179, 180), ("from-idle", "from-selected"), (53, 19), "dr-from"),
        (0x3AB48, (181, 182, 183, 184, 185), dr_to_variants, (53, 38), "dr-to-idle"),
        (0x3AC38, (186, 187, 188, 189, 190), dr_to_variants, (53, 38), "dr-to-selected"),
        (0x3AA80, (201, 202, 203, 204, 205), dr_to_variants, (53, 23), "dr-to-idle"),
        (0x3ACB0, (206, 207, 208, 209, 210), dr_to_variants, (53, 23), "dr-to-selected"),
        (0x3AB98, (221, 222, 223, 224, 225), dr_to_variants, (53, 36), "dr-to-idle"),
        (0x3AC88, (226, 227, 228, 229, 230), dr_to_variants, (53, 36), "dr-to-selected"),
    )
    for base, expected_roles, labels, size, kind in dr_tables:
        for index, (expected, label) in enumerate(zip(expected_roles, labels)):
            role, x, y = struct.unpack_from(">I2H", component, base + index * 8)
            if (role, x, y) != (expected, 0, 0):
                raise ValueError("Unexpected DR widget record")
            result.append((role, label, size, kind))
    return result


def battery(state, style, size):
    image = Image.new("RGB", size, style["status_matte"])
    draw = ImageDraw.Draw(image)
    accent = style.get("status_accent", style["accent"])
    bars = style.get("status_accent", style["bars"])
    low = style.get("status_low", style["low"])
    outline = low if state == "low" else accent
    draw.rounded_rectangle((2, 5, 27, 16), radius=2, fill=style["well"], outline=outline)
    draw.rounded_rectangle((28, 8, 30, 13), radius=1, fill=outline)
    if state == "blue":
        draw.rectangle((4, 7, 25, 14), fill=style["blue"])
    elif state == "bolt":
        draw.polygon(((16, 6), (11, 11), (15, 11), (13, 15), (20, 10), (16, 10)),
                     fill=bars)
    elif state == "low":
        draw.rectangle((20, 7, 25, 14), fill=low)
    else:
        count = {"empty": 0, "one": 1, "two": 2, "three": 3}[state]
        for left in (20, 12, 4)[:count]:
            draw.rectangle((left, 7, left + 5, 14), fill=bars)
    return image


def status_icon(label, style, size):
    image = Image.new("RGB", size, style["status_matte"])
    draw = ImageDraw.Draw(image)
    ink = style["ink"]
    accent = style.get("status_accent", style["accent"])
    muted = style.get("status_muted", style["muted"])
    if label == "bt":
        draw.line(((8, 3), (8, 18), (13, 14), (4, 7)), fill=accent, width=2)
        draw.line(((8, 3), (13, 7), (4, 14)), fill=accent, width=2)
    elif label.startswith("gps"):
        body = muted if label == "gps-search" else ink
        draw.line(((4, 4), (15, 15)), fill=body, width=2)
        draw.polygon(((7, 3), (10, 6), (7, 9), (4, 6)), outline=body)
        draw.polygon(((13, 9), (16, 12), (13, 15), (10, 12)), outline=body)
        if label != "gps-search":
            draw.arc((6, 7, 14, 16), 35, 145, fill=accent, width=2)
        if label == "gps-fix":
            draw.arc((4, 8, 16, 19), 35, 145, fill=accent, width=2)
    elif label.startswith("sd"):
        shape = ((3, 3), (11, 3), (14, 6), (14, 18), (3, 18))
        if label == "sd":
            draw.polygon(shape, fill=accent)
            cut = style["active_ink"]
            for x in (5, 7, 9):
                draw.line((x, 4, x, 6), fill=cut)
            # Crisp 3×5 / 4×5 pixel "SD" micro-glyphs centered in the card body.
            draw.point((
                (5, 10), (6, 10), (7, 10), (5, 11), (5, 12), (6, 12), (7, 12),
                (7, 13), (5, 14), (6, 14), (7, 14),
                (9, 10), (10, 10), (11, 10), (9, 11), (12, 11), (9, 12), (12, 12),
                (9, 13), (12, 13), (9, 14), (10, 14), (11, 14),
            ), fill=cut)
        else:
            stroke = muted
            draw.polygon(shape, outline=stroke)
            for x in (5, 7, 9):
                draw.line((x, 5, x, 7), fill=stroke)
    elif label == "clock":
        draw.ellipse((3, 4, 16, 17), outline=ink, width=2)
        draw.line(((10, 7), (10, 11), (13, 13)), fill=accent, width=1)
    elif label == "picture":
        draw.rounded_rectangle((2, 4, 18, 17), radius=2, outline=ink)
        draw.ellipse((12, 6, 14, 8), fill=accent)
        draw.polygon(((4, 15), (8, 10), (11, 13), (13, 11), (16, 15)), fill=accent)
    elif label == "radio":
        draw.line((4, 6, 16, 2), fill=ink)
        draw.rounded_rectangle((2, 6, 18, 17), radius=2, outline=ink)
        draw.ellipse((4, 9, 9, 14), outline=accent)
        draw.line((12, 9, 16, 9), fill=accent)
        draw.line((12, 12, 16, 12), fill=ink)
        draw.line((12, 15, 16, 15), fill=ink)
    elif label == "sound":
        draw.arc((0, 4, 9, 17), 285, 75, fill=ink, width=1)
        draw.arc((0, 7, 5, 14), 285, 75, fill=accent, width=1)
        draw.rectangle((0, 9, 1, 12), fill=accent)
    else:
        raise ValueError(f"Status label needs the badge renderer: {label}")
    return image


def status_badge(label, style, size, font):
    image = Image.new("RGB", size, style["status_matte"])
    draw = ImageDraw.Draw(image)
    width, height = size
    accent = style.get("status_accent", style["accent"])
    draw.rounded_rectangle((1, 2, width - 2, height - 3), radius=3,
                           fill=style["well"], outline=style.get("status_muted", style["rim"]))
    if label == "usb-com":
        compact = font.font_variant(size=7)
        draw.text((width // 2, 7), "USB", font=compact, anchor="mm", fill=accent)
        draw.text((width // 2, 14), "COM", font=compact, anchor="mm", fill=style["ink"])
    else:
        draw.text((width // 2, height // 2), "VOX", font=font, anchor="mm", fill=accent)
    return image


def chip(label, state, style, size, font):
    width, height = size
    image = Image.new("RGB", size, style["matte"])
    draw = ImageDraw.Draw(image)
    bounds = (2, 1, width - 3, height - 2)
    pill_radius = max(4, (height - 4) // 2)
    if state == "active":
        fill, outline, text = style["active"], style["active_edge"], style["active_ink"]
        draw.rounded_rectangle(bounds, radius=pill_radius, fill=fill, outline=outline)
    elif state == "idle":
        fill, outline, text = style["idle"], style["idle_edge"], style["idle_ink"]
        draw.rounded_rectangle(bounds, radius=pill_radius, fill=fill, outline=outline)
    else:
        fill, outline, text = style["mode"], style["mode_edge"], style["mode_ink"]
        draw.rounded_rectangle(bounds, radius=pill_radius, fill=fill, outline=outline, width=1)
    draw.text((width // 2, height // 2), label, font=font, anchor="mm", fill=text)
    return image


def splash_logo_edit(outdir, layout, font_path, beta_label="beta 4.9"):
    """Update the shared Opening Picture logo (img 414, 168x76) with the firmware version banner."""
    from io import BytesIO
    import os

    label_tag = os.environ.get("ID52_BETA_LABEL", beta_label).strip()
    selector = {"kind": "image", "id": 414, "preserve": []}
    target = layout.resolve(selector)
    if (target.raster.width, target.raster.height) != (168, 76):
        raise ValueError("Unexpected splash logo geometry for image 414")
    with Image.open(BytesIO(target.raster.png(layout.originals["component4"]))) as src:
        stock_logo = src.convert("RGB")
    bbox = stock_logo.getbbox()
    if bbox is None:
        raise ValueError("Stock splash logo image 414 is empty")
    trimmed = stock_logo.crop(bbox)
    target_h = 46
    target_w = round(trimmed.width * target_h / trimmed.height)
    scaled = trimmed.resize((target_w, target_h), Image.Resampling.LANCZOS)

    canvas = Image.new("RGB", (168, 76), (0, 0, 0))
    canvas.paste(scaled, ((168 - target_w) // 2, 2))
    draw = ImageDraw.Draw(canvas)
    # Subtle warm-amber divider line separating iCOM logo from mod version banner.
    draw.line((14, 53, 153, 53), fill=(92, 62, 16), width=1)
    draw.line((42, 53, 125, 53), fill=(215, 148, 30), width=1)
    version_text = f"{layout.release} mod by grayhex {label_tag}" if label_tag else f"{layout.release} mod by grayhex"
    for pt in (11, 10, 9):
        vfont = ImageFont.truetype(str(font_path), pt)
        left, _, right, _ = vfont.getbbox(version_text)
        if right - left <= 162:
            break
    draw.text((84, 65), version_text, font=vfont, anchor="mm", fill=(245, 166, 35))
    name = "image-414.png"
    canvas.save(outdir / name)
    return {"selector": selector, "png": name}


def dr_widget(label, state, style, size, font):
    """Draw D-STAR / DR TO and FROM badges in unified Inter + line-icon style."""
    width, height = size
    selected = state == "dr-to-selected" or label == "from-selected"
    bg = style["select_matte"] if selected else style["matte"]
    fg = style["select_ink"] if selected else style["ink"]
    accent = style["select_ink"] if selected else style["accent"]
    image = Image.new("RGB", size, bg)
    draw = ImageDraw.Draw(image)
    cx = width // 2

    if state == "dr-from":
        from_font = font.font_variant(size=14)
        draw.text((cx, height // 2), "FROM", font=from_font, anchor="mm", fill=accent)
        return image

    compact = height <= 25
    to_font = font.font_variant(size=9 if compact else 13)
    draw.text((cx, 5 if compact else 8), "TO", font=to_font, anchor="mm", fill=accent)

    def draw_person(px, py, r, body_w, body_h, color):
        draw.ellipse((px - r, py - r, px + r, py + r), outline=color, width=1)
        draw.pieslice((px - body_w, py + r + 1, px + body_w, py + r + 1 + body_h * 2),
                      180, 360, outline=color, width=1)

    if compact:
        py = 14
        if label == "group":
            draw_person(cx - 8, py, 2, 4, 4, fg)
            draw_person(cx + 8, py, 2, 4, 4, fg)
            draw_person(cx, py + 1, 2, 5, 4, accent)
        elif label == "person":
            draw_person(cx, py, 2, 6, 5, fg)
        elif label == "local":
            draw_person(cx - 4, py, 2, 5, 5, fg)
            draw.ellipse((cx + 5, py, cx + 9, py + 4), fill=accent)
        elif label == "reply":
            draw_person(cx - 5, py, 2, 5, 5, fg)
            draw.line((cx + 10, py + 3, cx + 3, py + 3), fill=accent, width=2)
            draw.line((cx + 6, py, cx + 3, py + 3, cx + 6, py + 6), fill=accent, width=1)
        else:  # server / gateway
            draw.rounded_rectangle((cx - 9, py - 2, cx + 3, py + 6), radius=1, outline=fg)
            draw.line((cx - 5, py + 7, cx - 1, py + 7), fill=fg)
            draw.rectangle((cx + 5, py - 2, cx + 10, py + 7), outline=accent)
            draw.point((cx + 7, py), fill=accent)
    else:
        py = 21 if height >= 38 else 20
        if label == "group":
            draw_person(cx - 10, py, 3, 6, 7, fg)
            draw_person(cx + 10, py, 3, 6, 7, fg)
            draw_person(cx, py + 2, 3, 7, 7, accent)
        elif label == "person":
            draw_person(cx, py, 4, 9, 9, fg)
        elif label == "local":
            draw_person(cx - 5, py, 4, 8, 9, fg)
            draw.arc((cx + 4, py - 2, cx + 12, py + 8), 300, 60, fill=accent, width=2)
            draw.arc((cx + 7, py - 5, cx + 16, py + 11), 300, 60, fill=accent, width=1)
        elif label == "reply":
            draw_person(cx - 6, py, 4, 8, 9, fg)
            draw.line((cx + 13, py + 4, cx + 3, py + 4), fill=accent, width=2)
            draw.line((cx + 7, py, cx + 3, py + 4, cx + 7, py + 8), fill=accent, width=2)
        else:  # server / gateway
            draw.rounded_rectangle((cx - 12, py - 3, cx + 3, py + 8), radius=2, outline=fg, width=2)
            draw.line((cx - 7, py + 11, cx - 2, py + 11), fill=fg, width=2)
            draw.line((cx - 4, py + 8, cx - 4, py + 11), fill=fg, width=2)
            draw.rounded_rectangle((cx + 6, py - 3, cx + 13, py + 11), radius=1, outline=accent, width=2)
            draw.point((cx + 9, py), fill=accent)
            draw.line((cx + 8, py + 7, cx + 11, py + 7), fill=accent)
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
        select_offset = offset + 5 * 2
        style = colors | {
            "status_matte": tuple(rgb_row(c1[offset:offset + 2], "rgb565be")),
            "select_matte": tuple(rgb_row(c1[select_offset:select_offset + 2], "rgb565be")),
            "select_ink": "#ffffff" if bank == 0 else "#0e1012",
        }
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
            elif state.startswith("dr-"):
                image = dr_widget(label, state, style, size, small)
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
    edits.extend(ru_string_pool_edits(outdir, layout, font_path))
    edits.extend(frequency_edits(outdir, layout, font_path))
    edits.extend(ui03_edits(outdir, layout, font_path, STYLES))
    edits.extend(ui05_edits(outdir, layout, font_path, STYLES))
    edits.append(splash_logo_edit(outdir, layout, font_path))

    recipe = {"edits": edits}
    (outdir / "recipe.json").write_text(json.dumps(recipe, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    if compare:
        patch = create_patch(layout, compile_artwork(layout, recipe, outdir))
        _, modified, _ = checked_patch(originals, patch)
        write_comparisons(outdir, font_path, layout, modified)


def write_comparisons(outdir, font_path, layout, modified):
    c1 = layout.originals["component1"]
    layouts = operating_layouts(c1)
    ids = [{name: image_id(c1, bank, role) for name, role in (
        ("battery", 124), ("battery_low", 125), ("main_active", 247), ("active", 248), ("active_b", 249),
        ("idle_a", 253), ("idle", 254),
        ("vfo", 424), ("compact_vfo", 425), ("mr", 388), ("dr", 177),
        ("dr_to", 181), ("dr_from", 179),
        ("bt", 128), ("gps", 238), ("gps_search", 236), ("sd", 419), ("rec_small", 406),
        ("scope_up", 412), ("scope_left", 413), ("scope_right", 414),
        ("scope_f", 415), ("scope_s", 416), ("meter_mute", 390), ("auto_reply", 231),
    )} for bank in range(2)]
    small = ImageFont.truetype(str(font_path), 11)
    comparisons(outdir / "comparison", layout, modified, ids, layouts, small)
    widget_comparisons(outdir / "comparison", layout, modified, native_widgets(c1), small)
    write_ui03_comparisons(outdir / "comparison", layout, modified, font_path)
    write_ui05_comparisons(outdir / "comparison", layout, modified, font_path)
    # Render 1x (320x280) native Opening Picture splash proof at traced coords (76,69) & (76,163).
    from io import BytesIO
    splash_screen = Image.new("RGB", (320, 280), (0, 0, 0))
    for img_id, pos in ((414, (76, 69)), (416, (76, 163))):
        with Image.open(BytesIO(layout.images[img_id].png(modified["component4"]))) as im:
            splash_screen.paste(im.convert("RGB"), pos)
    splash_screen.save(outdir / "comparison" / "splash-proof.png")
    verify_gallery_links(outdir / "comparison" / "state-gallery.html")
