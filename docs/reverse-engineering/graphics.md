# RGB565 drawing, clipping, and theme variants

This trace covers the original ID-52A/E using official releases 1.26 and 1.27. The checked component hashes are recorded in [the reference manifests](../../manifests). Addresses in the table are mapped component 1 addresses. Subtract `0xffe00000` for component 1 file offsets.

| Observation | 1.27 address | 1.26 address |
|---|---:|---:|
| Opaque RGB565 row copy | `0xfff1023d` | `0xfff10245` |
| RGB565 color-key writer | `0xfff10287` | `0xfff1028f` |
| Descriptor consumer and output rectangle | `0xfff11832` | `0xfff1183a` |
| Theme-dependent image and key selection | `0xfff119ec` | `0xfff119f4` |

The opaque path calculates the destination as `0xb8dc + y * 0x280 + 2 * x`, where the origin words are read at offsets 0 and 2 of the caller's coordinate structure. It copies `width * 2` bytes per row with `SMOVF`, advances the destination by 640 bytes, and reduces the row count to `280 - y` when needed. This corroborates the 320 × 280 geometry used in the design studies. Horizontal bounds need to be established at the callers. In the descriptor consumer, the returned bounds are inclusive `x, y, x + width - 1, y + height - 1`.

The keyed path reads a caller-supplied 16-bit pixel value from the stack. It compares each source pixel against that word and skips the framebuffer write on equality. It uses the same framebuffer base and row pitch. The verified loop has no visible clipping in the inspected body. The caller at `0xfff119ec` in 1.27 loads its key with a theme-relative word offset supplied in R3. Transparency depends on the selected key and rendering path.

For the themed image path the active theme byte at `0xffa7c3` selects a component 1 record at file offset `0x41790 + theme * 0xbbc`. The caller loads an image ID from `record + 0x4cc + role * 4` and resolves the image through the native descriptor lookup. For example, role 11 resolves to ID 10 in theme 0 and ID 29 in theme 1. Both are 12 × 34 right-pointing indicators. The 36 × 34 folder shapes at IDs 18 and 37 also pair visually across the two native variants. ID 44 is a 55 × 55 satellite motif. Its exact on-screen callers remain open.

The text writer uses 16-word RGB565 gradients at record-relative offset `0x6a + ramp * 0x20`. Both known theme records contain 35 consecutive gradients, ending at relative offset `0x4ca` exclusive. The following words have a different structure. Ramp IDs 0–34 are the bounded palette range accepted by the patch tool. The mapping from every ramp to a screen element remains open. See [the text decoder and palette trace](localization.md).

## Layout and localization implications

An image can change inside its existing descriptor rectangle while keeping the consumer's geometry intact. The descriptor contains geometry and a pixel pointer. Its screen origin is supplied independently by code at the call site. Screen-level changes in the Night Amber concepts, including the scope waterfall, menu grid placement, and redistribution of controls, require tracing and verifying separate screen-specific routes.

The [main-menu trace](main-menu.md) resolves the nine native icon/label positions, the two language branches and both banks. It establishes that all 120 main-menu rasters use the opaque row copy and fit the horizontal and vertical bounds.

The [operator and Band Scope trace](operator.md) identifies the status widget tables, the three themed scope colors, and the two native waterfall palettes.

The Russian display proof uses retained native metrics and verified Shift-JIS glyphs. Its four labels fit its proof layout, and all four exceed the original English byte spans. The display paths still need per-screen validation of text pointer ownership, decoder mode and clipping before relocating strings. See [the existing localization measurements](localization.md#text-colors-and-an-offline-menu-study).

## Reproduce the trace

Use the [pinned Ghidra setup](ghidra.md). Set `GHIDRA_DIR` and `JAVA_HOME`, and unpack both official releases into a private directory `lab` with `v126` and `v127` subdirectories.

```sh
mkdir -p "$lab/projects"
for version in 126 127; do
  "$GHIDRA_DIR/support/analyzeHeadless" "$lab/projects" "id52-graphics$version" \
    -import "$lab/v$version/component1.bin" \
    -loader BinaryLoader -loader-baseAddr 0xffe00000 \
    -processor RX:BE:32:RXv2 -noanalysis \
    -scriptPath "$PWD/tools/ghidra" -postScript InspectId52Graphics.py "$version"
done
```
