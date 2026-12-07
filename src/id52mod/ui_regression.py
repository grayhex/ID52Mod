"""Automated UI-06 regression and release-review checks for offline ID-52 patches."""

from collections import Counter, defaultdict
import struct

from .localization import measure
from .resources import rgb_row
from .ui_inventory import THEME_ROLES, inventory
from .ui_labels import (
    ISOLATED_LANGUAGE_TABLE_OFFSET,
    ISOLATED_LANGUAGE_TABLE_SIZE,
    LabelTarget,
    LanguageOptionPointerTarget,
    LanguageOptionTableTarget,
    SHARED_LANGUAGE_TABLE_VA,
    SPEECH_LANGUAGE_OPTIONS_POINTER,
    StringPointerTarget,
    StringPoolTarget,
    decode_relocated_string,
    label_text,
)
from .ui_patch import (
    COMPONENTS,
    Layout,
    PALETTE_COLORS,
    RAMP_LENGTH,
    RAMP_START,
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


def _icon_foreground_contrast(words, width, height, preserve):
    """Return (status, contrast) for an >=8x8 icon anchored to its dominant surface luminance.

    Uses the median non-key pixel luminance as the icon's surface/gradient midpoint (so
    subtle gradient fills and rounded pill interiors are treated as background) and
    measures the 95th-percentile pixel contrast (at least the 4th-highest contrast pixel)
    so neither a 1-3 px rim outlier nor a background gradient distorts foreground legibility.

    status is one of:
      - 'checked': foreground contrast against dominant surface was measured
      - 'needs_background_context': single-color 0xF81F color-keyed icon whose contrast
        depends on the runtime canvas background (no fabricated 3.0 fallback)
      - 'only_key_pixels': icon contains only preserved key pixels (error)
      - 'flat': opaque icon collapsed to a single flat color (error)
    """
    non_key_counts = Counter(w for w in words if w not in preserve)
    if not non_key_counts:
        return "only_key_pixels", None

    matte_keys = [rgb565_to_rgb(w) for w in preserve if w != 0xF81F]
    if matte_keys:
        samples = []
        for word, count in non_key_counts.items():
            fg = rgb565_to_rgb(word)
            ratio = min(contrast_ratio(fg, bg) for bg in matte_keys)
            samples.append((ratio, count))
    elif 0xF81F in preserve and len(non_key_counts) == 1:
        only_word = next(iter(non_key_counts))
        return "needs_background_context", rgb565_to_rgb(only_word)
    else:
        if len(non_key_counts) <= 1:
            return "flat", None
        # Compute median luminance across all non-key pixels (= background/pill/gradient midpoint).
        lum_counts = sorted((relative_luminance(rgb565_to_rgb(w)), c) for w, c in non_key_counts.items())
        total_px = sum(c for _, c in lum_counts)
        half = (total_px + 1) // 2
        acc = 0
        bg_lum = lum_counts[0][0]
        for lum, c in lum_counts:
            acc += c
            if acc >= half:
                bg_lum = lum
                break
        samples = [
            (((max(lum, bg_lum) + 0.05) / (min(lum, bg_lum) + 0.05)), c)
            for lum, c in lum_counts
        ]

    # Measure 98th-percentile pixel contrast (and require at least 4 pixels >= that contrast)
    # so a bright 1-3 px corner/border highlight cannot mask a low-contrast interior symbol,
    # while concise 1-2 character badges ("A", "B", "CD") are measured on their actual ink.
    samples.sort(key=lambda item: item[0])
    total_px = sum(count for _, count in samples)
    rank_from_top = max(4, total_px // 50)
    target_px = max(1, total_px - rank_from_top + 1)
    seen = 0
    chosen = samples[-1][0]
    for ratio, count in samples:
        seen += count
        if seen >= target_px:
            chosen = ratio
            break
    return "checked", chosen


def audit_patch(originals, patch, *, strict=True, allowed_collapsed_pairs=()):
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
    c4_orig = verified_orig["component4"]
    c4_mod = modified["component4"]
    failures = []

    ramp_results = []
    palette_results = []
    label_results = []
    icon_min_contrast = None
    icon_count = 0
    images_checked = 0
    images_skipped_too_small = 0
    images_needs_background_context = 0
    needs_bg_context_icons = []
    patched_image_bytes = {}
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

        elif kind == "language-option-table":
            if not isinstance(target, LanguageOptionTableTarget):
                failures.append(f"Unexpected non-table target for {selector['id']}")
                continue
            after_bytes = c1_mod[target.offset:target.offset + target.size]
            for opt_idx, text in enumerate(target.decode_labels(after_bytes)):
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
                    "id": f"{selector['id']}[{opt_idx}]", "text": text,
                    "advance_px_font3": advance_px, "missing_fonts": missing_fonts, "passed": ok,
                })
                if missing_fonts:
                    failures.append(
                        f"Language option {selector['id']}[{opt_idx}] ({text!r}) has missing glyphs in fonts {missing_fonts}"
                    )
                if advance_px is not None and advance_px > MAX_LABEL_ADVANCE_PX:
                    failures.append(
                        f"Language option {selector['id']}[{opt_idx}] ({text!r}) width {advance_px} px > {MAX_LABEL_ADVANCE_PX} px"
                    )
            if len(c1_mod) >= SPEECH_LANGUAGE_OPTIONS_POINTER + 4:
                speech_ptr, = struct.unpack_from(">I", c1_mod, SPEECH_LANGUAGE_OPTIONS_POINTER)
                if speech_ptr != SHARED_LANGUAGE_TABLE_VA:
                    failures.append(
                        f"SPEECH Language option pointer 0x{speech_ptr:08x} was unexpectedly altered"
                    )

        elif kind == "language-option-pointer":
            if not isinstance(target, LanguageOptionPointerTarget):
                failures.append(f"Unexpected non-pointer target for {selector['id']}")
                continue
            tbl_end = ISOLATED_LANGUAGE_TABLE_OFFSET + ISOLATED_LANGUAGE_TABLE_SIZE
            if tbl_end > len(c1_mod):
                failures.append(f"{selector['id']}: isolated language option table outside component 1")
            else:
                try:
                    LanguageOptionTableTarget().decode_labels(c1_mod[ISOLATED_LANGUAGE_TABLE_OFFSET:tbl_end])
                except ValueError as error:
                    failures.append(f"{selector['id']}: destination table invalid ({error})")
            if len(c1_mod) >= SPEECH_LANGUAGE_OPTIONS_POINTER + 4:
                speech_ptr, = struct.unpack_from(">I", c1_mod, SPEECH_LANGUAGE_OPTIONS_POINTER)
                if speech_ptr != SHARED_LANGUAGE_TABLE_VA:
                    failures.append(
                        f"SPEECH Language option pointer 0x{speech_ptr:08x} was unexpectedly altered"
                    )

        elif kind == "string-pool":
            if not isinstance(target, StringPoolTarget):
                failures.append(f"Unexpected non-pool target for {selector['id']}")
                continue

        elif kind == "string-pointer":
            if not isinstance(target, StringPointerTarget):
                failures.append(f"Unexpected non-string-pointer target for 0x{selector['offset']:x}")
                continue
            va, = struct.unpack_from(">I", c1_mod, target.offset)
            _, text = decode_relocated_string(c1_mod, va)
            advance_px = None
            missing_fonts = []
            if len(layout.fonts) >= 5:
                for line in text.split("\n"):
                    if not line:
                        continue
                    for font_id in (3, 4):
                        glyphs, metrics = measure(layout.fonts[font_id], c4_mod, line)
                        if None in glyphs and font_id not in missing_fonts:
                            missing_fonts.append(font_id)
                        if font_id == 3:
                            line_px = metrics["advance_px"]
                            advance_px = line_px if advance_px is None else max(advance_px, line_px)
                            max_label_px = max(max_label_px, line_px)
            ok = not missing_fonts and (advance_px is None or advance_px <= MAX_LABEL_ADVANCE_PX)
            label_results.append({
                "id": f"ptr:0x{target.offset:05x}",
                "text": text,
                "advance_px_font3": advance_px,
                "missing_fonts": missing_fonts,
                "passed": ok,
            })
            if missing_fonts:
                failures.append(
                    f"Relocated string 0x{target.offset:05x} ({text!r}) has missing glyphs in fonts {missing_fonts}"
                )
            if advance_px is not None and advance_px > MAX_LABEL_ADVANCE_PX:
                failures.append(
                    f"Relocated string 0x{target.offset:05x} ({text!r}) width {advance_px} px > {MAX_LABEL_ADVANCE_PX} px"
                )

        elif kind in ("glyph", "frequency-glyph"):
            glyph_count += 1
            raw = c4_mod[target.offset:target.offset + target.size]
            if selector["character"] != " " and len(set(raw)) <= 1:
                failures.append(f"{target.label}: blank/flat glyph bitmap")

        elif kind == "image":
            icon_count += 1
            image_selectors.append(selector)
            orig_raw = c4_orig[target.offset:target.offset + target.size]
            raw = c4_mod[target.offset:target.offset + target.size]
            patched_image_bytes[selector["id"]] = (
                target.raster.width, target.raster.height, orig_raw, raw,
            )
            words = [w for (w,) in struct.iter_unpack(">H", raw)]
            preserve = set(target.preserve)
            if target.raster.width < 8 or target.raster.height < 8:
                images_skipped_too_small += 1
                continue
            status, metric = _icon_foreground_contrast(
                words, target.raster.width, target.raster.height, preserve,
            )
            if status == "only_key_pixels":
                failures.append(f"{target.label}: image contains only preserved key pixels")
            elif status == "flat":
                failures.append(f"{target.label}: opaque icon collapsed to a single flat color")
            elif status == "needs_background_context":
                images_needs_background_context += 1
                needs_bg_context_icons.append((target.label, selector["id"], metric))
            else:
                images_checked += 1
                icon_min_contrast = metric if icon_min_contrast is None else min(icon_min_contrast, metric)
                if metric < MIN_ICON_CONTRAST:
                    failures.append(f"{target.label}: internal contrast {metric:.2f}:1 < {MIN_ICON_CONTRAST}:1")

    # Distinctness checks for scope & meter pairs when both members are edited in a theme.
    for theme, words in palette_words_by_theme.items():
        for first, second in (("scope.signal", "scope.sweep"),
                              ("scope.signal", "scope.center"),
                              ("operator.meter-active", "operator.meter-idle")):
            if first in words and second in words and words[first] == words[second]:
                failures.append(f"Theme {theme}: {first} and {second} quantized to the same RGB565 word")

    # Check for distinct stock rasters that collapsed to identical pixels after patching.
    allowed_set = {tuple(sorted(pair)) for pair in allowed_collapsed_pairs}
    collapsed_distinct_pairs = []
    by_size = defaultdict(list)
    for image_id, (w, h, orig_raw, mod_raw) in sorted(patched_image_bytes.items()):
        by_size[(w, h)].append((image_id, orig_raw, mod_raw))
    for group in by_size.values():
        for idx, (id_a, orig_a, mod_a) in enumerate(group):
            for id_b, orig_b, mod_b in group[idx + 1:]:
                if orig_a != orig_b and mod_a == mod_b and (id_a, id_b) not in allowed_set:
                    collapsed_distinct_pairs.append([id_a, id_b])
    if collapsed_distinct_pairs:
        failures.append(
            f"Distinct stock rasters collapsed to identical pixels: {collapsed_distinct_pairs}"
        )

    partial_duplicates = []
    half_patched_theme_pairs = []
    if image_selectors and len(verified_orig["component1"]) >= THEME_BASE + 2 * THEME_STRIDE:
        inv = inventory(layout, image_selectors)
        partial_duplicates = inv.get("partially_patched_duplicates", [])
        if partial_duplicates:
            failures.append(f"Partially patched identical-pixel duplicates remain: {partial_duplicates}")
        patched_ids = set(patched_image_bytes)
        for pair in inv.get("theme_pairs", []):
            ids = pair["image_ids"]
            if len(ids) == 2 and ids[0] != ids[1]:
                in_0, in_1 = ids[0] in patched_ids, ids[1] in patched_ids
                if in_0 != in_1:
                    half_patched_theme_pairs.append({
                        "role": pair["role"],
                        "image_ids": list(ids),
                        "patched": [i for i in ids if i in patched_ids],
                        "stock": [i for i in ids if i not in patched_ids],
                    })
        if half_patched_theme_pairs:
            failures.append(
                f"Half-patched theme pairs (one bank patched, other stock): {half_patched_theme_pairs}"
            )
        # Validate single-color 0xF81F color-keyed icons against their bound theme canvas when known.
        inv_by_id = {row["id"]: row for row in inv.get("image_inventory", [])}
        theme_index = {"daylight": 0, "night": 1}
        for label, img_id, fg_rgb in needs_bg_context_icons:
            bindings = inv_by_id.get(img_id, {}).get("theme_bindings", [])
            for binding in bindings:
                t_idx = theme_index.get(binding["theme"])
                if t_idx is not None:
                    bg_word, = struct.unpack_from(">H", c1_mod, THEME_BASE + t_idx * THEME_STRIDE + 4)
                    ratio = contrast_ratio(fg_rgb, rgb565_to_rgb(bg_word))
                    if ratio < MIN_ICON_CONTRAST:
                        failures.append(
                            f"{label}: color-keyed foreground vs {binding['theme']} canvas "
                            f"contrast {ratio:.2f}:1 < {MIN_ICON_CONTRAST}:1"
                        )

    # Check selected-row coherence when selected-row strips and icons are patched together:
    # 1) 1x37 highlight strips (img 7/15 Daylight, 26/34 Night) must have no half-height split;
    # 2) selected SET icons (roles 283..308) and selected chevrons (img 11/12/30/31, role 176)
    #    must match the selected-row strip midpoint color (no residual stock blue/cyan boxes);
    # 3) Ramp 12 paper endpoint must match the selected-row strip midpoint color.
    selected_row_issues = []
    if len(c1_mod) >= THEME_BASE + 2 * THEME_STRIDE and len(layout.images) > 35:
        for bank, strip_ids, chev_ids in ((0, (7, 15), (11, 12)), (1, (26, 34), (30, 31))):
            if not any(sid in patched_image_bytes for sid in strip_ids):
                continue
            ref_mid_rgb = None
            for sid in strip_ids:
                if sid not in patched_image_bytes:
                    continue
                w, h, _, mod_raw = patched_image_bytes[sid]
                if w != 1 or h < 8:
                    continue
                col = [tuple(rgb_row(mod_raw[y * 2:y * 2 + 2], "rgb565be")) for y in range(h)]
                ref_mid_rgb = col[h // 2]
                # Check interior smoothness (y=2..h-3): reject abrupt half-height stripes!
                for y in range(2, h - 3):
                    delta = max(abs(col[y][c] - col[y + 1][c]) for c in range(3))
                    if delta > 24:
                        selected_row_issues.append(
                            f"Bank {bank} strip img {sid} has abrupt vertical jump ({delta}) at y={y}->{y + 1}"
                        )
                        break
            if ref_mid_rgb is not None:
                # Check Ramp 12 paper matches strip midpoint when Ramp 12 is edited.
                if any(r["theme"] == bank and r["ramp"] == 12 for r in ramp_results):
                    r12_off = THEME_BASE + bank * THEME_STRIDE + RAMP_START + 12 * RAMP_LENGTH
                    r12_row = rgb_row(c1_mod[r12_off:r12_off + RAMP_LENGTH], "rgb565be")
                    paper_rgb = tuple(r12_row[-3:])
                    if max(abs(paper_rgb[c] - ref_mid_rgb[c]) for c in range(3)) > 20:
                        selected_row_issues.append(
                            f"Bank {bank} Ramp 12 paper {hex_rgb(paper_rgb)} mismatches strip midpoint {hex_rgb(ref_mid_rgb)}"
                        )
                # Check selected chevrons & selected SET/checkbox icons match strip midpoint on x=0, y=h//2.
                sel_check_ids = list(chev_ids)
                for role in (*range(283, 309), 176):
                    img_id, = struct.unpack_from(">I", c1_mod, THEME_BASE + bank * THEME_STRIDE + THEME_ROLES + role * 4)
                    sel_check_ids.append(img_id)
                for img_id in sel_check_ids:
                    if img_id not in patched_image_bytes:
                        continue
                    w, h, _, mod_raw = patched_image_bytes[img_id]
                    row_off = (h // 2) * w * 2
                    edge_rgb = tuple(rgb_row(mod_raw[row_off:row_off + 2], "rgb565be"))
                    if max(abs(edge_rgb[c] - ref_mid_rgb[c]) for c in range(3)) > 24:
                        selected_row_issues.append(
                            f"Bank {bank} selected asset img {img_id} edge {hex_rgb(edge_rgb)} "
                            f"mismatches strip {hex_rgb(ref_mid_rgb)}"
                        )
    if selected_row_issues:
        failures.extend(selected_row_issues)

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
        "icon_legibility": not any(
            "internal contrast" in f or "flat color" in f or "key pixels" in f or "color-keyed foreground" in f
            for f in failures
        ),
        "selected_row_coherence": not selected_row_issues,
        "zero_partial_duplicates": not partial_duplicates,
        "zero_half_patched_theme_pairs": not half_patched_theme_pairs,
        "zero_collapsed_distinct_pairs": not collapsed_distinct_pairs,
    }
    report = {
        "schema": 1,
        "release": patch["release"],
        "edits": len(patch["edits"]),
        "passed": not failures and all(checks.values()),
        "checks": checks,
        "summary": {
            "images_audited": icon_count,
            "images_checked": images_checked,
            "images_skipped_too_small": images_skipped_too_small,
            "images_needs_background_context": images_needs_background_context,
            "glyphs_audited": glyph_count,
            "ramps_audited": len(ramp_results),
            "palette_words_audited": len(palette_results),
            "labels_audited": len(label_results),
            "max_label_advance_px_font3": max_label_px,
            "min_icon_contrast": round(icon_min_contrast, 2) if icon_min_contrast is not None else None,
            "partially_patched_duplicates": partial_duplicates,
            "half_patched_theme_pairs": half_patched_theme_pairs,
            "collapsed_distinct_pairs": collapsed_distinct_pairs,
        },
        "ramps": ramp_results,
        "palettes": palette_results,
        "failures": failures,
    }
    if strict and not report["passed"]:
        raise ValueError("UI regression audit failed: " + "; ".join(failures))
    return report
