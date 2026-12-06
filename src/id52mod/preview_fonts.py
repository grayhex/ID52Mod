"""Shared preview font loader with verified Cyrillic glyph discrimination.

Avoids Pillow's bitmap ``ImageFont.load_default()`` fallback silently rendering
all Cyrillic letters ("А", "Б", "Я", "Ё", "Ж") as identical 5x7 boxes when a
prototype or Virtual Lab is launched without ``--font`` (or with a broken path).
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from PIL import ImageFont

_REPO_ROOT = Path(__file__).resolve().parents[2]

_SYSTEM_FONT_CANDIDATES: tuple[Path, ...] = (
    # Local pinned Inter asset when present (never committed to Git).
    _REPO_ROOT / "work" / "assets" / "Inter-SemiBold.otf",
    # Windows Cyrillic-capable UI fonts.
    Path("C:/Windows/Fonts/segoeui.ttf"),
    Path("C:/Windows/Fonts/arial.ttf"),
    Path("C:/Windows/Fonts/tahoma.ttf"),
    Path("C:/Windows/Fonts/calibri.ttf"),
    # Linux Cyrillic-capable sans-serif fonts.
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"),
    Path("/usr/share/fonts/TTF/DejaVuSans.ttf"),
    Path("/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf"),
    # macOS Cyrillic-capable fonts.
    Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
    Path("/Library/Fonts/Arial.ttf"),
    Path("/System/Library/Fonts/Helvetica.ttc"),
)


def supports_cyrillic(font: ImageFont.ImageFont) -> bool:
    """Return True iff the font renders distinct non-empty masks for Russian letters."""
    try:
        masks = [bytes(font.getmask(ch)) for ch in ("А", "Б", "Я", "Ё", "Ж")]
    except Exception:
        return False
    if any(not m for m in masks):
        return False
    return len(set(masks)) == len(masks)


def _iter_candidates(font_path: Path | str | None) -> Iterable[Path]:
    seen: set[str] = set()
    if font_path is not None:
        candidate = Path(font_path)
        key = str(candidate)
        seen.add(key)
        yield candidate
    for candidate in _SYSTEM_FONT_CANDIDATES:
        key = str(candidate)
        if key not in seen:
            seen.add(key)
            yield candidate


def load_preview_font(
    font_path: Path | str | None,
    size: int,
    *,
    require_cyrillic: bool = False,
) -> ImageFont.ImageFont:
    """Load a TrueType/OpenType font at ``size`` with automatic Cyrillic fallback.

    When ``require_cyrillic=True``, rejects any font (including Pillow's bitmap
    default) that collapses Cyrillic letters into identical tofu boxes, raising
    ``RuntimeError`` instructing the user to pass ``--font Inter-SemiBold.otf``
    if no Cyrillic-capable font is available on the host.
    """
    for candidate in _iter_candidates(font_path):
        if not candidate.is_file():
            continue
        try:
            loaded = ImageFont.truetype(str(candidate), size)
        except OSError:
            continue
        if require_cyrillic and not supports_cyrillic(loaded):
            continue
        return loaded

    try:
        fallback = ImageFont.load_default(size=size)
    except TypeError:
        fallback = ImageFont.load_default()
    if require_cyrillic and not supports_cyrillic(fallback):
        raise RuntimeError(
            "Cyrillic preview rendering requires a Cyrillic-capable TrueType/OpenType font; "
            "pass --font /path/to/Inter-SemiBold.otf"
        )
    return fallback


def load_preview_font_set(
    font_path: Path | str | None,
    sizes: tuple[int, ...],
    *,
    require_cyrillic: bool = False,
) -> tuple[ImageFont.ImageFont, ...]:
    """Load a tuple of fonts at the requested pixel sizes using the same verified face."""
    return tuple(
        load_preview_font(font_path, sz, require_cyrillic=require_cyrillic)
        for sz in sizes
    )
