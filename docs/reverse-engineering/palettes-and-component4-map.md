# Theme Palettes, Menu Text Call Sites & Full 16 MiB Component 4 Map

This study closes the remaining P1 graphics/palette mapping and menu text call-site probes across official original **ID-52A/E 1.26** (`52E126.dat`, SHA-256 `34be0c4eeb755e3c42dc4822c1b94e566327359fe30a4704f353075ee19dc8f2`) and **1.27** (`52E127.dat`, SHA-256 `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce`), reproducible via [tools/ghidra/InspectId52PalettesAndMenus.py](../../tools/ghidra/InspectId52PalettesAndMenus.py). All offsets in `component1.bin` are big-endian data (`0xffe00000` base) with a `+8` byte code displacement in 1.26 relative to 1.27.

---

## 1. Exhaustive 53-word Theme Palette Map (`THEME_BASE = 0xffe41790`, stride `0xbbc`)

All 28 executable code references to `THEME_BASE` (`0xffe41790`) reside strictly inside the graphics primitive library (`0xfff1031c`–`0xfff133f9` in 1.27). Filled rectangles use `0xfff11cb9(word_idx, rect_ptr)` (**461** `BSR.A` callers in both 1.26 and 1.27), which selects bank `0` (White) or `1` (Black) via RAM byte `0x00ffa7c3`, indexes `0xffe41790 + bank * 0xbbc + word_idx * 2` (`53` big-endian `RGB565BE` words before `RAMP_START = 0x6a`), and calls `0xfff10539`. Outlined/framed boxes use `0xfff11def` / `0xfff11ee0`.

| Word | Offset | Stock Bank 0 (White) | Stock Bank 1 (Black) | Direct `0xfff11cb9` callers | Corroborated UI element / role |
|---:|---:|---|---|---:|---|
| `0` | `+0x00` | `0xa534` (`#a4a5a4`) | `0x39e7` (`#393c39`) | 1 (`0xfff1ccef`) | Top status-strip background fill (kept stock in UI patches so matte matches) |
| `1` | `+0x02` | `0x2104` (`#202020`) | `0x7bcf` (`#7b797b`) | 1 (`0xfff31138`) | Sub-bar / secondary border |
| `2` | `+0x04` | `0xffff` (`#ffffff`) | `0x0000` (`#000000`) | 18 (`0xfff0b50a`…) | Primary operating-screen canvas matte (preserved by all opaque widgets) |
| `3` | `+0x06` | `0x7bcf` (`#7b797b`) | `0x7bcf` (`#7b797b`) | 1 (`0xfff1cf6a`) | Operating Dual Watch horizontal band divider (`0x40e9c`/`0x40ea0`) |
| `4` | `+0x08` | `0x8c51` (`#8b898b`) | `0x8c51` (`#8b898b`) | 1 (`0xfff0d49c`) | D-STAR / DR outer frame & inner dividers (`0x3b6c0..0x3b700`) |
| `5` | `+0x0a` | `0x02d9` (`#0059cd`) | `0x661f` (`#62c2ff`) | dynamic (table) | Selected list / DR highlight row matte (matched by UI-03 & DR widgets) |
| `6` | `+0x0c` | `0xd6ba` (`#d5d6d5`) | `0x2104` (`#202020`) | dynamic (`0xfff1b5..`) | `operator.meter-idle` — inactive 14-segment S-meter bars (patched) |
| `7` | `+0x0e` | `0x02d9` (`#0059cd`) | `0x03bc` (`#0075e6`) | dynamic (`0xfff1b5..`) | `operator.meter-active` — active 14-segment S-meter bars (patched) |
| `8` | `+0x10` | `0x528a` (`#525052`) | `0x94b2` (`#949694`) | 1 (`0xfff0b6ac`) + dynamic | `scope.grid` — Band Scope baseline, ticks & waterfall side time-markers (patched) |
| `9` | `+0x12` | `0xa514` (`#a4a1a4`) | `0x4228` (`#414441`) | 2 (`0xfff0b528`, `0xfff0b56d`) | `scope.center` — Band Scope center marker line (patched) |
| `10` | `+0x14` | `0x3b72` (`#396d94`) | `0xadf7` (`#adbdbf`) | 2 (`0xfff0b553`, `0xfff0b587`) | `scope.signal` — Band Scope 31-bin signal bars (patched) |
| `11` | `+0x16` | `0x0700` (`#00e200`) | `0x07e0` (`#00ff00`) | via `0xfff0b9a2` | `scope.sweep` — Band Scope active vertical sweep cursor (patched in UI-05) |
| `18` | `+0x24` | `0xffff` (`#ffffff`) | `0x0000` (`#000000`) | 54 (`0xfff0f675`…) | Generic dialog / sub-menu panel background canvas |
| `27` | `+0x36` | `0x7bcf` (`#7b797b`) | `0x7bcf` (`#7b797b`) | 1 (`0xfff1655a`) | Secondary panel rule / separator |
| `31` | `+0x3e` | `0xe301` (`#e66108`) | `0xe301` (`#e66108`) | 1 (`0xfff0aced`) | Accent alert / warning fill (orange-red) |
| `32` | `+0x40` | `0x02d9` (`#0059cd`) | `0x661f` (`#62c2ff`) | 2 (`0xfff0ad14`, `0xfff13f7a`) | Accent active / selection highlight fill (blue) |
| `34` | `+0x44` | `0xffff` (`#ffffff`) | `0x0000` (`#000000`) | 16 (`0xfff1996c`…) | Main Menu & list panel background fill |
| `41` | `+0x52` | `0x0000` (`#000000`) | `0x0000` (`#000000`) | 4 (`0xfff18e26`…) | Dark separator / blanking fill |
| `46` | `+0x5c` | `0xfca1` (`#ff9608`) | `0xfca1` (`#ff9608`) | via `0xfff0c28b` | `scope.border` — Band Scope 4-edge active focus border (patched in UI-05) |
| `48–52` | `+0x60..+0x68` | `0000/ffff/f800/07e0/001f/f81f` | same | `w48` (`0xfff0b8e2`) + key refs | Fixed hardware/key RGB565 constants (black, white, red, green, blue, magenta key `0xf81f`) |

---

## 2. Menu & Text-Draw Call Sites (`0xfff121d7 -> 0xfff12219 -> 0xfff10fae`)

All clipped UI text rendering routes through `0xfff121d7` (**152** `BSR.A` callers in both 1.26 and 1.27), which validates clipping bounds via `0xfff2d8a4`, delegates to `0xfff12219`, and invokes the core Shift-JIS glyph loop `0xfff10fae`:

- **Font selection (`R3`):** Static immediate callers pass Fonts `0` (`15` sites, `34 px` 2-bpp), `2` (`4` sites, `18 px` 4-bpp), `3` (`21` sites, `21 px` 4-bpp — primary menu/settings/list font), and `4` (`3` sites, `27 px` 4-bpp — headers/large labels); `107` sites select dynamically via table records (e.g., `0xfff1e231 -> 0xfff090bc` for Settings list rows, which returns Font `2`/`3` or `0`/`1` from list style & row flag).
- **Ramp & opaque paper fill (`0xfff12219`):** When the transparency flag `R6 == 0`, `0xfff12219` reads `THEME_BASE + bank * 0xbbc + 0x6a + ramp * 32 + 0x1e` (`0x88[R15]`, the 16th entry / paper color of the selected 16-level RGB565 text ramp) and clears the exact bounding rectangle via `0xfff10539` before compositing glyphs.
- **Decoder & horizontal clipping (`0xfff10fae`):** Copies the 4-halfword clip rectangle `[left, top, right, bottom]` to `0x4[SP]..0xa[SP]`, iterates character-by-character via `0xfff10f3a` (single-byte ASCII / Shift-JIS lead-byte decoder, terminating on `0x00`), resolves each glyph descriptor in `component4.bin` via `0xfff120a8(code, font_id)`, and clips every glyph horizontally against `0x8[SP]` (`rect.right`) so overlong strings truncate cleanly at the box boundary rather than overflowing the framebuffer.
- **Settings icon-prefix convention (`0xfff1e231`):** Top-level `SET` menu items store a 1-byte `0x01..0x18` icon index before the Shift-JIS string; `0xfff1e231` adds `+0x100` (idle) or `+0x11a` (selected) to draw the `36 × 34` icon via `0xfff117b4`, then advances past the prefix byte to draw the label.

---

## 3. Complete 16 MiB `component4.bin` Region Map & Compressed-Graphics Audit

`component4.bin` (`16,777,216` bytes, mapped to external NOR flash `0x05000000`–`0x05ffffff`, byte-identical across official 1.23, 1.25, 1.26, and 1.27) divides cleanly into four 128 KiB-aligned versioned banks plus erased flash tail:

| File offset range | Size | NOR base | Version marker | DAT header | Contents & encoding |
|---|---:|---|---|---|---|
| `0x000000`–`0x01ffff` | `128 KiB` | `0x05000000` | `DX3867 V1.80` (`0x01fff0`) | Field 4 | Native RGB565BE images `0..56`, frequency glyph bank 0 (`0x00319c+`), `0x010000..0x01ffef` `0xFF` padding |
| `0x020000`–`0x33f8f7` | `3,198 KiB` | `0x05020000` | *(in Bank 5)* | Field 5 | Native RGB565BE images `57..841` (all 842 UI rasters = `3,287,700` raw bytes, uncompressed) |
| `0x33f8f8`–`0x347331` | `30.6 KiB` | `0x0533f8f8` | *(in Bank 5)* | Field 5 | Packed 4-bpp frequency digit & decimal masks across all 7 native sizes (uncompressed) |
| `0x347332`–`0xccd5c3` | `9,753 KiB` | `0x05347332` | *(in Bank 5)* | Field 5 | Fonts `0..8` glyph bitmaps (packed 2-bpp & 4-bpp grayscale: ASCII, Kana, Cyrillic, Kanji — uncompressed) |
| `0xccd5c4`–`0xd3676c` | `420.4 KiB` | `0x05ccd5c4` | *(in Bank 5)* | Field 5 | Fonts `0..8` Shift-JIS descriptor & `0x05000000`-based pointer tables |
| `0xd40000`–`0xefffff` | `1,792 KiB` | `0x05d40000` | `DX3867 V3.31` (`0xeffff0`) | Field 5 | Erased `0xFF` flash padding (`0xeffff0` version marker only) |
| `0xf00000`–`0xf9ffff` | `640 KiB` | `0x05f00000` | `DX3867 V1.00` (`0xf9fff0`) | Field 6 | `0xf00000`–`0xf8a5b0` (`566,704` bytes) voice/speech synthesis index (`0001..0008`) & audio frames (entropy `5.5–7.5`); `0xf8a5b0..0xf9ffef` `0xFF` |
| `0xfa0000`–`0xfbffff` | `128 KiB` | `0x05fa0000` | `DX3867 V1.00` (`0xfbfff0`) | Field 7 | Erased `0xFF` bank (`0xfbfff0` version marker only) |
| `0xfc0000`–`0xffffff` | `256 KiB` | `0x05fc0000` | — | — | Erased `0xFF` NOR flash tail |

### Negative result — compressed graphics scan

Scanning all 256 × 64 KiB pages of `component4.bin` for Shannon entropy and standard compressed image/archive signatures found:
- **0 pages** with high compression entropy (`> 7.5` bits/byte).
- **0 hits** for PNG, JFIF/EXIF JPEG, GIF87a/89a, BMP, WebP, RIFF, or OggS.
- **1 false-positive** 3-byte `0x1f 0x8b 0x08` match at `0x5ef35a`, located squarely inside the uncompressed 2-bpp Kanji glyph bitmap region (`0x347332`–`0xccd5c3`).

**Conclusion:** All UI graphics, frequency digits, and fonts in `component4.bin` are stored **uncompressed** (raw big-endian RGB565 and packed 2-bpp/4-bpp grayscale). No hidden compressed graphics archive exists in the UI resource bank.
