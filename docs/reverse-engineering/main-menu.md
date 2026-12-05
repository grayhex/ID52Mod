# Native main-menu image trace

The original ID-52A/E 1.26 and 1.27 use the same native images and the same slot, role and theme tables. The reference archive, DAT and decoded component SHA-256 values are in the [release manifests](../../manifests). The tables in this page are big-endian. Addresses beginning with `0xffe` or `0xfff` are mapped component 1 addresses with load base `0xffe00000`. The firmware reads state and language from RAM.

| Observation | 1.27 | 1.26 |
|---|---:|---:|
| Load rectangle table base into R13 | `0xfff2e0a0` | `0xfff2e0a8` |
| Read selected slot from `0xff800c` | `0xfff2e0df` | `0xfff2e0e7` |
| Load slot table into R6 | `0xfff2e0e3` | `0xfff2e0eb` |
| Loop bound and current menu ID from `0xff800d + slot` | `0xfff2e0f4–0xfff2e0f9` | `0xfff2e0fc–0xfff2e101` |
| Compare slot with selection and set R9 to Boolean equality | `0xfff2e16f–0xfff2e173` | `0xfff2e177–0xfff2e17b` |
| Load the icon role and call the draw entry | `0xfff2e18c–0xfff2e18f` | `0xfff2e194–0xfff2e197` |
| Read the display language byte at `0xff8003` | `0xfff2e195–0xfff2e19b` | `0xfff2e19d–0xfff2e1a3` |
| Load the label role and call the same draw entry | `0xfff2e1b3–0xfff2e1b5` | `0xfff2e1bb–0xfff2e1bd` |
| Resolve the active theme byte at `0xffa7c3` | `0xfff117bc` | `0xfff117c4` |
| Test the resulting rectangle for repaint | `0xfff2d8a4` | `0xfff2d8ac` |
| Call the opaque RGB565 row copy | `0xfff1184b` | `0xfff11853` |

The nine-slot loop reads the menu ID for each current slot. Menu ID zero takes a rectangle fill branch. Nonzero IDs index the table at `0xffe4311c + (menu ID − 1) * 24`. Each record holds six 32-bit roles in this order: icon normal, icon selected, English normal, English selected, Japanese normal, Japanese selected. The selected Boolean indexes the icon pair. For the label the caller reads `+8 + 8 * display_language + 4 * selected`. The English and Japanese interpretations are corroborated by the stock label rasters. The [language selector trace](language-selector.md) gives the settings path and the distinction between display and speech.

The lookup at `0xfff117b4` resolves the image ID via `0xffe41790 + theme * 0xbbc + 0x4cc + role * 4`. Menu ID 1 has roles `[349, 359, 309, 319, 329, 339]`, and the following nine records add 1 to each field per ID. For example, theme 0 resolves the first record to `[367, 377, 327, 337, 347, 357]` and theme 1 to `[755, 765, 715, 725, 735, 745]`. The [artwork manifest](../../examples/night-amber/main-menu/manifest.json) enumerates all records. Meaning was checked against the original English and Japanese labels and the corresponding icon art. CD is receive history, confirmed by `受信履歴` in the Japanese raster.

## Placement and rendering bounds

The slot table at `0xffe430d4` stores pairs of 32-bit rectangle indices. Subsequent loads use the first two BE 16-bit fields of each record at `0xffe159a8 + index * 8` as the draw origin. The recorded rectangles use inclusive ends. Both releases agree on the following bounds.

| Row | Icon Y | Label Y |
|---|---|---|
| 1 | 41–95 | 96–119 |
| 2 | 120–174 | 175–198 |
| 3 | 199–253 | 254–277 |

The three column ranges are 1–106, 107–212 and 213–318. Icons are 106 × 55 and labels are 106 × 24. Every tile fits a 320 × 280 framebuffer. The draw entry uses descriptor sizes to compute inclusive bounds and passes a temporary rectangle to the dirty-region check. That check gates the draw without changing the origin or dimensions. The actual copy at `0xfff1023d` in 1.27 writes `width * 2` bytes per row with a 640-byte destination pitch and reduces the height if `y + height > 280`. No horizontal crop or source offset executes on this path. The stock slot ranges satisfy both bounds without clipping.

Both tile calls reach the opaque copy. No RGB565 words are transparency keys for these images. The white `0xffff` and black `0x0000` areas in the two banks are opaque mattes. The stock normal icons have matte side columns and top rows. The stock normal labels have matte side columns and bottom rows. The replacements use each bank's exact native matte in the two-pixel margin surrounding the authored cards. The separate [keyed draw path](graphics.md) at `0xfff119ec` in 1.27 is outside these call chains.

The local composition uses all nine confirmed origins and explicit fixture menu IDs so that all ten concepts can be shown. Runtime assignment of menu IDs to slots, other screen elements and display hardware behavior remain outside the proof. The two layout fixtures do not assert the device's default order or pagination.

## Reproduce

Follow the [pinned Ghidra setup](ghidra.md). Run the following after verifying the official archives and unpacking them into private `v126` and `v127` directories under `lab`.

```sh
mkdir -p "$lab/projects"
for version in 126 127; do
  "$GHIDRA_DIR/support/analyzeHeadless" "$lab/projects" "id52-main-menu$version" \
    -import "$lab/v$version/component1.bin" \
    -loader BinaryLoader -loader-baseAddr 0xffe00000 \
    -processor RX:BE:32:RXv2 -noanalysis \
    -scriptPath "$PWD/tools/ghidra" -postScript InspectId52MainMenu.py "$version"
done
```

The script dumps the relevant code, all nine slot rectangles and all ten mappings into both theme banks. Follow the [Night Amber workflow](../night-amber.md#main-menu-artwork) to generate 1× stock and patched previews from the corresponding component 4.
