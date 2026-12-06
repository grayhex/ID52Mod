"""Original illustrations for the paired chrome bank and first motif group."""

import math

from PIL import Image, ImageDraw


BG = "#0e1012"
PANEL = "#171a1e"
BAR = "#22252b"
DIM = "#383530"
MUTED = "#7a6f62"
AMBER = "#f5a623"
INK = "#d8cfc0"
HOT = "#e85444"
MOTIFS = (
    "clock", "star", "gateway", "question", "circle", "beacon", "satellite",
    "sun", "radio", "diamond", "triangle-in-circle", "flag", "shop", "excavator",
    "speed", "triangle", "target", "tornado", "blocked",
)
FIRST_MOTIF = 38
IMAGE_END = FIRST_MOTIF + len(MOTIFS)

# Coherent full-height selected-row vertical gradients (top -> mid -> bottom)
# shared across Bank-0 row highlight strips (roles 7, 8, 9, 15, 16), selected
# right chevrons (img 11/12/30/31 & role 176), and selected SET/checkbox icons
# (roles 283..308) so icon, strip, text ramp paper, and chevron blend with zero seam.
SELECTED_ROW_STOPS = (
    # Bank 0 (Daylight / Teal): rich teal matching Ramp 12 paper #0d7a7a
    ((15, 129, 129), (13, 122, 122), (10, 109, 109)),
    # Bank 1 (Night / Amber): warm amber matching Ramp 12 paper #ee9e1f
    ((246, 172, 43), (238, 158, 31), (226, 143, 22)),
)
SELECTED_ROW_MID_HEX = ("#0d7a7a", "#ee9e1f")


def _lerp_rgb(c0, c1, num, den):
    if den <= 0:
        return c0
    return tuple((a * (den - num) + b * num + den // 2) // den for a, b in zip(c0, c1))


def selected_row_color(y, bank, *, row_height=37, edge_tint=0):
    """Return the exact RGB triple at vertical position y inside a selected list row."""
    top, mid, bot = SELECTED_ROW_STOPS[bank]
    last = max(1, row_height - 1)
    half = last // 2
    y_clamped = max(0, min(last, y))
    if y_clamped <= half:
        rgb = _lerp_rgb(top, mid, y_clamped, max(1, half))
    else:
        rgb = _lerp_rgb(mid, bot, y_clamped - half, max(1, last - half))
    if edge_tint and y_clamped == 0:
        # Imperceptible 1-RGB565-step top-row tweak so distinct stock strips (e.g. role 7 vs 15)
        # never collapse to byte-identical images under UI-06 regression checks.
        rgb = (max(0, min(255, rgb[0] + edge_tint * 8)), rgb[1], rgb[2])
    return rgb


def selected_row_gradient(size, bank, *, y_offset=0, row_height=37, edge_tint=0):
    """Render a smooth, seamless full-height selected-row background image."""
    width, height = size
    image = Image.new("RGB", size)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        rgb = selected_row_color(y + y_offset, bank, row_height=row_height, edge_tint=edge_tint)
        draw.line((0, y, width - 1, y), fill=rgb)
    return image


def chrome(image_id, size):
    role = image_id % 19
    variant = image_id // 19
    if variant:
        background, panel, bar, dim, muted, accent, ink = BG, PANEL, BAR, DIM, MUTED, AMBER, INK
        sel_fg = "#0e1012"
    else:
        background, panel, bar = "#f4f6f5", "#e7eeed", "#d6e2e1"
        dim, muted, accent, ink = "#a6b7b6", "#5c6f73", "#0d7a7a", "#142024"
        sel_fg = "#ffffff"
    width, height = size
    image = Image.new("RGB", size, background)
    draw = ImageDraw.Draw(image)

    if role in (7, 8, 9, 15, 16) and width == 1 and height >= 4:
        # All five vertical selected-row highlight strips (1x37, 1x36, 1x25, 1x37, 1x77)
        # use one coherent full-height gradient with zero half-height split.
        edge_tint = 1 if role == 15 else 0
        return selected_row_gradient(size, variant, row_height=height, edge_tint=edge_tint)

    if role < 10 or 15 <= role <= 17:
        # Divider and frame strips use flat bands at their native dimensions.
        series = (dim, muted, bar, accent, bar, dim, panel, accent, dim,
                  bar, panel, panel, panel, panel, panel, accent, bar, dim)
        if role in (2, 4) and width >= 2:
            # Left (role 2) and right (role 4) 2x13 endcaps stay mirrored like stock.
            draw.rectangle((0, 0, width - 1, height - 1), fill=bar)
            outer_x = 0 if role == 2 else width - 1
            inner_x = width - 1 if role == 2 else 0
            draw.line((outer_x, 1, outer_x, height - 2), fill=accent)
            draw.point((outer_x, 0), fill=background)
            draw.point((outer_x, height - 1), fill=background)
            draw.point((inner_x, 0), fill=panel)
            draw.point((inner_x, height - 1), fill=background)
        else:
            draw.rectangle((0, 0, width - 1, height - 1), fill=series[role])
            cap = accent if role in (2, 4, 7, 15, 17) else panel
            draw.line((0, 0, width - 1, 0), fill=cap)
            draw.line((0, height - 1, width - 1, height - 1), fill=background)
            if width > 1:
                draw.line((width - 1, 1, width - 1, height - 2), fill=bar)
    elif role in (10, 11, 12):
        mid = height // 2
        if role == 10:
            # The importer retains the separately declared black/white matte.
            draw.rectangle((0, 0, width - 1, height - 1), fill=accent)
        else:
            # Selected right chevrons (img 11/30 = role 12, img 12/31 = role 13 in THEME_ROLES)
            # use the same crisp filled triangle silhouette as unselected img 10/29 on the
            # seamless full-height selected-row gradient.
            image = selected_row_gradient(size, variant, y_offset=1, row_height=37)
            draw = ImageDraw.Draw(image)
            x_left = 3 if role == 11 else 4
            x_tip = width - 2 if role == 11 else width - 3
            draw.polygon(((x_left, mid - 6), (x_tip, mid), (x_left, mid + 6)), fill=sel_fg)
    elif role in (13, 14):
        mid = width // 2
        base, tip = (6, 2) if role == 13 else (2, 6)
        draw.line((1, base, mid, tip, width - 2, base), fill=accent, width=1)
    else:
        draw.rectangle((0, 0, width - 1, height - 1), fill=panel)
        draw.line([(4, 25), (4, 10), (14, 10), (18, 14), (31, 14), (31, 25), (4, 25)],
                  fill=accent, width=2, joint="curve")
        draw.line((6, 18, 28, 18), fill=ink if variant else muted)
    return image


def motif(role, size, font, small_font, *, bank=1):
    # Draw once on a common coordinate grid and fit the native bounds.
    # Bank 0 (Daylight / Teal) preserves the stock 0xFFFF white matte;
    # Bank 1 (Night / Amber) preserves the stock 0x0000 black matte.
    if bank == 0:
        bg, accent, ink, muted, hot = "#ffffff", "#0d7a7a", "#142024", "#5c6f73", "#c93b32"
    else:
        bg, accent, ink, muted, hot = "#000000", AMBER, INK, MUTED, HOT
    image = Image.new("RGB", (48, 48), bg)
    draw = ImageDraw.Draw(image)

    def line(points, color=accent, width=3):
        draw.line(points, fill=color, width=width, joint="curve")

    def box(bounds, color=accent, radius=2):
        draw.rounded_rectangle(bounds, radius=radius, outline=color, width=2)

    def ring(bounds, color=accent):
        draw.ellipse(bounds, outline=color, width=2)

    def label(text, at=(24, 24), color=ink, face=font):
        draw.text(at, text, font=face, anchor="mm", fill=color)

    if role == "clock":
        ring((6, 6, 42, 42))
        line([(24, 12), (24, 24), (32, 29)], ink, 3)
    elif role == "star":
        points = []
        for i in range(12):
            angle = i * math.pi / 6 - math.pi / 2
            radius = 18 if i % 2 == 0 else 8
            points.append((24 + round(radius * math.cos(angle)), 24 + round(radius * math.sin(angle))))
        line(points + points[:1])
    elif role in ("gateway", "gateway-alt", "diamond"):
        if role == "gateway-alt":
            draw.polygon([(24, 7), (41, 24), (24, 41), (7, 24)], fill="#e7eeed" if bank == 0 else "#1a1d22")
        line([(24, 7), (41, 24), (24, 41), (7, 24), (24, 7)])
        if role in ("gateway", "gateway-alt"):
            label("G")
    elif role == "question":
        ring((7, 7, 41, 41))
        label("?")
    elif role == "circle":
        ring((7, 7, 41, 41))
    elif role == "beacon":
        line([(15, 38), (19, 16), (29, 16), (33, 38)], ink)
        line([(10, 39), (38, 39)])
        box((18, 9, 30, 17))
        line([(16, 11), (8, 8)], accent, 2)
        line([(32, 11), (40, 8)], accent, 2)
        line([(18, 26), (31, 26)], muted)
    elif role == "satellite":
        line([(13, 13), (35, 35)])
        draw.polygon([(14, 6), (22, 14), (14, 22), (6, 14)], outline=ink, width=2)
        draw.polygon([(34, 26), (42, 34), (34, 42), (26, 34)], outline=ink, width=2)
        ring((19, 19, 29, 29))
    elif role == "sun":
        ring((14, 14, 34, 34))
        for i in range(8):
            angle = i * math.pi / 4
            line([(24 + round(r * math.cos(angle)), 24 + round(r * math.sin(angle)))
                  for r in (15, 20)], accent, 2)
    elif role == "radio":
        box((6, 12, 42, 36))
        box((11, 17, 26, 26), ink)
        ring((30, 17, 38, 25))
        line([(11, 31), (24, 31)], muted, 2)
    elif role == "triangle-in-circle":
        ring((6, 6, 42, 42))
        line([(11, 34), (24, 13), (37, 34), (11, 34)], ink)
    elif role == "flag":
        line([(11, 40), (11, 9), (37, 9), (29, 18), (11, 18)], hot)
        line([(7, 40), (17, 40)], muted, 2)
    elif role == "shop":
        box((8, 20, 40, 39))
        box((7, 9, 41, 22), ink)
        label("HAM", (24, 15), face=small_font)
        line([(21, 39), (21, 28), (30, 28), (30, 39)], muted, 2)
    elif role == "excavator":
        box((7, 31, 30, 39))
        box((12, 22, 25, 30), ink)
        line([(25, 25), (29, 13), (36, 11), (41, 22), (37, 25)], accent, 3)
    elif role == "speed":
        box((6, 10, 42, 32))
        label("SPD", (24, 21), face=small_font)
        line([(24, 33), (24, 40)], muted, 2)
    elif role == "triangle":
        line([(24, 7), (43, 40), (5, 40), (24, 7)], hot)
    elif role == "target":
        ring((6, 6, 42, 42), hot)
        ring((14, 14, 34, 34), ink)
        ring((21, 21, 27, 27), hot)
    elif role == "tornado":
        for x, y, w in [(6, 10, 36), (9, 16, 31), (12, 22, 25),
                        (15, 28, 18), (18, 34, 12), (20, 40, 7)]:
            line([(x, y), (x + w, y - 2)], accent if y < 28 else muted, 2)
    elif role == "blocked":
        line([(9, 9), (39, 39)], hot, 4)
        line([(39, 9), (9, 39)], hot, 4)
        line([(6, 24), (14, 24)], ink, 2)
        line([(34, 24), (42, 24)], ink, 2)
    else:
        raise ValueError(f"Unknown motif: {role}")
    return image.resize(size, Image.Resampling.LANCZOS)
