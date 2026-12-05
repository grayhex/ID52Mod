# ID52Mod roadmap

## P0 · Firmware Research Toolkit

- [x] Preserve the DAT/ZIP unpacker CLI and test container failures, Autokey and LZSS with synthetic fixtures.
- [x] Match complete reference manifests for official 1.26 and 1.27 and compare stored hashes and decoded bytes.
- [x] Verify experimental in-memory codec round trips and run synthetic tests in GitHub Actions.
- [x] Document the official settings backup and restoration workflow.
- [ ] Determine the meaning of the DAT trailer and confirm the roles of the remaining header version fields across more releases. Locate any documented interrupted-update recovery procedure.

## P1 · Reverse engineering

- [x] Reproduce the RX big-endian headless import with a pinned Ghidra and processor extension.
- [x] Corroborate the component 1 base and vector locations with boot disassembly and literal references. Record component 2 Thumb evidence.
- [x] Trace the generic text decoder, font lookup and measurement code, plus a 4 bpp text compositing path.
- [x] Identify the separate speech, display and system language records and their shared option directory.
- [ ] Follow individual menu call sites to determine their font IDs, decoder modes, text ownership and clipping constraints.
- [ ] Confirm the application entry transfer, component 3 architecture and exact hardware identities.
- [x] Trace the component 1 image-ID lookup into both component 4 image tables and verify the image record boundaries.
- [x] Trace native image descriptors into opaque and color-keyed draws, the 320 × 280 framebuffer geometry, and theme-dependent image selection.
- [ ] Trace individual screens and callers for image roles, keys and horizontal clipping.

## P1 · Graphics and Resource Explorer

- [x] Survey 16-bit pixel row periods and validate 55- and 36-pixel RGB565 raster regions with byte-level and visual evidence.
- [x] Generate a local searchable contact sheet with offsets, dimensions, format and confidence. Include raw stride and pixel format controls in the CLI.
- [x] Export the 842 native RGB565 images and identify the component 4 glyph table and its 2-bit and 4-bit packed formats.
- [x] Resolve native glyph metrics, determine Shift-JIS coverage for Russian and identify RGB565 text color ramps.
- [ ] Map menu and image palettes to individual elements. Locate any compressed graphics.

## P2 · UI modding

- [x] Add an offline Russian menu study with byte-budget and pixel-width checks.
- [x] Build a reversible offline patch format and before/after preview for fixed-size RGB565 images, uniquely owned glyphs, and text ramps.
- [x] Generate the initial Night Amber artwork, palette and Inter Cyrillic subset within native resource bounds.
- [x] Patch six bounded Japanese display labels with Russian text while preserving the original settings and speech options. Preview the intended two-choice UI offline.
- [ ] Isolate the display option table from speech and verify storage and validation for the native selector name.
- [ ] Expand Russian label coverage and establish safe relocation for longer strings.
- [x] Redraw the 38-image chrome bank and all 19 motifs in the first native image group.
- [x] Trace the native main-menu layout and replace all 120 icon and label rasters across both banks. Provide Russian rasters through the Japanese display branch and local 1× comparisons.
- [x] Restyle verified battery, channel and mode badges on the operating screen. Recolor the native Band Scope and waterfall and add Russian Quick and scope settings titles.
- [x] Confirm two native theme choices and produce Daylight / Teal and Night / Amber through one reversible recipe.
- [x] Restyle frequency digits and decimal points across seven verified sizes, qualify the font 5 aliases, and update S-meter and Bluetooth, GPS and SD states.
- [ ] Trace remaining status, settings and D-STAR imagery. Expand coverage beyond the current 241 of 842 native rasters using the generated stock-resource inventory.
- [ ] Trace and validate the rest of the operating layout, including card containers and other text positions.
- [ ] Validate the Night Amber menu appearance and display-language behavior on hardware when an authorized test path is available.
