#!/usr/bin/env python3
"""Build, review, apply, and reverse patches to decoded ID-52 UI components."""

import argparse
from dataclasses import replace
import json
from pathlib import Path

import _id52_bootstrap
from id52mod.explorer import export_sheet
from id52mod.language_menu import PREVIEW_COLORS
from id52mod.localization import measure, read_fonts
from id52mod.menu_proof import menu_proof, render_menu
from id52mod.ui_artwork import compile_artwork
from id52mod.ui_inventory import export_inventory, inventory
from id52mod.ui_labels import (
    LabelTarget,
    LanguageOptionPointerTarget,
    LanguageOptionTableTarget,
    StringPointerTarget,
    StringPoolTarget,
    label_text,
)
from id52mod.ui_patch import COMPONENTS, GlyphWidthTarget, Layout, checked_patch, create_patch
from id52mod.ui_regression import audit_patch


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(args, components):
    layout = Layout(components)
    patch = create_patch(layout, compile_artwork(layout, read_json(args.recipe), args.recipe.parent))
    args.outdir.mkdir(parents=True)
    write_json(args.outdir / "patch.json", patch)
    return {"release": patch["release"], "patch": str(args.outdir / "patch.json"), "edits": len(patch["edits"])}


def preview_labels(original, modified, labels):
    _, fonts = read_fonts(original["component1"], original["component4"])
    font = fonts[3]
    pixels = modified["component4"]
    title, _ = measure(font, pixels, "Русский")
    return render_menu(pixels, font, title,
                       [measure(font, pixels, entry["after"])[0] for entry in labels],
                       PREVIEW_COLORS, 280)


def review(args, components):
    patch = read_json(args.patch)
    original, modified, targets = checked_patch(components, patch)
    # Pack the reviewed spans for the existing explorer without mixing address spaces in the patch.
    pixels = bytearray()
    rasters = []
    labels = []
    for target in targets:
        before, after = [
            inputs[target.component][target.offset:target.offset + target.size]
            for inputs in (original, modified)
        ]
        if isinstance(target, LabelTarget):
            labels.append({
                **target.audit(), "id": target.label,
                "before": label_text(before), "after": label_text(after),
            })
            continue
        if isinstance(target, LanguageOptionTableTarget):
            for idx, text in enumerate(target.decode_labels(after)):
                labels.append({
                    **target.audit(), "id": f"language-option[{idx}]",
                    "before": ("English", "Japanese", "英語", "日本語")[idx],
                    "after": text,
                })
            continue
        if isinstance(target, (GlyphWidthTarget, LanguageOptionPointerTarget, StringPoolTarget, StringPointerTarget)):
            continue

        for label, data in (("Before", before), ("After", after)):
            raster = replace(target.raster, offset=len(pixels))
            pixels.extend(data)
            rasters.append((raster, {
                "label": f"{target.label} · {label}",
                "confidence": "verified UI extent",
                "component": target.component,
                "component_offset": target.offset,
                "evidence": f"Decoded {target.component} offset 0x{target.offset:x}, {target.size} bytes.",
            }))
    if args.menu:
        menu_proof(original["component1"], original["component4"], read_json(args.menu),
                   args.outdir / "menu", preview_pixels=modified["component4"])
    else:
        args.outdir.mkdir(parents=True)
    if labels:
        write_json(args.outdir / "labels.json", labels)
        for start in range(0, len(labels), 6):
            name = "labels.png" if start == 0 else f"labels-{start // 6 + 1}.png"
            (args.outdir / name).write_bytes(preview_labels(original, modified, labels[start:start + 6]))
    if rasters:
        export_sheet(args.outdir / "resources", pixels, rasters)
    return {
        "release": patch["release"], "edits": len(targets),
        "review": str(args.outdir / "resources/index.html") if rasters else None,
        "labels": str(args.outdir / "labels.json") if labels else None,
    }


def resource_inventory(args, components):
    layout = Layout(components)
    selectors = []
    if args.recipe:
        recipe = read_json(args.recipe)
        # Validate the complete recipe through the normal build entry point.
        create_patch(layout, compile_artwork(layout, recipe, args.recipe.parent))
        selectors = [edit["selector"] for edit in recipe["edits"]
                     if edit["selector"]["kind"] == "image"]
    report = inventory(layout, selectors)
    export_inventory(args.outdir, layout, report)
    write_json(args.outdir / "inventory.json", report)
    return {"release": layout.release, "images": report["images"],
            "by_screen": report["by_screen"], "report": str(args.outdir / "inventory.json")}


def regression_audit(args, components):
    patch = read_json(args.patch)
    report = audit_patch(components, patch, strict=not args.allow_failures)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        write_json(args.out, report)
    return report


def transfer(args, components):
    reverse = args.command == "reverse"
    patch = read_json(args.patch)
    original, modified, targets = checked_patch(components, patch, reverse=reverse)
    result = original if reverse else modified
    args.outdir.mkdir(parents=True)
    for name in COMPONENTS:
        (args.outdir / f"{name}.bin").write_bytes(result[name])
    return {"release": patch["release"], "edits": len(targets), "output": str(args.outdir)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, run in (("build", build), ("preview", review), ("apply", transfer), ("reverse", transfer)):
        command = commands.add_parser(name)
        for component in COMPONENTS:
            command.add_argument(component, type=Path)
        command.add_argument("recipe" if name == "build" else "patch", type=Path)
        command.add_argument("outdir", type=Path)
        if name == "preview":
            command.add_argument("--menu", type=Path, help="preview a menu proof with patched glyph masks")
        command.set_defaults(run=run)

    command = commands.add_parser("inventory", help="triage native images by traced screen and role")
    for component in COMPONENTS:
        command.add_argument(component, type=Path)
    command.add_argument("outdir", type=Path)
    command.add_argument("--recipe", type=Path, help="validate a recipe and report its image coverage")
    command.set_defaults(run=resource_inventory)

    command = commands.add_parser("audit", help="run UI-06 regression, contrast, clipping and reverse checks")
    for component in COMPONENTS:
        command.add_argument(component, type=Path)
    command.add_argument("patch", type=Path)
    command.add_argument("--out", type=Path, help="optional JSON report output path")
    command.add_argument("--allow-failures", action="store_true",
                         help="return the JSON audit report even when checks fail")
    command.set_defaults(run=regression_audit)

    args = parser.parse_args()
    try:
        components = {name: getattr(args, name).read_bytes() for name in COMPONENTS}
        print(json.dumps(args.run(args, components), ensure_ascii=False, indent=2))
    except (ValueError, OSError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
