"""Render private 1× operator and Band Scope fixtures from compiled resources."""

from io import BytesIO
import math
import random

from PIL import Image, ImageDraw

from id52mod.resources import Raster, rgb_row
from id52mod.ui_patch import PALETTE_COLORS, THEME_BASE, THEME_STRIDE, WATERFALL_BASE, WATERFALL_COLORS


FRAME = (320, 280)


def theme_words(component, bank):
    start = THEME_BASE + bank * THEME_STRIDE
    end = start + 2 * (max(PALETTE_COLORS.values()) + 1)
    words = rgb_row(component[start:end], "rgb565be")
    return [tuple(words[i:i + 3]) for i in range(0, len(words), 3)]


def image(data, raster):
    with Image.open(BytesIO(raster.png(data))) as preview:
        return preview.copy()


def fixture():
    """Deterministic sample levels for the 31-bin, 40-row display path."""
    rng = random.Random(52)
    history = []
    for row in range(40):
        center = 15 + 1.5 * math.sin(row / 9)
        levels = [
            min(255, int(18 + rng.randrange(16)
                         + 221 * math.exp(-((x - center) / 1.7) ** 2)
                         + 115 * math.exp(-((x - 9) / 1.3) ** 2)
                         + 135 * math.exp(-((x - 24) / 1.2) ** 2)))
            for x in range(31)
        ]
        history.append(levels)
    return history


def plot(canvas, component, bank):
    colors = theme_words(component, bank)
    grid, center, signal = (colors[PALETTE_COLORS[name]] for name in ("scope.grid", "scope.center", "scope.signal"))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 159, 319, 161), fill=grid)
    draw.rectangle((162, 164, 163, 188), fill=center)
    draw.rectangle((24, 189, 301, 190), fill=grid)
    for x in range(27, 298, 45):
        draw.rectangle((x, 191, x + 1, 194), fill=grid)

    samples = fixture()
    palette_bank = 1 - bank
    palette = WATERFALL_BASE + palette_bank * 2 * WATERFALL_COLORS
    heat = rgb_row(component[palette:palette + WATERFALL_COLORS * 2], "rgb565be")
    for column, sample in enumerate(samples[0]):
        x = 24 + column * 9
        height = min(8, (sample + 31) // 32) * 3
        draw.rectangle((x, 188 - height, x + 7, 187), fill=signal)
    for row, samples_at_time in enumerate(samples):
        y = 197 + row * 2
        for column, sample in enumerate(samples_at_time):
            x = 24 + column * 9
            rgb = tuple(heat[sample * 3:sample * 3 + 3])
            draw.rectangle((x, y, x + 7, y + 1), fill=rgb)


def screen(layout, data, bank, ids, cells, small, large, *, modern, scope):
    c1, c4 = data["component1"], data["component4"]
    matte = theme_words(c1, bank)[2]
    canvas = Image.new("RGB", FRAME, matte)
    draw = ImageDraw.Draw(canvas)
    dark = bank == 1
    ink, muted = ("#ffebc5", "#c5a77d") if dark else ("#49331c", "#705539")
    panel, edge = ("#17120d", "#49331c") if dark else ("#f7ebd7", "#cfb68d")
    if not modern:
        ink, muted = ("#ffffff", "#bdbdbd") if dark else ("#111111", "#464646")

    battery, channel, vfo = (cell[:2] for cell in cells)
    positions = {"battery": battery, "active": channel, "vfo": vfo}
    if not scope:
        positions["idle"] = (channel[0], channel[1] + 162)
    if modern:
        draw.line((0, 23, 319, 23), fill=edge)
        draw.rounded_rectangle((2, 67, 317, 143), radius=8, fill=panel, outline=edge)
        if not scope:
            draw.rounded_rectangle((2, 228, 317, 275), radius=8, fill=panel, outline=edge)
    for role, origin in positions.items():
        canvas.paste(image(c4, layout.images[ids[role]]), origin)
    draw.text((315, 8), "12:34", font=small, fill=muted, anchor="ra")
    draw.text((15, 81), "145.500", font=large, fill=ink)
    draw.text((312, 106), "FM", font=small, fill=muted, anchor="ra")

    if scope:
        draw.text((15, 124), "Спектр" if modern else "Band Scope", font=small, fill=ink)
        draw.text((309, 124), "±125 kHz", font=small, fill=muted, anchor="ra")
        plot(canvas, c1, bank)
    else:
        for index in range(14):
            x = 16 + index * 13
            tone = (ink if index < 8 else muted) if modern else ink
            if index < 8:
                draw.rounded_rectangle((x, 124, x + 9, 129), radius=2, fill=tone)
            elif modern:
                draw.rounded_rectangle((x, 124, x + 9, 129), radius=2, outline=edge)
        draw.text((15, 232), "433.500", font=large, fill=ink)
        draw.text((312, 252), "FM", font=small, fill=muted, anchor="ra")
    return canvas


def comparisons(outdir, layout, modified, ids, cells, small, large):
    outdir.mkdir()
    for bank in range(2):
        for scope in (False, True):
            board = Image.new("RGB", (652, 304), "#241c13")
            title = ImageDraw.Draw(board)
            for column, data in enumerate((layout.originals, modified)):
                x = column * 332
                title.text((x + 5, 5), ("Stock resources · fixture", "Night Amber · fixture")[column],
                           font=small, fill="#ffebc5")
                board.paste(screen(layout, data, bank, ids[bank], cells, small, large,
                                   modern=bool(column), scope=scope), (x, 24))
            name = "scope" if scope else "dual-watch"
            board.save(outdir / f"{name}-bank-{bank}.png")

    strip = Image.new("RGB", (600, 114), "#241c13")
    draw = ImageDraw.Draw(strip)
    for column, data in enumerate((layout.originals, modified)):
        component = data["component1"]
        x = column * 290 + 12
        draw.text((x, 5), ("Stock palette", "Night Amber")[column], font=small, fill="#ffebc5")
        for bank in range(2):
            y = 27 + 44 * bank
            raster = Raster(WATERFALL_BASE + bank * WATERFALL_COLORS * 2, WATERFALL_COLORS, 1)
            strip.paste(image(component, raster).resize((256, 22), Image.Resampling.NEAREST), (x, y))
    strip.save(outdir / "waterfall-palettes.png")
