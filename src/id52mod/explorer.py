"""Export a private, static resource contact sheet."""

import html
import json
from pathlib import Path


def export_sheet(outdir, data, rasters):
    outdir = Path(outdir)
    # Require a fresh directory so existing research exports are preserved.
    outdir.mkdir(parents=True)
    records = []
    cards = []
    for index, (raster, evidence) in enumerate(rasters):
        name = f"preview-{index + 1:03d}.png"
        (outdir / name).write_bytes(raster.png(data))
        label = evidence["label"]
        status = evidence["confidence"]
        component_offset = evidence.get("component_offset", raster.offset)
        offset = f"0x{component_offset:x}"
        geometry = f"{raster.width} × {raster.height} · {raster.pixel_format}"
        details = f"{offset} · {geometry} · {status}"
        records.append({
            **evidence, "offset": component_offset, "width": raster.width,
            "height": raster.height, "format": raster.pixel_format,
            "stride": raster.row_stride,
            "preview": name,
        })
        cards.append(f"""
<article data-search="{html.escape(f'{label} {details}', quote=True)}">
  <a href="{name}" aria-label="Open full-size preview of {html.escape(label, quote=True)}">
    <img src="{name}" width="{raster.width}" height="{raster.height}" loading="lazy" alt="{html.escape(label, quote=True)}">
  </a>
  <h2>{html.escape(label)}</h2>
  <p>{html.escape(details)}</p>
  <details><summary>Evidence</summary><p>{html.escape(evidence['evidence'])}</p></details>
</article>""")
    template = Path(__file__).resolve().parents[2] / "explorer" / "index.html"
    (outdir / "index.html").write_text(
        template.read_text(encoding="utf-8").replace("<!-- PREVIEW CARDS -->", "".join(cards)),
        encoding="utf-8",
    )
    (outdir / "resources.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
