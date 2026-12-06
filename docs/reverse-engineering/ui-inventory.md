# UI image triage

The inventory command accounts for all 842 native image descriptors in the original ID-52A/E 1.26 and 1.27. It checks the decoded component fingerprints through the same `Layout` used to build patches. The [release manifests](../../manifests) record the official DAT SHA-256 values. The image descriptors and theme words are big-endian. Image offsets in the report refer to decoded component 4. Theme and widget table offsets refer to decoded component 1.

## Reproduce

Verify and unpack an official release as described in the [artwork workflow](../night-amber.md). Generate the combined artwork, then run the following command with a fresh private output directory.

```sh
python3 tools/id52_ui.py inventory "$c1" "$c4" "$lab/triage" \
  --recipe "$lab/current-ui/recipe.json"
```

Open `triage/index.html` to inspect stock pixels. Search for `main-menu night selected`, `status-strip battery low`, `operating compact-mode` or `unresolved stock`. `triage/inventory.json` contains the complete report. `triage/resources.json` attaches each row's metadata to its PNG. The optional recipe is validated through the normal patch builder. Omitting it produces a stock baseline inventory.

The combined artwork generator writes the same report to `current-ui/coverage.json`. Its existing `images`, `patched`, `stock` and `image_inventory` fields remain available. Here `patched` means that the validated recipe selects the image for replacement. The gallery itself displays original pixels for triage.

## Evidence and decisions

Each row records geometry, byte extent, pixel hash, theme bindings, known screen uses, state, rendering mode, visual priority, preserved recipe words, identical-pixel IDs and shared-extent IDs. A role use includes the table offset and a link to the relevant trace. The display palette binding alone establishes a relationship between images and themes. A screen name requires a qualified caller.

The theme image directory follows the text ramps at record-relative offset `0x4cc` and extends to the next record at stride `0xbbc`. The report reads all 444 words in each directory and records pairs by role index. Individual call sites for many of those indices remain open. The [graphics trace](graphics.md) corroborates the lookup formula. The [main-menu trace](main-menu.md) qualifies its six role fields and ten concepts. The [operator trace](operator.md) qualifies the battery, band, mode and status groups. The [operating-layouts trace](operating-layouts.md) qualifies the list-style-2 right-indicator pair (role 175) and the channel-detail compact `MR`/`CALL` badges (roles 174 and 148).

`replace` identifies images with a traced UI use eligible for the existing artwork workflow. `unresolved` identifies images whose screen caller remains open, including authored motifs with an untraced runtime role. An image can have replacement artwork and still require caller research. The visual priority for unresolved images stays explicit until their use is established.

Physical alias groups require the same byte extent. Identical-pixel groups require matching dimensions and SHA-256 of the full raster. Theme pairing uses the directory's role index. These are independent relationships. Semantic uses are attached only through qualified role indices. A match in a duplicate group does not assign that use to another descriptor. `partially_patched_duplicates` highlights groups with both selected and stock members for further caller research.

## Current coverage

| Traced surface | Images | Selected by combined recipe | Stock |
|---|---:|---:|---:|
| Main menu | 120 | 120 | 0 |
| Operating badges | 38 | 38 | 0 |
| Operating D-STAR / DR (`TO` & `FROM`) | 64 | 64 | 0 |
| Status strip | 38 | 38 | 0 |
| Shared chrome indicators (roles 11, 175) | 4 | 4 | 0 |
| Channel-detail compact badges (roles 148, 174) | 4 | 4 | 0 |
| Unresolved screen caller | 574 | 54 | 520 |
| Total | 842 | 322 | 520 |

The four shared chrome indicators cover role 11 (IDs `10` / `29`, color-keyed path) and role 175 (IDs `193` / `581`, opaque list-style-2 path at `0xfff091d6`); both retain the declared matte words. The [complete status-strip registry](status-strip.md) adds six newly traced widget families, and the [operating-layouts trace](operating-layouts.md) qualifies the channel-detail compact `MR` and `CALL` pairs (roles 174 and 148, IDs `192` / `580` and `166` / `554`) as well as all 32 D-STAR / DR `TO` and `FROM` widget roles (64 rasters across both banks, roles `179–190`, `201–210`, `221–230`). Other chrome and motif screen uses remain open. The table counts image IDs. Future images used by multiple traced surfaces will appear in each relevant surface count.

The current stock data contains 24 identical-pixel groups and no shared image extents. All six previously partially patched duplicate groups are resolved (`partially_patched_duplicates == []`) with corroborated call-site traces in both 1.26 and 1.27; the remaining 18 identical-pixel groups remain completely stock until their callers are traced. Settings and scan icon assignments remain research targets.
