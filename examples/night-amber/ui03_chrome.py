"""Author UI-03 settings, list chrome, recording, audio, FM radio and key-hint assets."""

from io import BytesIO
import struct

from PIL import Image, ImageDraw, ImageFont

from id52mod.localization import measure
from id52mod.resources import rgb_row
from id52mod.ui_inventory import THEME_ROLES
from id52mod.ui_labels import LanguageOptionTableTarget, label_text, resolve_label
from id52mod.ui_patch import RAMP_LENGTH, RAMP_START, THEME_BASE, THEME_STRIDE

from icons import selected_row_gradient


SET_CONCEPTS = (
    "tone-control", "scan", "dtmf", "function", "my-station", "dv-memory",
    "dv-set", "speech", "qso-log", "connectors", "display", "sounds",
    "time-set", "sd-card", "bluetooth", "others", "folder",
    "bt-headset", "bt-headset-connected", "bt-icom-headset", "bt-icom-headset-connected",
    "bt-tablet", "bt-tablet-connected", "scope-set",
)

UI03_MISC = (
    (176, "right-indicator", (12, 34), "list-selected"),
    (369, "folder", (36, 34), "header"),
    (406, "rec", (16, 16), "rec-small"),
    (407, "pause", (16, 16), "rec-small"),
    (408, "rec", (25, 34), "rec-large"),
    (409, "play", (25, 34), "rec-large"),
    (410, "mic", (20, 34), "rec-large"),
    (411, "cancel", (15, 34), "rec-large"),
    (426, "on", (34, 34), "speaker"),
    (427, "mute", (34, 34), "speaker"),
    (428, "on", (21, 21), "speaker"),
    (429, "mute", (21, 21), "speaker"),
    (421, "FM RADIO", (84, 16), "fm-radio"),
    (422, "FM РАДИО", (71, 16), "fm-radio"),
    (131, "144", (31, 20), "band-freq"),
    (133, "430", (31, 20), "band-freq"),
    (132, "144", (27, 18), "band-freq"),
    (134, "430", (27, 18), "band-freq"),
    (149, "144", (27, 18), "band-freq"),
    (150, "430", (27, 18), "band-freq"),
    (244, "QUICK", (61, 28), "softkey"),
    (245, "PTT", (39, 28), "softkey"),
    (246, "ENT", (39, 28), "softkey"),
)


def ui03_widget_specs(component):
    """Return all 75 traced UI-03 dual-bank roles verified against component 1 tables."""
    for base, expected in (
        (0x40C60, (406, 407)),
        (0x40DB8, (131, 133)),
        (0x40DD0, (132, 134)),
        (0x433F8, (427, 426, 429, 428)),
    ):
        for idx, role in enumerate(expected):
            if struct.unpack_from(">I2H", component, base + idx * 8) != (role, 0, 0):
                raise ValueError(f"Unexpected UI-03 widget record at 0x{base + idx * 8:x}")
    specs = []
    for idx, name in enumerate(SET_CONCEPTS):
        specs.append((257 + idx, name, (36, 34), "set-normal"))
        specs.append((283 + idx, name, (36, 34), "set-selected"))
    for role, label, kind in (
        (281, "unchecked", "checkbox-normal"),
        (282, "checked", "checkbox-normal"),
        (307, "unchecked", "checkbox-selected"),
        (308, "checked", "checkbox-selected"),
    ):
        specs.append((role, label, (36, 34), kind))
    specs.extend(UI03_MISC)
    return specs


def _stock_row_gradient(pixels, raster):
    """Copy column x=0 across the full width so selected-row icons blend with zero seam."""
    size = (raster.width, raster.height)
    image = Image.new("RGB", size)
    draw = ImageDraw.Draw(image)
    for y in range(raster.height):
        offset = raster.offset + y * raster.row_size
        rgb = tuple(rgb_row(pixels[offset:offset + 2], "rgb565be"))
        draw.line((0, y, raster.width - 1, y), fill=rgb)
    return image


def _stock_corner_rgb(pixels, raster):
    return tuple(rgb_row(pixels[raster.offset:raster.offset + 2], "rgb565be"))


def draw_set_icon(name, base_image, fg, accent, muted, font):
    """Draw one 36x34 Settings/List icon in clean line-art + Inter style."""
    image = base_image.copy()
    draw = ImageDraw.Draw(image)
    w, h = image.size
    cx, cy = w // 2, h // 2
    tiny = font.font_variant(size=9)
    micro = font.font_variant(size=8)

    if name == "tone-control":
        draw.line((5, cy, 30, cy), fill=muted, width=1)
        pts = [(6, cy), (9, cy - 6), (12, cy - 8), (15, cy - 6), (18, cy),
               (21, cy + 6), (24, cy + 8), (27, cy + 6), (30, cy)]
        draw.line(pts, fill=accent, width=2, joint="curve")
    elif name == "scan":
        draw.ellipse((5, 13, 16, 24), outline=fg, width=2)
        draw.ellipse((19, 13, 30, 24), outline=fg, width=2)
        draw.ellipse((8, 16, 13, 21), fill=accent)
        draw.ellipse((22, 16, 27, 21), fill=accent)
        draw.line((9, 13, 12, 8, 15, 8), fill=fg, width=2)
        draw.line((26, 13, 23, 8, 20, 8), fill=fg, width=2)
        draw.line((15, 13, 20, 13), fill=accent, width=2)
    elif name == "dtmf":
        for row in range(3):
            for col in range(3):
                x0 = 8 + col * 7
                y0 = 6 + row * 7
                draw.rounded_rectangle((x0, y0, x0 + 4, y0 + 4), radius=1,
                                       fill=accent if (row == 1 and col == 1) else fg)
        draw.rectangle((15, 27, 19, 29), fill=muted)
    elif name == "function":
        draw.line((9, 25, 23, 11), fill=fg, width=3)
        draw.arc((19, 5, 29, 15), 40, 290, fill=accent, width=2)
        draw.line((9, 9, 25, 25), fill=accent, width=2)
        draw.rectangle((7, 7, 13, 12), fill=fg)
    elif name == "my-station":
        draw.ellipse((cx - 5, 6, cx + 5, 16), outline=accent, width=2)
        draw.pieslice((cx - 10, 18, cx + 10, 34), 180, 360, outline=fg, width=2)
    elif name == "dv-memory":
        draw.rounded_rectangle((5, 9, 16, 27), radius=2, outline=fg, width=2)
        draw.line((8, 4, 8, 9), fill=fg, width=2)
        draw.rectangle((8, 12, 13, 16), fill=accent)
        draw.text((25, 19), "CS", font=tiny, anchor="mm", fill=accent)
    elif name == "dv-set":
        draw.text((12, 17), "DV", font=tiny, anchor="mm", fill=accent)
        draw.line((24, 11, 24, 26), fill=fg, width=2)
        draw.arc((20, 6, 28, 13), 130, 50, fill=fg, width=2)
    elif name == "speech":
        draw.ellipse((7, 8, 17, 18), outline=fg, width=2)
        draw.pieslice((5, 20, 19, 32), 180, 360, outline=fg, width=2)
        draw.arc((19, 11, 25, 21), 300, 60, fill=accent, width=2)
        draw.arc((22, 8, 30, 24), 300, 60, fill=accent, width=2)
    elif name == "qso-log":
        draw.rounded_rectangle((7, 5, 29, 29), radius=2, outline=fg, width=2)
        for x in (11, 16, 21, 25):
            draw.line((x, 3, x, 7), fill=accent, width=2)
        draw.text((18, 19), "LOG", font=micro, anchor="mm", fill=accent)
    elif name == "connectors":
        draw.line((12, 6, 12, 13), fill=accent, width=2)
        draw.rectangle((9, 13, 15, 22), outline=fg, width=2)
        draw.line((12, 22, 12, 28), fill=fg, width=2)
        draw.rectangle((21, 7, 27, 13), outline=accent, width=2)
        draw.rectangle((20, 13, 28, 22), outline=fg, width=2)
        draw.line((24, 22, 24, 28), fill=fg, width=2)
    elif name == "display":
        draw.rounded_rectangle((5, 6, 30, 23), radius=2, outline=fg, width=2)
        draw.rectangle((8, 9, 27, 20), fill=accent)
        draw.line((18, 23, 18, 27), fill=fg, width=2)
        draw.line((12, 27, 24, 27), fill=fg, width=2)
    elif name == "sounds":
        draw.ellipse((9, 21, 16, 27), fill=accent)
        draw.line((15, 23, 15, 8, 25, 11), fill=fg, width=2)
        draw.ellipse((20, 19, 27, 25), fill=accent)
        draw.line((25, 21, 25, 11), fill=fg, width=2)
    elif name == "time-set":
        draw.ellipse((7, 6, 29, 28), outline=fg, width=2)
        draw.line((18, 10, 18, 17, 23, 20), fill=accent, width=2)
    elif name == "sd-card":
        shape = ((10, 5), (22, 5), (26, 9), (26, 28), (10, 28))
        draw.polygon(shape, outline=fg, width=2)
        for x in (13, 16, 19):
            draw.line((x, 7, x, 11), fill=accent, width=1)
        draw.text((18, 20), "SD", font=tiny, anchor="mm", fill=accent)
    elif name == "bluetooth":
        draw.line((17, 6, 17, 28, 24, 22, 11, 11), fill=accent, width=2)
        draw.line((17, 6, 24, 12, 11, 23), fill=accent, width=2)
    elif name == "others":
        draw.rounded_rectangle((5, 9, 30, 25), radius=4, outline=accent, width=2)
        draw.text((18, 17), "etc.", font=tiny, anchor="mm", fill=fg)
    elif name == "folder":
        draw.polygon(((5, 9), (14, 9), (17, 12), (30, 12), (30, 26), (5, 26)),
                     outline=accent, width=2)
        draw.line((6, 16, 29, 16), fill=fg, width=1)
    elif name.startswith("bt-headset") or name.startswith("bt-icom-headset"):
        draw.arc((8, 6, 28, 26), 180, 360, fill=fg, width=2)
        draw.rounded_rectangle((6, 14, 11, 23), radius=2, fill=accent)
        draw.rounded_rectangle((25, 14, 30, 23), radius=2, fill=accent)
        if "connected" in name:
            draw.polygon(((21, 4), (16, 11), (20, 11), (17, 16), (24, 9), (20, 9)), fill=accent)
        if "icom" in name:
            draw.text((18, 28), "IC", font=micro, anchor="mm", fill=fg)
    elif name.startswith("bt-tablet"):
        draw.rounded_rectangle((10, 6, 26, 28), radius=2, outline=fg, width=2)
        draw.rectangle((13, 9, 23, 23), outline=accent, width=1)
        draw.point((18, 26), fill=accent)
        if "connected" in name:
            draw.polygon(((23, 4), (18, 11), (22, 11), (19, 16), (26, 9), (22, 9)), fill=accent)
    elif name == "scope-set":
        draw.rounded_rectangle((5, 7, 30, 27), radius=2, outline=fg, width=2)
        for idx, bh in enumerate((4, 8, 12, 7, 10, 5)):
            x0 = 8 + idx * 3
            draw.rectangle((x0, 24 - bh, x0 + 1, 24), fill=accent)
    else:
        raise ValueError(f"Unknown settings icon: {name}")
    return image


def draw_ui03_widget(role, label, kind, size, bank, style, base_image, font):
    """Render one UI-03 asset using the unified Daylight / Teal or Night / Amber system."""
    w, h = size
    cx, cy = w // 2, h // 2
    sel_fg = "#ffffff" if bank == 0 else "#0e1012"

    if kind == "set-normal":
        return draw_set_icon(label, base_image, style["ink"], style["accent"], style["muted"], font)
    if kind == "set-selected":
        sel_accent = "#ffffff" if bank == 0 else "#0e1012"
        sel_muted = "#c8e8e8" if bank == 0 else "#4a3310"
        return draw_set_icon(label, base_image, sel_fg, sel_accent, sel_muted, font)
    if kind == "header":
        return draw_set_icon("folder", base_image, "#ffffff" if bank == 0 else "#f5a623",
                             "#d8eef0" if bank == 0 else "#f2c46d", style["muted"], font)

    image = base_image.copy()
    draw = ImageDraw.Draw(image)

    if kind in ("checkbox-normal", "checkbox-selected"):
        fg = sel_fg if kind == "checkbox-selected" else style["ink"]
        accent = sel_fg if kind == "checkbox-selected" else style["accent"]
        draw.rounded_rectangle((8, 7, 27, 26), radius=3, outline=fg, width=2)
        if label == "checked":
            draw.line((12, 17, 16, 22, 24, 11), fill=accent, width=3, joint="curve")
    elif kind == "list-selected":
        # Crisp filled triangle matching unselected chevrons with 1-px inset vs Bank-0 role 12
        # (so distinct stock pairs 11 vs 194 and 30 vs 582 stay distinct under UI-06).
        draw.polygon(((2, cy - 6), (w - 3, cy), (2, cy + 6)), fill=sel_fg)
    elif kind == "rec-small":
        if label == "rec":
            draw.ellipse((2, 2, 13, 13), fill=style["low"])
        else:
            draw.rounded_rectangle((3, 2, 6, 13), radius=1, fill=style["accent"])
            draw.rounded_rectangle((9, 2, 12, 13), radius=1, fill=style["accent"])
    elif kind == "rec-large":
        if label == "rec":
            draw.ellipse((3, 7, 21, 25), fill=style["low"])
        elif label == "play":
            draw.polygon(((5, 7), (21, 17), (5, 27)), fill=style["accent"])
        elif label == "mic":
            draw.rounded_rectangle((6, 5, 14, 19), radius=4, outline=style["accent"], width=2)
            draw.arc((3, 12, 17, 24), 0, 180, fill=style["ink"], width=2)
            draw.line((10, 24, 10, 29), fill=style["ink"], width=2)
            draw.line((6, 29, 14, 29), fill=style["ink"], width=2)
        else:  # cancel
            draw.line((3, 10, 12, 24), fill=style["low"], width=3)
            draw.line((12, 10, 3, 24), fill=style["low"], width=3)
    elif kind == "speaker":
        if w >= 30:
            draw.polygon(((6, 13), (12, 13), (19, 7), (19, 26), (12, 20), (6, 20)),
                         outline=style["ink"], width=2)
            if label == "on":
                draw.arc((19, 11, 25, 22), 300, 60, fill=style["accent"], width=2)
                draw.arc((21, 7, 30, 26), 300, 60, fill=style["accent"], width=2)
            else:
                draw.line((7, 7, 27, 27), fill=style["low"], width=3)
        else:
            draw.polygon(((3, 8), (7, 8), (11, 4), (11, 16), (7, 12), (3, 12)),
                         outline=style["ink"], width=1)
            if label == "on":
                draw.arc((11, 6, 16, 14), 300, 60, fill=style["accent"], width=2)
                draw.arc((13, 4, 19, 16), 300, 60, fill=style["accent"], width=1)
            else:
                draw.line((4, 4, 17, 17), fill=style["low"], width=2)
    elif kind == "fm-radio":
        draw.rounded_rectangle((1, 1, w - 2, h - 2), radius=4,
                               fill=style["active"], outline=style["active_edge"])
        fm_font = font.font_variant(size=10)
        draw.text((cx, cy), label, font=fm_font, anchor="mm", fill=style["active_ink"])
    elif kind == "band-freq":
        draw.rounded_rectangle((1, 1, w - 2, h - 2), radius=3,
                               fill=style["well"], outline=style["rim"])
        bf_font = font.font_variant(size=10 if h <= 18 else 11)
        draw.text((cx, cy), label, font=bf_font, anchor="mm", fill=style["ink"])
    elif kind == "softkey":
        draw.rounded_rectangle((1, 2, w - 2, h - 3), radius=5,
                               fill=style["well"], outline=style["accent"], width=1)
        key_font = font.font_variant(size=11)
        draw.text((cx, cy), label, font=key_font, anchor="mm", fill=style["ink"])
    else:
        raise ValueError(f"Unknown UI-03 widget kind: {kind}")
    return image


def ui03_edits(outdir, layout, font_path, styles):
    """Generate all 150 verified UI-03 PNGs and return their recipe edit records."""
    c1, c4 = layout.originals["component1"], layout.originals["component4"]
    specs = ui03_widget_specs(c1)
    small = ImageFont.truetype(str(font_path), 11)
    edits = []
    for bank, style in enumerate(styles):
        for role, label, size, kind in specs:
            image_id, = struct.unpack_from(">I", c1, THEME_BASE + bank * THEME_STRIDE + THEME_ROLES + role * 4)
            selector = {"kind": "image", "id": image_id, "preserve": []}
            target = layout.resolve(selector)
            if (target.raster.width, target.raster.height) != size:
                raise ValueError(f"Unexpected UI-03 geometry for role {role} (ID {image_id})")
            if kind in ("set-selected", "checkbox-selected", "list-selected"):
                base = selected_row_gradient(size, bank, y_offset=1, row_height=37)
            elif kind in ("header", "softkey"):
                base = Image.new("RGB", size, _stock_corner_rgb(c4, target.raster))
            else:
                base = Image.new("RGB", size, style["matte"])
            rendered = draw_ui03_widget(role, label, kind, size, bank, style, base, small)
            name = f"image-{image_id:03d}.png"
            rendered.save(outdir / name)
            edits.append({"selector": selector, "png": name})
    return edits


def write_ui03_comparisons(outdir, layout, modified, font_path):
    """Export 1x before/after sheets for all 75 UI-03 roles across both themes."""
    c1 = layout.originals["component1"]
    specs = ui03_widget_specs(c1)
    small = ImageFont.truetype(str(font_path), 11)
    settings_specs = [s for s in specs if s[3].startswith(("set-", "checkbox-")) or s[0] == 369]
    chrome_specs = [s for s in specs if s not in settings_specs]

    def open_img(data, image_id):
        with Image.open(BytesIO(layout.images[image_id].png(data["component4"]))) as im:
            return im.copy()

    for bank, theme in enumerate(("Daylight / Teal", "Night / Amber")):
        bg = "#edf1f0" if bank == 0 else "#15171b"
        ink = "#142024" if bank == 0 else "#d8cfc0"
        for sheet_name, group in (("ui03-settings", settings_specs), ("ui03-chrome", chrome_specs)):
            cols = 2
            rows = (len(group) + cols - 1) // cols
            row_h = 42
            col_w = 390
            board = Image.new("RGB", (cols * col_w, 28 + rows * row_h), bg)
            draw = ImageDraw.Draw(board)
            draw.text((8, 6), f"{theme} · {sheet_name} (Stock -> Patched)", font=small, fill=ink)
            for idx, (role, label, _, kind) in enumerate(group):
                col = idx // rows
                row = idx % rows
                x0 = col * col_w + 8
                y0 = 28 + row * row_h
                image_id, = struct.unpack_from(">I", c1, THEME_BASE + bank * THEME_STRIDE + THEME_ROLES + role * 4)
                draw.text((x0, y0 + 10), f"{image_id} · {label}", font=small, fill=ink)
                orig = open_img(layout.originals, image_id)
                mod = open_img(modified, image_id)
                board.paste(orig, (x0 + 195, y0 + max(0, (36 - orig.height) // 2)))
                board.paste(mod, (x0 + 290, y0 + max(0, (36 - mod.height) // 2)))
            board.save(outdir / f"{sheet_name}-bank-{bank}.png")

    _write_native_list_proofs(outdir, layout, modified)


def _draw_ramp_text(canvas, layout, modified, font, text, x, y, bank, ramp_idx):
    """Composite native 4-bpp Font 3 glyphs using the actual patched component 1 RGB565 ramp."""
    c1, c4 = modified["component1"], modified["component4"]
    ramp_off = THEME_BASE + bank * THEME_STRIDE + RAMP_START + ramp_idx * RAMP_LENGTH
    ramp_rgb = rgb_row(c1[ramp_off:ramp_off + RAMP_LENGTH], "rgb565be")
    palette = [tuple(ramp_rgb[i * 3:i * 3 + 3]) for i in range(16)]
    glyphs, _ = measure(font, c4, text)
    px = canvas.load()
    cx = x
    for glyph in glyphs:
        if glyph is None:
            cx += 6
            continue
        if glyph.raster is None:
            cx += glyph.advance
            continue
        r = glyph.raster
        data = c4[r.offset:r.offset + r.row_size * r.height]
        for gy in range(r.height):
            row_start = gy * r.row_size
            for gx in range(r.width):
                byte = data[row_start + (gx // 2)]
                nibble = (byte >> 4) if (gx % 2 == 0) else (byte & 0x0F)
                dx, dy = cx + gx, y + glyph.top + gy
                if 0 <= dx < canvas.width and 0 <= dy < canvas.height and nibble < 15:
                    px[dx, dy] = palette[nibble]
        cx += glyph.advance + 1


def _render_native_list_screen(layout, modified, bank, title, page_label, rows, selected_idx, *, with_icons=True):
    """Render a 1x (320x280) native list screen from patched component1 & component4 bytes."""
    c1, c4 = modified["component1"], modified["component4"]
    font3 = layout.fonts[3]
    bg = (255, 255, 255) if bank == 0 else (0, 0, 0)
    hdr_bg = (90, 118, 122) if bank == 0 else (56, 62, 68)
    divider = (196, 206, 208) if bank == 0 else (56, 56, 60)

    def load_img(img_id):
        with Image.open(BytesIO(layout.images[img_id].png(c4))) as im:
            return im.copy()

    canvas = Image.new("RGB", (320, 280), bg)
    draw = ImageDraw.Draw(canvas)
    # Header bar (top 36 px)
    draw.rectangle((0, 0, 319, 35), fill=hdr_bg)
    draw.line((0, 36, 319, 36), fill=divider)
    _draw_ramp_text(canvas, layout, modified, font3, title, 8, 7, bank, 14 if bank == 0 else 4)
    _draw_ramp_text(canvas, layout, modified, font3, page_label, 272, 9, bank, 14 if bank == 0 else 4)

    strip_id = 15 if bank == 0 else 34
    strip_img = load_img(strip_id)
    chev_norm_id = 10 if bank == 0 else 29
    chev_sel_id = 11 if bank == 0 else 30
    chev_norm = load_img(chev_norm_id)
    chev_sel = load_img(chev_sel_id)
    # Color-key matte for unselected chevron (img 10 preserves 0xFFFF, img 29 preserves 0x0000)
    row_y0 = 37
    row_h = 38
    for idx, (label, set_concept_idx) in enumerate(rows):
        y = row_y0 + idx * row_h
        is_sel = idx == selected_idx
        if is_sel:
            for x in range(304):
                canvas.paste(strip_img, (x, y))
        else:
            draw.line((0, y + row_h - 1, 303, y + row_h - 1), fill=divider)
        text_x = 10
        if with_icons and set_concept_idx is not None:
            role = (283 if is_sel else 257) + set_concept_idx
            icon_id, = struct.unpack_from(">I", c1, THEME_BASE + bank * THEME_STRIDE + THEME_ROLES + role * 4)
            canvas.paste(load_img(icon_id), (4, y + 1))
            text_x = 46
        _draw_ramp_text(canvas, layout, modified, font3, label, text_x, y + 8, bank, 12 if is_sel else 10)
        if with_icons:
            canvas.paste(chev_sel if is_sel else chev_norm, (288, y + 1))

    # Right scrollbar track
    draw.rectangle((305, 37, 319, 279), fill=(224, 232, 232) if bank == 0 else (28, 32, 36))
    draw.rectangle((307, 48, 317, 136), fill=(13, 122, 122) if bank == 0 else (180, 150, 96))
    return canvas


def _write_native_list_proofs(outdir, layout, modified):
    """Export 1x (320x280) SET 2/3 & Language list proofs reproducing Issue #48 owner photos."""
    set_rows_en = [
        ("SPEECH", SET_CONCEPTS.index("speech")),
        ("DTMF/T-CALL", SET_CONCEPTS.index("dtmf")),
        ("QSO/RX Log", SET_CONCEPTS.index("qso-log")),
        ("Function", SET_CONCEPTS.index("function")),
        ("Display", SET_CONCEPTS.index("display")),
        ("Sounds", SET_CONCEPTS.index("sounds")),
    ]
    # Reproduces Owner Photo 3 (Daylight, Function selected) and Owner Photo 1 (Night, SPEECH selected)
    _render_native_list_screen(
        layout, modified, 0, "SET", "2/3", set_rows_en, selected_idx=3, with_icons=True,
    ).save(outdir / "list-proof-set-bank-0.png")
    _render_native_list_screen(
        layout, modified, 1, "SET", "2/3", set_rows_en, selected_idx=0, with_icons=True,
    ).save(outdir / "list-proof-set-bank-1.png")

    # Decode live option strings from the patched isolated language table when present.
    table_target = LanguageOptionTableTarget()
    c1_mod = modified["component1"]
    table_bytes = c1_mod[table_target.offset:table_target.offset + table_target.size]
    if table_bytes != b"\xff" * table_target.size:
        en0, en1, ru0, ru1 = table_target.decode_labels(table_bytes)
    else:
        en0, en1, ru0, ru1 = ("English", "Japanese", "English", "Русский")

    def _live_label(label_id, fallback):
        try:
            tgt = resolve_label(c1_mod, label_id)
            return label_text(c1_mod[tgt.offset:tgt.offset + tgt.size])
        except ValueError:
            return fallback

    # Reproduces Owner Photo 2 (Night System Language) & Daylight Russian Display Language
    _render_native_list_screen(
        layout, modified, 0, _live_label("display.language", "Язык интерфейса"), "1/1",
        [(ru0, None), (ru1, None)], selected_idx=1, with_icons=False,
    ).save(outdir / "list-proof-lang-bank-0.png")
    _render_native_list_screen(
        layout, modified, 1, "System Language", "1/1", [(en0, None), (en1, None)], selected_idx=1, with_icons=False,
    ).save(outdir / "list-proof-lang-bank-1.png")
    set_rows_ru = [
        (_live_label("set.speech.item", "Озвучка"), SET_CONCEPTS.index("speech")),
        (_live_label("set.function.item", "Функции"), SET_CONCEPTS.index("function")),
        (_live_label("set.display.item", "Дисплей"), SET_CONCEPTS.index("display")),
        (_live_label("set.sounds.item", "Звуки"), SET_CONCEPTS.index("sounds")),
        (_live_label("set.sd.item", "SD-карта"), SET_CONCEPTS.index("sd-card")),
        (_live_label("set.others.item", "Прочее"), SET_CONCEPTS.index("others")),
    ]
    _render_native_list_screen(
        layout, modified, 1, "Настройки", "2/3", set_rows_ru, selected_idx=2, with_icons=True,
    ).save(outdir / "list-proof-set-ru-bank-1.png")
