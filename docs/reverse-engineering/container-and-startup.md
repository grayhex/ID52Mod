# Container versions and RX application startup

This research block covers the original ID-52A/E official releases 1.23, 1.25, 1.26 and 1.27. Decoded component hashes, stream integrity checks and DAT fingerprints are in the [release manifests](../../manifests). The earlier releases expand the research corpus. UI patch resolution continues to require the verified 1.26/1.27 component pairs.

## Official inputs

| Release | Vendor page | ZIP SHA-256 |
|---|---|---|
| 1.23 | [3578](https://www.icomjapan.com/support/firmware_driver/3578/) | `a24db0dcf8185af35f8a0b1ac85117827c4299f2dff8e50c33a402217bca1e3a` |
| 1.25 | [3903](https://www.icomjapan.com/support/firmware_driver/3903/) | `e9cc3296a262ee278dff9b77c865b8cc75871e3f1dc79155556e65af9ac2e56c` |
| 1.26 | [4247](https://www.icomjapan.com/support/firmware_driver/4247/) | `7d5d7835f6f685bd3472dc14b901242e08d24b7a464bfc1d25eb3f4d3e319b90` |
| 1.27 | [4273](https://www.icomjapan.com/support/firmware_driver/4273/) | `f1ed829ad48a9805786eff17da965f9f89619dab0ce9f31a47f96f2cad108532` |

Every archive names the original ID-52A/E on its vendor page. The unpacker verified all four stored MD5 fields and consumed each decoded stream completely. The [derived audit](../../manifests/container-audit-1.23-1.27.json) records each input and component SHA-256, every matching version marker offset, component identity groups and trailer controls. Originals and Ghidra outputs stay in private storage.

## Header version associations

The seven fixed-width ASCII header fields have these values.

| Release | Field 1 | Field 2 | Field 3 | Field 4 | Field 5 | Fields 6 / 7 |
|---|---|---|---|---|---|---|
| 1.23 | 3.61 | 3.02-E00 | 3.41-000 | 1.80 | 3.31 | 1.00 / 1.00 |
| 1.25 | 3.81 | 3.02-E00 | 3.51-000 | 1.80 | 3.31 | 1.00 / 1.00 |
| 1.26 | 3.91 | 3.02-E00 | 3.61-000 | 1.80 | 3.31 | 1.00 / 1.00 |
| 1.27 | 4.01 | 3.02-E00 | 3.61-000 | 1.80 | 3.31 | 1.00 / 1.00 |

The component 1 marker at file offset `0x1c` contains `DX3867 V` followed by field 1. Its public release identifier at offset zero remains a separate string, for example `1.25-000`. The official 1.25 page lists Main CPU 1.25, Sub CPU 1.01 and DSP 1.04. A header value and a publicly displayed version can therefore belong to different numbering schemes.

Field 2 matches component 2 bytes at `0x7ff0`. Field 3 matches UTF-16BE strings at component 3 offsets `0x10020` and `0x3ffee`. Component 3 changes from 1.23 to 1.25 and again to 1.26, alongside that header field. Components 2 and 4 are byte-identical across all four releases. Component 3 is identical in 1.26 and 1.27. These observations strengthen the payload associations of the first three fields.

Component 4 contains `DX3867 V` markers for field 4 at `0x1fff0`, field 5 at `0xeffff0`, and the repeated `1.00` values at `0xf9fff0` and `0xfbfff0`. The repeated values leave the individual association of fields 6 and 7 ambiguous. The audit preserves both candidates for each field. Their content, execution roles and bank boundaries require independent caller evidence. Exact string matches alone establish marker locations.

## Trailer controls

All four DAT trailers equal `38 67`. Interpreting each nibble as a decimal digit gives `3867`, matching the model-family identifier in the payload markers. All four samples share that identifier. A model identifier and a different constant remain competing explanations.

The audit calculates the following controls over all DAT bytes preceding the trailer. It compares each result with the trailer in both byte orders.

| Release | Sum modulo 65536 | CRC-16/XMODEM, initial 0 | CRC-16/CCITT-FALSE, initial 0xffff |
|---|---|---|---|
| 1.23 | b68a | 8fa9 | 3964 |
| 1.25 | 0e89 | 3d12 | 6673 |
| 1.26 | 2d7f | a4db | 6e41 |
| 1.27 | 8523 | 2e6f | 566a |

Every control differs from the observed trailer in both byte orders. Other checksum scopes and algorithms remain possible. The unpacker continues to report arbitrary trailer bytes in its original manifest schema.

## Reset to application transfer

Component 1 is mapped at `0xffe00000` through `0xffffffff`. The big-endian reset vector at file offset `0x1ffffc` is `0xffffe281` in all four releases. The pinned RX processor extension applies the instruction-fetch transformation when disassembling the big-endian data import.

The bounded reset block initializes ISP, INTB, EXTB and FPSW, performs calls to the existing initialization code, then makes a direct `BSR.A` at `0xffffe2ed` to `0xffe00430`. Its following instruction loops at `0xffffe2f1` if that call returns. The script checks the decoded call flow and target explicitly.

At `0xffe00430`, the application startup clears the interrupt-enable flag. After its status-bit loop, it loads `0xffe00030` at `0xffe00439` and writes it to INTB at `0xffe0043f`. The application then calls its initialization routines. Those call targets differ by release. The reset block through the startup call is byte-identical across all four inputs. This establishes the transfer from the reset code to the previously identified application vector directory.

This path corroborates the RX component 1 map.

## Component 2 (Sub CPU) & Component 3 (DSP) architecture evidence

Independent binary inspection of `component2.bin` (`32 KiB`) and `component3.bin` (`256 KiB`) across official releases 1.25, 1.26, and 1.27 resolves both secondary processor architectures and matches Icom's published release-note version numbers:

- **Component 2 (`32 KiB`, DAT header field 2 `3.02-E00`, byte-identical in 1.23–1.27):**
  - ARM Cortex-M Thumb firmware with little-endian vector table at offset `0x0000`: initial stack pointer `0x20002000` (8 KiB SRAM) and Thumb reset vector `0x08001019` (STM32-style `0x08000000` flash base + 4 KiB offset).
  - Tail strings at `0x7fe8` and `0x7ff0` carry **`1.01-E00`** (matching the official Icom **Sub CPU 1.01** release note) followed by **`3.02-E00`** (DAT header field 2).
- **Component 3 (`256 KiB`, DAT header field 3 `3.51-000` in 1.25 / `3.61-000` in 1.26–1.27):**
  - **Texas Instruments TMS320C55x (`C5505` / `C5515` / `C5535` family)** DSP firmware in standard TI C55x big-endian boot-image format (`0x09AA` boot signature, TI SPRABD7).
  - Contains two `0x09AA` boot images:
    1. Offset `0x00000`: entry point `0x00F1EE` with a 9-entry hardware register-initialization table writing `0x1C00 = 0x173F` (`EBSR`), `0x1C1F = 0x0000` (`CCR2` PLL bypass), `0x1C20..0x1C23` (`CGCR1–4` PLL configuration), `0xFFFF = 0xC000` (the C5515/C5535 ROM bootloader cycle-delay pseudo-register waiting for PLL lock), and `0x1C1F = 0x0001` (enable PLL clock), carrying `0.00-000` / `0.01-000`.
    2. Offset `0x10000`: entry point `0x00A8AC` (`0` register entries) whose first boot section (`0x0012` bytes -> DSP word address `0x000060`) carries the 16-bit word-packed ASCII public DSP version string: **`1.04-000`** in 1.25 (matching official Icom **DSP 1.04**) and **`1.05-000`** in 1.26 & 1.27 (matching official Icom **DSP 1.05**), alongside `3.51-000` / `3.61-000` and D-STAR baseband framing strings (`DIRECT  DIRECT`).
- **Remaining physical-hardware boundary:** Exact physical silicon package markings (e.g., exact STM32 / RX65N / TMS320C55xx suffix) require hardware teardown; the ISA families, boot formats, and release-note component identities (`Main CPU`, `Sub CPU`, `DSP`, and external NOR `component4`) are now fully corroborated.

## Reproduce

Obtain the official archives from the pages above and keep them in a private `ID52_INPUT` directory. Set `lab` to a fresh private directory. From the repository root, run the following commands.

```sh
for version in 123 125 126 127; do
  python3 tools/id52_research.py verify "$ID52_INPUT/52E$version.zip" "manifests/52E$version.json"
  python3 tools/id52_unpack.py "$ID52_INPUT/52E$version.zip" "$lab/v$version"
done
python3 tools/id52_research.py container-audit \
  "$ID52_INPUT/52E123.zip" "$ID52_INPUT/52E125.zip" \
  "$ID52_INPUT/52E126.zip" "$ID52_INPUT/52E127.zip" > "$lab/container-audit.json"
cmp manifests/container-audit-1.23-1.27.json "$lab/container-audit.json"
```

Configure the [pinned Ghidra tools](ghidra.md), including the RX extension and JDK. Run the bounded startup probe for each version.

```sh
mkdir -p "$lab/projects"
for version in 123 125 126 127; do
  "$GHIDRA_DIR/support/analyzeHeadless" "$lab/projects" "id52-boot$version" \
    -import "$lab/v$version/component1.bin" \
    -loader BinaryLoader -loader-baseAddr 0xffe00000 \
    -processor RX:BE:32:RXv2 -noanalysis \
    -scriptPath "$PWD/tools/ghidra" \
    -postScript InspectId52Boot.py "$lab/boot$version.json"
done
```

The JSON records decoded instructions and their flow targets for the two bounded blocks. Review both stdout and the report. An unexpected reset vector or application call causes the script to fail.
