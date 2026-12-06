# ID-52 firmware 1.27: initial research

Target: original Icom ID-52A/ID-52E, not ID-52 PLUS. Sample: 52E127.dat from official ZIP. Firmware source: https://www.icomjapan.com/support/firmware_driver/4273/ (verify model and SHA-256 before use). No vendor binary is stored in this repository.

## Verified baseline

The original Python unpacker was run again on the supplied ZIP on 2026-12-05; its output manifest matched the earlier manifest byte-for-byte. See manifests/52E127.json for exact sizes, hashes, offsets and feedback values.

- Signature: 33 88 66 77. Header length: 0x5c (92 bytes).
- Seven 8-byte ASCII version fields from offset 4; four pairs of big-endian uint32 compressed and decoded sizes from 0x3c.
- Four consecutive stored payloads; each followed by a 16-byte MD5 of the stored bytes. All four hashes match.
- Per-component autokey deobfuscation and LZSS decode work for this sample. The algorithm and exact parameters are in tools/id52_unpack.py. Initial feedback is inferred assuming first LZSS flag 0xff; this assumption is not verified for other firmware.
- All compressed input consumed; decoded sizes match the header; the inverse autokey transform reproduced original stored bytes. This is NOT a full recompression or firmware rebuild test.
- Trailer: 38 67. Meaning unknown.

| Component | Offset (hex) | Stored bytes | Decoded bytes |
|---|---:|---:|---:|
| 1 | 0x5c | 1410172 | 2097152 |
| 2 | 0x1584e8 | 19814 | 32768 |
| 3 | 0x15d25e | 145891 | 262144 |
| 4 | 0x180c51 | 7299856 | 16777216 |

## Confirmed strings in decoded component 1 (file offsets, not load addresses)

| Offset | String |
|---|---|
| 0x0 | 1.27-000 |
| 0x1c | DX3867 V4.01 |
| 0x464 | banner containing Smalight OS     for RX600(BIG)  Ver3.10 |
| 0x52819 | Band Scope |
| 0x535da | Firmware Update |
| 0x53741 | Opening Picture |
| 0x54cfd | RX History |
| 0x57b19 | Background Color |

The OS banner strongly suggests Renesas RX600 big-endian code in component 1; load address, exact MCU, vector table and disassembly still require validation. Roles of components 2/3 are unknown (auxiliary MCU/DSP are hypotheses). Component 4 may contain graphics; RGB565 is a hypothesis, not a confirmed format. No internal checksums, authenticity/signature behavior, bootloader/recovery or on-device compatibility have been established. No experimental update has been built or flashed.

## References

- https://github.com/sq6emm/ic705-ic9700-ic905-bring-your-own-firmware (upstream Icom format research; MIT, notice preserved)
- https://github.com/redballoonsecurity/rx-proc-ghidra (candidate RX processor module; verify compatibility)
- https://www.icomjapan.com/support/firmware_driver/4273/ (vendor download page)

## Next steps

P0: reproduce baseline, add synthetic test vectors and robust bounded parsing, map the container precisely, compare official firmware revisions if available. Investigate internal structures and recovery from official documentation. Implement only offline codec/round-trip experiments initially; no installable modified firmware or signing/authentication bypass. P1: map code and resource tables, validate image dimensions, stride, byte order, RGB565 hypothesis, fonts, palettes, and generate local previews and a read-only resource explorer. P2: design a reversible UI-only patch representation and validate changes offline before any future hardware work. Never change RF limits, calibration, transmit or safety behavior. Keep claims and hypotheses separate, document exact commands and tests.

## Follow-up

This page records the initial baseline. See [the research log](RESEARCH_LOG.md) for the later 1.26 comparison, runtime address evidence and component 4 raster findings.

The later [four-release container and startup study](reverse-engineering/container-and-startup.md) traces the reset-to-application call, compares header markers across 1.23–1.27 and records the reviewed vendor repair guidance.
