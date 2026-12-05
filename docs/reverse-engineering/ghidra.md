# Reproduce the Ghidra probes

The following setup was exercised on Linux x86-64. The import is a local analysis of already decoded files.

| Tool | Release asset | SHA-256 |
|---|---|---|
| JDK 21 | [Temurin 21.0.13.1+2](https://github.com/adoptium/temurin21-binaries/releases/tag/jdk-21.0.13.1%2B2), `OpenJDK21U-jdk_x64_linux_hotspot_21.0.13.1_2.tar.gz` | `bb8a93f9ae6e7a693b2b721e85dbeff26ae1a77447985a8d7afcdd9c7cf6222e` |
| Ghidra 11.3.2 | [Official release](https://github.com/NationalSecurityAgency/ghidra/releases/tag/Ghidra_11.3.2_build), `ghidra_11.3.2_PUBLIC_20250415.zip` | `99d45035bdcc3d6627e7b1232b7b379905a9fad76c772c920602e2b5d8b2dac2` |
| RX processor extension | [v0.2.1 release](https://github.com/redballoonsecurity/rx-proc-ghidra/releases/tag/v0.2.1), `ghidra_11.3.2_PUBLIC_20261202_rx-proc-ghidra.zip` | `3abb26774c1076d5aa79666723ca43353eb3d8330c3701fdab00613987fd2609` |

Verify the downloaded archives with `sha256sum`, extract Ghidra into a private workspace and unpack the RX extension into the extracted Ghidra installation's `Ghidra/Extensions` directory. Set `JAVA_HOME` to a JDK 21 installation containing `bin/javac`. The cloud machine's system Java was a runtime-only installation and failed headless initialization.

From the repo root, set `GHIDRA_DIR` to the Ghidra installation, `DECODED_DIR` to the verified 1.27 unpacker output, and `RESEARCH_DIR` to a private scratch directory outside Git.

```sh
export XDG_CONFIG_HOME="$RESEARCH_DIR/ghidra-config"
export XDG_CACHE_HOME="$RESEARCH_DIR/ghidra-cache"
mkdir -p "$RESEARCH_DIR/projects" "$XDG_CONFIG_HOME" "$XDG_CACHE_HOME"

"$GHIDRA_DIR/support/analyzeHeadless" "$RESEARCH_DIR/projects" id52-component1 \
  -import "$DECODED_DIR/component1.bin" \
  -loader BinaryLoader -loader-baseAddr 0xffe00000 \
  -processor RX:BE:32:RXv2 -noanalysis \
  -scriptPath "$PWD/tools/ghidra" -postScript InspectId52Rx.py

"$GHIDRA_DIR/support/analyzeHeadless" "$RESEARCH_DIR/projects" id52-component2 \
  -import "$DECODED_DIR/component2.bin" \
  -loader BinaryLoader -loader-baseAddr 0x08000000 \
  -processor ARM:LE:32:Cortex -noanalysis \
  -scriptPath "$PWD/tools/ghidra" -postScript InspectId52Thumb.py
```

Use unused project names for repeated imports. Inspect stdout for the script's disassembly and `Import succeeded`. The RX extension applies the big-endian instruction-fetch transformation while preserving the original data bytes. The language can decode RXv1/RXv2 instructions and does not determine the device model. See [the recorded observations](../RESEARCH_LOG.md#component-1-and-2).
