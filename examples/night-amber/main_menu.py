"""Render the verified native main-menu resources and private 1× comparisons."""

from collections import Counter
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import struct
from xml.etree import ElementTree

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

from id52mod.ui_artwork import import_png
from id52mod.ui_patch import Layout, THEME_BASE, THEME_STRIDE


ASSETS = Path(__file__).with_name("main-menu")
ROLE_TABLE = 0x4311C
THEME_ROLES = 0x4CC
POSITION_TABLE = 0x159A8
SLOT_TABLE = 0x430D4
SCREEN = (320, 280)
LANGUAGES = ("english", "japanese")


def read_manifest():
    manifest = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
    if manifest["schema"] != 1 or manifest["surface"] != "main-menu":
        raise ValueError("Unsupported main-menu artwork manifest")
    return manifest


def native_slots(component):
    """Return the inclusive icon and label rectangles for the nine stock slots."""
    return [
        tuple(struct.unpack_from(">4H", component, POSITION_TABLE + entry * 8)
              for entry in struct.unpack_from(">2I", component, SLOT_TABLE + slot * 8))
        for slot in range(9)
    ]


def native_ids(component, index, bank):
    record = struct.unpack_from(">6I", component, ROLE_TABLE + index * 24)
    theme = THEME_BASE + bank * THEME_STRIDE + THEME_ROLES
    return [struct.unpack_from(">I", component, theme + role * 4)[0] for role in record]


def fit_icon(svg, settings, *, rich=False):
    from cairosvg import svg2png

    width, height = (value * settings["supersample"] for value in settings["icon_fit"])
    if rich:
        result = svg2png(bytestring=svg, output_width=width, output_height=height)
        with Image.open(BytesIO(result)) as rendered:
            rgba = rendered.convert("RGBA")
        bounds = rgba.getchannel("A").getbbox()
        if bounds is None:
            raise ValueError("SVG has no visible artwork")
        drawn_width, drawn_height = bounds[2] - bounds[0], bounds[3] - bounds[1]
        fit = min(width / drawn_width, height / drawn_height)
        size = round(drawn_width * fit), round(drawn_height * fit)
        return (rgba.crop(bounds).resize(size, Image.Resampling.LANCZOS),)

    source = ElementTree.fromstring(svg)
    paths = list(source)
    if len(paths) != 2 or paths[0].get("opacity") != "0.2" or paths[1].get("opacity") is not None:
        raise ValueError("Expected the two upstream Phosphor Duotone layers")
    layers = []
    for path in paths:
        # Keep the two upstream shapes and replace their shared tint locally.
        path.attrib.pop("opacity", None)
        layer = ElementTree.Element(source.tag, source.attrib)
        layer.append(path)
        result = svg2png(bytestring=ElementTree.tostring(layer), output_width=width, output_height=height)
        with Image.open(BytesIO(result)) as rendered:
            layers.append(rendered.getchannel("A"))
    bounds = ImageChops.lighter(*layers).getbbox()
    if bounds is None:
        raise ValueError("SVG has no visible artwork")
    drawn_width, drawn_height = bounds[2] - bounds[0], bounds[3] - bounds[1]
    fit = min(width / drawn_width, height / drawn_height)
    size = round(drawn_width * fit), round(drawn_height * fit)
    return tuple(layer.crop(bounds).resize(size, Image.Resampling.LANCZOS) for layer in layers)


def label_mask(text, font, settings):
    left, top, right, bottom = font.getbbox(text)
    mask = Image.new("L", (right - left, bottom - top))
    ImageDraw.Draw(mask).text((-left, -top), text, fill=255, font=font)
    mask = mask.crop(mask.getbbox())
    limit = [value * settings["supersample"] for value in settings["label_fit"]]
    if mask.width > limit[0] or mask.height > limit[1]:
        raise ValueError(f"Label exceeds its native artwork bounds: {text}")
    return mask


def render(masks, role, bank, geometry, settings):
    kind, state = role.split("_")
    scale = settings["supersample"]
    width, height = (value * scale for value in geometry[kind])
    outer_height = sum(geometry[part][1] for part in ("icon", "english")) * scale
    inset = settings["card_inset"] * scale
    bounds = (inset, inset, width - inset - 1, outer_height - inset - 1)
    radius = settings["card_radius"] * scale
    style = bank[state]
    panel = Image.new("RGB", (width, outer_height), bank["matte"])
    shape = Image.new("L", panel.size)
    ImageDraw.Draw(shape).rounded_rectangle(bounds, radius=radius, fill=255)
    gradient = Image.linear_gradient("L").resize(panel.size, Image.Resampling.BILINEAR)
    surface = ImageOps.colorize(gradient, style["card_top"], style["card_bottom"])
    if "inner_glow" in style:
        # Soft luminous inner edge glow matching Issue #50 Mockup 2 selected cards.
        glow_mask = Image.new("L", panel.size, 0)
        ImageDraw.Draw(glow_mask).rounded_rectangle(
            bounds, radius=radius, outline=255, width=6 * scale,
        )
        glow_mask = glow_mask.filter(ImageFilter.GaussianBlur(radius=4 * scale))
        glow_mask = ImageChops.multiply(glow_mask, shape).point(lambda v: int(v * 0.55))
        surface.paste(style["inner_glow"], (0, 0), glow_mask)
    elif "highlight" in style:
        halo = ImageOps.invert(Image.radial_gradient("L")).resize(panel.size, Image.Resampling.BILINEAR)
        surface.paste(style["highlight"], (0, 0), halo.point(lambda value: value // 2))
    panel.paste(surface, mask=shape)
    if style["edge_width"]:
        ImageDraw.Draw(panel).rounded_rectangle(
            bounds, radius=radius, outline=style["edge"], width=style["edge_width"] * scale,
        )
    row = 0 if kind == "icon" else geometry["icon"][1] * scale
    card = panel.crop((0, row, width, row + height))
    x, y = settings["icon_center" if kind == "icon" else "label_center"]
    if kind == "icon" and len(masks) == 1 and masks[0].mode == "RGBA":
        icon_rgba = masks[0]
        card.paste(icon_rgba, (x * scale - icon_rgba.width // 2, y * scale - icon_rgba.height // 2), icon_rgba)
    else:
        colors = (style["fill"], style["ink"]) if kind == "icon" else (style["text"],)
        for mask, color in zip(masks, colors, strict=True):
            card.paste(color, (x * scale - mask.width // 2, y * scale - mask.height // 2), mask)
    # A 4× box filter keeps the outer matte exact and the frame edges aligned.
    return card.resize(tuple(geometry[kind]), Image.Resampling.BOX)


def from_png(data):
    with Image.open(BytesIO(data)) as image:
        return image.copy()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_comparisons(outdir, manifest, slots, tiles, release):
    catalog = outdir / "comparison"
    catalog.mkdir()
    display = {"english": "english", "japanese": "japanese-to-russian"}
    geometry = manifest["geometry"]
    width, icon_height = geometry["icon"]
    tile_height = icon_height + geometry["english"][1]
    proofs = []
    for bank, colors in enumerate(manifest["banks"]):
        for language in LANGUAGES:
            name = f"bank-{bank}-{display[language]}"
            sheet = Image.new("RGB", (4 * (width + 6) + 4, 32 + len(tiles) * (tile_height + 23)), "#15171b")
            draw = ImageDraw.Draw(sheet)
            for col, heading in enumerate(("Original · normal", "Modern · normal",
                                           "Original · selected", "Modern · selected")):
                draw.text((5 + col * (width + 6), 8), heading, fill="#d8cfc0")
            for index, concept in enumerate(manifest["concepts"]):
                row = 28 + index * (tile_height + 23)
                subtitle = f'{concept["labels"]["english"]}  ·  {concept["icon"]["name"]}  ·  {concept["status"]}'
                draw.text((5, row), subtitle, fill="#9e9588")
                for col, (state, version) in enumerate((("normal", 0), ("normal", 1),
                                                        ("selected", 0), ("selected", 1))):
                    x, y = 5 + col * (width + 6), row + 16
                    for role, top in (("icon", 0), (language, icon_height)):
                        sheet.paste(tiles[index][bank][f"{role}_{state}"][version], (x, y + top))
            sheet.save(catalog / f"{name}.png")

            # Menu IDs are runtime choices. These are explicit fixture orders
            # for the confirmed slots; they are not a claim about default order.
            for page, order in enumerate((range(9), (0, 1, 2, 3, 4, 5, 6, 7, 9)), start=1):
                selected = 4 if page == 1 else 8
                proof = Image.new("RGB", (2 * SCREEN[0] + 12, SCREEN[1] + 24), "#15171b")
                draw = ImageDraw.Draw(proof)
                for version, heading in enumerate(("Original", "Modern")):
                    x = version * (SCREEN[0] + 12)
                    screen = Image.new("RGB", SCREEN, colors["matte"])
                    for slot, index in enumerate(order):
                        state = "selected" if slot == selected else "normal"
                        for role, rect in zip(("icon", language), slots[slot]):
                            screen.paste(tiles[index][bank][f"{role}_{state}"][version], rect[:2])
                    draw.text((x + 6, 5), heading, fill="#d8cfc0")
                    proof.paste(screen, (x, 24))
                filename = f"{name}-layout-{page}.png"
                proof.save(catalog / filename)
                proofs.append({
                    "preview": filename, "bank": bank, "language_branch": language,
                    "menu_role_ids": [index + 1 for index in order], "selected_slot": selected,
                })

    counts = Counter(concept["status"] for concept in manifest["concepts"])
    write_json(catalog / "coverage.json", {
        "schema": manifest["schema"], "release": release, "surface": manifest["surface"],
        "coverage": {status: counts[status] for status in ("reused", "custom", "unresolved")},
        "assets": manifest,
        "stock_slot_rectangles": slots,
        "illustrative_layouts": proofs,
    })


def generate(outdir, font_path, component1, component4):
    manifest = read_manifest()
    settings = manifest["rasterization"]
    layout = Layout({"component1": component1.read_bytes(), "component4": component4.read_bytes()})
    try:
        import cairosvg
    except ImportError as error:
        raise ValueError("Install CairoSVG 2.8.2 to generate main-menu artwork") from error
    if f"CairoSVG {cairosvg.__version__}" != settings["renderer"]:
        raise ValueError(f'Expected {settings["renderer"]} for main-menu artwork')
    if sha256(font_path.read_bytes()).hexdigest() != settings["label_font_sha256"]:
        raise ValueError(f'Expected {settings["label_font"]} from the pinned Inter release')

    font = ImageFont.truetype(str(font_path), settings["label_font_size"] * settings["supersample"])
    c1, c4 = (layout.originals[name] for name in ("component1", "component4"))
    slots = native_slots(c1)
    geometry = manifest["geometry"]
    for icon, label in slots:
        for rect, kind in ((icon, "icon"), (label, "english")):
            left, top, right, bottom = rect
            if ([right - left + 1, bottom - top + 1] != geometry[kind]
                    or not (0 <= left <= right < SCREEN[0] and 0 <= top <= bottom < SCREEN[1])):
                raise ValueError("Main-menu slot exceeds the verified framebuffer bounds")

    outdir.mkdir(parents=True)
    edits = []
    tiles = []
    for index, concept in enumerate(manifest["concepts"]):
        icon = concept["icon"]
        is_rich = icon.get("variant") == "rich-rgba"
        svg_day = (ASSETS / icon["file"]).read_bytes()
        if sha256(svg_day).hexdigest() != icon["sha256"]:
            raise ValueError(f'Unexpected SVG hash for {icon["name"]}')
        if "file_night" in icon:
            svg_night = (ASSETS / icon["file_night"]).read_bytes()
            if sha256(svg_night).hexdigest() != icon["sha256_night"]:
                raise ValueError(f'Unexpected night SVG hash for {icon["name"]}')
        else:
            svg_night = svg_day
        icon_by_bank = (fit_icon(svg_day, settings, rich=is_rich), fit_icon(svg_night, settings, rich=is_rich))
        label_masks = {kind: (label_mask(concept["labels"][kind], font, settings),) for kind in LANGUAGES}
        concept_tiles = []
        for bank, colors in enumerate(manifest["banks"]):
            ids = concept["ids"][bank]
            if ids != native_ids(c1, index, bank):
                raise ValueError(f'Image role mismatch for {concept["concept"]}, theme {bank}')
            images = {}
            masks = {"icon": icon_by_bank[bank], **label_masks}
            for role, image_id in zip(manifest["role_order"], ids, strict=True):
                kind = role.split("_")[0]
                selector = {"kind": "image", "id": image_id, "preserve": settings["color_keys"]}
                target = layout.resolve(selector)
                raster = target.raster
                if [raster.width, raster.height] != geometry[kind] or raster.pixel_format != "rgb565be":
                    raise ValueError(f"Unexpected geometry for {target.label}")
                name = f"image-{image_id:03d}.png"
                render(masks[kind], role, colors, geometry, settings).save(outdir / name)
                before = c4[target.offset:target.offset + target.size]
                after = import_png(outdir / name, target, before)
                target.validate_bytes(before, after)
                images[role] = from_png(raster.png(c4)), from_png(replace(raster, offset=0).png(after))
                edits.append({"selector": selector, "png": name})
            concept_tiles.append(images)
        tiles.append(concept_tiles)
    write_json(outdir / "recipe.json", {"edits": edits})
    write_comparisons(outdir, manifest, slots, tiles, layout.release)
