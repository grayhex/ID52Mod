"""Author UI-05 Band Scope arrows, mode badges, and operating scan/meter chrome."""

from io import BytesIO
import struct

from PIL import Image, ImageDraw, ImageFont

from id52mod.resources import rgb_row
from id52mod.ui_inventory import THEME_ROLES
from id52mod.ui_patch import PALETTE_COLORS, RAMP_LENGTH, RAMP_START, THEME_BASE, THEME_STRIDE


MAGENTA_KEY = 0xF81F

UI05_TABLE_RECORDS = (
    (0x59F3C, 412, "marker-up", (14, 8), "scope-arrow", [MAGENTA_KEY]),
    (0x59F4C, 413, "edge-left", (8, 14), "scope-arrow", [MAGENTA_KEY]),
    (0x59F5C, 414, "edge-right", (8, 14), "scope-arrow", [MAGENTA_KEY]),
    (0x3AA30, 415, "F", (14, 17), "scope-badge", []),
    (0x3AA40, 416, "S", (14, 19), "scope-badge", []),
    (0x40D14, 390, "meter-mute", (52, 20), "meter-mute", []),
    (0x40C08, 231, "auto-reply", (26, 20), "auto-reply", []),
)


def ui05_widget_specs(component):
    """Return all 7 traced UI-05 dual-bank roles verified against component 1 tables."""
    specs = []
    for table_offset, expected_role, label, size, kind, preserve in UI05_TABLE_RECORDS:
        role, x, y = struct.unpack_from(">I2H", component, table_offset)
        if (role, x, y) != (expected_role, 0, 0):
            raise ValueError(f"Unexpected UI-05 widget record at 0x{table_offset:x}")
        specs.append((role, label, size, kind, preserve))
    return specs


def draw_scope_arrow(c4, raster, bank):
    """Recolor a color-keyed Band Scope arrow while preserving every 0xF81F key pixel."""
    matte_word = 0xFFFF if bank == 0 else 0x0000
    core_rgb = (217, 107, 31) if bank == 0 else (245, 166, 35)
    bevel_rgb = (234, 166, 119) if bank == 0 else (135, 89, 18)
    halo_rgb = (255, 255, 255) if bank == 0 else (0, 0, 0)
    key_rgb = (255, 0, 255)

    image = Image.new("RGB", (raster.width, raster.height))
    pixels = image.load()
    for y in range(raster.height):
        row_off = raster.offset + y * raster.row_size
        for x in range(raster.width):
            word, = struct.unpack_from(">H", c4, row_off + x * 2)
            if word == MAGENTA_KEY:
                pixels[x, y] = key_rgb
            elif word == matte_word:
                pixels[x, y] = halo_rgb
            elif word == 0xEB21:
                pixels[x, y] = core_rgb
            else:
                pixels[x, y] = bevel_rgb
    return image


def draw_ui05_widget(label, kind, size, style, font):
    """Render an opaque UI-05 Band Scope mode badge or operating scan/meter badge."""
    w, h = size
    cx, cy = w // 2, h // 2
    image = Image.new("RGB", size, style["matte"])
    draw = ImageDraw.Draw(image)

    if kind == "scope-badge":
        draw.rounded_rectangle((1, 1, w - 2, h - 2), radius=3,
                               fill=style["mode"], outline=style["mode_edge"], width=1)
        badge_font = font.font_variant(size=10)
        draw.text((cx, cy), label, font=badge_font, anchor="mm", fill=style["mode_ink"])
    elif kind == "meter-mute":
        draw.rounded_rectangle((1, 2, w - 2, h - 3), radius=3,
                               fill=style["well"], outline=style["low"], width=1)
        # Compact speaker cone on left + crisp red mute cross
        draw.polygon(((6, 8), (9, 8), (13, 5), (13, 14), (9, 11), (6, 11)), fill=style["ink"])
        draw.line((15, 7, 20, 12), fill=style["low"], width=2)
        draw.line((20, 7, 15, 12), fill=style["low"], width=2)
        mute_font = font.font_variant(size=8)
        draw.text((35, cy), "MUTE", font=mute_font, anchor="mm", fill=style["low"])
    elif kind == "auto-reply":
        draw.rounded_rectangle((1, 2, w - 2, h - 3), radius=3,
                               fill=style["well"], outline=style["rim"], width=1)
        a_font = font.font_variant(size=10)
        draw.text((8, cy), "A", font=a_font, anchor="mm", fill=style["ink"])
        draw.polygon(((18, 4), (14, 10), (17, 10), (15, 15), (21, 9), (18, 9)), fill=style["accent"])
    else:
        raise ValueError(f"Unknown UI-05 widget kind: {kind}")
    return image


def ui05_edits(outdir, layout, font_path, styles):
    """Generate all 14 verified UI-05 PNGs and return their recipe edit records."""
    c1, c4 = layout.originals["component1"], layout.originals["component4"]
    specs = ui05_widget_specs(c1)
    small = ImageFont.truetype(str(font_path), 11)
    edits = []
    for bank, style in enumerate(styles):
        for role, label, size, kind, preserve in specs:
            image_id, = struct.unpack_from(">I", c1, THEME_BASE + bank * THEME_STRIDE + THEME_ROLES + role * 4)
            selector = {"kind": "image", "id": image_id, "preserve": list(preserve)}
            target = layout.resolve(selector)
            if (target.raster.width, target.raster.height) != size:
                raise ValueError(f"Unexpected UI-05 geometry for role {role} (ID {image_id})")
            if kind == "scope-arrow":
                rendered = draw_scope_arrow(c4, target.raster, bank)
            else:
                rendered = draw_ui05_widget(label, kind, size, style, small)
            name = f"image-{image_id:03d}.png"
            rendered.save(outdir / name)
            edits.append({"selector": selector, "png": name})
    return edits


def write_ui05_comparisons(outdir, layout, modified, font_path):
    """Export 1x before/after sheets for UI-05 roles, scope palette words, and Ramp 2."""
    c1 = layout.originals["component1"]
    specs = ui05_widget_specs(c1)
    small = ImageFont.truetype(str(font_path), 11)
    palette_keys = ("scope.grid", "scope.center", "scope.signal", "scope.sweep", "scope.border")

    def open_img(data, image_id):
        with Image.open(BytesIO(layout.images[image_id].png(data["component4"]))) as im:
            return im.copy()

    for bank, theme in enumerate(("Daylight / Teal", "Night / Amber")):
        bg = "#edf1f0" if bank == 0 else "#15171b"
        ink = "#142024" if bank == 0 else "#d8cfc0"
        row_h = 30
        height = 36 + (len(specs) + len(palette_keys) + 1) * row_h + 12
        board = Image.new("RGB", (460, height), bg)
        draw = ImageDraw.Draw(board)
        draw.text((10, 8), f"{theme} · UI-05 Scope & Scan Assets (Stock -> Patched)", font=small, fill=ink)
        y = 36
        for role, label, _, kind, _ in specs:
            image_id, = struct.unpack_from(">I", c1, THEME_BASE + bank * THEME_STRIDE + THEME_ROLES + role * 4)
            draw.text((10, y + 6), f"ID {image_id:03d} (r{role}) · {label}", font=small, fill=ink)
            orig = open_img(layout.originals, image_id)
            mod = open_img(modified, image_id)
            board.paste(orig, (220, y + max(0, (row_h - orig.height) // 2)))
            board.paste(mod, (320, y + max(0, (row_h - mod.height) // 2)))
            y += row_h

        for key in palette_keys:
            w_idx = PALETTE_COLORS[key]
            off = THEME_BASE + bank * THEME_STRIDE + 2 * w_idx
            orig_rgb = tuple(rgb_row(layout.originals["component1"][off:off + 2], "rgb565be"))
            mod_rgb = tuple(rgb_row(modified["component1"][off:off + 2], "rgb565be"))
            draw.text((10, y + 6), f"word {w_idx:2d} · {key}", font=small, fill=ink)
            draw.rectangle((220, y + 4, 286, y + 22), fill=orig_rgb, outline="#666666")
            draw.rectangle((320, y + 4, 386, y + 22), fill=mod_rgb, outline="#666666")
            y += row_h

        # Ramp 2 (SKIP / PSKIP / WX)
        ramp_off = THEME_BASE + bank * THEME_STRIDE + RAMP_START + 2 * RAMP_LENGTH
        draw.text((10, y + 6), "ramp  2 · SKIP / PSKIP", font=small, fill=ink)
        for x0, data in ((220, layout.originals), (320, modified)):
            row = rgb_row(data["component1"][ramp_off:ramp_off + RAMP_LENGTH], "rgb565be")
            for step in range(16):
                rgb = tuple(row[step * 3:step * 3 + 3])
                draw.rectangle((x0 + step * 4, y + 4, x0 + step * 4 + 3, y + 22), fill=rgb)
        board.save(outdir / f"ui05-scope-scan-bank-{bank}.png")
