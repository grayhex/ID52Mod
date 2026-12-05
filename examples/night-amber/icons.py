"""Original illustrations for the paired chrome bank and first motif group."""

import math

from PIL import Image, ImageDraw


BG = "#17120d"
PANEL = "#241c13"
BAR = "#312418"
DIM = "#5e4930"
MUTED = "#c5a77d"
AMBER = "#ffba55"
INK = "#ffebc5"
HOT = "#ff7354"
MOTIFS = (
    "clock", "star", "gateway", "question", "circle", "beacon", "satellite",
    "sun", "radio", "diamond", "camp", "flag", "shop", "excavator",
    "speed", "warning", "target", "tornado", "blocked",
)
FIRST_MOTIF = 38
IMAGE_END = FIRST_MOTIF + len(MOTIFS)


def chrome(image_id, size):
    role = image_id % 19
    variant = image_id // 19
    if variant:
        background, panel, bar, dim, muted, accent, ink = BG, PANEL, BAR, DIM, MUTED, AMBER, INK
    else:
        background, panel, bar = "#f0f3f0", "#e3e9e7", "#d8e1df"
        dim, muted, accent, ink = "#97aaa9", "#415963", "#006e80", "#112a35"
    width, height = size
    image = Image.new("RGB", size, background)
    draw = ImageDraw.Draw(image)

    if role < 10 or 15 <= role <= 17:
        # Divider and frame strips use flat bands at their native dimensions.
        series = (dim, muted, bar, accent, bar, dim, panel, accent, dim,
                  bar, panel, panel, panel, panel, panel, accent, bar, dim)
        draw.rectangle((0, 0, width - 1, height - 1), fill=series[role])
        cap = accent if role in (2, 4, 7, 15, 17) else panel
        draw.line((0, 0, width - 1, 0), fill=cap)
        draw.line((0, height - 1, width - 1, height - 1), fill=background)
        if width > 1:
            draw.line((width - 1, 1, width - 1, height - 2), fill=bar)
    elif role in (10, 11, 12):
        if role != 10:
            draw.rectangle((0, 0, width - 1, height - 1), fill=panel if role == 11 else bar)
        mid = height // 2
        if role == 10:
            # The importer retains the separately declared black/white matte.
            draw.rectangle((0, 0, width - 1, height - 1), fill=accent)
        else:
            draw.line((3, mid - 5, width - 3, mid, 3, mid + 5),
                      fill=accent if role == 11 else ink, width=2)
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


def motif(role, size, font, small_font):
    # Draw once on a common coordinate grid and fit the native bounds.
    image = Image.new("RGB", (48, 48), BG)
    draw = ImageDraw.Draw(image)

    def line(points, color=AMBER, width=3):
        draw.line(points, fill=color, width=width, joint="curve")

    def box(bounds, color=AMBER, radius=2):
        draw.rounded_rectangle(bounds, radius=radius, outline=color, width=2)

    def ring(bounds, color=AMBER):
        draw.ellipse(bounds, outline=color, width=2)

    def label(text, at=(24, 24), color=INK, face=font):
        draw.text(at, text, font=face, anchor="mm", fill=color)

    if role == "clock":
        ring((6, 6, 42, 42))
        line([(24, 12), (24, 24), (32, 29)], INK, 3)
    elif role == "star":
        points = []
        for i in range(12):
            angle = i * math.pi / 6 - math.pi / 2
            radius = 18 if i % 2 == 0 else 8
            points.append((24 + round(radius * math.cos(angle)), 24 + round(radius * math.sin(angle))))
        line(points + points[:1])
    elif role in ("gateway", "diamond"):
        line([(24, 7), (41, 24), (24, 41), (7, 24), (24, 7)])
        if role == "gateway":
            label("G")
    elif role == "question":
        ring((7, 7, 41, 41))
        label("?")
    elif role == "circle":
        ring((7, 7, 41, 41))
    elif role == "beacon":
        line([(15, 38), (19, 16), (29, 16), (33, 38)], INK)
        line([(10, 39), (38, 39)])
        box((18, 9, 30, 17))
        line([(16, 11), (8, 8)], AMBER, 2)
        line([(32, 11), (40, 8)], AMBER, 2)
        line([(18, 26), (31, 26)], MUTED)
    elif role == "satellite":
        line([(13, 13), (35, 35)])
        draw.polygon([(14, 6), (22, 14), (14, 22), (6, 14)], outline=INK, width=2)
        draw.polygon([(34, 26), (42, 34), (34, 42), (26, 34)], outline=INK, width=2)
        ring((19, 19, 29, 29))
    elif role == "sun":
        ring((14, 14, 34, 34))
        for i in range(8):
            angle = i * math.pi / 4
            line([(24 + round(r * math.cos(angle)), 24 + round(r * math.sin(angle)))
                  for r in (15, 20)], AMBER, 2)
    elif role == "radio":
        box((6, 12, 42, 36))
        box((11, 17, 26, 26), INK)
        ring((30, 17, 38, 25))
        line([(11, 31), (24, 31)], MUTED, 2)
    elif role == "camp":
        ring((6, 6, 42, 42))
        line([(11, 34), (24, 13), (37, 34), (11, 34)], INK)
        line([(24, 22), (24, 34)], MUTED, 2)
    elif role == "flag":
        line([(11, 40), (11, 9), (37, 9), (29, 18), (11, 18)], HOT)
        line([(7, 40), (17, 40)], MUTED, 2)
    elif role == "shop":
        box((8, 20, 40, 39))
        box((7, 9, 41, 22), INK)
        label("HAM", (24, 15), face=small_font)
        line([(21, 39), (21, 28), (30, 28), (30, 39)], MUTED, 2)
    elif role == "excavator":
        box((7, 31, 30, 39))
        box((12, 22, 25, 30), INK)
        line([(25, 25), (29, 13), (36, 11), (41, 22), (37, 25)], AMBER, 3)
    elif role == "speed":
        box((6, 10, 42, 32))
        label("SPD", (24, 21), face=small_font)
        line([(24, 33), (24, 40)], MUTED, 2)
    elif role == "warning":
        line([(24, 7), (43, 40), (5, 40), (24, 7)], HOT)
        label("!", (24, 28), HOT)
    elif role == "target":
        ring((6, 6, 42, 42), HOT)
        ring((14, 14, 34, 34), INK)
        ring((21, 21, 27, 27), HOT)
    elif role == "tornado":
        for x, y, w in [(6, 10, 36), (9, 16, 31), (12, 22, 25),
                        (15, 28, 18), (18, 34, 12), (20, 40, 7)]:
            line([(x, y), (x + w, y - 2)], AMBER if y < 28 else MUTED, 2)
    elif role == "blocked":
        line([(9, 9), (39, 39)], HOT, 4)
        line([(39, 9), (9, 39)], HOT, 4)
        line([(6, 24), (14, 24)], INK, 2)
        line([(34, 24), (42, 24)], INK, 2)
    else:
        raise ValueError(f"Unknown motif: {role}")
    return image.resize(size, Image.Resampling.LANCZOS)
