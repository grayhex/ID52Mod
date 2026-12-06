"""Generate original Night Amber artwork at the confirmed ID-52 asset sizes."""

import argparse
from functools import partial
import json
from pathlib import Path
import struct
import sys

from PIL import Image, ImageDraw, ImageFont

from icons import chrome, FIRST_MOTIF, IMAGE_END, motif, MOTIFS

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from id52mod.localization import RUSSIAN
from id52mod.ui_artwork import compile_artwork
from id52mod.ui_patch import Layout, THEME_BASE, THEME_STRIDE, checked_patch, create_patch
from id52mod.ui_inventory import THEME_ROLES, inventory


def generate(outdir, font_path, component1, component4, *, exclude_images=()):
    c1 = component1.read_bytes()
    layout = Layout({"component1": c1, "component4": component4.read_bytes()})
    outdir.mkdir(parents=True)
    recipe_path = Path(__file__).with_name("recipe.json")
    recipe = json.loads(recipe_path.read_text(encoding="utf-8"))
    motif_font = ImageFont.truetype(str(font_path), 24)
    small_font = ImageFont.truetype(str(font_path), 11)
    for image_id in range(IMAGE_END):
        if image_id in exclude_images:
            continue
        selector = {"kind": "image", "id": image_id, "preserve": {10: [65535], 29: [0]}.get(image_id, [])}
        raster = layout.resolve(selector).raster
        size = (raster.width, raster.height)
        if image_id < FIRST_MOTIF:
            image = chrome(image_id, size)
        else:
            image = motif(MOTIFS[image_id - FIRST_MOTIF], size, motif_font, small_font)
        name = f"image-{image_id:03d}.png"
        image.save(outdir / name)
        recipe["edits"].append({"selector": selector, "png": name})

    # Role 175 is the list-style-2 unselected right-indicator pair (IDs 193 / 581),
    # pixel-identical in stock firmware to Role 11 (IDs 10 / 29).
    for bank, source_id, preserve in ((0, 10, [65535]), (1, 29, [0])):
        image_id, = struct.unpack_from(">I", c1, THEME_BASE + bank * THEME_STRIDE + THEME_ROLES + 175 * 4)
        if image_id in exclude_images:
            continue
        selector = {"kind": "image", "id": image_id, "preserve": preserve}
        raster = layout.resolve(selector).raster
        image = chrome(source_id, (raster.width, raster.height))
        name = f"image-{image_id:03d}.png"
        image.save(outdir / name)
        recipe["edits"].append({"selector": selector, "png": name})

    font = ImageFont.truetype(str(font_path), 72)
    for character in RUSSIAN:
        selector = {"kind": "glyph", "font": 3, "character": character}
        raster = layout.resolve(selector).raster
        left, top, right, bottom = font.getbbox(character)
        glyph = Image.new("L", (right - left, bottom - top), 255)
        ImageDraw.Draw(glyph).text((-left, -top), character, font=font, fill=0)
        glyph.thumbnail((raster.width, raster.height), Image.Resampling.LANCZOS)
        cell = Image.new("L", (raster.width, raster.height), 255)
        cell.paste(glyph, ((raster.width - glyph.width) // 2, raster.height - glyph.height))
        name = f"glyph-{ord(character):04x}.png"
        cell.save(outdir / name)
        recipe["edits"].append({"selector": selector, "png": name})

    (outdir / recipe_path.name).write_text(
        json.dumps(recipe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def generate_current(outdir, font_path, component1, component4):
    from main_menu import generate as main_menu
    from operator_preview import reference_board
    from operator_ui import generate as operator, write_comparisons

    originals = {"component1": component1.read_bytes(), "component4": component4.read_bytes()}
    layout = Layout(originals)
    outdir.mkdir(parents=True)
    edits = []
    # The traced clock pair is owned by the operator pass in the combined recipe.
    for section, render in (("chrome", partial(generate, exclude_images=(38,))), ("menu", main_menu),
                            ("operator", partial(operator, compare=False))):
        directory = outdir / section
        render(directory, font_path, component1, component4)
        recipe = json.loads((directory / "recipe.json").read_text(encoding="utf-8"))
        for edit in recipe["edits"]:
            if "png" in edit:
                edit["png"] = (Path(section) / edit["png"]).as_posix()
            edits.append(edit)
    coverage = inventory(layout, [edit["selector"] for edit in edits
                                  if edit["selector"]["kind"] == "image"])
    recipe = {"edits": edits}
    for name, payload in (("recipe.json", recipe), ("coverage.json", coverage)):
        (outdir / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    patch = create_patch(layout, compile_artwork(layout, recipe, outdir))
    _, modified, _ = checked_patch(originals, patch)
    write_comparisons(outdir / "operator", font_path, layout, modified)
    reference_board(outdir, font_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("component1", type=Path)
    parser.add_argument("component4", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--font", type=Path, required=True, help="Inter-SemiBold.otf from the Inter distribution")
    surfaces = parser.add_mutually_exclusive_group()
    surfaces.add_argument("--main-menu", action="store_true", help="generate the verified main-menu images")
    surfaces.add_argument("--operator", action="store_true", help="generate operator and Band Scope resources")
    surfaces.add_argument("--current", action="store_true", help="generate all current UI artwork and inventory")
    args = parser.parse_args()
    if args.main_menu:
        from main_menu import generate as render
    elif args.operator:
        from operator_ui import generate as render
    elif args.current:
        render = generate_current
    else:
        render = generate

    try:
        render(args.out, args.font, args.component1, args.component4)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
