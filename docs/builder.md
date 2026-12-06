# Local ID52Mod Builder

The builder accepts official firmware ZIP or DAT for the **original ID-52A/E 1.26 and 1.27**. It verifies the complete reference manifest, generates the selected artwork, compiles the existing reversible patch, renders previews, applies the patch to decoded components and verifies byte-exact reversal. It repeats artwork generation and requires an identical patch.

Every result is labelled **OFFLINE ONLY — NOT FLASHABLE**. Outputs are local previews, a reversible patch and decoded components. Installable DAT packaging remains a future milestone requiring the format and hardware acceptance work tracked in [issue #16](https://github.com/grayhex/ID52Mod/issues/16). The [vendor recovery review](reverse-engineering/update-recovery.md) records the distributor repair guidance for damaged firmware.

## Windows 11 setup

Use 64-bit Python 3.10 or later with the Windows `py` launcher. Extract the source ZIP into a writable folder. The source distribution includes the project scripts, SVG assets, notices and documentation. Keep your firmware and generated results private.

1. Install [MSYS2](https://www.msys2.org/). Its default installation directory is `C:\msys64`. The Windows Package Manager command is `winget install --id MSYS2.MSYS2 --exact`.
2. In the **MSYS2 UCRT64** terminal, run `pacman -S mingw-w64-ucrt-x86_64-cairo`. This installs Cairo and its native dependencies.
3. In PowerShell, from the ID52Mod folder, run the setup command below. It creates `.venv`, installs the explicitly pinned Python dependencies and records your Cairo directory.

```powershell
powershell -ExecutionPolicy Bypass -File tools/setup-builder.ps1
```

For a custom Cairo installation, pass `-CairoBin "C:\path to\Cairo\bin"`. The directory must contain `libcairo-2.dll` and its dependent DLLs. The launcher reads the saved UTF-8 path. Setting `ID52_CAIRO_BIN` explicitly takes precedence over that saved path.

4. Download the [Inter 4.1 distribution](https://github.com/rsms/inter/releases/tag/v4.1), extract it and select **extras/otf/Inter-SemiBold.otf**. The builder checks SHA-256 `0a4d30778fa2dc239368d90fd854b88b27e7ede737450da72686a90eca66f02c`.
5. Run `builder.cmd`. Open the loopback address printed in the console, normally `http://127.0.0.1:8765`.
6. Select your official firmware ZIP/DAT and the font, choose a profile and click **Build and verify**. The page shows the verified version, current stage, validation result and links to the outputs. **Cancel** stops artwork subprocesses and removes partial build results.

The Windows launcher places successful builds under `%LOCALAPPDATA%\ID52Mod\builds`. Each build receives a fresh directory. Keep the console running while reviewing outputs. Closing the server removes temporary uploads and preserves completed results. The GUI sends files only to this computer's loopback server. The builder performs no network downloads during a build.

## Portable CLI

On macOS/Linux install Python 3.10+, a native Cairo library and `requirements-builder.txt` in a virtual environment. For example, Debian/Ubuntu provides Cairo through `libcairo2`; macOS Homebrew provides it through `brew install cairo`.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-builder.txt
.venv/bin/python tools/id52_builder.py doctor --font /path/to/Inter-SemiBold.otf
.venv/bin/python tools/id52_builder.py inspect /path/to/52E127.zip
.venv/bin/python tools/id52_builder.py build /path/to/52E127.zip \
  --font /path/to/Inter-SemiBold.otf --out work/build-127
.venv/bin/python tools/id52_builder.py serve --output-root work/builder --port 8765
```

On Windows use `.venv\Scripts\python.exe` for the same commands and set `ID52_CAIRO_BIN` when invoking the CLI directly. Quote paths containing spaces. The CLI works independently of the web server. The original research CLI entry points remain available.

## Profiles and language

| Profile | Artwork recipe |
|---|---|
| `current` (default) | Combined chrome, menu, operator, frequency typography, scope and partial Russian localization |
| `main-menu` | Main-menu rasters in both themes and both display branches |
| `operator` | Operator/status widgets, frequency masks, scope/waterfall colors and Russian scope titles |
| `chrome` | Chrome/motifs, Cyrillic subset, text ramps and six Russian display titles |

Select exactly one profile. Each is an existing independently validated recipe. Choose `current` for the combined result. Arbitrary module combinations are rejected. Both native theme banks remain available through **White → Daylight / Teal** and **Black → Night / Amber**.

Russian is partial and reuses the native Japanese display branch. The native selector still displays Japanese. The stock route requires Japanese under both **System Language** and **Display Language**. The profiles preserve their existing translation scope. See the [artwork workflow](night-amber.md) for the exact coverage and fixture limitations.

## Outputs and verification

A successful directory contains the following files and subdirectories.

- `OFFLINE-ONLY.txt` identifies the result's status.
- `original/` contains decoded copies and the verified original manifest.
- `artwork/` contains the recipe, generated PNGs and native-size proof boards.
- `patch.json` records the reversible UI operations and whole-component fingerprints.
- `regression-report.json` records the automated UI-06 audit across WCAG 2.1 RGB565 contrast (ramps & palette words), label clipping, icon legibility, zero partial duplicates, descriptor bounds, unchanged non-UI bytes and byte-exact reverse.
- `edited/` contains all four decoded components. Components 2 and 3 are copied byte-for-byte.
- `review/resources/index.html` shows the before/after resource gallery, and `artwork/operator/comparison/state-gallery.html` (or `artwork/comparison/state-gallery.html` in `operator` mode) presents the 1× native-resolution 8-state release gallery. Label previews appear under `review/` when applicable.
- `build-report.json` records the release, DAT hash, complete input manifest, profile, dependency and Cairo versions, font/SVG hashes, project source hash, recipe hash, modified spans, `regression_summary`, output file hashes and completed verification checks.

The build checks both directions through the existing patch engine and compares every byte outside the approved UI spans. A second artwork pass must produce the identical complete patch, including component fingerprints. Same inputs and profile under the same tool environment yield identical patch and edited-component hashes. The report records platform and native library versions for comparison between environments. Logs contain local build paths.

A source mismatch, dependency error, changed asset, failed preview, failed reverse or cancellation stops the build. Existing output directories are rejected. Temporary uploads and failed output directories are cleaned up. Cancellation during an in-process validation completes cleanup when that validation yields. Completed outputs become available in the GUI after verification. The server binds to `127.0.0.1`, requires its local session for outputs and protects upload/build actions against cross-origin requests. It exposes files only inside completed build directories.

## Tests and source distribution

```sh
python3 -m unittest discover -s tests -v
python3 tools/package_builder.py work/ID52Mod-Builder-source.zip
```

The packaging command requires Git and uses the tracked project source tree. It includes the Phosphor MIT license and project notices. It rejects tracked DAT, BIN, ZIP, PDF and PNG research artifacts. The generated ZIP contains no font or firmware. Recipients can run the included setup and launcher without Git. Inter is supplied separately and validated locally.

CI exercises the shared orchestration with synthetic containers, the real patch engine, failure cleanup, reproducibility checks, loopback uploads/downloads and path/host/session restrictions. The Windows job installs native Cairo and runs the CLI smoke check and synthetic suite. Proprietary firmware is excluded from CI.

For an optional local integration check, run the default build on each official 1.26/1.27 archive, then repeat one release in a fresh directory. Compare `patch.json` and the four `edited/component*.bin` files. Each build also checks a repeated artwork pass internally. Use `--profile` to exercise the other independent recipes.

A standalone Windows executable was evaluated as a follow-up distribution option. Freezing requires including the Cairo DLL dependency chain, CFFI resources, SVG assets and their notices, and exercising the result on a clean Windows machine. The current distribution uses Python plus the launcher. Clean Windows testing with official firmware and a standalone executable remains an open release gate.
