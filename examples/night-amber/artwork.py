"""Generate original Night Amber artwork at the confirmed ID-52 asset sizes."""

import argparse
from functools import partial
import json
from pathlib import Path
import struct
import sys

from PIL import ImageFont

from icons import chrome, FIRST_MOTIF, IMAGE_END, motif, MOTIFS

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from typography import ui_font_edits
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
    for image_id in range(FIRST_MOTIF):
        if image_id in exclude_images:
            continue
        selector = {"kind": "image", "id": image_id, "preserve": {10: [65535], 29: [0]}.get(image_id, [])}
        raster = layout.resolve(selector).raster
        image = chrome(image_id, (raster.width, raster.height))
        name = f"image-{image_id:03d}.png"
        image.save(outdir / name)
        recipe["edits"].append({"selector": selector, "png": name})

    # Paint BOTH theme banks for motif roles 20..38 (Bank 0 Daylight/Teal on 0xFFFF,
    # Bank 1 Night/Amber on 0x0000) so no motif theme pair is half-patched.
    for motif_index, role_name in enumerate(MOTIFS):
        theme_role = 20 + motif_index
        for bank in (0, 1):
            image_id, = struct.unpack_from(">I", c1, THEME_BASE + bank * THEME_STRIDE + THEME_ROLES + theme_role * 4)
            if image_id in exclude_images:
                continue
            selector = {"kind": "image", "id": image_id, "preserve": []}
            raster = layout.resolve(selector).raster
            image = motif(role_name, (raster.width, raster.height), motif_font, small_font, bank=bank)
            name = f"image-{image_id:03d}.png"
            image.save(outdir / name)
            recipe["edits"].append({"selector": selector, "png": name})

    # Role 77 (IDs 95 / 483) is the secondary Gateway diamond pair whose Bank 1
    # raster (483) is pixel-identical in stock firmware to Role 22 Bank 1 (464).
    # Paint Bank 0 with a distinct subtle diamond tint (preserving stock 40 != 95)
    # and Bank 1 identically to 464 (preserving zero partially patched duplicates).
    for bank, role_name in ((0, "gateway-alt"), (1, "gateway")):
        image_id, = struct.unpack_from(">I", c1, THEME_BASE + bank * THEME_STRIDE + THEME_ROLES + 77 * 4)
        if image_id in exclude_images:
            continue
        selector = {"kind": "image", "id": image_id, "preserve": []}
        raster = layout.resolve(selector).raster
        image = motif(role_name, (raster.width, raster.height), motif_font, small_font, bank=bank)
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

    recipe["edits"].extend(ui_font_edits(outdir, layout, font_path))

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
    # The traced clock pair (Bank 0 ID 38 / Bank 1 ID 462) is owned by the operator pass.
    for section, render in (("chrome", partial(generate, exclude_images=(38, 462))), ("menu", main_menu),
                            ("operator", partial(operator, compare=False))):
        directory = outdir / section
        render(directory, font_path, component1, component4)
        recipe = json.loads((directory / "recipe.json").read_text(encoding="utf-8"))
        for edit in recipe["edits"]:
            if "png" in edit:
                edit["png"] = (Path(section) / edit["png"]).as_posix()
            if "bin" in edit:
                edit["bin"] = (Path(section) / edit["bin"]).as_posix()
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
