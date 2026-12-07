"""Build and validate reversible edits to verified decoded UI resources."""

import base64
import binascii
from collections import Counter
from dataclasses import dataclass
from functools import cached_property
import struct

from .component4 import glyph_entries, native_images
from .container import digest
from .frequency import read_frequency_glyphs
from .localization import read_fonts
from .resources import Raster
from .ui_labels import (
    ISOLATED_LANGUAGE_TABLE_OFFSET,
    ISOLATED_LANGUAGE_TABLE_SIZE,
    LanguageOptionPointerTarget,
    LanguageOptionTableTarget,
    StringPointerTarget,
    decode_relocated_string,
    resolve_label,
    resolve_language_option_pointer,
    resolve_language_option_table,
    resolve_string_pointer,
    resolve_string_pool,
)


FORMAT = "id52mod-offline-ui-v1"
MAX_EDITS = 8192
COMPONENTS = ("component1", "component4")
THEME_BASE, THEME_STRIDE = 0x41790, 0xBBC
RAMP_START, RAMP_LENGTH, RAMP_COUNT = 0x6A, 32, 35
# RGB565 word indices used by the operator meter and Band Scope.
PALETTE_COLORS = {
    "operator.meter-idle": 6, "operator.meter-active": 7,
    "scope.grid": 8, "scope.center": 9, "scope.signal": 10,
    "scope.sweep": 11, "scope.border": 46,
}
WATERFALL_BASE, WATERFALL_COLORS = 0x154F2, 256
FIELDS = {
    "image": {"kind", "id", "preserve"},
    "glyph": {"kind", "font", "character"},
    "glyph-width": {"kind", "font", "character"},
    "frequency-glyph": {"kind", "size", "character"},
    "label": {"kind", "id"},
    "language-option-table": {"kind", "id"},
    "language-option-pointer": {"kind", "id"},
    "string-pool": {"kind", "id", "size"},
    "string-pointer": {"kind", "offset", "expected_target"},
    "ramp": {"kind", "theme", "ramp"},
    "palette-color": {"kind", "theme", "id"},
    "waterfall": {"kind", "bank"},
}


@dataclass(frozen=True)
class Target:
    component: str
    raster: Raster
    label: str
    preserve: tuple[int, ...] = ()

    @property
    def size(self):
        return self.raster.row_size * self.raster.height

    @property
    def offset(self):
        return self.raster.offset

    def audit(self):
        return {"component": self.component, "offset": self.offset, "size": self.size}

    def validate_bytes(self, before, after):
        if len(before) != self.size or len(after) != self.size or before == after:
            raise ValueError(f"{self.label}: expected an actual, same-size byte replacement")
        if self.preserve:
            words = zip(struct.iter_unpack(">H", before), struct.iter_unpack(">H", after))
            if any(old != new and (old in self.preserve or new in self.preserve)
                   for (old,), (new,) in words):
                raise ValueError(f"{self.label}: replacement changes the color-key mask")

        if self.raster.pixel_format in ("gray2", "gray4"):
            bits = int(self.raster.pixel_format[-1])
            padding_bits = (-self.raster.width * bits) % 8
            mask = (1 << padding_bits) - 1
            if any((before[index] ^ after[index]) & mask
                   for index in range(self.raster.row_size - 1, self.size, self.raster.row_size)):
                raise ValueError(f"{self.label}: replacement changes row padding")


@dataclass(frozen=True)
class GlyphWidthTarget:
    """Single-byte glyph advance/width field inside a unique GLYPH_RECORD in component 4."""

    offset: int
    stock_width: int
    label: str
    size: int = 1
    component: str = "component4"

    def audit(self):
        return {"component": self.component, "offset": self.offset, "size": self.size}

    def encode(self, width):
        if type(width) is not int or not (1 <= width <= self.stock_width):
            raise ValueError(f"{self.label}: width {width!r} must be in 1..{self.stock_width}")
        return bytes([width])

    def validate_bytes(self, before, after):
        if len(before) != 1 or len(after) != 1 or before == after:
            raise ValueError(f"{self.label}: expected 1-byte width change")
        if before[0] != self.stock_width:
            raise ValueError(f"{self.label}: expected stock width {self.stock_width}, got {before[0]}")
        if not (1 <= after[0] <= self.stock_width):
            raise ValueError(f"{self.label}: new width {after[0]} exceeds stock width {self.stock_width}")


def index(value, limit, field):
    if type(value) is not int or not 0 <= value < limit:
        raise ValueError(f"{field} must be an integer in 0..{limit - 1}")
    return value


class Layout:
    """Resolve edits by resource identity against the original component pair."""

    def __init__(self, originals):
        self.originals = originals
        self.release, self.fonts = read_fonts(originals["component1"], originals["component4"])

    @cached_property
    def images(self):
        return [raster for raster, _ in native_images(self.originals["component4"])]

    @cached_property
    def frequency_glyphs(self):
        return read_frequency_glyphs(self.originals["component1"], self.originals["component4"])

    @cached_property
    def glyph_extents(self):
        # Include every nonzero pointer in the directory in the alias check,
        # even when its packing could not be inferred.
        from .component4 import GLYPH_TABLE, RESOURCE_BASE

        data = self.originals["component4"]
        aliases = Counter(struct.unpack_from(">I", data, rec + 4)[0] - RESOURCE_BASE
                          for rec in GLYPH_TABLE)
        return {raster.offset: raster for raster, _ in glyph_entries(data)
                if raster is not None and aliases[raster.offset] == 1}

    def resolve(self, selector):
        if not isinstance(selector, dict):
            raise ValueError("A UI selector must be an object")
        kind = selector.get("kind")
        if not isinstance(kind, str) or kind not in FIELDS:
            raise ValueError("Selector must identify a verified UI resource")
        keys = set(selector)
        if kind == "string-pointer":
            if not (FIELDS[kind] <= keys <= (FIELDS[kind] | {"expected_length"})):
                raise ValueError("Selector must identify a verified UI resource")
        elif kind == "glyph":
            if not (FIELDS[kind] <= keys <= (FIELDS[kind] | {"width"})):
                raise ValueError("Selector must identify a verified UI resource")
        elif keys != FIELDS[kind]:
            raise ValueError("Selector must identify a verified UI resource")

        if kind == "image":
            image_id = index(selector["id"], len(self.images), "Image ID")
            keys = selector["preserve"]
            if not isinstance(keys, list) or len(keys) > 16:
                raise ValueError("Preserved colors must be an array of up to 16 RGB565 words")
            preserve = tuple(index(word, 65536, "RGB565 word") for word in keys)
            return Target("component4", self.images[image_id], f"Image {image_id}", preserve)

        if kind in ("glyph", "glyph-width"):
            font = index(selector["font"], len(self.fonts), "Font ID")
            char = selector["character"]
            if not isinstance(char, str) or len(char) != 1 or not char.isprintable():
                raise ValueError("A glyph selector needs one printable character")
            glyph = self.fonts[font].glyph(self.originals["component4"], char)
            raster = glyph.raster if glyph else None
            if raster is None or self.glyph_extents.get(raster.offset) != raster:
                raise ValueError("Glyph must have a unique, confirmed bitmap extent and packing")
            if kind == "glyph-width":
                desc_off = self.fonts[font].descriptor_offset(char)
                return GlyphWidthTarget(desc_off, raster.width, f"Font {font} glyph {char} width")
            req_w = selector.get("width")
            if req_w is not None:
                if type(req_w) is not int or not (1 <= req_w <= raster.width):
                    raise ValueError(f"Font {font} glyph {char}: narrowed width {req_w!r} must be 1..{raster.width}")
                raster = Raster(raster.offset, req_w, raster.height, raster.pixel_format)
            return Target("component4", raster, f"Font {font} glyph {char}")

        if kind == "frequency-glyph":
            fonts = self.frequency_glyphs
            size = index(selector["size"], len(fonts), "Frequency font size")
            character = selector["character"]
            if not isinstance(character, str) or character not in fonts[size]:
                raise ValueError("Frequency glyph must be a digit or decimal point")
            return Target("component4", fonts[size][character].raster, f"Frequency size {size} glyph {character}")

        if kind == "label":
            return resolve_label(self.originals["component1"], selector["id"])

        if kind == "language-option-table":
            return resolve_language_option_table(self.originals["component1"], selector["id"])

        if kind == "language-option-pointer":
            return resolve_language_option_pointer(self.originals["component1"], selector["id"])
        if kind == "string-pool":
            return resolve_string_pool(self.originals["component1"], selector["id"], selector["size"])
        if kind == "string-pointer":
            return resolve_string_pointer(
                self.originals["component1"],
                selector["offset"],
                selector["expected_target"],
                selector.get("expected_length"),
            )

        if kind == "waterfall":
            bank = index(selector["bank"], 2, "Waterfall palette bank")
            offset = WATERFALL_BASE + bank * WATERFALL_COLORS * 2
            return Target("component1", Raster(offset, WATERFALL_COLORS, 1), f"Waterfall palette {bank}")

        theme = index(selector["theme"], 2, "Theme index")
        if kind == "palette-color":
            name = selector["id"]
            if not isinstance(name, str) or name not in PALETTE_COLORS:
                raise ValueError("Unknown verified UI palette color")
            offset = THEME_BASE + theme * THEME_STRIDE + 2 * PALETTE_COLORS[name]
            return Target("component1", Raster(offset, 1, 1), f"Theme {theme} {name}")

        ramp = index(selector["ramp"], RAMP_COUNT, "Text ramp")
        offset = THEME_BASE + theme * THEME_STRIDE + RAMP_START + ramp * RAMP_LENGTH
        return Target("component1", Raster(offset, 16, 1), f"Theme {theme} text ramp {ramp}")


def fingerprints(components):
    return {name: digest(components[name]) for name in COMPONENTS}


def encode(data):
    return base64.b64encode(data).decode("ascii")


def decode(value):
    if not isinstance(value, str):
        raise ValueError("Edit bytes must be base64 strings")
    try:
        return base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as error:
        raise ValueError("Edit contains invalid base64") from error


def _validate_cross_edit_invariants(targets, modified):
    """Ensure every redirected pointer resolves to a valid populated target in modified component 1."""
    c1 = modified["component1"]
    checked_lang_table = False
    for target in targets:
        if isinstance(target, LanguageOptionPointerTarget) and not checked_lang_table:
            end = ISOLATED_LANGUAGE_TABLE_OFFSET + ISOLATED_LANGUAGE_TABLE_SIZE
            if end > len(c1):
                raise ValueError(f"{target.label}: isolated language option table is outside component 1")
            LanguageOptionTableTarget().decode_labels(c1[ISOLATED_LANGUAGE_TABLE_OFFSET:end])
            checked_lang_table = True
        elif isinstance(target, StringPointerTarget):
            va, = struct.unpack_from(">I", c1, target.offset)
            decode_relocated_string(c1, va)


def create_patch(layout, replacements):
    base = layout.originals
    edits = []
    targets = []
    for selector, after in replacements:
        target = layout.resolve(selector)
        before = base[target.component][target.offset:target.offset + target.size]
        target.validate_bytes(before, after)
        targets.append(target)
        edits.append({"selector": selector, **target.audit(), "before": encode(before), "after": encode(after)})
    parsed = parse_edits(edits, base)
    result = transfer(base, parsed, reverse=False)
    _validate_cross_edit_invariants(targets, result)
    return {
        "format": FORMAT,
        "release": layout.release,
        "original_sha256": fingerprints(base),
        "modified_sha256": fingerprints(result),
        "edits": edits,
    }


def parse_edits(edits, components):
    if not isinstance(edits, list) or not 1 <= len(edits) <= MAX_EDITS:
        raise ValueError(f"Patch requires 1–{MAX_EDITS} edits")
    parsed = []
    for edit in edits:
        fields = {"selector", "component", "offset", "size", "before", "after"}
        if not isinstance(edit, dict) or set(edit) != fields:
            raise ValueError("Invalid UI edit fields")
        component, offset, size = edit["component"], edit["offset"], edit["size"]
        if (component not in COMPONENTS or type(offset) is not int or type(size) is not int
                or size < 1 or offset < 0 or offset + size > len(components[component])):
            raise ValueError("Edit extent is outside the component")
        before, after = decode(edit["before"]), decode(edit["after"])
        if len(before) != size or len(after) != size:
            raise ValueError("Edit data does not match the recorded extent")
        parsed.append((edit, before, after))

    ordered = sorted(parsed, key=lambda parsed_edit: (parsed_edit[0]["component"], parsed_edit[0]["offset"]))
    for (a, _, _), (b, _, _) in zip(ordered, ordered[1:]):
        if a["component"] == b["component"] and a["offset"] + a["size"] > b["offset"]:
            raise ValueError("Patch has overlapping edits")
    return parsed


def transfer(components, parsed, *, reverse):
    changed = {name: bytearray(components[name]) for name in COMPONENTS}
    for edit, before, after in parsed:
        expected, replacement = (after, before) if reverse else (before, after)
        start = edit["offset"]
        span = slice(start, start + edit["size"])
        data = changed[edit["component"]]
        if data[span] != expected:
            raise ValueError(f"Edit input bytes do not match at 0x{start:x}")
        data[span] = replacement
    return {name: bytes(data) for name, data in changed.items()}


def checked_patch(components, patch, *, reverse=False):
    """Return original, edited components, and proved targets after full validation."""
    fields = {"format", "release", "original_sha256", "modified_sha256", "edits"}
    if not isinstance(patch, dict) or set(patch) != fields or patch["format"] != FORMAT:
        raise ValueError("Unknown UI patch format")
    input_field = "modified_sha256" if reverse else "original_sha256"
    if fingerprints(components) != patch[input_field]:
        raise ValueError("Whole-component SHA-256 does not match this patch")

    parsed = parse_edits(patch["edits"], components)
    if reverse:
        original, modified = transfer(components, parsed, reverse=True), components
    else:
        original, modified = components, None

    layout = Layout(original)
    if patch["release"] != layout.release or fingerprints(original) != patch["original_sha256"]:
        raise ValueError("Patch baseline is inconsistent with the verified release")
    targets = []
    for edit, before, after in parsed:
        target = layout.resolve(edit["selector"])
        if target.audit() != {name: edit[name] for name in target.audit()}:
            raise ValueError("Edit extent does not match its verified UI selector")
        target.validate_bytes(before, after)
        targets.append(target)

    if not reverse:
        modified = transfer(original, parsed, reverse=False)
    _validate_cross_edit_invariants(targets, modified)
    if fingerprints(modified) != patch["modified_sha256"]:
        raise ValueError("Patched component SHA-256 does not match")
    return original, modified, targets
