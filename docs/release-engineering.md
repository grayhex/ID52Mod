# ID52Mod Release Engineering & BYOF Web Installer Readiness (Issue #54)

ID52Mod strictly follows a **Bring-Your-Own-Firmware (BYOF)** architecture: **no proprietary Icom `.dat` files, decoded binaries, or unmodified vendor bytes are ever stored in Git, CI artifacts, or public releases.**

## 1. Centralized Release Registry (`releases/registry.json`)

All version metadata lives in [`releases/registry.json`](../releases/registry.json) and is strictly validated by [`src/id52mod/release_config.py`](../src/id52mod/release_config.py):

- Target models (`ID-52A`, `ID-52E`) and pinned official stock SHA-256 hashes (`1.26`, `1.27`).
- Per-release `id`, splash/UI `label` (e.g. `beta 4.9`), `base_release`, `profile`, `native_beta4` flag, unique Bank-0 / Bank-1 version markers (`1.86` / `3.37`), `safe_mode_key`, `hardware_status`, and changelog entries.
- Validation command: `python3 tools/id52_release.py verify-registry`.

## 2. Compact Zero-Proprietary Patch Format (`.id52patch`, Schema v1)

Implemented in [`src/id52mod/byof_patch.py`](../src/id52mod/byof_patch.py):

- **Header:** 8-byte magic `ID52P01\x00` + `u32 BE` JSON header length + UTF-8 JSON header (`schema`, `mod_version`, `release`, `source_dat_sha256`, `target_dat_sha256`, per-component SHA-256s, `header_versions`, `trailer_hex`, `edit_count`, `payload_sha256`).
- **Payload:** deterministic `gzip` (`mtime=0`, level 9) stream of sparse `(component_index: u8, offset: u32 BE, length: u32 BE, new_bytes)` diff records for `component1` (`0`) and `component4` (`3`) **only**.
- **Hard security & copyright guarantees:**
  - Contains **zero** unmodified stock Icom bytes and **zero** `before` bytes.
  - Strictly forbids edits to `component2`, `component3`, or the resident boot block `component1[0x1FE000..0x1FFFFF]`.
  - For **Beta 4.9 (`1.27`)**, the full `.id52patch` is **490,019 bytes (~478 KiB)** vs. 9.6 MiB for a `.dat` image.

## 3. Unified Release Pipeline & Versioned `release-manifest.json`

[`tools/id52_release.py`](../tools/id52_release.py) (`src/id52mod/release_pipeline.py`) combines the UI Builder, Native RX overlay, DAT Packer, `.id52patch` generator, `release-manifest.json` (schema v1), and automated verification:

```bash
python3 tools/id52_release.py build work/input/52E127.dat \
  --font work/assets/Inter-SemiBold.otf \
  --out work/release_b49 \
  --prev-beta-dat work/beta/52E12745.dat \
  --accept-hardware-risk
```

Every build automatically verifies:
1. Official source DAT SHA-256 against `releases/registry.json`.
2. Reproducible artwork generation, byte-exact patch reversal, and strict 10/10 UI-06 regression audit.
3. Bit-exact `.id52patch` round-trip reconstruction (`apply_byof_patch(stock, patch) == target_dat`).
4. Radio-exact forward install (`Stock -> Beta`), optional prior-beta upgrade (`Beta 4.5 -> Beta 4.9`), and bit-exact rollback (`Beta -> Stock`) simulation with `boot_block_untouched: true` and `components_2_3_verbatim: true`.

## 4. Browser-Native JavaScript BYOF PoC (`web/byof-poc/`)

- [`web/byof-poc/id52_patcher.js`](../web/byof-poc/id52_patcher.js): zero-dependency ES module implementing RFC 1321 MD5, Web Crypto SHA-256, `DecompressionStream('gzip')`, Autokey, and deterministic LZSS matching `src/id52mod/codecs.py` bit-for-bit.
- [`web/byof-poc/index.html`](../web/byof-poc/index.html): minimal local browser PoC (zero server upload) for loading stock `52E127.dat` + `.id52patch` and downloading the verified output `.dat`.
- Verified in Node.js (`v26.14.0`) against the real 9.6 MiB **Beta 4.9** build in **0.47 s** with **9,604,464 / 9,604,464 bytes identical** (`fffb1ee615716c93461c5e7f350e2e2f50d704b27f2a18768a7a525ebc887c40`).

## 5. CI/CD Workflow (`.github/workflows/release-package.yml`)

Triggered manually via `workflow_dispatch`, enforces zero `.dat`/`.id52patch` files in Git, runs registry validation and unit/JS-parity tests, packages metadata checksums, and requires **manual human approval** via the `release-approval` GitHub Environment before promotion.

## 6. Public Firmware Builder

The [Firmware Builder](https://grayhex.github.io/ID52Mod/) uses the existing BYOF JavaScript module in a Web Worker. It identifies the original Icom DAT by SHA-256 and downloads the selected patch from the same site. The browser verifies the published patch fingerprint and output fingerprint before exposing a download. The source and output firmware stay in the browser.

The Pages site is staged from an explicit file list. Its catalog projects official input fingerprints from the registry. Release entries are limited to bundles supplied with `--public-release`. Staging without that argument sets `enabled: false`, creates an empty release list, and copies no patch files.

```sh
python3 tools/package_web_builder.py work/pages
python3 -m http.server 8769 --bind 127.0.0.1 --directory work/pages
```

Publish the contents of the staging directory at the root of the `gh-pages` branch, with Pages set to deploy from that branch and directory. Keep `.nojekyll` in the snapshot. For a public firmware release, stage a fresh directory with `--public-release PATH_TO_APPROVED_BUNDLE`. Pass the option once per approved release. The staging command reads each bundle's `release-manifest.json` and verifies the registry's hardware status, verification results and patch checksums. It copies the validated patch and the public catalog fields. The release registry's development default does not select what is published.
