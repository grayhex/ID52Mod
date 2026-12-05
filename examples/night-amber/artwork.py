"""Generate original Night Amber artwork at the confirmed ID-52 asset sizes."""

import argparse
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from id52mod.localization import RUSSIAN
from id52mod.ui_patch import Layout


AMBER = "#ffba55"
INK = "#ffebc5"
PANEL = "#241c13"
BACKGROUND = "#17120d"


def generate(outdir, font_path, component1, component4):
    layout = Layout({"component1": component1.read_bytes(), "component4": component4.read_bytes()})
    outdir.mkdir(parents=True)
    arrow = Image.new("RGB", (12, 34), AMBER)
    # The patch builder retains the declared black mask from native image 29.
    arrow.save(outdir / "arrow.png")

    folder = Image.new("RGB", (36, 34), PANEL)
    draw = ImageDraw.Draw(folder)
    draw.line([(4, 25), (4, 10), (14, 10), (18, 14), (31, 14), (31, 25), (4, 25)],
              fill=AMBER, width=2, joint="curve")
    draw.line([(6, 18), (28, 18)], fill=INK, width=1)
    folder.save(outdir / "folder.png")

    satellite = Image.new("RGB", (55, 55), BACKGROUND)
    draw = ImageDraw.Draw(satellite)
    draw.line([(13, 13), (42, 42)], fill=AMBER, width=3)
    draw.polygon([(14, 7), (22, 15), (15, 22), (7, 14)], outline=INK, width=2)
    draw.polygon([(40, 33), (48, 41), (41, 48), (33, 40)], outline=INK, width=2)
    draw.ellipse((21, 21, 33, 33), outline=AMBER, width=3)
    satellite.save(outdir / "satellite.png")

    recipe_path = Path(__file__).with_name("recipe.json")
    recipe = json.loads(recipe_path.read_text(encoding="utf-8"))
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("component1", type=Path)
    parser.add_argument("component4", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--font", type=Path, required=True, help="Inter-SemiBold.otf from the Inter distribution")
    args = parser.parse_args()
    generate(args.out, args.font, args.component1, args.component4)
