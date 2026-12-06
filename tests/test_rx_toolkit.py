from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.rx_toolkit import (
    MEMORY_AVAILABILITY_EVIDENCE,
    RX_ABI_SPEC,
    TOOLCHAIN_PIN_SPEC,
    RxCpu,
    RxMemory,
    detect_host_rx_toolchain,
    verify_synthetic_rx_models,
    word_swap_rx_be,
    word_unswap_rx_be,
)


class RxToolkitTests(unittest.TestCase):
    def test_word_unswap_roundtrip_and_abi_evidence_boundaries(self):
        raw = bytes.fromhex("0003bbd4e2fb1aa15ae10200")
        logical = word_unswap_rx_be(raw)
        self.assertEqual(word_swap_rx_be(logical), raw)
        with self.assertRaises(ValueError):
            word_unswap_rx_be(b"\x01\x02\x03")

        self.assertIn("big-endian", TOOLCHAIN_PIN_SPEC["endianness_flags"].lower())
        self.assertEqual(RX_ABI_SPEC["return_register"], "R1 (32-bit scalar)")
        # Memory availability MUST NOT claim erased flash or RAM is proven free.
        for key, info in MEMORY_AVAILABILITY_EVIDENCE.items():
            self.assertNotIn("PROVEN FREE", info["status"])
        self.assertIsInstance(detect_host_rx_toolchain(), dict)

    def test_synthetic_rx_execution_matches_python_smeter_and_decivolt_models(self):
        res = verify_synthetic_rx_models()
        self.assertEqual(res["smeter_cases_verified"], 256)
        self.assertEqual(res["decivolt_cases_verified"], 254)
        self.assertTrue(res["all_matched_python_models"])

    def test_isolated_rx_bsr_hook_and_ram_indexed_load(self):
        # Synthetic routine identical in structure to traced 0xffe95226:
        # BSR.A +0x20 (hooked active_band), MOV.L #0x0003bbd4, R14, ADD R1, R14, MOVU.B 0x1a9a[R14], R1, RTS
        code = bytes.fromhex("05200000fbe2d4bb03004b1e5ae19a1a02")
        mem = RxMemory()
        mem.map_code(0xFFF02000, code)
        mem.write_u8(0x0003D66E, 1)
        mem.write_u8(0x0003D66F, 0)

        for band, expected in ((0, 1), (1, 0)):
            def _hook(cpu: RxCpu, b: int = band) -> None:
                cpu.regs[1] = b
            out = RxCpu(mem, hooks={0xFFF02020: _hook}).call(0xFFF02000)
            self.assertTrue(out.halted_by_rts)
            self.assertEqual(out.returned_r1, expected)


if __name__ == "__main__":
    unittest.main()
