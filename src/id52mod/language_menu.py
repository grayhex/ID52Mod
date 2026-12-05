"""Inspect native language menu records and render an offline English/Russian study."""

import json
from pathlib import Path
import struct

from .localization import measure, read_fonts
from .menu_proof import LABEL_LIMIT, LABEL_X, parse_colors, render_menu


COMPONENT1_BASE = 0xFFE00000
LANGUAGE_RECORDS = (0x2BD84, 0x2E6F4, 0x2E738)
PREVIEW_COLORS = parse_colors({
    "background": "#17120d", "row": "#241c13", "selected": "#49331c",
    "text": "#ffebc5", "accent": "#ffba55",
})


def mapped_string(data, address):
    offset = address - COMPONENT1_BASE
    if not 0 <= offset < len(data):
        raise ValueError(f"Language string pointer outside component 1: 0x{address:x}")
    end = data.find(b"\0", offset, offset + 64)
    if end == -1:
        raise ValueError(f"Language string has no terminator at 0x{offset:x}")
    return data[offset:end].decode("shift_jis")


def language_records(data):
    records = []
    for offset in LANGUAGE_RECORDS:
        english, japanese = (struct.unpack_from(">I", data, offset + field)[0] for field in (0x14, 0x20))
        options, setting = struct.unpack_from(">II", data, offset + 0x28)
        start = options - COMPONENT1_BASE
        if not 0 <= start <= len(data) - 24:
            raise ValueError("Language option directory is outside component 1")
        pointers = struct.unpack_from(">6I", data, start)
        records.append({
            "offset": offset,
            "titles": [mapped_string(data, address) for address in (english, japanese)],
            "option_offset": start,
            "option_labels": [mapped_string(data, address) for address in pointers[:4]],
            "following_labels": [mapped_string(data, address) for address in pointers[4:]],
            "setting_field": setting,
            "raw_3c": data[offset + 0x3C],
        })
    return records


def language_preview(component1, component4, outdir):
    release, fonts = read_fonts(component1, component4)
    settings = language_records(component1)
    system = settings[-1]
    english = system["option_labels"][0]
    labels = [english, "Русский"]
    titles = [system["titles"][0], "Язык системы"]
    font = fonts[3]
    rows = []
    for text in labels:
        masks, widths = measure(font, component4, text)
        if widths["advance_px"] is None or widths["advance_px"] > LABEL_LIMIT - LABEL_X:
            raise ValueError(f"Language option exceeds native preview bounds: {text}")
        rows.append(masks)
    frames = {}
    for language, title in enumerate(titles):
        masks, widths = measure(font, component4, title)
        if widths["advance_px"] is None or widths["advance_px"] > LABEL_LIMIT - LABEL_X:
            raise ValueError(f"Language title exceeds native preview bounds: {title}")
        for selection in range(len(rows)):
            frames[f"language-{language}-{selection}.png"] = render_menu(
                component4, font, masks, rows, PREVIEW_COLORS, 280, selected=selection,
            )

    outdir = Path(outdir)
    outdir.mkdir(parents=True)
    for name, image in frames.items():
        (outdir / name).write_bytes(image)

    report = {"release": release, "settings": settings, "prototype_options": labels}
    (outdir / "language-records.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    template = Path(__file__).resolve().parents[2] / "explorer" / "language.html"
    (outdir / "index.html").write_text(template.read_text(encoding="utf-8"), encoding="utf-8")
    return report
