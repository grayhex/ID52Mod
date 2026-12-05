"""Draw Inter numerals inside the verified native frequency metrics."""

from PIL import Image, ImageDraw, ImageFont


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
