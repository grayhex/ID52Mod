"""Draw Inter numerals and baseline-locked UI text inside verified native metrics."""

from PIL import Image, ImageDraw, ImageFont

from id52mod.localization import RUSSIAN


ASCII_PRINTABLE = "".join(chr(code) for code in range(0x21, 0x7F))
# Baseline-locked Inter-SemiBold sizes matched to each stock UI font's
# cap-height, x-height and descender metrics (verified on ID-52 1.26 and 1.27).
# Font 0 (34 px gray2) covers Power OFF, Charging, FM/DR headings & large dialogs;
# Cyrillic cells in stock Fonts 0/3/4 are ~28% wider than ASCII, so RUSSIAN uses a
# sleeker point size (22.0 pt in Font 0, 14.5 pt in Font 3, 18.5 pt in Font 4).
UI_FONT_SPECS = (
    (0, 26.0, 28, ASCII_PRINTABLE),
    (0, 22.0, 28, RUSSIAN),
    (2, 14.0, 15, ASCII_PRINTABLE),
    (3, 18.0, 18, ASCII_PRINTABLE),
    (3, 14.5, 17, RUSSIAN),
    (4, 22.0, 23, ASCII_PRINTABLE),
    (4, 18.5, 22, RUSSIAN),
)


def glyph_masks(glyphs, font_path):
    oversample = 4
    source = ImageFont.truetype(str(font_path), 64 * oversample)
    masks = {}
    for character in glyphs:
        left, top, right, bottom = source.getbbox(character)
        mask = Image.new("L", (right - left, bottom - top), 255)
        ImageDraw.Draw(mask).text((-left, -top), character, font=source, fill=0)
        masks[character] = mask.crop(mask.point(lambda value: 255 - value).getbbox())

    digits = [character for character in glyphs if character != "."]
    baseline = min(glyph.top + glyph.raster.height for glyph in glyphs.values())
    scale = min(
        min((glyphs[character].raster.width - 2) / masks[character].width,
            (baseline - glyphs[character].top) / masks[character].height)
        for character in digits
    )
    for character, glyph in glyphs.items():
        raster = glyph.raster
        mask = masks[character]
        width = min(raster.width - 2, max(1, round(mask.width * scale)))
        height = min(baseline - glyph.top, max(1, round(mask.height * scale)))
        fitted = mask.resize((width, height), Image.Resampling.LANCZOS)
        cell = Image.new("L", (raster.width, raster.height), 255)
        cell.paste(fitted, ((raster.width - width) // 2, baseline - glyph.top - height))
        yield character, cell


def frequency_edits(outdir, layout, font_path):
    for size, glyphs in enumerate(layout.frequency_glyphs):
        for character, mask in glyph_masks(glyphs, font_path):
            name = f"frequency-{size}-{ord(character):02x}.png"
            mask.save(outdir / name)
            yield {"selector": {"kind": "frequency-glyph", "size": size, "character": character},
                   "png": name}


def render_native_glyph(ttf_4x, character, line_height, baseline, glyph):
    """Render one glyph on a fixed baseline without per-character vertical scaling."""
    scale = 4
    width, height = glyph.raster.width, glyph.raster.height
    pad_x = max(width, line_height) * scale
    canvas_w = pad_x * 3
    canvas_h = (line_height + 8) * scale
    origin_y = (baseline + 4) * scale
    high = Image.new("L", (canvas_w, canvas_h), 255)
    ImageDraw.Draw(high).text((pad_x, origin_y), character, font=ttf_4x, fill=0, anchor="ls")
    bbox = high.point(lambda value: 255 - value).getbbox()
    if bbox is None:
        return Image.new("L", (width, height), 255)
    left, top, right, bottom = bbox
    ink_w = right - left
    band = high.crop((left, 4 * scale, right, (4 + line_height) * scale))
    target_w = max(1, round(ink_w / scale))
    max_w = max(1, width - (1 if width >= 6 else 0))
    if target_w > max_w:
        target_w = max_w
    resized = band.resize((target_w, line_height), Image.Resampling.LANCZOS)
    resized = resized.point(lambda value: 255 if value >= 248 else value)
    ink_box = resized.point(lambda value: 255 if value < 240 else 0).getbbox()
    shift_y = 0
    if ink_box is not None:
        r_top, r_bottom = ink_box[1], ink_box[3]
        if r_top < glyph.top:
            shift_y = glyph.top - r_top
        elif r_bottom > glyph.top + height:
            shift_y = (glyph.top + height) - r_bottom
            if r_top + shift_y < glyph.top:
                sub = band.crop((0, max(0, top - 4 * scale), ink_w, min(line_height * scale, bottom - 4 * scale)))
                sub_h = min(height, max(1, round(sub.height / scale)))
                sub = sub.resize((target_w, sub_h), Image.Resampling.LANCZOS)
                cell = Image.new("L", (width, height), 255)
                cell.paste(sub, ((width - target_w) // 2, (height - sub_h) // 2))
                return cell
    line_img = Image.new("L", (width, line_height), 255)
    line_img.paste(resized, ((width - target_w) // 2, shift_y))
    return line_img.crop((0, glyph.top, width, glyph.top + height))


def ui_font_edits(outdir, layout, font_path):
    """Generate baseline-locked Inter-SemiBold glyphs for Fonts 2, 3 and 4."""
    pixels = layout.originals["component4"]
    for font_id, point_size, baseline, characters in UI_FONT_SPECS:
        font = layout.fonts[font_id]
        ttf_4x = ImageFont.truetype(str(font_path), round(point_size * 4))
        for character in characters:
            glyph = font.glyph(pixels, character)
            if glyph is None or glyph.raster is None:
                continue
            selector = {"kind": "glyph", "font": font_id, "character": character}
            layout.resolve(selector)
            cell = render_native_glyph(ttf_4x, character, font.line_height, baseline, glyph)
            name = f"glyph-f{font_id}-{ord(character):04x}.png"
            cell.save(outdir / name)
            yield {"selector": selector, "png": name}
