"""Automated UI-06 regression and release-review checks for offline ID-52 patches."""

import struct

from .localization import measure
from .resources import rgb_row
from .ui_inventory import THEME_ROLES, inventory
from .ui_labels import LabelTarget, label_text
from .ui_patch import (
    COMPONENTS,
    Layout,
    PALETTE_COLORS,
    THEME_BASE,
    THEME_STRIDE,
    checked_patch,
)


FOREGROUND_PALETTES = {
    "scope.center", "scope.signal", "scope.sweep", "scope.border", "operator.meter-active",
}
SUBTLE_PALETTES = {"scope.grid", "operator.meter-idle"}
MIN_TEXT_CONTRAST = 4.5
MIN_UI_CONTRAST = 3.0
MIN_SUBTLE_CONTRAST = 1.3
MIN_ICON_CONTRAST = 2.5
MAX_LABEL_ADVANCE_PX = 240


def relative_luminance(rgb):
    """Return WCAG 2.1 relative luminance for an (r, g, b) triple in 0..255."""
    def channel(value):
        srgb = value / 255.0
        return srgb / 12.92 if srgb <= 0.03928 else ((srgb + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(rgb[0]) + 0.7152 * channel(rgb[1]) + 0.0722 * channel(rgb[2])


def contrast_ratio(first, second):
    """Return WCAG 2.1 contrast ratio (>= 1.0) between two RGB triples."""
    l1, l2 = relative_luminance(first), relative_luminance(second)
    light, dark = (l1, l2) if l1 >= l2 else (l2, l1)
    return (light + 0.05) / (dark + 0.05)


def rgb565_to_rgb(word):
    return tuple(rgb_row(struct.pack(">H", word), "rgb565be"))


def hex_rgb(rgb):
    return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def _unchanged_outside(before, after, edits, component):
    end = 0
    for edit in sorted((e for e in edits if e["component"] == component), key=lambda e: e["offset"]):
        start = edit["offset"]
        if before[end:start] != after[end:start]:
            return False
        end = start + edit["size"]
    return len(before) == len(after) and before[end:] == after[end:]


def audit_patch(originals, patch, *, strict=True):
    """Verify descriptor bounds, RGB565 contrast, clipping, icon legibility and exact reverse."""
    verified_orig, modified, targets = checked_patch(originals, patch)
    restored, _, _ = checked_patch(modified, patch, reverse=True)
    exact_reverse = restored == verified_orig
    outside_unchanged = all(
        _unchanged_outside(verified_orig[name], modified[name], patch["edits"], name)
        for name in COMPONENTS
    )

    layout = Layout(verified_orig)
    c1_mod = modified["component1"]
    c4_mod = modified["component4"]
    failures = []

    ramp_results = []
    palette_results = []
    label_results = []
    icon_min_contrast = None
    icon_count = 0
    glyph_count = 0
    max_label_px = 0
    image_selectors = []
    palette_words_by_theme = {0: {}, 1: {}}

    for edit, target in zip(patch["edits"], targets):
        selector = edit["selector"]
        kind = selector["kind"]

        if kind == "ramp":
            row = rgb_row(c1_mod[target.offset:target.offset + target.size], "rgb565be")
            ink, paper = tuple(row[:3]), tuple(row[-3:])
            ratio = round(contrast_ratio(ink, paper), 2)
            ok = ratio >= MIN_TEXT_CONTRAST
            ramp_results.append({
                "theme": selector["theme"], "ramp": selector["ramp"],
                "ink": hex_rgb(ink), "paper": hex_rgb(paper),
                "contrast": ratio, "passed": ok,
            })
            if not ok:
                failures.append(f"Theme {selector['theme']} ramp {selector['ramp']} contrast {ratio}:1 < {MIN_TEXT_CONTRAST}:1")

        elif kind == "palette-color":
            theme = selector["theme"]
            name = selector["id"]
            fg_word, = struct.unpack_from(">H", c1_mod, target.offset)
            bg_word, = struct.unpack_from(">H", c1_mod, THEME_BASE + theme * THEME_STRIDE + 4)
            fg_rgb, bg_rgb = rgb565_to_rgb(fg_word), rgb565_to_rgb(bg_word)
            palette_words_by_theme[theme][name] = fg_word
            ratio = round(contrast_ratio(fg_rgb, bg_rgb), 2)
            threshold = MIN_UI_CONTRAST if name in FOREGROUND_PALETTES else MIN_SUBTLE_CONTRAST
            ok = ratio >= threshold
            palette_results.append({
                "theme": theme, "id": name,
                "color": hex_rgb(fg_rgb), "canvas": hex_rgb(bg_rgb),
                "contrast": ratio, "min_required": threshold, "passed": ok,
            })
            if not ok:
                failures.append(f"Theme {theme} {name} contrast {ratio}:1 < {threshold}:1")

        elif kind == "label":
            if not isinstance(target, LabelTarget):
                failures.append(f"Unexpected non-label target for {selector['id']}")
                continue
            after_bytes = c1_mod[target.offset:target.offset + target.size]
            text = label_text(after_bytes)
            advance_px = None
            missing_fonts = []
            if len(layout.fonts) >= 5:
                for font_id in (3, 4):
                    glyphs, metrics = measure(layout.fonts[font_id], c4_mod, text)
                    if None in glyphs:
                        missing_fonts.append(font_id)
                    if font_id == 3:
                        advance_px = metrics["advance_px"]
                        max_label_px = max(max_label_px, advance_px)
            ok = not missing_fonts and (advance_px is None or advance_px <= MAX_LABEL_ADVANCE_PX)
            label_results.append({
                "id": selector["id"], "text": text,
                "advance_px_font3": advance_px, "missing_fonts": missing_fonts, "passed": ok,
            })
            if missing_fonts:
                failures.append(f"Label {selector['id']} ({text!r}) has missing glyphs in fonts {missing_fonts}")
            if advance_px is not None and advance_px > MAX_LABEL_ADVANCE_PX:
                failures.append(f"Label {selector['id']} ({text!r}) width {advance_px} px > {MAX_LABEL_ADVANCE_PX} px")

        elif kind in ("glyph", "frequency-glyph"):
            glyph_count += 1
            raw = c4_mod[target.offset:target.offset + target.size]
            if selector["character"] != " " and len(set(raw)) <= 1:
                failures.append(f"{target.label}: blank/flat glyph bitmap")

        elif kind == "image":
            icon_count += 1
            image_selectors.append(selector)
            raw = c4_mod[target.offset:target.offset + target.size]
            words = [w for (w,) in struct.iter_unpack(">H", raw)]
            preserve = set(target.preserve)
            if target.raster.width >= 8 and target.raster.height >= 8:
                non_key = [rgb565_to_rgb(w) for w in set(words) if w not in preserve]
                if not non_key:
                    failures.append(f"{target.label}: image contains only preserved key pixels")
                    continue
                if preserve:
                    # For non-magenta matte keys (e.g., 0xFFFF or 0x0000), measure ink vs key matte.
                    matte_keys = [rgb565_to_rgb(w) for w in preserve if w != 0xF81F]
                    if matte_keys:
                        c_max = max(contrast_ratio(fg, bg) for fg in non_key for bg in matte_keys)
                    else:
                        lums = [relative_luminance(c) for c in non_key]
                        c_max = (max(lums) + 0.05) / (min(lums) + 0.05) if len(non_key) > 1 else MIN_UI_CONTRAST
                else:
                    if len(non_key) <= 1:
                        failures.append(f"{target.label}: opaque icon collapsed to a single flat color")
                        continue
                    lums = [relative_luminance(c) for c in non_key]
                    c_max = (max(lums) + 0.05) / (min(lums) + 0.05)
                icon_min_contrast = c_max if icon_min_contrast is None else min(icon_min_contrast, c_max)
                if c_max < MIN_ICON_CONTRAST:
                    failures.append(f"{target.label}: internal contrast {c_max:.2f}:1 < {MIN_ICON_CONTRAST}:1")

    # Distinctness checks for scope & meter pairs when both members are edited in a theme.
    for theme, words in palette_words_by_theme.items():
        for first, second in (("scope.signal", "scope.sweep"),
                              ("scope.signal", "scope.center"),
                              ("operator.meter-active", "operator.meter-idle")):
            if first in words and second in words and words[first] == words[second]:
                failures.append(f"Theme {theme}: {first} and {second} quantized to the same RGB565 word")

    partial_duplicates = []
    if image_selectors and len(verified_orig["component1"]) >= THEME_BASE + 2 * THEME_STRIDE:
        inv = inventory(layout, image_selectors)
        partial_duplicates = inv["partially_patched_duplicates"]
        if partial_duplicates:
            failures.append(f"Partially patched identical-pixel duplicates remain: {partial_duplicates}")

    if not exact_reverse:
        failures.append("Byte-exact reversal failed")
    if not outside_unchanged:
        failures.append("Bytes outside approved UI spans were modified")

    checks = {
        "descriptor_bounds": True,
        "byte_exact_reverse": exact_reverse,
        "unchanged_non_ui_bytes": outside_unchanged,
        "rgb565_contrast": (
            all(r["passed"] for r in ramp_results)
            and all(p["passed"] for p in palette_results)
            and not any("quantized to the same" in f for f in failures)
        ),
        "clipping_and_labels": (
            all(lbl["passed"] for lbl in label_results)
            and not any("blank/flat glyph" in f for f in failures)
        ),
        "icon_legibility": not any("internal contrast" in f or "flat color" in f or "key pixels" in f for f in failures),
        "zero_partial_duplicates": not partial_duplicates,
    }
    report = {
        "schema": 1,
        "release": patch["release"],
        "edits": len(patch["edits"]),
        "passed": not failures and all(checks.values()),
        "checks": checks,
        "summary": {
            "images_audited": icon_count,
            "glyphs_audited": glyph_count,
            "ramps_audited": len(ramp_results),
            "palette_words_audited": len(palette_results),
            "labels_audited": len(label_results),
            "max_label_advance_px_font3": max_label_px,
            "min_icon_contrast": round(icon_min_contrast, 2) if icon_min_contrast is not None else None,
            "partially_patched_duplicates": partial_duplicates,
        },
        "ramps": ramp_results,
        "palettes": palette_results,
        "failures": failures,
    }
    if strict and not report["passed"]:
        raise ValueError("UI regression audit failed: " + "; ".join(failures))
    return report
