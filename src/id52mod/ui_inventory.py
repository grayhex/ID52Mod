"""Account for native image uses without inferring screen roles from artwork."""

from collections import Counter, defaultdict
import struct

from .container import digest
from .status_widgets import STATUS_WIDGETS
from .ui_patch import THEME_BASE, THEME_STRIDE

THEME_ROLES = 0x4CC
ROLE_COUNT = (THEME_STRIDE - THEME_ROLES) // 4
THEMES = ("daylight", "night")


def known_uses(component):
    """Return the role uses qualified by the menu and operator call-site traces."""
    uses = defaultdict(list)
    menu_roles = ("icon-normal", "icon-selected", "english-normal", "english-selected",
                  "japanese-normal", "japanese-selected")
    concepts = ("voice", "record", "fm-radio", "memory", "rx-history", "dv-gateway",
                "gps", "settings", "picture", "scope")
    for index, name in enumerate(concepts):
        for field, state in enumerate(menu_roles):
            offset = 0x4311C + index * 24 + field * 4
            role, = struct.unpack_from(">I", component, offset)
            uses[role].append({"screen": "main-menu", "role": name, "state": state,
                               "priority": "high", "render_mode": "opaque", "table_offset": offset,
                               "evidence": "docs/reverse-engineering/main-menu.md"})

    groups = (
        (0x3D954, "status-strip", "battery", ("empty", "one", "two", "three", "blue", "bolt", "low")),
        (0x40A08, "operating", "band", ("main-active", "a-active", "b-active", "ap-active", "tm-active",
                                       None, "main-idle", "a-idle", "b-idle", "tm-idle")),
        (0x40D58, "operating", "mode", ("dr", "vfo", "mr", "call", "wx")),
        (0x40D88, "operating", "compact-mode", ("dr", "vfo", "mr", "call", "wx")),
    )
    for base, screen, role_name, states in groups:
        for index, state in enumerate(states):
            if state is None:
                continue
            offset = base + index * 8
            role, x, y = struct.unpack_from(">I2H", component, offset)
            if x or y:
                raise ValueError(f"Unexpected widget adjustment at 0x{offset:x}")
            uses[role].append({"screen": screen, "role": role_name, "state": state,
                               "priority": "high", "render_mode": "opaque", "table_offset": offset,
                               "evidence": "docs/reverse-engineering/operator.md"})
    status_names = {"bt": ("bluetooth", "enabled"), "gps-search": ("gps", "search"),
                    "gps-receive": ("gps", "receive"), "gps-fix": ("gps", "fix"),
                    "sd": ("sd", "active"), "sd-idle": ("sd", "idle")}
    for widget in STATUS_WIDGETS:
        role_name, state = status_names.get(widget.name, (widget.name, "enabled"))
        uses[widget.role].append({"screen": "status-strip", "role": role_name, "state": state,
                                  "priority": "high", "render_mode": "opaque",
                                  "table_offset": widget.table_offset,
                                  "evidence": "docs/reverse-engineering/status-strip.md"})
    uses[11].append({"screen": "shared-chrome", "role": "right-indicator", "state": "keyed",
                     "priority": "high", "render_mode": "color-keyed",
                     "evidence": "docs/reverse-engineering/graphics.md"})
    uses[175].append({"screen": "shared-chrome", "role": "right-indicator", "state": "list-style-2",
                      "priority": "high", "render_mode": "opaque",
                      "evidence": "docs/reverse-engineering/operating-layouts.md"})
    for role, state in ((174, "mr"), (148, "call")):
        uses[role].append({"screen": "channel-detail", "role": "compact-mode", "state": state,
                           "priority": "high", "render_mode": "opaque",
                           "evidence": "docs/reverse-engineering/operating-layouts.md"})
    dr_to_states = ("group", "person", "local", "reply", "server")
    dr_groups = (
        (0x3AD48, "from", ("idle", "selected")),
        (0x3AB48, "to-normal-idle", dr_to_states),
        (0x3AC38, "to-normal-selected", dr_to_states),
        (0x3AA80, "to-compact-idle", dr_to_states),
        (0x3ACB0, "to-compact-selected", dr_to_states),
        (0x3AB98, "to-enlarged-idle", dr_to_states),
        (0x3AC88, "to-enlarged-selected", dr_to_states),
    )
    for base, role_name, states in dr_groups:
        for index, state in enumerate(states):
            offset = base + index * 8
            role, x, y = struct.unpack_from(">I2H", component, offset)
            if x or y:
                raise ValueError(f"Unexpected DR widget adjustment at 0x{offset:x}")
            uses[role].append({"screen": "operating-dr", "role": role_name, "state": state,
                               "priority": "high", "render_mode": "opaque", "table_offset": offset,
                               "evidence": "docs/reverse-engineering/operating-layouts.md"})
    return uses


def inventory(layout, image_selectors=()):
    component = layout.originals["component1"]
    pixels = layout.originals["component4"]
    selected = {}
    for selector in image_selectors:
        if selector.get("kind") != "image":
            raise ValueError("Inventory replacements must select images")
        layout.resolve(selector)
        image_id = selector["id"]
        if image_id in selected:
            raise ValueError(f"Duplicate replacement for image {image_id}")
        selected[image_id] = selector["preserve"]

    uses = known_uses(component)
    bindings = defaultdict(list)
    pairs = []
    for role in range(ROLE_COUNT):
        ids = []
        for bank, theme in enumerate(THEMES):
            offset = THEME_BASE + bank * THEME_STRIDE + THEME_ROLES + role * 4
            image_id, = struct.unpack_from(">I", component, offset)
            if image_id >= len(layout.images):
                raise ValueError(f"Invalid image ID in theme role {role}")
            ids.append(image_id)
            bindings[image_id].append({"theme": theme, "role": role, "table_offset": offset})
        pairs.append({"role": role, "image_ids": ids})

    aliases, duplicates = defaultdict(list), defaultdict(list)
    for image_id, raster in enumerate(layout.images):
        size = raster.row_size * raster.height
        aliases[(raster.offset, size)].append(image_id)
        content = digest(pixels[raster.offset:raster.offset + size])
        duplicates[(raster.width, raster.height, content)].append(image_id)

    records = []
    for image_id, raster in enumerate(layout.images):
        size = raster.row_size * raster.height
        content = digest(pixels[raster.offset:raster.offset + size])
        semantic = []
        for binding in bindings[image_id]:
            for use in uses.get(binding["role"], []):
                if use not in semantic:
                    semantic.append(use)
        records.append({
            "id": image_id, "width": raster.width, "height": raster.height,
            "offset": raster.offset, "size": size, "pixel_sha256": content,
            "status": "patched" if image_id in selected else "stock",
            "disposition": "replace" if semantic else "unresolved",
            "screens": sorted({use["screen"] for use in semantic}) or ["unresolved"],
            "uses": semantic, "visual_priority": "high" if semantic else "unresolved",
            "theme_bindings": bindings[image_id],
            "shared_extent_ids": aliases[(raster.offset, size)],
            "identical_pixel_ids": duplicates[(raster.width, raster.height, content)],
            "preserve_words": selected.get(image_id),
            "reason": "Qualified by a screen call-site trace" if semantic else "Screen caller remains unresolved",
        })

    by_screen = defaultdict(Counter)
    for record in records:
        for screen in record["screens"]:
            by_screen[screen][record["status"]] += 1
    return {
        "schema": 1, "release": layout.release,
        "component_sha256": {name: digest(data) for name, data in layout.originals.items()},
        "images": len(records), "patched": len(selected), "stock": len(records) - len(selected),
        "dispositions": dict(Counter(record["disposition"] for record in records)),
        "by_screen": {screen: {"images": sum(counts.values()), "patched": counts["patched"],
                               "stock": counts["stock"]} for screen, counts in sorted(by_screen.items())},
        "theme_pairs": pairs,
        "shared_extents": [ids for ids in aliases.values() if len(ids) > 1],
        "identical_pixels": [ids for ids in duplicates.values() if len(ids) > 1],
        "partially_patched_duplicates": [ids for ids in duplicates.values()
                                         if any(i in selected for i in ids)
                                         and any(i not in selected for i in ids)],
        "image_inventory": records,
    }


def export_inventory(outdir, layout, report):
    from .explorer import export_sheet

    rasters = []
    for record, raster in zip(report["image_inventory"], layout.images):
        states = " ".join(f'{use["role"]} {use["state"]}' for use in record["uses"])
        themes = " ".join(sorted({entry["theme"] for entry in record["theme_bindings"]}))
        rasters.append((raster, {
            **record,
            "label": f'Image {record["id"]:03d} · {" / ".join(record["screens"])} · {states} · {themes} · {record["status"]}',
            "confidence": record["disposition"],
            "evidence": record["reason"] + ". " + " ".join(sorted({use["evidence"] for use in record["uses"]})),
        }))
    export_sheet(outdir, layout.originals["component4"], rasters)
