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
- [ ] Follow code references from the component 1 menu tables into text, palette and image drawing functions. Confirm the application entry transfer, component 3 architecture and exact hardware identities.
- [x] Trace the component 1 image-ID lookup into both component 4 image tables and verify the image record boundaries.
- [ ] Follow the descriptor lookup through to the drawing and color-compositing routines.

## P1 · Graphics and Resource Explorer

- [x] Survey 16-bit pixel row periods and validate 55- and 36-pixel RGB565 raster regions with byte-level and visual evidence.
- [x] Generate a local searchable contact sheet with offsets, dimensions, format and confidence. Include raw stride and pixel format controls in the CLI.
- [x] Export the 842 native RGB565 images and identify the component 4 glyph table and its 2-bit and 4-bit packed formats.
- [ ] Resolve glyph metrics, code-point mapping and compositing. Locate palettes and any compressed graphics.

## P2 · UI modding

Begin after format, boundaries and consumers are established. Prototype an offline reversible patch format and UI preview, then a palette and graphics editor with explicit checks of allowed UI byte ranges. Hardware validation is a separate milestone.
