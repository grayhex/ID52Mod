"""Beta 5 Artwork Generators: Menu-11 Essentials 2x2 Icon Submenu, 4 Module Pages & Light/Dark FM Radio."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .ui_artwork import rgb565


# Exact RGB565 constants shared between asset generators and RXv2 assembly
RGB565_FM_DAY_CONSOLE = rgb565((0xEE, 0xF3, 0xF2))   # #eef3f2 Daylight light lower console
RGB565_FM_NIGHT_CONSOLE = rgb565((0x19, 0x16, 0x11)) # #191611 Night dark lower console
RGB565_FM_DAY_BAR_ON = rgb565((0x0C, 0x6D, 0x76))    # #0c6d76 Daylight active teal block
RGB565_FM_DAY_BAR_OFF = rgb565((0xCF, 0xDE, 0xDD))   # #cfdedd Daylight inactive soft mist
RGB565_FM_NIGHT_BAR_ON = rgb565((0xF5, 0xB4, 0x3C))  # #f5b43c Night active warm amber
RGB565_FM_NIGHT_BAR_OFF = rgb565((0x4A, 0x3A, 0x1E)) # #4a3a1e Night inactive dim amber
RGB565_FM_NEEDLE_RED = rgb565((0xDC, 0x26, 0x26))    # #dc2626 Crisp red FM tuning needle
RGB565_FM_NEEDLE_HI = rgb565((0xFF, 0x66, 0x5A))     # #ff665a Bright red needle highlight
RGB565_HUB_SEL_DAY = rgb565((0x0C, 0x6D, 0x76))      # #0c6d76 Daylight selection border
RGB565_HUB_SEL_NIGHT = rgb565((0xF5, 0xA6, 0x23))    # #f5a623 Night selection border
RGB565_SM_PEAK_DAY = rgb565((0xDC, 0x26, 0x26))      # #dc2626 Daylight S-Meter peak marker
RGB565_SM_PEAK_NIGHT = rgb565((0xFF, 0xE6, 0x80))    # #ffe680 Night S-Meter peak marker


def _examples_root() -> Path:
    return Path(__file__).resolve().parents[2] / "examples" / "night-amber"


def _draw_hub_icon(kind: str, size: int, accent: str, fill_soft: str, ink: str) -> Image.Image:
    """Draw a 4x-supersampled crisp vector-style icon for each of the 4 Essentials Hub tiles."""
    s = 4
    w = size * s
    im = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    if kind == "battery":
        # Rounded battery body + terminal + lightning bolt
        d.rounded_rectangle((6 * s, 11 * s, 35 * s, 30 * s), radius=4 * s, fill=fill_soft, outline=accent, width=2 * s)
        d.rounded_rectangle((35 * s, 16 * s, 39 * s, 25 * s), radius=1 * s, fill=accent)
        # Charge bars inside left half
        d.rectangle((10 * s, 15 * s, 14 * s, 26 * s), fill=accent)
        d.rectangle((16 * s, 15 * s, 20 * s, 26 * s), fill=accent)
        # Crisp lightning bolt on right half
        bolt = [(27 * s, 13 * s), (22 * s, 21 * s), (26 * s, 21 * s), (24 * s, 28 * s), (31 * s, 19 * s), (27 * s, 19 * s)]
        d.polygon(bolt, fill=ink)
    elif kind == "smeter":
        # Ascending S-meter bars + red/bright peak hold bar on right
        heights = (6, 9, 13, 17, 21)
        for idx, bh in enumerate(heights):
            bx = (5 + idx * 7) * s
            by = (32 - bh) * s
            col = "#dc2626" if idx == 4 else (accent if idx < 3 else fill_soft)
            outline = accent if idx == 3 else None
            d.rounded_rectangle((bx, by, bx + 5 * s, 32 * s), radius=1 * s, fill=col, outline=outline, width=s if outline else 0)
        # Small peak triangle over bar 4
        d.polygon([(35 * s, 6 * s), (33 * s, 10 * s), (38 * s, 10 * s)], fill="#dc2626")
    elif kind == "fm":
        # Retro tabletop radio silhouette
        d.rounded_rectangle((5 * s, 10 * s, 37 * s, 32 * s), radius=5 * s, fill=fill_soft, outline=accent, width=2 * s)
        # Speaker grille slats
        for ry in (15, 19, 23):
            d.line((10 * s, ry * s, 32 * s, ry * s), fill=ink, width=round(1.6 * s))
        # Twin rotary knobs + red dial needle
        d.ellipse((9 * s, 25 * s, 14 * s, 30 * s), fill=accent)
        d.ellipse((28 * s, 25 * s, 33 * s, 30 * s), fill=accent)
        d.line((16 * s, 28 * s, 26 * s, 28 * s), fill=ink, width=round(1.5 * s))
        d.rectangle((21 * s, 25 * s, 23 * s, 30 * s), fill="#dc2626")
    else:
        # Band Scope / Display waveform + baseline
        d.rounded_rectangle((4 * s, 7 * s, 38 * s, 33 * s), radius=4 * s, fill=fill_soft, outline=accent, width=2 * s)
        pts = [
            (7 * s, 27 * s), (12 * s, 27 * s), (15 * s, 22 * s), (18 * s, 25 * s),
            (21 * s, 12 * s), (24 * s, 24 * s), (27 * s, 19 * s), (30 * s, 27 * s), (35 * s, 27 * s),
        ]
        d.line(pts, fill=accent, width=2 * s, joint="curve")
        d.line((7 * s, 29 * s, 35 * s, 29 * s), fill=ink, width=s)

    return im.resize((size, size), Image.Resampling.LANCZOS)


def render_essentials_hub_and_pages(
    font_path: Path,
    rle_encode_fn,
    *,
    beta_label: str = "beta 5",
) -> tuple[list[bytes], list[bytes], dict[str, list[Image.Image]]]:
    """Render 4 Hub 2x2 icon screens + 16 Module Pages (4 modules x 2 themes x 2 langs).

    Returns:
      - hub_rles:   4 PackBits-16 RLE blobs [day_en, day_ru, night_en, night_ru]
      - page_rles: 16 PackBits-16 RLE blobs ordered as page_idx * 4 + bank * 2 + lang
                   (page_idx: 0=Battery, 1=S-Meter, 2=FM Radio, 3=Scope & UI)
      - previews:  dict with realistic 1x 320x280 previews ('hub', 'battery', 'smeter', 'fm', 'scope')
    """
    f_hdr = ImageFont.truetype(str(font_path), 16)
    f_ver = ImageFont.truetype(str(font_path), 11)
    f_tile = ImageFont.truetype(str(font_path), 14)
    f_sub = ImageFont.truetype(str(font_path), 11)
    f_row = ImageFont.truetype(str(font_path), 14)
    f_foot = ImageFont.truetype(str(font_path), 12)
    f_big = ImageFont.truetype(str(font_path), 24)

    palettes = (
        {
            "bg": "#f4f7f5", "hdr": "#0c6d76", "hdr_ink": "#ffffff",
            "card": "#ffffff", "edge": "#8ca8a6", "accent": "#0d7a7a",
            "soft": "#e4f4f4", "ink": "#1d2930", "muted": "#4b6064",
            "pill_bg": "#e4f4f4", "pill_edge": "#0d7a7a", "pill_ink": "#0a4c52",
            "track": "#e3eceb", "bar_on": "#0c6d76", "bar_off": "#d6e6e4",
        },
        {
            "bg": "#0e1012", "hdr": "#2a2013", "hdr_ink": "#f7b32b",
            "card": "#000000", "edge": "#4d3e24", "accent": "#f5a623",
            "soft": "#241b0e", "ink": "#f5a615", "muted": "#a89b86",
            "pill_bg": "#2b1f10", "pill_edge": "#ee9e1f", "pill_ink": "#ffebc2",
            "track": "#221b11", "bar_on": "#f5a623", "bar_off": "#3a2d18",
        },
    )

    hub_copy = {
        "english": {
            "hdr": "ID52Mod  ·  Essentials",
            "tiles": [
                ("battery", "Battery Pro", "Voltage & Rate"),
                ("smeter", "S-Meter Pro", "Peak Hold"),
                ("fm", "FM Radio Pro", "Retro UI & Band"),
                ("scope", "Scope & UI", "Display Tweaks"),
            ],
            "footer": "[▲▼◄►] Select · [ENT] Open · [CLR] Back",
        },
        "russian": {
            "hdr": "ID52Mod  ·  Функции",
            "tiles": [
                ("battery", "Батарея Pro", "Вольтаж и темп"),
                ("smeter", "S-Метр Pro", "Удержание пика"),
                ("fm", "FM Радио Pro", "Ретро и шкала"),
                ("scope", "Спектр и UI", "Экран и тема"),
            ],
            "footer": "[▲▼◄►] Выбор · [ENT] Вход · [CLR] Назад",
        },
    }

    hub_rects = ((12, 46, 154, 140), (166, 46, 308, 140), (12, 148, 154, 242), (166, 148, 308, 242))
    hub_rles: list[bytes] = []
    hub_previews: list[Image.Image] = []

    for bank_idx, pal in enumerate(palettes):
        for lang in ("english", "russian"):
            text = hub_copy[lang]
            im = Image.new("RGB", (320, 280), pal["bg"])
            d = ImageDraw.Draw(im)
            d.rectangle((0, 0, 319, 34), fill=pal["hdr"])
            d.rectangle((0, 35, 319, 36), fill=pal["accent"])
            d.text((14, 17), text["hdr"], font=f_hdr, fill=pal["hdr_ink"], anchor="lm")
            d.text((306, 17), beta_label, font=f_ver, fill=pal["hdr_ink"], anchor="rm")

            for idx, (kind, title, sub) in enumerate(text["tiles"]):
                x1, y1, x2, y2 = hub_rects[idx]
                d.rounded_rectangle((x1, y1, x2, y2), radius=8, fill=pal["card"], outline=pal["edge"], width=1)
                ic = _draw_hub_icon(kind, 42, pal["accent"], pal["soft"], pal["ink"])
                im.paste(ic, ((x1 + x2) // 2 - 21, y1 + 8), ic)
                d.text(((x1 + x2) // 2, y1 + 61), title, font=f_tile, fill=pal["ink"], anchor="mm")
                d.text(((x1 + x2) // 2, y1 + 78), sub, font=f_sub, fill=pal["muted"], anchor="mm")

            d.rounded_rectangle((12, 249, 307, 272), radius=6, fill=pal["pill_bg"], outline=pal["pill_edge"], width=1)
            d.text((160, 260), text["footer"], font=f_foot, fill=pal["pill_ink"], anchor="mm")

            hub_rles.append(rle_encode_fn(im))
            prev = im.copy()
            dp = ImageDraw.Draw(prev)
            # Highlight tile 0 in preview to show exact runtime selection frame
            x1, y1, x2, y2 = hub_rects[0]
            dp.rounded_rectangle((x1, y1, x2, y2), radius=8, outline=pal["accent"], width=3)
            hub_previews.append(prev)

    # 4 Module Settings Pages (every card surface uses exact Ramp 0 paper: #FFFFFF Day / #000000 Night!)
    pages_spec = [
        {
            "key": "battery",
            "english": {
                "hdr": "Battery Pro",
                "hero_lbl": "LIVE VOLTAGE",
                "hero_sub": "Min/Max & Power:",
                "rows": ("Status Bar Voltage", "Refresh Cadence", "Reset Min / Max"),
                "footer": "[▲▼] Row · [◄►/ENT] Change · [CLR] Hub",
            },
            "russian": {
                "hdr": "Батарея Pro",
                "hero_lbl": "НАПРЯЖЕНИЕ",
                "hero_sub": "Мин/Макс · Питание:",
                "rows": ("Вольтаж в шапке", "Частота обновл.", "Сброс Мин / Макс"),
                "footer": "[▲▼] Пункт · [◄►/ENT] Изм. · [CLR] Хаб",
            },
            "sample_vals": ("ON", "LIVE", "[ENT]"),
        },
        {
            "key": "smeter",
            "english": {
                "hdr": "S-Meter Pro",
                "hero_lbl": "LIVE VFO SIGNAL & PEAK",
                "hero_sub": "Relative 0-14 segs",
                "rows": ("Peak Hold Marker", "Peak Decay Time", "Reset VFO Peaks"),
                "footer": "[▲▼] Row · [◄►/ENT] Change · [CLR] Hub",
            },
            "russian": {
                "hdr": "S-Метр Pro",
                "hero_lbl": "СИГНАЛ И ПИК VFO A/B",
                "hero_sub": "Сегменты 0-14 (отн.)",
                "rows": ("Удержание пика", "Затухание пика", "Сбросить пики"),
                "footer": "[▲▼] Пункт · [◄►/ENT] Изм. · [CLR] Хаб",
            },
            "sample_vals": ("ON", "3 SEC", "[ENT]"),
        },
        {
            "key": "fm",
            "english": {
                "hdr": "FM Radio Pro",
                "hero_lbl": "FM RADIO MODE UI",
                "hero_sub": "FM Mode = Retro · FM ON = Stock",
                "rows": ("Retro FM Mode UI", "Dial Scale Range"),
                "footer": "[▲▼] Row · [◄►/ENT] Change · [CLR] Hub",
            },
            "russian": {
                "hdr": "FM Радио Pro",
                "hero_lbl": "ЭКРАН FM RADIO MODE",
                "hero_sub": "FM Mode = Ретро · FM ON = Сток",
                "rows": ("Ретро FM Mode", "Шкала частот"),
                "footer": "[▲▼] Пункт · [◄►/ENT] Изм. · [CLR] Хаб",
            },
            "sample_vals": ("ON", "88-108"),
        },
        {
            "key": "scope",
            "english": {
                "hdr": "Scope & Display",
                "hero_lbl": f"ID52Mod 1.27 {beta_label}",
                "hero_sub": "Safe Mode: Hold [SQL] at boot",
                "rows": ("Daylight Waterfall", "Dual-Watch Pills"),
                "footer": "[▲▼] Row · [◄►/ENT] Change · [CLR] Hub",
            },
            "russian": {
                "hdr": "Спектр и Экран",
                "hero_lbl": f"ID52Mod 1.27 {beta_label}",
                "hero_sub": "Сейф-режим: [SQL] при старте",
                "rows": ("Светлый водопад", "Фон частот DW"),
                "footer": "[▲▼] Пункт · [◄►/ENT] Изм. · [CLR] Хаб",
            },
            "sample_vals": ("ON", "ON"),
        },
    ]

    page_rles: list[bytes] = []
    page_previews: dict[str, list[Image.Image]] = {p["key"]: [] for p in pages_spec}
    row_ys = (130, 166, 202)

    for spec in pages_spec:
        for bank_idx, pal in enumerate(palettes):
            for lang in ("english", "russian"):
                cp = spec[lang]
                im = Image.new("RGB", (320, 280), pal["bg"])
                d = ImageDraw.Draw(im)
                d.rectangle((0, 0, 319, 34), fill=pal["hdr"])
                d.rectangle((0, 35, 319, 36), fill=pal["accent"])
                d.text((14, 17), cp["hdr"], font=f_hdr, fill=pal["hdr_ink"], anchor="lm")
                d.text((306, 17), "ID52Mod", font=f_ver, fill=pal["hdr_ink"], anchor="rm")

                # Top summary / telemetry card (Y=44..122, Ramp 0 paper fill!)
                d.rounded_rectangle((12, 44, 307, 122), radius=8, fill=pal["card"], outline=pal["edge"], width=1)
                d.text((22, 59), cp["hero_lbl"], font=f_row, fill=pal["accent"], anchor="lm")
                d.text((22, 78), cp["hero_sub"], font=f_sub, fill=pal["muted"], anchor="lm")
                if spec["key"] == "battery":
                    d.rounded_rectangle((22, 100, 297, 114), radius=3, fill=pal["track"], outline=pal["edge"], width=1)

                # Interactive setting rows (Y=130..161, 166..197, 202..233; Ramp 0 paper fill!)
                for r_idx, row_lbl in enumerate(cp["rows"]):
                    ry = row_ys[r_idx]
                    d.rounded_rectangle((12, ry, 307, ry + 31), radius=6, fill=pal["card"], outline=pal["edge"], width=1)
                    d.text((26, ry + 15), row_lbl, font=f_row, fill=pal["ink"], anchor="lm")

                d.rounded_rectangle((12, 247, 307, 271), radius=6, fill=pal["pill_bg"], outline=pal["pill_edge"], width=1)
                d.text((160, 259), cp["footer"], font=f_foot, fill=pal["pill_ink"], anchor="mm")

                page_rles.append(rle_encode_fn(im))

                # Realistic 1x preview with row 0 highlighted & sample runtime values
                prev = im.copy()
                dp = ImageDraw.Draw(prev)
                dp.rectangle((14, row_ys[0] + 4, 18, row_ys[0] + 27), fill=pal["accent"])
                dp.rounded_rectangle((12, row_ys[0], 307, row_ys[0] + 31), radius=6, outline=pal["accent"], width=2)
                for r_idx, sval in enumerate(spec["sample_vals"]):
                    dp.text((296, row_ys[r_idx] + 15), sval, font=f_row, fill=pal["accent"], anchor="rm")
                if spec["key"] == "battery":
                    dp.text((296, 62), "8.0V", font=f_big, fill=pal["ink"], anchor="rm")
                    dp.text((296, 86), "7.9/8.2V LI-ION", font=f_sub, fill=pal["ink"], anchor="rm")
                    for bi in range(10):
                        bx = 26 + bi * 27
                        dp.rectangle((bx, 103, bx + 22, 111), fill=pal["bar_on"] if bi < 8 else pal["bar_off"])
                elif spec["key"] == "smeter":
                    dp.text((22, 102), "VFO A: S9 (PK S9)   VFO B: S3 (PK S7)", font=f_sub, fill=pal["ink"], anchor="lm")
                page_previews[spec["key"]].append(prev)

    return hub_rles, page_rles, {"hub": hub_previews, **page_previews}


def render_fm_radio_beta5_assets(
    font_path: Path,
    rle_encode_fn,
) -> tuple[list[bytes], list[bytes], list[bytes], list[bytes], list[bytes], list[Image.Image]]:
    """Render Beta 5 FM Radio assets: Light Daylight & Dark Night lower tuner consoles + Red needle!

    Returns:
      - radio_rles:  2 PackBits-16 RLE blobs (196x92) [day, night]
      - pill_rles:   4 PackBits-16 RLE blobs (100x21) [day_en, day_ru, night_en, night_ru]
      - dial_rles:   4 PackBits-16 RLE blobs (320x46) [day_88, night_88, day_76, night_76]
      - arrow_rles:  4 PackBits-16 RLE blobs (12x14)  [day_L, day_R, night_L, night_R]
      - badge_rles:  4 PackBits-16 RLE blobs (56x22)  [day_FM, day_ATT, night_FM, night_ATT]
      - previews:    4 full 320x280 1x previews       [day_en, day_ru, night_en, night_ru]
    """
    from cairosvg import svg2png

    fm_dir = _examples_root() / "fm-radio"
    radio_imgs: list[Image.Image] = []
    radio_rles: list[bytes] = []
    for name in ("vintage-radio-day.svg", "vintage-radio-night.svg"):
        png_bytes = svg2png(bytestring=(fm_dir / name).read_bytes(), output_width=196, output_height=92)
        with Image.open(BytesIO(png_bytes)) as im:
            rgb = im.convert("RGB")
        radio_imgs.append(rgb)
        radio_rles.append(rle_encode_fn(rgb))

    scale = 4
    pill_w, pill_h = 100, 21
    f_pill_4x = ImageFont.truetype(str(font_path), 12 * scale)
    themes = (
        {
            "bg": "#ffffff", "pill_fill": "#0c6d76", "pill_ink": "#ffffff",
            "ink": "#1d2930", "arrow": "#191611",
            "console_bg": "#eef3f2", "sep": "#bfd2d0",
            "rule": "#0c6d76", "tick_maj": "#142024", "tick_min": "#688284", "lbl": "#142024",
            "bar_on": "#0c6d76", "bar_off": "#cfdedd",
            "badge_fm_fill": "#eef3f2", "badge_fm_edge": "#0c6d76", "badge_fm_ink": "#0c6d76",
            "badge_att_fill": "#dc2626", "badge_att_edge": "#dc2626", "badge_att_ink": "#ffffff",
            "status_bg": "#a5a6a5", "status_line": "#191611",
        },
        {
            "bg": "#000000", "pill_fill": "#f5a623", "pill_ink": "#0e1012",
            "ink": "#f5a615", "arrow": "#f5a623",
            "console_bg": "#191611", "sep": "#4a391d",
            "rule": "#d99a2e", "tick_maj": "#ffd26a", "tick_min": "#b8832c", "lbl": "#f5b841",
            "bar_on": "#f5b43c", "bar_off": "#4a3a1e",
            "badge_fm_fill": "#191611", "badge_fm_edge": "#f5b43c", "badge_fm_ink": "#f5b841",
            "badge_att_fill": "#f5b43c", "badge_att_edge": "#ffd26a", "badge_att_ink": "#191611",
            "status_bg": "#393d39", "status_line": "#f5a623",
        },
    )

    pill_imgs: list[Image.Image] = []
    pill_rles: list[bytes] = []
    for pal in themes:
        for label in ("FM RADIO", "FM РАДИО"):
            hi = Image.new("RGB", (pill_w * scale, pill_h * scale), pal["bg"])
            d = ImageDraw.Draw(hi)
            d.rounded_rectangle((0, 0, pill_w * scale - 1, pill_h * scale - 1), radius=10 * scale, fill=pal["pill_fill"])
            d.text((pill_w * scale // 2, pill_h * scale // 2), label, font=f_pill_4x, fill=pal["pill_ink"], anchor="mm")
            pill = hi.resize((pill_w, pill_h), Image.Resampling.LANCZOS)
            pill_imgs.append(pill)
            pill_rles.append(rle_encode_fn(pill))

    arrow_imgs: list[Image.Image] = []
    arrow_rles: list[bytes] = []
    aw, ah = 12, 14
    for pal in themes:
        for direction in ("left", "right"):
            hi = Image.new("RGB", (aw * scale, ah * scale), pal["bg"])
            d = ImageDraw.Draw(hi)
            if direction == "left":
                pts = [(aw * scale - 2 * scale, 1 * scale), (2 * scale, ah * scale // 2), (aw * scale - 2 * scale, ah * scale - 1 * scale)]
            else:
                pts = [(2 * scale, 1 * scale), (aw * scale - 2 * scale, ah * scale // 2), (2 * scale, ah * scale - 1 * scale)]
            d.polygon(pts, fill=pal["arrow"])
            ar = hi.resize((aw, ah), Image.Resampling.LANCZOS)
            arrow_imgs.append(ar)
            arrow_rles.append(rle_encode_fn(ar))

    # 4 Dial Scales (320x46): [day_88_108, night_88_108, day_76_108, night_76_108]
    dial_w, dial_h = 320, 46
    f_dial_4x = ImageFont.truetype(str(font_path), 13 * scale)
    dial_imgs: list[Image.Image] = []
    dial_rles: list[bytes] = []
    for band_mode in ("88_108", "76_108"):
        for pal in themes:
            hi_d = Image.new("RGB", (dial_w * scale, dial_h * scale), pal["console_bg"])
            dd = ImageDraw.Draw(hi_d)
            dd.line((0, 0, dial_w * scale - 1, 0), fill=pal["sep"], width=scale)
            dd.line((18 * scale, 21 * scale, 302 * scale, 21 * scale), fill=pal["rule"], width=round(1.6 * scale))
            if band_mode == "88_108":
                # 88@35, 92@85, 96@135, 100@185, 104@235, 108@285 (50 px per 4 MHz)
                for step in range(-2, 28):
                    tx = 35 + step * 10
                    if tx < 20 or tx > 300:
                        continue
                    if step % 5 == 0 and 0 <= step <= 25:
                        dd.line((tx * scale, 9 * scale, tx * scale, 21 * scale), fill=pal["tick_maj"], width=round(1.8 * scale))
                        dd.text((tx * scale, 33 * scale), str(88 + (step // 5) * 4), font=f_dial_4x, fill=pal["lbl"], anchor="mm")
                    else:
                        top_y = 14 if (step % 5 in (2, 3)) else 16
                        dd.line((tx * scale, top_y * scale, tx * scale, 21 * scale), fill=pal["tick_min"], width=round(1.2 * scale))
            else:
                # 76@32, 84@96, 92@160, 100@224, 108@288 (64 px per 8 MHz = 8 px per 1 MHz)
                for mhz in range(75, 110):
                    tx = 32 + (mhz - 76) * 8
                    if tx < 20 or tx > 300:
                        continue
                    if (mhz - 76) % 8 == 0 and 76 <= mhz <= 108:
                        dd.line((tx * scale, 9 * scale, tx * scale, 21 * scale), fill=pal["tick_maj"], width=round(1.8 * scale))
                        dd.text((tx * scale, 33 * scale), str(mhz), font=f_dial_4x, fill=pal["lbl"], anchor="mm")
                    else:
                        top_y = 13 if ((mhz - 76) % 4 == 0) else 16
                        dd.line((tx * scale, top_y * scale, tx * scale, 21 * scale), fill=pal["tick_min"], width=round(1.2 * scale))
            di = hi_d.resize((dial_w, dial_h), Image.Resampling.LANCZOS)
            dial_imgs.append(di)
            dial_rles.append(rle_encode_fn(di))

    # 4 Bottom-right pill badges (56x22): [day_FM, day_ATT, night_FM, night_ATT]
    bw, bh = 56, 22
    f_badge_4x = ImageFont.truetype(str(font_path), 13 * scale)
    badge_imgs: list[Image.Image] = []
    badge_rles: list[bytes] = []
    for pal in themes:
        for lbl, fill_c, edge_c, ink_c in (
            ("FM", pal["badge_fm_fill"], pal["badge_fm_edge"], pal["badge_fm_ink"]),
            ("ATT", pal["badge_att_fill"], pal["badge_att_edge"], pal["badge_att_ink"]),
        ):
            hi_b = Image.new("RGB", (bw * scale, bh * scale), pal["console_bg"])
            db = ImageDraw.Draw(hi_b)
            db.rounded_rectangle(
                (scale, scale, bw * scale - scale - 1, bh * scale - scale - 1),
                radius=9 * scale, fill=fill_c, outline=edge_c, width=round(1.6 * scale),
            )
            db.text((bw * scale // 2, bh * scale // 2), lbl, font=f_badge_4x, fill=ink_c, anchor="mm")
            bi = hi_b.resize((bw, bh), Image.Resampling.LANCZOS)
            badge_imgs.append(bi)
            badge_rles.append(rle_encode_fn(bi))

    # 4 Realistic 1x 320x280 visual proofs (102.5 MHz -> red needle at exact X = 216!)
    f_status = ImageFont.truetype(str(font_path), 14)
    f_freq = ImageFont.truetype(str(font_path), 31)
    f_mhz = ImageFont.truetype(str(font_path), 20)
    previews: list[Image.Image] = []
    for bank_idx, pal in enumerate(themes):
        for lang_idx in (0, 1):
            im = Image.new("RGB", (320, 280), pal["bg"])
            d = ImageDraw.Draw(im)
            d.rectangle((0, 0, 319, 22), fill=pal["status_bg"])
            d.line((0, 23, 319, 23), fill=pal["status_line"], width=1)
            d.rectangle((8, 6, 30, 16), outline=pal["ink"], width=1)
            d.rectangle((10, 8, 26, 14), fill=pal["ink"])
            d.rectangle((31, 9, 33, 13), fill=pal["ink"])
            d.text((42, 11), "8.0V", font=f_status, fill=pal["ink"], anchor="lm")
            d.text((310, 11), "SD  16:11", font=f_status, fill=pal["ink"], anchor="rm")
            im.paste(pill_imgs[bank_idx * 2 + lang_idx], (12, 28))
            im.paste(radio_imgs[bank_idx], (62, 50))
            im.paste(arrow_imgs[bank_idx * 2], (26, 158))
            im.paste(arrow_imgs[bank_idx * 2 + 1], (282, 158))
            d.text((186, 165), "102.5", font=f_freq, fill=pal["ink"], anchor="rm")
            d.text((192, 168), "MHz", font=f_mhz, fill=pal["ink"], anchor="lm")
            # Theme-matched lower tuner console (LIGHT in Daylight, DARK in Night!)
            d.rectangle((0, 186, 319, 279), fill=pal["console_bg"])
            im.paste(dial_imgs[bank_idx], (0, 188))
            # Crisp interactive RED tuning needle at 102.5 MHz -> nx = 35 + ((145 * 5) >> 2) = 216
            nx = 216
            d.rectangle((nx - 2, 191, nx + 2, 214), fill=pal["console_bg"])
            d.rectangle((nx - 1, 192, nx + 1, 213), fill="#dc2626")
            d.rectangle((nx, 193, nx, 212), fill="#ff665a")
            for b_i in range(4):
                bx = 20 + b_i * 6
                bh_px = 4 + b_i * 4
                d.rectangle((bx, 262 - bh_px, bx + 3, 261), fill=pal["bar_on"])
            for s_i in range(10):
                sx = 54 + s_i * 17
                d.rectangle((sx, 249, sx + 13, 261), fill=pal["bar_on"] if s_i < 8 else pal["bar_off"])
            im.paste(badge_imgs[bank_idx * 2], (244, 245))
            previews.append(im)

    return radio_rles, pill_rles, dial_rles, arrow_rles, badge_rles, previews
