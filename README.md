# ID52Mod

Offline research toolkit for the original Icom ID-52A and ID-52E. The project investigates user-interface code and graphics, with future work on themes, fonts and localization. It does not target the ID-52 PLUS.

## Reproduce

Use Python 3.10 or later. The toolkit uses the standard library. Obtain the original firmware ZIP from the [Icom 1.27 support page](https://www.icomjapan.com/support/firmware_driver/4273/) and keep it outside Git. The verifier compares the DAT hash and all decoded component metadata with the reference manifest.

```sh
python3 tools/id52_research.py verify /path/to/52E127.zip manifests/52E127.json
python3 tools/id52_unpack.py /path/to/52E127.zip work/1.27
diff -u manifests/52E127.json work/1.27/manifest.json
python3 -m unittest discover -s tests -v
```

Generate the local Resource Explorer directly from the native image or glyph descriptors in either verified release. Open the generated `index.html` in a browser. Use a fresh output directory for each export.

```sh
python3 tools/id52_research.py native-catalog work/1.27/component4.bin work/id52-images --count 842
python3 tools/id52_research.py native-catalog work/1.27/component4.bin work/id52-glyphs --kind glyphs --count 17
```

See the [component 4 resource map](docs/reverse-engineering/component4-resources.md) for descriptor fields, exact image boundaries and the original glyph indices. The [research log](docs/RESEARCH_LOG.md) gives release comparisons and earlier crop experiments. Run `python3 tools/id52_research.py --help` for the other analysis and offline codec checks.

Check Russian glyph coverage and preview a candidate menu translation against the original string spans. Open the generated `menu.png` locally and inspect `report.json` for pixel widths, missing glyphs, and Shift-JIS byte counts.

```sh
python3 tools/id52_research.py fonts work/1.27/component1.bin work/1.27/component4.bin
python3 tools/id52_research.py menu-proof work/1.27/component1.bin work/1.27/component4.bin \
  examples/ru-display-menu.json work/ru-display-menu
```

See the [localization notes](docs/reverse-engineering/localization.md) for the font directory, identified text color ramps and reproducible Ghidra traces.

The [Night Amber workflow](docs/night-amber.md) creates and previews reversible offline replacements for native interface resources. It covers the 57-image chrome and glyph study, the 120-image main menu with English and Russian raster labels, and 52 operator widgets plus the Band Scope and waterfall palettes. See the [language selector notes](docs/reverse-engineering/language-selector.md) for the offline English/Russian picker and the shared speech menu constraint.

## Repository layout

| Path | Contents |
|---|---|
| `tools/` | Unpacker, research CLI and local Ghidra probes |
| `src/id52mod/` | Container parsing, offline codecs, analysis and resource rendering |
| `explorer/` | Static contact sheet template |
| `manifests/` | Firmware reference hashes and hash-bound raster metadata |
| `tests/` | Synthetic test vectors, CLI tests and PNG checks |
| `docs/` | [Initial research](docs/research-1.27.md), experiment log and [Ghidra setup](docs/reverse-engineering/ghidra.md) |

Keep firmware, decoded images and generated previews private. The codec experiment emits hashes and sizes only. The project has not built or flashed a modified update. See [the roadmap](ROADMAP.md) and [third-party notices](THIRD_PARTY_NOTICES.md).
