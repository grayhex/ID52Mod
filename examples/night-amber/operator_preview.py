"""Render private 1× operator and Band Scope fixtures from compiled resources."""

from html.parser import HTMLParser
from io import BytesIO
import math
from pathlib import Path
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

from id52mod.resources import Raster, rgb_row
from id52mod.ui_labels import label_text, resolve_label
from id52mod.ui_patch import (
    PALETTE_COLORS, RAMP_LENGTH, RAMP_START, THEME_BASE, THEME_STRIDE, WATERFALL_BASE, WATERFALL_COLORS,
)


FRAME = (320, 280)
THEMES = ("Daylight / Teal", "Night / Amber")
REFERENCE_SURFACES = (
    {"canvas": "#f4f6f5", "bar": "#e4eae9", "top": "#fafbfa", "bottom": "#eff3f2",
     "edge": "#cdd9d8", "gloss": "#ffffff", "rule": "#c5d2d1",
     "ink": "#142024", "main_ink": "#142024", "muted": "#5c6f73", "clock": "#142024"},
    {"canvas": "#0e1012", "bar": "#141619", "top": "#1c1f24", "bottom": "#15181c",
     "edge": "#2a2e33", "gloss": "#382a19", "rule": "#2a2e33",
     "ink": "#d8cfc0", "main_ink": "#f5a623", "muted": "#7a6f62", "clock": "#d8cfc0"},
)


def theme_words(component, bank):
    start = THEME_BASE + bank * THEME_STRIDE
    end = start + 2 * (max(PALETTE_COLORS.values()) + 1)
    words = rgb_row(component[start:end], "rgb565be")
    return [tuple(words[i:i + 3]) for i in range(0, len(words), 3)]


def image(data, raster):
    with Image.open(BytesIO(raster.png(data))) as preview:
        return preview.copy()


def fixture(bins=31):
    """Deterministic sample levels for the 31-bin or 41-bin, 40-row display path."""
    rng = random.Random(52 if bins == 31 else 152)
    center_base = bins // 2
    left_peak = round(bins * 9 / 31)
    right_peak = round(bins * 24 / 31)
    history = []
    for row in range(40):
        center = center_base + 1.5 * math.sin(row / 9)
        levels = [
            min(255, int(18 + rng.randrange(16)
                         + 221 * math.exp(-((x - center) / 1.7) ** 2)
                         + 115 * math.exp(-((x - left_peak) / 1.3) ** 2)
                         + 135 * math.exp(-((x - right_peak) / 1.2) ** 2)))
            for x in range(bins)
        ]
        history.append(levels)
    return history


def _paste_keyed(canvas, sprite, origin, key_rgb=(255, 0, 255)):
    """Composite a color-keyed RGB565 sprite (e.g. 0xF81F magenta key) onto canvas."""
    diff = ImageChops.difference(sprite, Image.new("RGB", sprite.size, key_rgb))
    mask = ImageChops.lighter(*diff.split()[:2])
    mask = ImageChops.lighter(mask, diff.getchannel("B")).point(lambda value: 255 if value else 0)
    canvas.paste(sprite, origin, mask)


def plot(canvas, layout, data, bank, ids, spec, *, waterfall=True, bins=31):
    """Render the traced 31-bin or 41-bin Band Scope (waterfall or no-waterfall)."""
    c1, c4 = data["component1"], data["component4"]
    colors = theme_words(c1, bank)
    grid, center, signal, sweep, border = (
        colors[PALETTE_COLORS[name]]
        for name in ("scope.grid", "scope.center", "scope.signal", "scope.sweep", "scope.border")
    )
    draw = ImageDraw.Draw(canvas)
    samples = fixture(bins=bins)

    # Active focus 4-edge border (0xfff0b782, theme word 46)
    for rect_bounds in spec["border"]:
        draw.rectangle(rect_bounds, fill=border)

    # [F] FIX and [S] Scroll opaque mode badges (0xfff0b836 / 0xfff0b854)
    canvas.paste(image(c4, layout.images[ids["scope_f"]]), spec["badge_f"][:2])
    canvas.paste(image(c4, layout.images[ids["scope_s"]]), spec["badge_s"][:2])

    # Center marker line, baseline and ticks
    draw.rectangle(spec["center"], fill=center)
    bar_x0, bar_y0, _, bar_y1 = spec["bar0"]
    base_y = bar_y1 + 2
    if bins == 41:
        start_x, pitch, bar_w = 19, 7, 6
        center_bin, sweep_bin = 20, 29
        span_left, span_right = 19, 304
    else:
        start_x, pitch, bar_w = bar_x0, 9, 8
        center_bin, sweep_bin = 15, 22
        span_left, span_right = 24, 301
    if waterfall:
        draw.rectangle((span_left, base_y, 162, base_y + 1), fill=grid)
        draw.rectangle((163, base_y, span_right, base_y + 1), fill=grid)
    else:
        draw.rectangle((span_left, base_y, 158, base_y + 1), fill=grid)
        draw.rectangle((167, base_y, span_right, base_y + 1), fill=grid)
    tick_step = 35 if bins == 41 else 45
    tick_start = 22 if bins == 41 else 27
    for x in range(tick_start, span_right - 1, tick_step):
        tick_top = base_y if abs(x - 162) <= 2 else base_y + 2
        draw.rectangle((x, tick_top, x + 1, base_y + 5), fill=grid)

    # Signal columns (31-bin or 41-bin)
    step_px = 3 if waterfall else 7
    for column, sample in enumerate(samples[0]):
        x = start_x + column * pitch
        height = min(8, (sample + 31) // 32) * step_px
        if height > 0:
            draw.rectangle((x, bar_y1 + 1 - height, x + bar_w - 1, bar_y1), fill=signal)

    if waterfall:
        draw.rectangle((span_left, 197, span_right, 276), fill=colors[2])
        palette_bank = 1 - bank
        palette = WATERFALL_BASE + palette_bank * 2 * WATERFALL_COLORS
        heat = rgb_row(c1[palette:palette + WATERFALL_COLORS * 2], "rgb565be")
        for row, samples_at_time in enumerate(samples):
            y = 197 + row * 2
            for column, sample in enumerate(samples_at_time):
                x = start_x + column * pitch
                rgb = tuple(heat[sample * 3:sample * 3 + 3])
                draw.rectangle((x, y, x + bar_w - 1, y + 1), fill=rgb)
        # Side waterfall time-axis ticks every 8 rows (0xfff0b9e4)
        for row in range(0, 40, 8):
            dy = row * 2
            for tick in (spec["wf_tick_left"], spec["wf_tick_right"]):
                draw.rectangle((tick[0], tick[1] + dy, tick[2], tick[3] + dy), fill=grid)

    # Active sweep cursor vertical bar (0xfff0b975, theme word 11)
    sx0, sy0, sx1, sy1 = spec["sweep"]
    sweep_w = sx1 - sx0
    sweep_x = start_x + sweep_bin * pitch
    draw.rectangle((sweep_x, sy0, sweep_x + sweep_w, sy1), fill=sweep)

    # Color-keyed tuning UP arrow at center bin + LEFT/RIGHT edge arrows (0xfff0b7a5)
    up_x, up_y = spec["arrow_up"][:2]
    center_arrow_x = up_x + 15 * 9 if bins == 31 else start_x + center_bin * pitch - 1
    _paste_keyed(canvas, image(c4, layout.images[ids["scope_up"]]), (center_arrow_x, up_y))
    _paste_keyed(canvas, image(c4, layout.images[ids["scope_left"]]), spec["arrow_left"][:2])
    _paste_keyed(canvas, image(c4, layout.images[ids["scope_right"]]), spec["arrow_right"][:2])

    # Edge frequency labels (0xfff0b6b8: Font 3, Ramp 33 over WF or Ramp 0 in No-WF)
    edge_ramp = native_ramp(c1, bank, 33 if waterfall else 0)
    edge_font = layout.fonts[3]
    edges = ("145.300", "145.700") if bins == 41 else ("145.350", "145.650")
    for bounds, freq_text in ((spec["edge_left"], edges[0]), (spec["edge_right"], edges[1])):
        if waterfall:
            draw.rectangle(bounds, fill=tuple(edge_ramp[-3:]))
        draw_native_text(canvas, c4, edge_font, freq_text, bounds, edge_ramp)


def native_ramp(component, bank, index):
    offset = THEME_BASE + bank * THEME_STRIDE + RAMP_START + index * RAMP_LENGTH
    return rgb_row(component[offset:offset + RAMP_LENGTH], "rgb565be")


def draw_frequency(canvas, pixels, glyphs, text, position, *, ramp=None, ink=None):
    rectangle, y_shift = position
    left, top, right, bottom = rectangle
    y = top + y_shift
    x = left
    if sum((glyphs["."] if character == " " else glyphs[character]).advance for character in text) > right - left + 1:
        raise ValueError(f"Frequency exceeds {rectangle}: {text}")
    if ramp:
        ImageDraw.Draw(canvas).rectangle((left, y, right, bottom + y_shift), fill=tuple(ramp[-3:]))
    for character in text:
        if character == " ":
            x += glyphs["."].advance
            continue
        glyph = glyphs[character]
        cell = image(pixels, glyph.raster).convert("L")
        origin = x, y + glyph.top
        if origin[1] + cell.height - 1 > bottom + y_shift:
            raise ValueError(f"Frequency glyph exceeds {rectangle}: {character}")
        if ramp:
            indexed = Image.frombytes("P", cell.size, cell.point(lambda value: value // 17).tobytes())
            indexed.putpalette(ramp)
            canvas.paste(indexed.convert("RGB"), origin)
        else:
            canvas.paste(ink, origin, ImageOps.invert(cell))
        x += glyph.advance


def draw_native_text(canvas, pixels, font, text, bounds, ramp, *, align="left"):
    """Render compiled native font glyphs into bounds using a 16-level RGB565 ramp."""
    left, top, right, bottom = bounds
    glyphs = [font.glyph(pixels, character) for character in text]
    if any(glyph is None for glyph in glyphs):
        missing = "".join(ch for ch, glyph in zip(text, glyphs) if glyph is None)
        raise ValueError(f"Font lacks glyphs for {missing!r}")
    total_width = sum(glyph.advance for glyph in glyphs)
    box_w = right - left + 1
    box_h = bottom - top + 1
    if align == "center":
        x = left + max(0, (box_w - total_width) // 2)
    elif align == "right":
        x = max(left, right + 1 - total_width)
    else:
        x = left
    y0 = top + max(0, (box_h - font.line_height) // 2)
    for glyph in glyphs:
        if x > right:
            break
        if glyph.raster is not None:
            cell = image(pixels, glyph.raster).convert("L")
            indexed = Image.frombytes("P", cell.size, cell.point(lambda value: value // 17).tobytes())
            indexed.putpalette(ramp)
            rgb = indexed.convert("RGB")
            gx, gy = x, y0 + glyph.top
            crop_right = min(rgb.width, right - gx + 1)
            crop_bottom = min(rgb.height, bottom - gy + 1)
            if crop_right > 0 and crop_bottom > 0:
                canvas.paste(rgb.crop((0, 0, crop_right, crop_bottom)), (gx, gy))
        x += glyph.advance


def meter(canvas, component, bank, origin, segments, level):
    colors = theme_words(component, bank)
    active, idle = (colors[PALETTE_COLORS[f"operator.meter-{role}"]] for role in ("active", "idle"))
    x, y = origin
    draw = ImageDraw.Draw(canvas)
    for index in range(14):
        width, height = segments[(index // 5) * 2:(index // 5) * 2 + 2]
        draw.rectangle((x, y + segments[5] - height, x + width - 1, y + segments[5] - 1),
                       fill=active if index < level else idle)
        x += width + 2


def _draw_status_strip(canvas, layout, data, bank, ids, layouts, small, *,
                       battery_key="battery", gps_key="gps"):
    c1, c4 = data["component1"], data["component4"]
    colors = theme_words(c1, bank)
    draw = ImageDraw.Draw(canvas)
    draw.rectangle(layouts["status_bar"], fill=colors[0])
    for slot, key in (("battery", battery_key), ("bt", "bt"), ("gps", gps_key), ("sd", "sd")):
        canvas.paste(image(c4, layout.images[ids[key]]), layouts[slot])
    draw.text((315, 8), "12:34", font=small, fill=REFERENCE_SURFACES[bank]["ink"], anchor="ra")


def _draw_top_indicators(canvas, layout, data, bank, rf_label, layouts, y_shift=0, dup_label=None, tone_label=None):
    c1, c4 = data["component1"], data["component4"]
    ramp = native_ramp(c1, bank, 0)
    font = layout.fonts[2]
    l, t, r, b = layouts["rf_mode"]
    draw_native_text(canvas, c4, font, rf_label, (l, t + y_shift, r, b + y_shift), ramp)
    if dup_label:
        l, t, r, b = layouts["dup"]
        draw_native_text(canvas, c4, font, dup_label, (l, t + y_shift, r, b + y_shift), ramp)
    if tone_label:
        l, t, r, b = layouts["tone"]
        draw_native_text(canvas, c4, font, tone_label, (l, t + y_shift, r, b + y_shift), ramp)


def _read_compiled_label(component1, label_id):
    target = resolve_label(component1, label_id)
    return label_text(component1[target.offset:target.offset + target.size])


def native_state_screen(layout, data, bank, ids, layouts, small, state, language="english", *, is_stock=False):
    """Render one of the ten traced operating screens at exact 1× native coordinates."""
    c1, c4 = data["component1"], data["component4"]
    colors = theme_words(c1, bank)
    canvas = Image.new("RGB", FRAME, colors[2])
    draw = ImageDraw.Draw(canvas)
    if state == "alert-rec":
        _draw_status_strip(canvas, layout, data, bank, ids, layouts, small,
                           battery_key="battery_low", gps_key="gps_search")
    else:
        _draw_status_strip(canvas, layout, data, bank, ids, layouts, small)

    jp_branch = language == "japanese-to-russian"
    russian = jp_branch and not is_stock
    stock_jp = jp_branch and is_stock
    text_font = layout.fonts[3]
    small_font = layout.fonts[2]
    ramp0 = native_ramp(c1, bank, 0)
    ramp1 = native_ramp(c1, bank, 1)
    band_origin = layouts["band_chip"][:2]
    segments = layouts["segments"]

    if state == "single-vfo":
        spec = layouts["single"]
        canvas.paste(image(c4, layout.images[ids["main_active"]]), band_origin)
        _draw_top_indicators(canvas, layout, data, bank, "FM", layouts)
        bounds, size, style = spec["freq"]
        draw_frequency(canvas, c4, layout.frequency_glyphs[size], "145.500",
                       (bounds, 0), ramp=native_ramp(c1, bank, style))
        meter(canvas, c1, bank, spec["meter"], segments, 9)
        canvas.paste(image(c4, layout.images[ids["vfo"]]), spec["mode_chip"])
        clock_text = "12 МАЯ 2026 12:34" if russian else ("2026年05月12日 12:34" if stock_jp else "2026/05/12 12:34")
        draw_native_text(canvas, c4, text_font, clock_text, spec["bottom_clock"], ramp1, align="center")

    elif state == "dual-watch":
        spec = layouts["dual_watch"]
        shift = layouts["dual_shift"]
        canvas.paste(image(c4, layout.images[ids["active"]]), band_origin)
        _draw_top_indicators(canvas, layout, data, bank, "FM", layouts, y_shift=0)
        bounds_a, size_a, style_a = spec["freq_a"]
        draw_frequency(canvas, c4, layout.frequency_glyphs[size_a], "145.500",
                       (bounds_a, 0), ramp=native_ramp(c1, bank, style_a))
        meter(canvas, c1, bank, spec["meter_a"], segments, 8)
        canvas.paste(image(c4, layout.images[ids["vfo"]]), spec["mode_a"])
        draw.rectangle(layouts["dual_divider_a"], fill=colors[3])
        canvas.paste(image(c4, layout.images[ids["idle"]]), (band_origin[0], band_origin[1] + shift))
        _draw_top_indicators(canvas, layout, data, bank, "DV", layouts, y_shift=shift)
        bounds_b, size_b, style_b = spec["freq_b"]
        draw_frequency(canvas, c4, layout.frequency_glyphs[size_b], "433.500",
                       (bounds_b, shift), ramp=native_ramp(c1, bank, style_b))
        meter(canvas, c1, bank, spec["meter_b"], segments, 0)
        canvas.paste(image(c4, layout.images[ids["compact_vfo"]]), spec["mode_b"])

    elif state == "dual-watch-b":
        spec = layouts["dual_watch_b"]
        b_shift = spec["b_shift"]
        canvas.paste(image(c4, layout.images[ids["idle_a"]]), band_origin)
        _draw_top_indicators(canvas, layout, data, bank, "FM", layouts, y_shift=0)
        bounds_a, size_a, style_a = spec["freq_a"]
        draw_frequency(canvas, c4, layout.frequency_glyphs[size_a], "145.500",
                       (bounds_a, 0), ramp=native_ramp(c1, bank, style_a))
        meter(canvas, c1, bank, spec["meter_a"], segments, 0)
        canvas.paste(image(c4, layout.images[ids["compact_vfo"]]), spec["mode_a"])
        draw.rectangle(layouts["dual_divider_b"], fill=colors[3])
        canvas.paste(image(c4, layout.images[ids["active_b"]]), (band_origin[0], band_origin[1] + b_shift))
        _draw_top_indicators(canvas, layout, data, bank, "FM", layouts, y_shift=b_shift,
                             dup_label="D-", tone_label="TSQL")
        bounds_b, size_b, style_b = spec["freq_b"]
        draw_frequency(canvas, c4, layout.frequency_glyphs[size_b], "433.500",
                       (bounds_b, b_shift), ramp=native_ramp(c1, bank, style_b))
        meter(canvas, c1, bank, spec["meter_b"], segments, 8)
        canvas.paste(image(c4, layout.images[ids["vfo"]]), spec["mode_b"])

    elif state == "memory":
        spec = layouts["memory"]
        canvas.paste(image(c4, layout.images[ids["main_active"]]), band_origin)
        _draw_top_indicators(canvas, layout, data, bank, "FM", layouts, dup_label="D-", tone_label="TSQL")
        bounds, size, style = spec["freq"]
        draw_frequency(canvas, c4, layout.frequency_glyphs[size], "145.625",
                       (bounds, 0), ramp=native_ramp(c1, bank, style))
        ch_name = "РЕПИТЕР 2М" if russian else ("ローカル RPT" if stock_jp else "LOCAL RPT 2M")
        # Resolve exact firmware table font (Font 0 at 0x3E9F0+0x10).
        mem_font = layout.fonts[spec["name_font"]]
        draw_native_text(canvas, c4, mem_font, ch_name, spec["name_rect"],
                         native_ramp(c1, bank, spec["name_ramp"]), align="center")
        meter(canvas, c1, bank, spec["meter"], segments, 7)
        canvas.paste(image(c4, layout.images[ids["mr"]]), spec["mode_chip"])
        draw_native_text(canvas, c4, text_font, "012", spec["ch_rect"], ramp0, align="right")

    elif state == "dr":
        spec = layouts["dr"]
        canvas.paste(image(c4, layout.images[ids["main_active"]]), band_origin)
        _draw_top_indicators(canvas, layout, data, bank, "DV", layouts)
        draw.rectangle(spec["frame"], outline=colors[4])
        draw.rectangle(spec["h_divider"], fill=colors[4])
        draw.rectangle(spec["v_divider"], fill=colors[4])
        draw.rectangle(spec["to_bg"], fill=colors[2])
        draw.rectangle(spec["from_bg"], fill=colors[2])
        canvas.paste(image(c4, layout.images[ids["dr_to"]]), spec["to_icon"][:2])
        canvas.paste(image(c4, layout.images[ids["dr_from"]]), spec["from_icon"][:2])
        to_name = "ВСЕМ СТАНЦИЯМ" if russian else ("全員呼出" if stock_jp else "Use Reflector")
        to_call = "CQCQCQ"
        from_name = "РЕПИТЕР МСК" if russian else ("東京レピータ" if stock_jp else "Tokyo RPT")
        # Resolve each DR field's exact firmware table font (Font 0 / 4 / 0 / 1 / 3).
        draw_native_text(canvas, c4, layout.fonts[spec["to_name_font"]], to_name, spec["to_name"], ramp0)
        draw_native_text(canvas, c4, layout.fonts[spec["to_call_font"]], to_call, spec["to_call"], ramp1)
        draw_native_text(canvas, c4, layout.fonts[spec["from_name_font"]], from_name, spec["from_name"], ramp0)
        draw_native_text(canvas, c4, layout.fonts[spec["from_freq_font"]], "439.200", spec["from_freq"], ramp1)
        draw_native_text(canvas, c4, layout.fonts[spec["from_call_font"]], "JP1YIU B", spec["from_call"], ramp1, align="right")
        meter(canvas, c1, bank, spec["meter"], segments, 6)
        canvas.paste(image(c4, layout.images[ids["dr"]]), spec["mode_chip"])

    elif state in ("scope", "scope-41"):
        spec = layouts["scope"]
        canvas.paste(image(c4, layout.images[ids["main_active"]]), band_origin)
        _draw_top_indicators(canvas, layout, data, bank, "FM", layouts)
        if jp_branch:
            scope_lbl = _read_compiled_label(c1, "scope.quick.open")
            draw_native_text(canvas, c4, text_font, scope_lbl, (170, 24, 315, 44), ramp1, align="right")
        bounds, size, style = spec["freq"]
        draw_frequency(canvas, c4, layout.frequency_glyphs[size], "145.500",
                       (bounds, 0), ramp=native_ramp(c1, bank, style))
        meter(canvas, c1, bank, spec["meter"], segments, 8)
        canvas.paste(image(c4, layout.images[ids["compact_vfo"]]), spec["mode_chip"])
        plot(canvas, layout, data, bank, ids, spec, waterfall=True, bins=41 if state == "scope-41" else 31)

    elif state == "scope-nowf":
        spec = layouts["single"]
        canvas.paste(image(c4, layout.images[ids["main_active"]]), band_origin)
        _draw_top_indicators(canvas, layout, data, bank, "FM", layouts)
        bounds, size, style = spec["freq"]
        draw_frequency(canvas, c4, layout.frequency_glyphs[size], "145.500",
                       (bounds, 0), ramp=native_ramp(c1, bank, style))
        meter(canvas, c1, bank, spec["meter"], segments, 7)
        canvas.paste(image(c4, layout.images[ids["vfo"]]), spec["mode_chip"])
        plot(canvas, layout, data, bank, ids, layouts["scope_nowf"], waterfall=False)

    elif state == "scan":
        spec = layouts["memory"]
        canvas.paste(image(c4, layout.images[ids["main_active"]]), band_origin)
        _draw_top_indicators(canvas, layout, data, bank, "FM", layouts, dup_label="D-")
        canvas.paste(image(c4, layout.images[ids["auto_reply"]]), layouts["top_extra"][:2])
        draw_native_text(canvas, c4, small_font, "ATT", layouts["att"], ramp0)
        bounds, size, style = spec["freq"]
        # Traced scan state blanks the decimal point during sweep (0xfff1b080).
        draw_frequency(canvas, c4, layout.frequency_glyphs[size], "145 625",
                       (bounds, 0), ramp=native_ramp(c1, bank, style))
        if jp_branch:
            scan_hdr = _read_compiled_label(c1, "set.scan.hdr")
            ch_name = f"{scan_hdr}: RPT 2M"
        else:
            ch_name = "SCAN: RPT 2M"
        mem_font = layout.fonts[spec["name_font"]]
        draw_native_text(canvas, c4, mem_font, ch_name, spec["name_rect"],
                         native_ramp(c1, bank, spec["name_ramp"]), align="center")
        draw_native_text(canvas, c4, text_font, "SKIP", spec["skip_rect"],
                         native_ramp(c1, bank, spec["skip_ramp"]), align="right")
        canvas.paste(image(c4, layout.images[ids["meter_mute"]]), spec["meter_left"])
        meter(canvas, c1, bank, spec["meter"], segments, 5)
        canvas.paste(image(c4, layout.images[ids["mr"]]), spec["mode_chip"])
        draw_native_text(canvas, c4, text_font, "012", spec["ch_rect"], ramp0, align="right")

    elif state == "alert-rec":
        spec = layouts["single"]
        canvas.paste(image(c4, layout.images[ids["main_active"]]), band_origin)
        _draw_top_indicators(canvas, layout, data, bank, "FM", layouts)
        canvas.paste(image(c4, layout.images[ids["rec_small"]]), layouts["rec_slot"][:2])
        bounds, size, style = spec["freq"]
        draw_frequency(canvas, c4, layout.frequency_glyphs[size], "145.500",
                       (bounds, 0), ramp=native_ramp(c1, bank, style))
        meter(canvas, c1, bank, spec["meter"], segments, 6)
        canvas.paste(image(c4, layout.images[ids["vfo"]]), spec["mode_chip"])
        if jp_branch:
            rec_lbl = _read_compiled_label(c1, "quick.rec-start")
            alert_text = f"{rec_lbl} / GPS"
        else:
            alert_text = "REC / NO GPS FIX"
        draw_native_text(canvas, c4, text_font, alert_text, spec["bottom_clock"], ramp1, align="center")

    else:
        raise ValueError(f"Unknown operating screen state: {state}")
    return canvas


def native_screen(layout, data, bank, ids, layouts, small, *, scope):
    return native_state_screen(layout, data, bank, ids, layouts, small,
                               "scope" if scope else "dual-watch", "english")


def reference_panel(canvas, bounds, style):
    left, top, right, bottom = bounds
    size = right - left, bottom - top
    gradient = Image.linear_gradient("L").resize(size, Image.Resampling.BILINEAR)
    panel = ImageOps.colorize(gradient, style["top"], style["bottom"])
    sweep = Image.new("L", size)
    ImageDraw.Draw(sweep).polygon(((0, size[1]), (size[0] * 2 // 3, size[1] * 4 // 5),
                                 (size[0], size[1] // 2), (size[0], size[1])), fill=70)
    panel.paste(style["gloss"], (0, 0), sweep.filter(ImageFilter.GaussianBlur(6)))
    clip = Image.new("L", size)
    ImageDraw.Draw(clip).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=8, fill=255)
    canvas.paste(panel, (left, top), clip)
    ImageDraw.Draw(canvas).rounded_rectangle(
        (left, top, right - 1, bottom - 1), radius=8, outline=style["edge"], width=1,
    )


def reference_screen(layout, data, bank, ids, segments, small):
    """Match the supplied composition offline with the compiled glyphs and widgets."""
    c1, c4 = data["component1"], data["component4"]
    style = REFERENCE_SURFACES[bank]
    canvas = Image.new("RGB", (320, 218), style["canvas"])
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, 319, 27), fill=style["bar"])
    draw.text((306, 8), "12:34", fill=style["clock"], font=small, anchor="ra")
    draw.line((253, 7, 253, 20), fill=style["rule"])
    reference_panel(canvas, (10, 45, 310, 134), style)
    reference_panel(canvas, (10, 168, 310, 214), style)
    draw.line((70, 151, 174, 151), fill=style["rule"])
    draw.line((257, 151, 300, 151), fill=style["rule"])

    positions = {"battery": (12, 3), "bt": (138, 3), "gps": (190, 3), "sd": (222, 3),
                 "active": (17, 36), "idle": (17, 143), "vfo": (190, 142)}
    colors = theme_words(c1, bank)
    for role, origin in positions.items():
        bitmap = image(c4, layout.images[ids[role]])
        matte = colors[0] if origin[1] == 3 else colors[2]
        difference = ImageChops.difference(bitmap, Image.new("RGB", bitmap.size, matte))
        mask = ImageChops.lighter(*difference.split()[:2])
        mask = ImageChops.lighter(mask, difference.getchannel("B")).point(lambda value: 255 if value else 0)
        canvas.paste(bitmap, origin, mask)
    draw_frequency(canvas, c4, layout.frequency_glyphs[4], "145.500",
                   ((28, 62, 250, 105), 0), ink=style["main_ink"])
    draw_frequency(canvas, c4, layout.frequency_glyphs[3], "433.500",
                   ((39, 177, 253, 210), 0), ink=style["muted"])
    for y, label, fill in ((79, "FM", style["ink"]), (186, "DV", style["muted"])):
        draw.line((263, y, 263, y + 17), fill=style["rule"])
        draw.text((298, y + 1), label, fill=fill, font=small, anchor="ra")
    meter(canvas, c1, bank, (30, 111), segments, 8)
    return canvas


OPERATING_STATES = (
    "single-vfo", "dual-watch", "dual-watch-b", "memory", "dr",
    "scope", "scope-41", "scope-nowf", "scan", "alert-rec",
)
STATE_TITLES = {
    "single-vfo": "1. Single VFO",
    "dual-watch": "2. Dual Watch (A MAIN · Y=184)",
    "dual-watch-b": "3. Dual Watch (B MAIN · Y=119 · TSQL)",
    "memory": "4. Memory (MR · Font 0 · TSQL)",
    "dr": "5. D-STAR (DR · Fonts 0/4/1/3)",
    "scope": "6. Band Scope + WF (31-bin)",
    "scope-41": "7. Band Scope + WF (41-bin)",
    "scope-nowf": "8. Band Scope (No WF)",
    "scan": "9. Scan + Skip / ATT",
    "alert-rec": "10. Low Batt + REC + No GPS",
}
LANGUAGES = ("english", "japanese-to-russian")


def concept_scope_pro_screen(layout, modified, bank, ids, layouts, small):
    """Separate offline concept study (SC-06): mocked annotations, peak markers & hit summary."""
    base = native_state_screen(layout, modified, bank, ids, layouts, small, "scope", "english")
    draw = ImageDraw.Draw(base)
    tiny = small.font_variant(size=9)
    pill_bg = "#eef3f2" if bank == 0 else "#1a1d22"
    pill_edge = "#0d7a7a" if bank == 0 else "#f5a623"
    pill_ink = "#142024" if bank == 0 else "#f2c46d"
    peak_accent = "#d96b1f" if bank == 0 else "#ffe394"

    # Mocked peak-hold markers and channel-name annotations (NOT native firmware bindings).
    # Place pills in the open band (y=118..131) between frequency (y<=111) and S-meter (y>=142)
    # with subtle leader stems down to peak triangles above the spectrum bars so nothing overlaps.
    stem_color = "#8fa6a8" if bank == 0 else "#595045"
    for col, label in ((9, "RPT-2M"), (15, "CALL"), (24, "WX")):
        px = 24 + col * 9 + 3
        box_w = 42 if len(label) > 4 else 32
        bx0 = max(20, min(300 - box_w, px - box_w // 2))
        draw.rounded_rectangle((bx0, 118, bx0 + box_w, 131), radius=2, fill=pill_bg, outline=pill_edge)
        draw.text((bx0 + box_w // 2, 125), label, font=tiny, anchor="mm", fill=pill_ink)
        for dy in range(133, 140, 2):
            draw.point((px, dy), fill=stem_color)
        draw.polygon(((px, 167), (px - 3, 163), (px + 3, 163)), fill=peak_accent)

    # Mocked frequency-hit summary strip along bottom edge of waterfall (offline study only)
    draw.rectangle((24, 261, 301, 276), fill="#142024" if bank == 0 else "#141619")
    draw.text((28, 268), "HITS 145.500 (14) · 145.625 (6) · PEAK HOLD", font=tiny,
              anchor="lm", fill="#ffffff" if bank == 0 else "#f5a623")

    board = Image.new("RGB", (340, 326), "#edf1f0" if bank == 0 else "#15171b")
    bdraw = ImageDraw.Draw(board)
    ink = "#142024" if bank == 0 else "#d8cfc0"
    bdraw.text((10, 6), f"{THEMES[bank]} · OFFLINE CONCEPT STUDY (SC-06)", font=small, fill=pill_edge)
    board.paste(base, (10, 24))
    bdraw.text((10, 309), "Mocked annotations, peak markers & hits · No native data bindings", font=tiny, fill=ink)
    return board


def comparisons(outdir, layout, modified, ids, layouts, small):
    outdir.mkdir()
    for bank, theme in enumerate(THEMES):
        for state in OPERATING_STATES:
            for language in LANGUAGES:
                board = Image.new("RGB", (652, 304), "#15171b")
                title = ImageDraw.Draw(board)
                branch = "English" if language == "english" else "Russian"
                for column, data in enumerate((layout.originals, modified)):
                    x = column * 332
                    if language == "japanese-to-russian":
                        col_branch = "Japanese" if column == 0 else "Russian"
                    else:
                        col_branch = "English"
                    label = f"Stock · {state} · {col_branch}" if column == 0 else f"{theme} · {state} · {col_branch}"
                    title.text((x + 5, 5), label, font=small, fill="#d8cfc0")
                    board.paste(native_state_screen(layout, data, bank, ids[bank], layouts, small,
                                                    state, language, is_stock=(column == 0)), (x, 24))
                board.save(outdir / f"{state}-bank-{bank}-{language}.png")
                if language == "english" and state in ("dual-watch", "scope"):
                    board.save(outdir / f"{state}-bank-{bank}.png")
        design = reference_screen(layout, modified, bank, ids[bank], layouts["segments"], small)
        design.save(outdir / f"reference-bank-{bank}.png")
        concept = concept_scope_pro_screen(layout, modified, bank, ids[bank], layouts, small)
        concept.save(outdir / f"concept-scope-pro-bank-{bank}.png")

    strip = Image.new("RGB", (600, 128), "#15171b")
    draw = ImageDraw.Draw(strip)
    bank_labels = ("Bank 0 · Night / Amber", "Bank 1 · Daylight / Teal")
    for column, data in enumerate((layout.originals, modified)):
        component = data["component1"]
        x = column * 290 + 12
        draw.text((x, 5), ("Stock waterfall", "Refined waterfall")[column], font=small, fill="#f5a623" if column else "#d8cfc0")
        for bank in range(2):
            y = 26 + 50 * bank
            draw.text((x, y), bank_labels[bank], font=small, fill="#9a968e")
            raster = Raster(WATERFALL_BASE + bank * WATERFALL_COLORS * 2, WATERFALL_COLORS, 1)
            strip.paste(image(component, raster).resize((256, 22), Image.Resampling.NEAREST), (x, y + 15))
    strip.save(outdir / "waterfall-palettes.png")
    write_state_gallery(outdir, layout, modified, ids, layouts, small)


class _ImgSrcCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sources = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "img":
            for key, val in attrs:
                if key.lower() == "src" and val:
                    self.sources.append(val)


def verify_gallery_links(html_path):
    """Verify every relative <img src=...> referenced by state-gallery.html exists on disk."""
    html_path = Path(html_path)
    parser = _ImgSrcCollector()
    parser.feed(html_path.read_text(encoding="utf-8"))
    missing = [
        src for src in parser.sources
        if not src.startswith(("http://", "https://", "data:")) and not (html_path.parent / src).is_file()
    ]
    if missing:
        raise FileNotFoundError(f"{html_path.name} references missing image(s): {missing}")
    return parser.sources


def write_state_gallery(outdir, layout, modified, ids, layouts, small):
    """Build 1× native-resolution 10-state galleries for both banks and both display branches."""
    margin, gap, header_h, cap_h = 12, 12, 30, 22
    cols, rows = 5, 2
    width = margin * 2 + cols * FRAME[0] + (cols - 1) * gap
    height = header_h + rows * (cap_h + FRAME[1]) + (rows - 1) * 16 + margin

    for bank, theme in enumerate(THEMES):
        bg = "#edf1f0" if bank == 0 else "#15171b"
        ink = "#142024" if bank == 0 else "#d8cfc0"
        accent = "#0d7a7a" if bank == 0 else "#f5a623"
        frame_border = "#c5d2d1" if bank == 0 else "#2a2e33"
        for language in LANGUAGES:
            branch = "English" if language == "english" else "Russian (JP branch)"
            board = Image.new("RGB", (width, height), bg)
            draw = ImageDraw.Draw(board)
            draw.text(
                (margin, 8),
                f"{theme} · {branch} · 1× Native State Gallery (320×280 per state · RGB565)",
                font=small,
                fill=accent,
            )
            for idx, state in enumerate(OPERATING_STATES):
                col = idx % cols
                row = idx // cols
                x = margin + col * (FRAME[0] + gap)
                y = header_h + row * (cap_h + FRAME[1] + 16)
                draw.text((x + 2, y + 4), STATE_TITLES[state], font=small, fill=ink)
                screen = native_state_screen(layout, modified, bank, ids[bank], layouts, small, state, language)
                board.paste(screen, (x, y + cap_h))
                draw.rectangle((x - 1, y + cap_h - 1, x + FRAME[0], y + cap_h + FRAME[1]), outline=frame_border)
            board.save(outdir / f"state-gallery-bank-{bank}-{language}.png")

    sections = []
    for bank, theme in enumerate(THEMES):
        for language in LANGUAGES:
            branch = "English" if language == "english" else "Russian (JP branch)"
            fname = f"state-gallery-bank-{bank}-{language}.png"
            sections.append(
                f"<section><h2>{theme} — {branch}</h2>"
                f"<img src='{fname}' alt='{theme} {branch} 1x native state gallery'></section>"
            )
    extras = [
        ("status-strip-bank-0.png", "Status strip — Daylight / Teal (Bank 0)"),
        ("status-strip-bank-1.png", "Status strip — Night / Amber (Bank 1)"),
        ("ui03-settings-bank-0.png", "Settings icons — Daylight / Teal (Bank 0)"),
        ("ui03-settings-bank-1.png", "Settings icons — Night / Amber (Bank 1)"),
        ("ui03-chrome-bank-0.png", "List, Audio, FM & Softkeys — Daylight / Teal (Bank 0)"),
        ("ui03-chrome-bank-1.png", "List, Audio, FM & Softkeys — Night / Amber (Bank 1)"),
        ("ui05-scope-scan-bank-0.png", "Band Scope & Scan — Daylight / Teal (Bank 0)"),
        ("ui05-scope-scan-bank-1.png", "Band Scope & Scan — Night / Amber (Bank 1)"),
        ("waterfall-palettes.png", "Waterfall 256-entry RGB565 palettes"),
    ]
    extra_html = "".join(
        f"<figure><figcaption>{title}</figcaption><img src='{fname}' alt='{title}'></figure>"
        for fname, title in extras
    )
    html = (
        "<!doctype html><html lang='en'><meta charset='utf-8'>"
        "<title>ID52Mod UI-06 Native State Gallery</title>"
        "<style>body{background:#121417;color:#e6dfd5;font:14px system-ui,sans-serif;margin:24px}"
        "h1{color:#f5a623;margin-bottom:4px}h2{color:#d8cfc0;margin:28px 0 10px}"
        "img{max-width:100%;height:auto;image-rendering:pixelated;border:1px solid #2e333a}"
        ".grid{display:flex;flex-wrap:wrap;gap:18px}figure{margin:0}"
        "figcaption{margin:0 0 6px;color:#b4aaa0}</style>"
        "<h1>ID52Mod UI-06 · 1× Native-Resolution State Gallery</h1>"
        "<p>OFFLINE ONLY — NOT FLASHABLE. All operating states rendered at exact 1× (320×280) RGB565.</p>"
        + "".join(sections)
        + "<h2>Component &amp; Subsystem Review Sheets</h2><div class='grid'>"
        + extra_html
        + "</div></html>\n"
    )
    (outdir / "state-gallery.html").write_text(html, encoding="utf-8")


def reference_board(outdir, font_path):
    """Put the compact operator study beside the compiled native menu fixtures."""
    heading = ImageFont.truetype(str(font_path), 16)
    note = ImageFont.truetype(str(font_path), 11)
    for language in ("english", "japanese-to-russian"):
        board = Image.new("RGB", (688, 554), "#edf1f0")
        draw = ImageDraw.Draw(board)
        for bank, theme in enumerate(THEMES):
            x = 16 + bank * 336
            draw.text((x, 12), theme, font=heading, fill="#142024" if bank == 0 else "#6e4714")
            with Image.open(outdir / f"operator/comparison/reference-bank-{bank}.png") as operator:
                board.paste(operator, (x, 40))
            draw.text((x, 271), "Main menu" if language == "english" else "Главное меню",
                      font=heading, fill="#142024")
            with Image.open(outdir / f"menu/comparison/bank-{bank}-{language}-layout-1.png") as menu:
                board.paste(menu.crop((332, 24 + 41, 652, 24 + 278)), (x, 295))
        draw.text((16, 537), "Compact operating study · compiled native menu tiles at 1× RGB565",
                  font=note, fill="#4c6064")
        board.save(outdir / f"reference-{language}.png")


def widget_comparisons(outdir, layout, modified, widgets, small):
    """Export every authored widget state at native size from compiled bytes."""
    import json
    import struct

    from id52mod.status_widgets import STATUS_WIDGETS

    component = layout.originals["component1"]
    manifest = []
    for bank, theme in enumerate(THEMES):
        rows = []
        for role, label, size, state in widgets:
            offset = THEME_BASE + bank * THEME_STRIDE + 0x4CC + role * 4
            image_id, = struct.unpack_from(">I", component, offset)
            rows.append((image_id, label, size, state))
            manifest.append({"bank": bank, "role": role, "id": image_id,
                             "label": label, "kind": state, "size": size})
        heights = [max(size[1], 16) + 10 for _, _, size, _ in rows]
        board = Image.new("RGB", (440, 30 + sum(heights)), "#edf1f0" if bank == 0 else "#15171b")
        draw = ImageDraw.Draw(board)
        ink = "#142024" if bank == 0 else "#d8cfc0"
        draw.text((8, 6), theme + " · native widgets", font=small, fill=ink)
        draw.text((270, 6), "Stock", font=small, fill=ink)
        draw.text((355, 6), "Patched", font=small, fill=ink)
        y = 30
        for (image_id, label, size, state), height in zip(rows, heights):
            draw.text((8, y + 4), f"{image_id} · {state} · {label}", font=small, fill=ink)
            raster = layout.images[image_id]
            for x, data in ((270, layout.originals), (355, modified)):
                board.paste(image(data["component4"], raster), (x, y))
            y += height
        board.save(outdir / f"widget-states-bank-{bank}.png")

        board = Image.new("RGB", (652, 144), "#15171b")
        draw = ImageDraw.Draw(board)
        for row, (gps, battery) in enumerate((("gps-search", 121), ("gps-receive", 125), ("gps-fix", 127))):
            for column, data in enumerate((layout.originals, modified)):
                x, y = column * 332, row * 48
                draw.text((x + 4, y + 2), f'{("Stock", "Patched")[column]} · {gps}',
                          font=small, fill="#d8cfc0")
                strip = Image.new("RGB", (320, 24), theme_words(data["component1"], bank)[0])
                for widget in STATUS_WIDGETS:
                    if widget.name.startswith("gps") and widget.name != gps:
                        continue
                    if widget.name == "sd-idle":
                        continue
                    rect = struct.unpack_from(">4H", component, 0x159A8 + widget.rectangle_offset)
                    image_id, = struct.unpack_from(">I", component,
                                                  THEME_BASE + bank * THEME_STRIDE + 0x4CC + widget.role * 4)
                    raster = layout.images[image_id]
                    if (rect[0] + raster.width > 320 or rect[1] + raster.height > 24):
                        raise ValueError(f"Status state exceeds the native strip: {widget.name}")
                    strip.paste(image(data["component4"], raster), rect[:2])
                image_id, = struct.unpack_from(">I", component,
                                              THEME_BASE + bank * THEME_STRIDE + 0x4CC + battery * 4)
                strip.paste(image(data["component4"], layout.images[image_id]), (3, 1))
                ImageDraw.Draw(strip).text((315, 8), "12:34", font=small,
                                           fill=REFERENCE_SURFACES[bank]["ink"], anchor="ra")
                board.paste(strip, (x, y + 21))
        board.save(outdir / f"status-strip-bank-{bank}.png")
    (outdir / "widget-states.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
