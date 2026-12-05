"""Render a local 320 × 240 menu study using firmware glyph masks."""

import json
import re

from .localization import measure, read_fonts
from .resources import gray_levels, rgb_png


WIDTH, HEIGHT = 320, 240
LABEL_X, LABEL_LIMIT = 32, 292
DEFAULT_COLORS = {
    "background": "#0c1724",
    "row": "#142337",
    "selected": "#1c3c53",
    "text": "#ebf5fa",
    "accent": "#69ddf1",
}


def parse_colors(overrides):
    if not isinstance(overrides, dict) or overrides.keys() - DEFAULT_COLORS.keys():
        raise ValueError("Use background, row, selected, text, or accent color keys")
    colors = DEFAULT_COLORS | overrides
    if not all(isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value)
               for value in colors.values()):
        raise ValueError("Colors must be six-digit #RRGGBB values")
    return {name: bytes.fromhex(value[1:]) for name, value in colors.items()}


def fill_rect(canvas, left, top, width, height, color):
    row = color * width
    for y in range(top, top + height):
        start = (y * WIDTH + left) * 3
        canvas[start:start + len(row)] = row


def draw_text(canvas, data, glyphs, left, top, ink, background, bottom):
    if None in glyphs:
        return
    for glyph in glyphs:
        raster = glyph.raster
        if left >= LABEL_LIMIT:
            break
        if raster:
            for index, row in enumerate(raster.rows(data)):
                y = top + glyph.top + index
                if y >= bottom:
                    break
                for x, gray in enumerate(gray_levels(row, raster.pixel_format, raster.width), left):
                    if x >= LABEL_LIMIT:
                        break
                    start = (y * WIDTH + x) * 3
                    canvas[start:start + 3] = bytes(
                        (foreground * (255 - gray) + base * gray) // 255
                        for foreground, base in zip(ink, background)
                    )
        left += glyph.advance


def render_menu(pixels, font, title_glyphs, lines, colors, canvas_height, *, selected=0):
    canvas = bytearray(colors["background"] * (WIDTH * canvas_height))
    fill_rect(canvas, 20, 19, 3, 26, colors["accent"])
    draw_text(canvas, pixels, title_glyphs, LABEL_X, 18, colors["text"], colors["background"], 50)
    for index, glyphs in enumerate(lines):
        top = 56 + 34 * index
        background = colors["selected"] if index == selected else colors["row"]
        fill_rect(canvas, 20, top, 280, 30, background)
        if index == selected:
            fill_rect(canvas, 20, top, 3, 30, colors["accent"])
        draw_text(canvas, pixels, glyphs, LABEL_X, top + max(0, (30 - font.line_height) // 2),
                  colors["text"], background, top + 30)

    stride = WIDTH * 3
    rows = (canvas[i:i + stride] for i in range(0, len(canvas), stride))
    return rgb_png(WIDTH, canvas_height, rows)


def checked_text(value, field):
    if not isinstance(value, str) or not 1 <= len(value) <= 128 or not value.isprintable():
        raise ValueError(f"{field} must have 1–128 printable characters")
    return value


def menu_proof(component1, component4, config, outdir, *, preview_pixels=None):
    if not isinstance(config, dict):
        raise ValueError("Menu configuration must be a JSON object")
    release, fonts = read_fonts(component1, component4)
    font_index = config.get("font", 3)
    if type(font_index) is not int or not 0 <= font_index < len(fonts):
        raise ValueError("Font must be a native record index between 0 and 8")
    font = fonts[font_index]
    colors = parse_colors(config.get("colors", {}))
    canvas_height = config.get("height", HEIGHT)
    if type(canvas_height) is not int or canvas_height not in (240, 280):
        raise ValueError("Preview height must be 240 or 280")
    pixels = component4 if preview_pixels is None else preview_pixels
    title = checked_text(config.get("title"), "Title")
    entries = config.get("entries")
    if not isinstance(entries, list) or not 1 <= len(entries) <= 5:
        raise ValueError("Provide 1–5 menu entries")

    reports = []
    lines = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Each menu entry must be an object")
        source = checked_text(entry.get("source"), "Source label")
        translation = checked_text(entry.get("translation"), "Translation")
        offset = entry.get("offset")
        if isinstance(offset, str):
            offset = int(offset, 0)
        if type(offset) is not int or offset < 0:
            raise ValueError("Source offset must be a nonnegative integer")
        source_bytes = source.encode("ascii") + b"\0"
        if not component1.startswith(source_bytes, offset):
            raise ValueError(f"Source label does not match component 1 at 0x{offset:x}")

        glyphs, widths = measure(font, component4, translation)
        encoded = widths["shift_jis_bytes_with_nul"]
        advance = widths["advance_px"]
        reports.append({
            "offset": offset,
            "source": source,
            "translation": translation,
            "source_bytes_with_nul": len(source_bytes),
            **widths,
            "fits_original_byte_span": encoded is not None and encoded <= len(source_bytes),
            "fits_preview_width": advance is not None and advance <= LABEL_LIMIT - LABEL_X,
        })
        lines.append(glyphs)

    title_glyphs, title_measure = measure(font, component4, title)
    preview = render_menu(pixels, font, title_glyphs, lines, colors, canvas_height)
    report = {
        "release": release,
        "font": font_index,
        "font_line_height_px": font.line_height,
        "preview": "menu.png",
        "preview_colors": {name: "#" + value.hex() for name, value in colors.items()},
        "preview_label_width_px": LABEL_LIMIT - LABEL_X,
        "preview_row_height_px": 30,
        "font_fits_preview_row_height": font.line_height <= 30,
        "title": {"text": title, **title_measure},
        "entries": reports,
    }
    outdir.mkdir(parents=True)
    (outdir / "menu.png").write_bytes(preview)
    (outdir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    return report
