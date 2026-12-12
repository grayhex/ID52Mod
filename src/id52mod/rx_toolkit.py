"""P0.1 Native Development Toolkit: Renesas RX Big-Endian ABI, memory evidence, and instruction verifier.

Provides a deterministic, zero-external-dependency offline instruction-test harness for isolated
Renesas RX Big-Endian (word-swapped fetch) non-RF routines:
- Reversible 32-bit word-unswap matching Renesas RX big-endian instruction fetch.
- Exact RX ABI specification and host cross-toolchain pin/detection (never fabricates absent tools).
- Explicit RAM and erased-flash availability evidence (never assumes erased flash or RAM is free).
- Isolated RX instruction executor validating both synthetic RX routines (S-meter bitfield decode,
  decivolt DIVU #10 split) and original non-RF routines extracted locally from component1.bin
  against the repository's Python models (`smeter_pro.py`, `battery_pro.py`, `scanner_primitives.py`).

Strictly offline research & verification harness — produces zero flashable output.
"""

from __future__ import annotations

from dataclasses import dataclass
import shutil
import struct
from typing import Callable

from id52mod.battery_pro import format_stock_voltage
from id52mod.smeter_pro import decode_smeter_byte

RX_FLASH_BASE = 0xFFE00000
RX_FLASH_SIZE = 0x00200000

TOOLCHAIN_PIN_SPEC: dict[str, str] = {
    "target_triple": "rx-elf",
    "endianness_flags": "-mbig-endian-data -mcpu=rx600",
    "recommended_gcc_release": "GCC for Renesas RX 8.3.0.202405-GNURX-ELF (pinned)",
    "disassembler_pin": "Ghidra 11.3.2 PUBLIC + redballoonsecurity/rx-proc-ghidra v0.2.1",
    "instruction_fetch_order": "32-bit word-swapped big-endian (logical[0..3] = raw[3,2,1,0])",
    "data_byte_order": "big-endian (MSB at lowest address)",
}

RX_ABI_SPEC: dict[str, object] = {
    "architecture": "Renesas RXv2 / RX600 family, Big-Endian data mode",
    "stack_pointer": "R0 (grows downward; ISP initialized to 0x00000404 in reset handler 0xffffe281)",
    "argument_registers": ["R1", "R2", "R3", "R4"],
    "return_register": "R1 (32-bit scalar)",
    "caller_saved_scratch": ["R1", "R2", "R3", "R4", "R5", "R14", "R15"],
    "callee_saved": ["R6", "R7", "R8", "R9", "R10", "R11", "R12", "R13"],
    "control_registers": {
        "INTB": "0xffe00030 (app 256-entry interrupt table; boot uses 0xfffffb00)",
        "EXTB": "0xffffff00 (boot exception table)",
        "ISP": "0x00000404 (boot interrupt stack pointer)",
    },
    "traced_global_bases": {
        "settings_ram_base": "0x0003bbd4 (indexed by +0x1a6a..+0x1b80)",
        "quick_menu_ram_state": "0x0003f754",
        "live_display_snapshot": "0x00ff8000 (cached previous at 0x00ff8a38, stride 0x0a38)",
    },
}

MEMORY_AVAILABILITY_EVIDENCE: dict[str, dict] = {
    "internal_ram_0x00000000_0x0007ffff": {
        "status": "OCCUPIED / UNVERIFIED FREE BOUNDARIES",
        "observed_literal_hits_127": 15284,
        "heaviest_regions": [
            "0x00000000-0x00013fff (boot/ISP/RTOS kernel & task stacks)",
            "0x00038000-0x00053fff (settings base 0x0003bbd4, Quick Menu 0x0003f754, memory/channel buffers — >11,000 hits)",
            "0x00060000-0x0007ffff (auxiliary runtime buffers — still referenced across every 16 KiB page)",
        ],
        "verdict": "Do NOT assume any static RAM address is free without full RTOS linker/task-stack ownership trace.",
    },
    "high_ram_0x00ff8000_0x00ff9fff": {
        "status": "OCCUPIED (UI LIVE/PREVIOUS SNAPSHOT)",
        "observed_literal_hits_127": 885,
        "verdict": "Owned by operating-screen live snapshot (0x00ff8000) and previous snapshot (0x00ff8a38).",
    },
    "erased_flash_0xfff8fdcc_0xffffd800": {
        "status": "CANDIDATE ERASED 0xFF FLASH — NOT PROVEN UNREFERENCED",
        "size_bytes": 449076,
        "verdict": (
            "Pure 0xFF bytes in 1.26 and 1.27, below resident boot block 0xffffe000. "
            "Raw byte scans produce false positives from negative BSR.A/BRA.A displacements; "
            "full instruction-operand and flash-layout verification plus hardware testing remain required."
        ),
    },
}


def detect_host_rx_toolchain() -> dict[str, str | None]:
    """Check whether pinned external RX cross-compiler/emulator binaries exist on PATH."""
    tools = ("rx-elf-gcc", "rx-elf-as", "rx-elf-objdump", "rx-elf-ld", "qemu-system-rx")
    return {name: shutil.which(name) for name in tools}


def word_unswap_rx_be(raw: bytes) -> bytes:
    """Convert raw big-endian RX flash bytes into logical instruction fetch byte order."""
    if len(raw) % 4 != 0:
        raise ValueError(f"RX word-unswap requires 4-byte multiple length, got {len(raw)}")
    out = bytearray(len(raw))
    out[0::4] = raw[3::4]
    out[1::4] = raw[2::4]
    out[2::4] = raw[1::4]
    out[3::4] = raw[0::4]
    return bytes(out)


def word_swap_rx_be(logical: bytes) -> bytes:
    """Inverse of word_unswap_rx_be (self-inverse 32-bit byte reversal)."""
    return word_unswap_rx_be(logical)


def extract_logical_code_slice(component1: bytes, va_start: int, length: int) -> bytes:
    """Extract logical RX instruction bytes starting at virtual address va_start from component1.bin."""
    if va_start < RX_FLASH_BASE or (va_start - RX_FLASH_BASE + length) > len(component1):
        raise ValueError(f"VA range 0x{va_start:08x}+{length} outside component1 image")
    off_rel = va_start - RX_FLASH_BASE
    aligned_start = off_rel & ~3
    aligned_end = (off_rel + length + 3) & ~3
    logical = word_unswap_rx_be(component1[aligned_start:aligned_end])
    delta = off_rel - aligned_start
    return logical[delta : delta + length]


@dataclass
class RxExecutionResult:
    cycles: int
    returned_r1: int
    regs: tuple[int, ...]
    pc: int
    halted_by_rts: bool


class RxMemory:
    """Sparse big-endian data memory + logical instruction memory for isolated RX unit execution."""

    def __init__(self) -> None:
        self._data: dict[int, int] = {}
        self._code_segments: list[tuple[int, bytes]] = []

    def map_code(self, va_start: int, logical_bytes: bytes) -> None:
        self._code_segments.append((va_start, bytes(logical_bytes)))

    def map_data(self, va_start: int, raw_bytes: bytes) -> None:
        base = va_start & 0xFFFFFFFF
        for i, b in enumerate(raw_bytes):
            self._data[(base + i) & 0xFFFFFFFF] = b

    def read_bytes(self, addr: int, length: int) -> bytes:
        base = addr & 0xFFFFFFFF
        return bytes(self._data.get((base + i) & 0xFFFFFFFF, 0) for i in range(length))

    def fetch_byte(self, va: int) -> int:
        for base, buf in self._code_segments:
            if base <= va < base + len(buf):
                return buf[va - base]
        raise KeyError(f"Instruction fetch outside mapped code: 0x{va:08x}")

    def fetch_bytes(self, va: int, n: int) -> bytes:
        return bytes(self.fetch_byte(va + i) for i in range(n))

    def write_u8(self, addr: int, val: int) -> None:
        self._data[addr & 0xFFFFFFFF] = val & 0xFF

    def read_u8(self, addr: int) -> int:
        return self._data.get(addr & 0xFFFFFFFF, 0)

    def write_u16_be(self, addr: int, val: int) -> None:
        self.write_u8(addr, (val >> 8) & 0xFF)
        self.write_u8(addr + 1, val & 0xFF)

    def read_u16_be(self, addr: int) -> int:
        return (self.read_u8(addr) << 8) | self.read_u8(addr + 1)

    def write_u32_be(self, addr: int, val: int) -> None:
        for i in range(4):
            self.write_u8(addr + i, (val >> (24 - 8 * i)) & 0xFF)

    def read_u32_be(self, addr: int) -> int:
        v = 0
        for i in range(4):
            v = (v << 8) | self.read_u8(addr + i)
        return v


class RxCpu:
    """Minimal deterministic Renesas RXv2 big-endian instruction interpreter for non-RF verification."""

    def __init__(
        self,
        mem: RxMemory,
        *,
        hooks: dict[int, Callable[["RxCpu"], None]] | None = None,
        initial_sp: int = 0x00010000,
    ):
        self.mem = mem
        self.hooks = dict(hooks or {})
        self.regs = [0] * 16
        self.regs[0] = initial_sp
        self.pc = 0
        self.flag_z = False
        self.flag_s = False
        self.flag_c = False
        self._sentinel_lr = 0xDEAD0000

    def _update_zs(self, val: int) -> None:
        v = val & 0xFFFFFFFF
        self.flag_z = v == 0
        self.flag_s = bool(v & 0x80000000)

    def _push32(self, val: int) -> None:
        self.regs[0] = (self.regs[0] - 4) & 0xFFFFFFFF
        self.mem.write_u32_be(self.regs[0], val)

    def _pop32(self) -> int:
        val = self.mem.read_u32_be(self.regs[0])
        self.regs[0] = (self.regs[0] + 4) & 0xFFFFFFFF
        return val

    def call(
        self,
        entry_va: int,
        args: tuple[int, ...] = (),
        *,
        max_steps: int = 512,
        stop_at: set[int] | None = None,
    ) -> RxExecutionResult:
        for i, v in enumerate(args[:4]):
            self.regs[1 + i] = v & 0xFFFFFFFF
        self._push32(self._sentinel_lr)
        self.pc = entry_va
        stops = stop_at or set()
        steps = 0
        while steps < max_steps:
            if self.pc == self._sentinel_lr:
                return RxExecutionResult(steps, self.regs[1], tuple(self.regs), self.pc, True)
            if self.pc in stops:
                return RxExecutionResult(steps, self.regs[1], tuple(self.regs), self.pc, False)
            if self.pc in self.hooks:
                self.hooks[self.pc](self)
                self.pc = self._pop32()
                steps += 1
                continue
            self._step()
            steps += 1
        return RxExecutionResult(steps, self.regs[1], tuple(self.regs), self.pc, False)

    def _step(self) -> None:
        b0 = self.mem.fetch_byte(self.pc)

        # RTS (02)
        if b0 == 0x02:
            self.pc = self._pop32()
            return

        # NOP (03)
        if b0 == 0x03:
            self.pc += 1
            return

        # BRA.A disp24 (04 d0 d1 d2)
        if b0 == 0x04:
            d0, d1, d2 = self.mem.fetch_bytes(self.pc + 1, 3)
            disp = d0 | (d1 << 8) | (d2 << 16)
            if disp & 0x800000:
                disp -= 0x1000000
            self.pc = (self.pc + disp) & 0xFFFFFFFF
            return

        # BSR.A disp24 (05 d0 d1 d2)
        if b0 == 0x05:
            d0, d1, d2 = self.mem.fetch_bytes(self.pc + 1, 3)
            disp = d0 | (d1 << 8) | (d2 << 16)
            if disp & 0x800000:
                disp -= 0x1000000
            self._push32(self.pc + 4)
            self.pc = (self.pc + disp) & 0xFFFFFFFF
            return

        # BEQ.B (20) / BNE.B (21) / BGEU.B (22) / BLTU.B (23) / BGTU.B (24) / BLEU.B (25) / BRA.B (2e)
        if b0 in (0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x2E):
            disp = struct.unpack("b", bytes([self.mem.fetch_byte(self.pc + 1)]))[0]
            take = (
                (b0 == 0x2E)
                or (b0 == 0x20 and self.flag_z)
                or (b0 == 0x21 and not self.flag_z)
                or (b0 == 0x22 and self.flag_c)
                or (b0 == 0x23 and not self.flag_c)
                or (b0 == 0x24 and (self.flag_c and not self.flag_z))
                or (b0 == 0x25 and ((not self.flag_c) or self.flag_z))
            )
            self.pc = ((self.pc + disp) if take else (self.pc + 2)) & 0xFFFFFFFF
            return

        # RTSD #imm8, Rlo-Rhi (3f lh imm8_div4)
        if b0 == 0x3F:
            b1 = self.mem.fetch_byte(self.pc + 1)
            imm8 = self.mem.fetch_byte(self.pc + 2) * 4
            r_lo, r_hi = (b1 >> 4) & 0xF, b1 & 0xF
            n_regs = r_hi - r_lo + 1
            self.regs[0] = (self.regs[0] + imm8 - 4 * n_regs) & 0xFFFFFFFF
            for r in range(r_lo, r_hi + 1):
                self.regs[r] = self._pop32()
            self.pc = self._pop32()
            return

        # ADD Rs, Rd (4b sd)
        if b0 == 0x4B:
            b1 = self.mem.fetch_byte(self.pc + 1)
            rs, rd = (b1 >> 4) & 0xF, b1 & 0xF
            res = (self.regs[rd] + self.regs[rs]) & 0xFFFFFFFF
            self.regs[rd] = res
            self._update_zs(res)
            self.pc += 2
            return

        # SUB Rs, Rd (43 sd)
        if b0 == 0x43:
            b1 = self.mem.fetch_byte(self.pc + 1)
            rs, rd = (b1 >> 4) & 0xF, b1 & 0xF
            res = (self.regs[rd] - self.regs[rs]) & 0xFFFFFFFF
            self.regs[rd] = res
            self._update_zs(res)
            self.pc += 2
            return

        # CMP Rs, Rd (47 sd)
        if b0 == 0x47:
            b1 = self.mem.fetch_byte(self.pc + 1)
            rs, rd = (b1 >> 4) & 0xF, b1 & 0xF
            self.flag_c = self.regs[rd] >= self.regs[rs]
            self._update_zs((self.regs[rd] - self.regs[rs]) & 0xFFFFFFFF)
            self.pc += 2
            return

        # AND Rs, Rd (53 sd) / OR Rs, Rd (57 sd)
        if b0 in (0x53, 0x57):
            b1 = self.mem.fetch_byte(self.pc + 1)
            rs, rd = (b1 >> 4) & 0xF, b1 & 0xF
            res = (self.regs[rd] & self.regs[rs]) if b0 == 0x53 else (self.regs[rd] | self.regs[rs])
            self.regs[rd] = res & 0xFFFFFFFF
            self._update_zs(self.regs[rd])
            self.pc += 2
            return

        # MOVU.B [Rs], Rd (58 sd) / disp8[Rs], Rd (59 sd d8) / disp16[Rs], Rd (5a sd d16_le)
        if b0 in (0x58, 0x59, 0x5A):
            b1 = self.mem.fetch_byte(self.pc + 1)
            rs, rd = (b1 >> 4) & 0xF, b1 & 0xF
            if b0 == 0x58:
                disp, size = 0, 2
            elif b0 == 0x59:
                disp, size = self.mem.fetch_byte(self.pc + 2), 3
            else:
                disp = struct.unpack("<H", self.mem.fetch_bytes(self.pc + 2, 2))[0]
                size = 4
            val = self.mem.read_u8((self.regs[rs] + disp) & 0xFFFFFFFF)
            self.regs[rd] = val
            self._update_zs(val)
            self.pc += size
            return

        # MOVU.B Rs, Rd (5b sd) / MOVU.W Rs, Rd (5f sd)
        if b0 in (0x5B, 0x5F):
            b1 = self.mem.fetch_byte(self.pc + 1)
            rs, rd = (b1 >> 4) & 0xF, b1 & 0xF
            val = self.regs[rs] & (0xFF if b0 == 0x5B else 0xFFFF)
            self.regs[rd] = val
            self._update_zs(val)
            self.pc += 2
            return

        # MOVU.W [Rs], Rd (5c sd) / disp8[Rs], Rd (5d sd d8) / disp16[Rs], Rd (5e sd d16_le)
        if b0 in (0x5C, 0x5D, 0x5E):
            b1 = self.mem.fetch_byte(self.pc + 1)
            rs, rd = (b1 >> 4) & 0xF, b1 & 0xF
            if b0 == 0x5C:
                disp, size = 0, 2
            elif b0 == 0x5D:
                disp, size = self.mem.fetch_byte(self.pc + 2) * 2, 3
            else:
                disp = struct.unpack("<H", self.mem.fetch_bytes(self.pc + 2, 2))[0] * 2
                size = 4
            val = self.mem.read_u16_be((self.regs[rs] + disp) & 0xFFFFFFFF)
            self.regs[rd] = val
            self._update_zs(val)
            self.pc += size
            return

        # SUB #uimm4 (60), CMP #uimm4 (61), ADD #uimm4 (62), MUL #uimm4 (63), AND #uimm4 (64), MOV.L #uimm4 (66)
        if b0 in (0x60, 0x61, 0x62, 0x63, 0x64, 0x66):
            b1 = self.mem.fetch_byte(self.pc + 1)
            imm4, rd = (b1 >> 4) & 0xF, b1 & 0xF
            if b0 == 0x60:
                res = (self.regs[rd] - imm4) & 0xFFFFFFFF
                self.regs[rd] = res
                self._update_zs(res)
            elif b0 == 0x61:
                self.flag_c = self.regs[rd] >= imm4
                self._update_zs((self.regs[rd] - imm4) & 0xFFFFFFFF)
            elif b0 == 0x62:
                res = (self.regs[rd] + imm4) & 0xFFFFFFFF
                self.regs[rd] = res
                self._update_zs(res)
            elif b0 == 0x63:
                self.regs[rd] = (self.regs[rd] * imm4) & 0xFFFFFFFF
            elif b0 == 0x64:
                res = self.regs[rd] & imm4
                self.regs[rd] = res
                self._update_zs(res)
            elif b0 == 0x66:
                self.regs[rd] = imm4
                self._update_zs(imm4)
            self.pc += 2
            return

        # SHLR #imm5, Rd (68/69) / SHLL #imm5, Rd (6c/6d)
        if b0 in (0x68, 0x69, 0x6C, 0x6D):
            b1 = self.mem.fetch_byte(self.pc + 1)
            imm5 = ((b0 & 1) << 4) | ((b1 >> 4) & 0xF)
            rd = b1 & 0xF
            if b0 in (0x68, 0x69):
                res = (self.regs[rd] >> imm5) & 0xFFFFFFFF
            else:
                res = (self.regs[rd] << imm5) & 0xFFFFFFFF
            self.regs[rd] = res
            self._update_zs(res)
            self.pc += 2
            return

        # PUSHM Rs-Rd (6e sd) / POPM Rs-Rd (6f sd) — RXv2 requires r_lo < r_hi
        if b0 in (0x6E, 0x6F):
            b1 = self.mem.fetch_byte(self.pc + 1)
            r_lo, r_hi = (b1 >> 4) & 0xF, b1 & 0xF
            if r_lo >= r_hi:
                raise ValueError(f"Invalid RXv2 PUSHM/POPM R{r_lo}-R{r_hi} at 0x{self.pc:08x}")
            if b0 == 0x6E:
                for r in range(r_hi, r_lo - 1, -1):
                    self._push32(self.regs[r])
            else:
                for r in range(r_lo, r_hi + 1):
                    self.regs[r] = self._pop32()
            self.pc += 2
            return

        # ADD #simm8, Rs, Rd (71 sd imm8)
        if b0 == 0x71:
            b1 = self.mem.fetch_byte(self.pc + 1)
            simm8 = struct.unpack("b", bytes([self.mem.fetch_byte(self.pc + 2)]))[0]
            rs, rd = (b1 >> 4) & 0xF, b1 & 0xF
            res = (self.regs[rs] + simm8) & 0xFFFFFFFF
            self.regs[rd] = res
            self._update_zs(res)
            self.pc += 3
            return

        # 75 1d simm8 (MUL), 2d (AND), 3d (TST), 4d (MOV.L #simm8), 5d (CMP #uimm8)
        if b0 == 0x75:
            b1 = self.mem.fetch_byte(self.pc + 1)
            imm8 = self.mem.fetch_byte(self.pc + 2)
            simm8 = struct.unpack("b", bytes([imm8]))[0]
            op, rd = (b1 >> 4) & 0xF, b1 & 0xF
            if op == 1:
                self.regs[rd] = (self.regs[rd] * simm8) & 0xFFFFFFFF
            elif op == 2:
                self.regs[rd] &= imm8
                self._update_zs(self.regs[rd])
            elif op == 3:
                self._update_zs(self.regs[rd] & imm8)
            elif op == 4:
                self.regs[rd] = simm8 & 0xFFFFFFFF
                self._update_zs(self.regs[rd])
            elif op == 5:
                self.flag_c = self.regs[rd] >= imm8
                self._update_zs((self.regs[rd] - imm8) & 0xFFFFFFFF)
            else:
                raise NotImplementedError(f"Unsupported 0x75 subop 0x{b1:02x} at 0x{self.pc:08x}")
            self.pc += 3
            return

        # CMP #simm16, Rd (76 0d imm16_le) / AND #imm16, Rd (76 2d imm16_le)
        if b0 == 0x76:
            b1 = self.mem.fetch_byte(self.pc + 1)
            sub, rd = (b1 >> 4) & 0xF, b1 & 0xF
            if sub == 0x0:
                simm16 = struct.unpack("<h", self.mem.fetch_bytes(self.pc + 2, 2))[0]
                uimm = simm16 & 0xFFFFFFFF
                self.flag_c = self.regs[rd] >= uimm
                self._update_zs((self.regs[rd] - uimm) & 0xFFFFFFFF)
                self.pc += 4
                return
            if sub == 0x2:
                imm16 = struct.unpack("<H", self.mem.fetch_bytes(self.pc + 2, 2))[0]
                self.regs[rd] &= imm16
                self._update_zs(self.regs[rd])
                self.pc += 4
                return
            raise NotImplementedError(f"Unsupported 0x76 subop 0x{b1:02x} at 0x{self.pc:08x}")

        # PUSH.L Rd (7e ad) / POP Rd (7e bd)
        if b0 == 0x7E:
            b1 = self.mem.fetch_byte(self.pc + 1)
            sub = b1 >> 4
            if sub == 0xA:
                self._push32(self.regs[b1 & 0xF])
                self.pc += 2
                return
            if sub == 0xB:
                self.regs[b1 & 0xF] = self._pop32()
                self.pc += 2
                return
            raise NotImplementedError(f"Unsupported 0x7e subop 0x{b1:02x} at 0x{self.pc:08x}")

        # MOV.B Rs, [Rd] (c3 ds) / MOV.B Rs, disp8[Rd] (c7 ds d8) / MOV.B Rs, Rd (cf sd)
        if b0 in (0xC3, 0xC7, 0xCF):
            b1 = self.mem.fetch_byte(self.pc + 1)
            if b0 == 0xCF:
                rs, rd = (b1 >> 4) & 0xF, b1 & 0xF
                sval = struct.unpack("b", bytes([self.regs[rs] & 0xFF]))[0]
                self.regs[rd] = sval & 0xFFFFFFFF
                self._update_zs(self.regs[rd])
                self.pc += 2
            else:
                rd, rs = (b1 >> 4) & 0xF, b1 & 0xF
                disp = 0 if b0 == 0xC3 else self.mem.fetch_byte(self.pc + 2)
                self.mem.write_u8((self.regs[rd] + disp) & 0xFFFFFFFF, self.regs[rs] & 0xFF)
                self.pc += 2 if b0 == 0xC3 else 3
            return

        # MOV.W Rs, [Rd] (d3 ds) / MOV.W Rs, disp8*2[Rd] (d7 ds d8) / MOV.W [Rs], Rd (dc sd)
        if b0 in (0xD3, 0xD7, 0xDC):
            b1 = self.mem.fetch_byte(self.pc + 1)
            if b0 in (0xD3, 0xD7):
                rd, rs = (b1 >> 4) & 0xF, b1 & 0xF
                disp = 0 if b0 == 0xD3 else self.mem.fetch_byte(self.pc + 2) * 2
                self.mem.write_u16_be((self.regs[rd] + disp) & 0xFFFFFFFF, self.regs[rs] & 0xFFFF)
                self.pc += 2 if b0 == 0xD3 else 3
            else:
                rs, rd = (b1 >> 4) & 0xF, b1 & 0xF
                u16 = self.mem.read_u16_be(self.regs[rs])
                sval = u16 - 0x10000 if (u16 & 0x8000) else u16
                self.regs[rd] = sval & 0xFFFFFFFF
                self._update_zs(self.regs[rd])
                self.pc += 2
            return

        # MOV.L Rs, [Rd] (e3 ds) / MOV.L Rs, disp8*4[Rd] (e7 ds d8)
        if b0 in (0xE3, 0xE7):
            b1 = self.mem.fetch_byte(self.pc + 1)
            rd, rs = (b1 >> 4) & 0xF, b1 & 0xF
            disp = 0 if b0 == 0xE3 else self.mem.fetch_byte(self.pc + 2) * 4
            self.mem.write_u32_be((self.regs[rd] + disp) & 0xFFFFFFFF, self.regs[rs])
            self.pc += 2 if b0 == 0xE3 else 3
            return

        # MOV.L [Rs], Rd (ec sd) / disp8*4[Rs], Rd (ed sd d8) / disp16*4[Rs], Rd (ee sd d16_le)
        if b0 in (0xEC, 0xED, 0xEE):
            b1 = self.mem.fetch_byte(self.pc + 1)
            rs, rd = (b1 >> 4) & 0xF, b1 & 0xF
            if b0 == 0xEC:
                disp, size = 0, 2
            elif b0 == 0xED:
                disp, size = self.mem.fetch_byte(self.pc + 2) * 4, 3
            else:
                disp = struct.unpack("<H", self.mem.fetch_bytes(self.pc + 2, 2))[0] * 4
                size = 4
            val = self.mem.read_u32_be((self.regs[rs] + disp) & 0xFFFFFFFF)
            self.regs[rd] = val
            self._update_zs(val)
            self.pc += size
            return

        # MOV.L Rs, Rd (ef sd)
        if b0 == 0xEF:
            b1 = self.mem.fetch_byte(self.pc + 1)
            rs, rd = (b1 >> 4) & 0xF, b1 & 0xF
            self.regs[rd] = self.regs[rs]
            self._update_zs(self.regs[rd])
            self.pc += 2
            return

        # MOV.B #imm8, [Rd] (f8 d4 imm8) / MOV.W #imm8, [Rd] (f8 d5 imm8)
        if b0 == 0xF8:
            b1 = self.mem.fetch_byte(self.pc + 1)
            rd, sz = (b1 >> 4) & 0xF, b1 & 0xF
            imm8 = self.mem.fetch_byte(self.pc + 2)
            if sz == 4:
                self.mem.write_u8(self.regs[rd], imm8)
                self.pc += 3
                return
            if sz == 5:
                simm = struct.unpack("b", bytes([imm8]))[0] & 0xFFFF
                self.mem.write_u16_be(self.regs[rd], simm)
                self.pc += 3
                return
            raise NotImplementedError(f"Unsupported 0xf8 subop 0x{b1:02x} at 0x{self.pc:08x}")

        # MOV.L #imm32, Rd (fb d2 imm32_le) / MOV.L #simm16, Rd (fb da imm16_le)
        if b0 == 0xFB:
            b1 = self.mem.fetch_byte(self.pc + 1)
            rd = (b1 >> 4) & 0xF
            if (b1 & 0xF) == 0x2:
                imm32 = struct.unpack("<I", self.mem.fetch_bytes(self.pc + 2, 4))[0]
                self.regs[rd] = imm32
                self._update_zs(imm32)
                self.pc += 6
                return
            if (b1 & 0xF) == 0xA:
                simm16 = struct.unpack("<h", self.mem.fetch_bytes(self.pc + 2, 2))[0] & 0xFFFFFFFF
                self.regs[rd] = simm16
                self._update_zs(simm16)
                self.pc += 4
                return
            raise NotImplementedError(f"Unsupported 0xfb subop 0x{b1:02x} at 0x{self.pc:08x}")

        # DIVU #imm8, Rd (fd 74 9d imm8) / DIVU #imm24, Rd (fd 7c 9d imm24_le) / SHLR/SHLL Rs, Rd (fd 60/62 sd)
        if b0 == 0xFD:
            b1 = self.mem.fetch_byte(self.pc + 1)
            b2 = self.mem.fetch_byte(self.pc + 2)
            if b1 in (0x60, 0x62):
                rs, rd = (b2 >> 4) & 0xF, b2 & 0xF
                cnt = self.regs[rs] & 0x1F
                res = (self.regs[rd] >> cnt) if b1 == 0x60 else (self.regs[rd] << cnt)
                self.regs[rd] = res & 0xFFFFFFFF
                self._update_zs(self.regs[rd])
                self.pc += 3
                return
            if b1 == 0x74 and (b2 & 0xF0) == 0x90:
                rd = b2 & 0xF
                imm8 = self.mem.fetch_byte(self.pc + 3)
                if imm8 == 0:
                    raise ZeroDivisionError(f"DIVU by zero at 0x{self.pc:08x}")
                self.regs[rd] = (self.regs[rd] & 0xFFFFFFFF) // imm8
                self.pc += 4
                return
            if b1 == 0x7C and (b2 & 0xF0) == 0x90:
                rd = b2 & 0xF
                d0, d1, d2 = self.mem.fetch_bytes(self.pc + 3, 3)
                imm24 = d0 | (d1 << 8) | (d2 << 16)
                if imm24 == 0:
                    raise ZeroDivisionError(f"DIVU by zero at 0x{self.pc:08x}")
                self.regs[rd] = (self.regs[rd] & 0xFFFFFFFF) // imm24
                self.pc += 6
                return
            raise NotImplementedError(f"Unsupported 0xfd subop 0x{b1:02x} 0x{b2:02x} at 0x{self.pc:08x}")

        # SCEQ.L Rd (fc db d0) / XOR Rs, Rd (fc 37 sd)
        if b0 == 0xFC:
            b1, b2 = self.mem.fetch_bytes(self.pc + 1, 2)
            if b1 == 0x37:
                rs, rd = (b2 >> 4) & 0xF, b2 & 0xF
                self.regs[rd] = (self.regs[rd] ^ self.regs[rs]) & 0xFFFFFFFF
                self._update_zs(self.regs[rd])
                self.pc += 3
                return
            if b1 == 0xDB and (b2 & 0xF) == 0x0:
                rd = (b2 >> 4) & 0xF
                self.regs[rd] = 1 if self.flag_z else 0
                self.pc += 3
                return
            raise NotImplementedError(f"Unsupported 0xfc subop {b1:02x} {b2:02x} at 0x{self.pc:08x}")

        # DIVU #imm8, Rd (fd 74 9d imm8)
        if b0 == 0xFD:
            b1, b2 = self.mem.fetch_bytes(self.pc + 1, 2)
            if b1 == 0x74 and (b2 >> 4) == 0x9:
                rd = b2 & 0xF
                imm8 = self.mem.fetch_byte(self.pc + 3)
                if imm8 == 0:
                    raise ZeroDivisionError("RX DIVU #0")
                self.regs[rd] = (self.regs[rd] // imm8) & 0xFFFFFFFF
                self._update_zs(self.regs[rd])
                self.pc += 4
                return
            raise NotImplementedError(f"Unsupported 0xfd prefix {b1:02x} {b2:02x} at 0x{self.pc:08x}")

        # MOVU.B [Ri, Rb], Rd (fe ci bd) / MOV.L [Ri, Rb], Rd (fe 6i bd)
        if b0 == 0xFE:
            b1, b2 = self.mem.fetch_bytes(self.pc + 1, 2)
            op, ri = (b1 >> 4) & 0xF, b1 & 0xF
            rb, rd = (b2 >> 4) & 0xF, b2 & 0xF
            if op == 0xC:
                val = self.mem.read_u8((self.regs[rb] + self.regs[ri]) & 0xFFFFFFFF)
                self.regs[rd] = val
                self._update_zs(val)
                self.pc += 3
                return
            if op == 0x6:
                val = self.mem.read_u32_be((self.regs[rb] + self.regs[ri] * 4) & 0xFFFFFFFF)
                self.regs[rd] = val
                self._update_zs(val)
                self.pc += 3
                return
            raise NotImplementedError(f"Unsupported 0xfe subop {b1:02x} {b2:02x} at 0x{self.pc:08x}")

        raise NotImplementedError(f"Unsupported RX opcode 0x{b0:02x} at 0x{self.pc:08x}")


def build_synthetic_smeter_decode_rx() -> bytes:
    """Assemble synthetic RX logical code implementing traced S-meter byte decode (level in R1, flags in R2/R3).

    Input:  R1 = packed stock S-meter byte (bits 7..4 level, bit 3 squelch blank, bits 2..1 active gate)
    Output: R1 = clamped level 0..14, R2 = squelch_blank (0/1), R3 = active_visible (0/1)
    """
    code = bytearray()
    # MOV.L R1, R2; SHLR #3, R2; AND #1, R2   (bit 3 -> squelch_blank)
    code.extend([0xEF, 0x12, 0x68, 0x32, 0x64, 0x12])
    # MOV.L R1, R3; TST #6, R3; BEQ.B +4; MOV.L #1, R3; BRA.B +2; MOV.L #0, R3
    code.extend([0xEF, 0x13, 0x75, 0x33, 0x06, 0x20, 0x06, 0x66, 0x13, 0x2E, 0x04, 0x66, 0x03])
    # SHLR #4, R1; CMP #14, R1; BNE.B +4; ... clamp 15 -> 14 via CMP #15, R1; BNE.B +4; MOV.L #14, R1
    code.extend([0x68, 0x41, 0x61, 0xF1, 0x21, 0x04, 0x66, 0xE1])
    # RTS
    code.append(0x02)
    return bytes(code)


def build_synthetic_decivolt_split_rx() -> bytes:
    """Assemble synthetic RX logical code matching 0xfff1610e DIVU #10 decivolt split.

    Input:  R1 = raw decivolts (0..255)
    Output: R1 = whole volts (raw // 10), R2 = tenths digit (raw % 10)
    """
    code = bytearray()
    # MOV.L R1, R2; DIVU #10, R1; MOV.L R1, R3; MUL #10, R3; SUB R3, R2; RTS
    code.extend([0xEF, 0x12, 0xFD, 0x74, 0x91, 0x0A, 0xEF, 0x13, 0x63, 0xA3, 0x43, 0x32, 0x02])
    return bytes(code)


def verify_synthetic_rx_models() -> dict:
    """Cross-check synthetic RX instruction execution against Python models for all 0..255 inputs."""
    # 1. Verify S-meter bitfield decode (0..255)
    mem_sm = RxMemory()
    mem_sm.map_code(0xFFF00000, build_synthetic_smeter_decode_rx())
    for raw in range(256):
        cpu = RxCpu(mem_sm)
        res = cpu.call(0xFFF00000, (raw,))
        py = decode_smeter_byte(raw)
        assert res.halted_by_rts
        assert res.returned_r1 == py.level
        assert (res.regs[2] != 0) == py.squelch_seg0_blank
        assert (res.regs[3] != 0) == py.active_visible

    # 2. Verify decivolt DIVU #10 integer/tenths split (1..254) against battery_pro formatter
    mem_dv = RxMemory()
    mem_dv.map_code(0xFFF01000, build_synthetic_decivolt_split_rx())
    for raw in range(1, 255):
        cpu = RxCpu(mem_dv)
        res = cpu.call(0xFFF01000, (raw,))
        assert res.halted_by_rts
        rx_str = f"{res.returned_r1:2d}.{res.regs[2]}V"
        assert rx_str == format_stock_voltage(raw)

    return {
        "smeter_cases_verified": 256,
        "decivolt_cases_verified": 254,
        "all_matched_python_models": True,
    }


def verify_original_id52_non_rf_routines(component1: bytes) -> dict:
    """Execute isolated original non-RF routines from verified ID-52 1.27 component1.bin."""
    mem = RxMemory()
    # Map exact logical bytes of traced 0xffe95a1d (Edge Select) and 0xffe95226 (PRIO Watch)
    mem.map_code(0xFFE95A1D, extract_logical_code_slice(component1, 0xFFE95A1D, 12))
    mem.map_code(0xFFE95226, extract_logical_code_slice(component1, 0xFFE95226, 20))

    # Edge Select reads RAM[0x0003bbd4 + 0x1aa1] = RAM[0x0003d675]
    mem.write_u8(0x0003D675, 0x07)
    r_edge = RxCpu(mem).call(0xFFE95A1D)
    assert r_edge.halted_by_rts and r_edge.returned_r1 == 0x07

    # PRIO Watch calls 0xffeaf503 (active band 0 or 1) and reads RAM[0x0003d66e + band]
    mem.write_u8(0x0003D66E, 0x01)
    mem.write_u8(0x0003D66F, 0x00)
    band_results = {}
    for band in (0, 1):
        def _active_band(cpu: RxCpu, b: int = band) -> None:
            cpu.regs[1] = b
        res = RxCpu(mem, hooks={0xFFEAF503: _active_band}).call(0xFFE95226)
        assert res.halted_by_rts
        band_results[f"band_{band}"] = res.returned_r1
    assert band_results == {"band_0": 1, "band_1": 0}

    return {
        "edge_select_0xffe95a1d_r1": r_edge.returned_r1,
        "prio_watch_0xffe95226": band_results,
        "verified_against_original_bytes": True,
    }
