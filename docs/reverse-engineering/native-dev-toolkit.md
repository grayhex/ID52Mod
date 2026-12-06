# P0.1 — Native Development Toolkit, RX ABI & Memory Evidence

> **Status:** Offline Renesas RX Big-Endian instruction-test harness, ABI specification, and RAM/flash availability audit complete ([src/id52mod/rx_toolkit.py](../../src/id52mod/rx_toolkit.py), [tests/test_rx_toolkit.py](../../tests/test_rx_toolkit.py)). Strictly **OFFLINE ONLY — NOT FLASHABLE**.

## 1. Pinned Cross-Toolchain & Analysis Environment

| Tool | Pinned Version / Flags | Purpose | Host Status |
|---|---|---|---|
| **Disassembler** | **Ghidra 11.3.2 PUBLIC** + `redballoonsecurity/rx-proc-ghidra v0.2.1` | Word-swapped `RX:BE:32:RXv2` static analysis on official 1.26 & 1.27 | **Verified locally** (`rc = 0` across all probes) |
| **Offline RX Verifier** | [src/id52mod/rx_toolkit.py](../../src/id52mod/rx_toolkit.py) (`RxCpu` / `RxMemory`) | Deterministic word-unswap + isolated RX instruction execution against Python models | **Verified in CI & locally** (`510` synthetic + original `1.27` checks) |
| **Cross-Compiler (Pinned Target)** | **GCC for Renesas RX `8.3.0.202405-GNURX-ELF`** (`-mbig-endian-data -mcpu=rx600`) | Future owner-installed native C/ASM compilation once hardware & memory ownership gates clear | External optional install (`detect_host_rx_toolchain()` checks PATH) |

## 2. Verified Renesas RX Big-Endian ABI (`ID-52A/E 1.26 & 1.27`)

- **Instruction fetch vs data byte order:** Internal flash (`0xffe00000`–`0xffffffff`) stores **big-endian data** (MSB at lowest address), while Renesas RX big-endian instruction fetch reads **32-bit word-swapped** streams (`logical[0..3] = raw[3,2,1,0]`, implemented reversibly in `word_unswap_rx_be()`).
- **Registers:** `R0` = stack pointer (`SP`, descending; reset handler `0xffffe281` initializes `ISP = 0x00000404`), `R1–R4` = arguments, `R1` = return value, `R6–R13` = callee-saved (`PUSHM`/`POPM`/`RTSD`), `R14–R15` = caller-saved scratch.
- **Interrupt & Exception Tables:** Application `INTB = 0xffe00030` (256-entry table, 232 default `RTE` vectors); resident boot `INTB = 0xfffffb00`, `EXTB = 0xffffff00`.
- **RTOS & Filesystem Identity (Verified across `1.26` & `1.27`):**
  - Main CPU kernel banner at `0x00000474`: **`Smalight OS for RX600(BIG) Ver3.10`** (commercial µITRON4.0 real-time kernel for Renesas RX600 Big-Endian).
  - Filesystem error string at `0x0592ed`: **`GRP_FS: no task environment(%d)`** (Grape Systems `GRP-FS` FAT stack bound to per-task RTOS contexts).
  - Sub CPU (`component2.bin`, `32 KiB`, byte-identical across `1.23`–`1.27`): **ARM Cortex-M0+ STM32L0xx** (`SP = 0x20002000`, `Reset = 0x08001019`, `32` IRQs, IOPORT GPIO banks `0x50000000–0x50001C00`, `SPI1` `0x40013000`, `ADC1` `0x40012400`, `RCC` `0x40021000`, `FLASH` `0x40022000`).
- **Traced Global RAM Bases:**
  - `0x0003BBD4` — settings & scanner RAM base (indexed via `+0x1A6A..+0x1B80`)
  - `0x0003F754` — Quick Menu RAM state
  - `0x00FF8000` — live display snapshot (cached previous at `0x00FF8A38`, stride `0x0A38`)

## 3. Memory Availability Evidence (Do NOT Assume Erased Flash or RAM Is Free)

| Region | Evidence (Official `1.27`) | Availability Verdict |
|---|---|---|
| `0x00000000`–`0x0007FFFF` (Internal RAM) | **`15,284`** literal references across every 16 KiB page (`> 11,000` in `0x00038000`–`0x00053FFF`, plus kernel/stacks in `0x00000000`–`0x00013FFF` and auxiliary buffers through `0x0007FFFF`) | **NOT PROVEN FREE.** Full RTOS task-stack and BSS/heap ownership map required before claiming any static RAM buffer. |
| `0x00FF8000`–`0x00FF9FFF` (High RAM) | **`885`** literal references | **OCCUPIED** by UI live/previous display snapshots (`0x00FF8000` / `0x00FF8A38`). |
| `0xFFF8FDCC`–`0xFFFFD800` (449,076 B `0xFF` flash) | Pure `0xFF` erased flash below `0xFFFFE000` boot block; full cross-image scan (`InspectId52PalettesAndMenus.py`) shows raw byte scans match negative `BSR.A`/`BRA.A` displacements (`1,042` in `main_code`, `384` in `startup_data_code`, `9` in `resident_boot`) | **CANDIDATE ONLY — NOT PROVEN UNREFERENCED.** Instruction-operand-level audit across all code regions + flash-layout/checksum checks + hardware validation remain mandatory before writing outside original string spans. |

## 4. Isolated Non-RF Instruction Validation Results

Executed in [src/id52mod/rx_toolkit.py](../../src/id52mod/rx_toolkit.py) with zero RF/TX code touched:
1. **Synthetic RX S-meter bitfield decode** (`256/256` raw bytes `0x00..0xFF`): 100% match against `id52mod.smeter_pro.decode_smeter_byte()`.
2. **Synthetic RX `DIVU #10` decivolt split** (`254/254` values `1..254`): 100% match against `id52mod.battery_pro.format_stock_voltage()`.
3. **Original ID-52 `1.27` non-RF routines executed directly from decoded `component1.bin`:**
   - `0xFFE95A1D` (`Edge Select`): loads `RAM[0x0003BBD4 + 0x1AA1]` (`0x0003D675`) into `R1` and returns cleanly via `RTS`.
   - `0xFFE95226` (`PRIO Watch`): invokes `BSR.A 0xFFEAF503` (hooked active band `0`/`1`), indexes `RAM[0x0003BBD4 + band + 0x1A9A]` (`0x0003D66E` / `0x0003D66F`), and returns exact per-band state via `RTS`.
