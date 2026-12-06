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
| Settings list & checkboxes | 106 | 106 | 0 |
| Operating D-STAR / DR (`TO` & `FROM`) | 64 | 64 | 0 |
| Operating badges (`band`, `mode`, `144`/`430`, `MUTE`, `A⚡`) | 50 | 50 | 0 |
| Status strip | 38 | 38 | 0 |
| Recording & voice playback | 12 | 12 | 0 |
| Band Scope arrows & `[F]`/`[S]` badges (UI-05) | 10 | 10 | 0 |
| Audio speaker (`ON` / `MUTE`) | 8 | 8 | 0 |
| Channel-detail compact badges (`MR`, `CALL`, `144`, `430`) | 8 | 8 | 0 |
| Shared chrome right-indicators (roles 11, 175, 176) | 6 | 6 | 0 |
| Softkey caps (`QUICK`, `PTT`, `ENT`) | 6 | 6 | 0 |
| FM Radio headers (`FM RADIO` / `FM РАДИО`) | 4 | 4 | 0 |
| Unresolved screen caller (dual-bank chrome strips + roles `21–38`, `77`) | 410 | 74 | 336 |
| Total | 842 | 506 | 336 |

The six shared chrome indicators cover role 11 (IDs `10` / `29`, color-keyed path), role 175 (IDs `193` / `581`, opaque list-style-2 unselected), and role 176 (IDs `194` / `582`, opaque list-style-2 selected at `0xfff091c3`). The [complete status-strip registry](status-strip.md) qualifies all 38 header rasters, the [operating-layouts trace](operating-layouts.md) qualifies all 64 D-STAR / DR `TO` & `FROM` rasters and channel-detail `MR`/`CALL` badges, the [UI-03 chrome trace](ui03-chrome.md) qualifies all 150 settings-list, checkbox, recording, speaker, FM Radio, `144`/`430`, and softkey-cap rasters, and the [UI-05 scope/scan trace](ui05-scope-scan.md) qualifies all 14 Band Scope arrow/badge and operating `MUTE`/`A⚡` rasters. Both theme banks of unresolved motif roles `21–38` (`39–56` Daylight on `0xFFFF` and `463–480` Night on `0x0000`) plus the secondary Gateway diamond role `77` (`95`/`483`) are painted symmetrically so `half_patched_theme_pairs == []` and `partially_patched_duplicates == []`.

The current stock data contains 24 identical-pixel groups and no shared image extents. All patched identical-pixel groups are completely resolved (`partially_patched_duplicates == []`, including `[464, 483]` and the four `144`/`430` compact pairs `[150, 167]`, `[538, 555]`, `[152, 168]`, `[540, 556]`); the remaining identical-pixel groups remain completely stock until their callers are traced.
