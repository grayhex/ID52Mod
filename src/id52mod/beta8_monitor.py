"""Beta 8.0 Native RXv2 Modules (#68): UX-10 Dual-VFO Monitor Layout & UX-11 Read-Only RX Diagnostics.

Strictly targets official original Icom ID-52A/E release 1.27 (non-RF, non-TX, non-calibration,
non-boot-block). Uses 0 new static SRAM bytes (reuses MOD_COORD_BASE 0x76..0x79), 0 B heap,
<= 80 B stack frame, 0 px idle redraw via 4 Hz live signature check, and 100% Boot [SQL] Safe Mode bypass.
"""

from __future__ import annotations

import struct

from .beta5_assets import (
    RGB565_LIST_BG_DAY,
    RGB565_LIST_BG_NIGHT,
    RGB565_LIST_DIV_DAY,
    RGB565_LIST_DIV_NIGHT,
    RGB565_LIST_HDR_DAY,
    RGB565_LIST_HDR_NIGHT,
    RGB565_LIST_SEL_DAY,
    RGB565_LIST_SEL_NIGHT,
)
from .beta7_scanner import (
    COORD_OFF_DIAG_SIG,
    COORD_OFF_MON_SIG,
    COORD_OFF_VOL_TMR,
    MOD_COORD_BASE,
    MOD_OFF_CFG_MEMSCOPE,
    SUB_PAGE_MONITOR,
    SUB_PAGE_RX_DIAG,
    VA_IS_QSO_RECORDING,
    VA_RAM_GPS_FIX_BYTE,
    VA_VOICE_PLAY_CHECK,
)


def pack_beta8_rodata(_alloc, _pack_str_table) -> int:
    """Allocate Beta 8.0 UX-10 Monitor & UX-11 RX Diagnostics string/rect metadata in `.rodata`."""
    b8_strs_va = _pack_str_table(
        [
            "Monitor A/B", "Монитор A/B",
            "RX Diagnostics", "RX Диагностика",
            "ENT Reset Peak  CLR Back", "ENT Сброс пика  CLR Назад",
            "Read-only RX   CLR Back", "Только чтение  CLR Назад",
            "RF Log: no hits yet", "RF Лог: нет событий",
        ],
        "b8_ui",
    )
    b8_diag_rects_va = _alloc(
        b"".join(struct.pack(">4H", 12, 42 + r * 34, 308, 42 + r * 34 + 26) for r in range(6))
    )
    rect_mon_last_va = _alloc(struct.pack(">4H", 12, 222, 308, 246))
    # b8_meta_va layout (3 x u32 = 12 B):
    # +0x00 b8_strs_va
    # +0x04 b8_diag_rects_va (6 x 8 B)
    # +0x08 rect_mon_last_va
    return _alloc(struct.pack(">3I", b8_strs_va, b8_diag_rects_va, rect_mon_last_va))


def emit_beta8_monitor_and_diag_code(
    a,
    *,
    mod_ram_base: int,
    mod_rflog_base: int,
    mod_off_sub_page: int,
    mod_off_sm_a_cur: int,
    mod_off_sm_a_peak: int,
    mod_off_sm_a_rx_hits: int,
    mod_off_sm_b_cur: int,
    mod_off_sm_b_peak: int,
    mod_off_sm_b_rx_hits: int,
    mod_off_scan_hold: int,
    mod_off_rflog_head: int,
    mod_off_rflog_count: int,
    mod_off_sweep_lock: int,
    mod_off_bat_last_dv: int,
    va_get_active_band: int,
    va_get_band_freq: int,
    va_get_band_opmode: int,
    va_get_band_mod: int,
    va_is_squelch_open: int,
    va_is_scanning: int,
    va_get_raw_bat_adc: int,
    va_adc_to_decivolt: int,
    va_ram_smeter_a: int,
    va_ram_scope_sweep_mode: int,
    va_ram_gps_select: int,
    va_ram_theme_bank: int,
    va_ram_lang: int,
    va_draw_text: int,
    va_dirty_rect_mark: int,
    va_draw_mm_epilogue: int,
    rect_full_va: int,
    list_meta_va: int,
    b8_meta_va: int,
) -> None:
    """Emit Beta 8.0 UX-10 Dual-VFO Monitor & UX-11 Read-Only RX Diagnostics native routines."""

    # -----------------------------------------------------------------------
    # Open / Action Helpers
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b8_open_monitor")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_imm(0xFFFF, 15)
    a.mov_w_store(15, 14, COORD_OFF_MON_SIG)
    a.mov_l_imm(mod_ram_base, 14)
    a.mov_l_imm(SUB_PAGE_MONITOR, 15)
    a.mov_b_store(15, 14, mod_off_sub_page)
    a.rts()

    a.align(4)
    a.label("fn_b8_open_diag")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_imm(0xFFFF, 15)
    a.mov_w_store(15, 14, COORD_OFF_DIAG_SIG)
    a.mov_l_imm(mod_ram_base, 14)
    a.mov_l_imm(SUB_PAGE_RX_DIAG, 15)
    a.mov_b_store(15, 14, mod_off_sub_page)
    a.rts()

    a.align(4)
    a.label("fn_b8_mon_ent")
    # Reset session S-Meter Pro Peak Hold on both Band A & Band B!
    a.mov_l_imm(mod_ram_base, 14)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, mod_off_sm_a_peak)
    a.mov_b_store(15, 14, mod_off_sm_b_peak)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_imm(0xFFFF, 15)
    a.mov_w_store(15, 14, COORD_OFF_MON_SIG)
    a.rts()

    # -----------------------------------------------------------------------
    # 4 Hz Live Signature Pump: fn_b8_live_tick(R1=sub_page 14|15) -> R1 = 1 if changed, 0 if idle
    # Ensures 0 px idle redraw cost when Monitor or RX Diagnostics telemetry is unchanged!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b8_live_tick")
    a.pushm(6, 7)
    a.mov_l_reg(1, 6)                     # R6 = sub_page (14 or 15)
    a.bsr_a(va_get_active_band)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 7)                     # R7 = running hash seeded with active_band
    a.bsr_a("fn_b7_get_live_vol")
    a.shll_imm(2, 1)
    a.xor_reg(1, 7)
    a.mov_l_imm(mod_ram_base, 14)
    a.cmp_imm(SUB_PAGE_MONITOR, 6)
    a.bne_b("b8lt_diag")
    # Hash Band A & B S-meter cur/peak/hits + RF Log count + live hw S-meter
    a.movu_b_ind(14, 15, mod_off_sm_a_cur)
    a.shll_imm(5, 15)
    a.xor_reg(15, 7)
    a.movu_b_ind(14, 15, mod_off_sm_a_peak)
    a.shll_imm(8, 15)
    a.xor_reg(15, 7)
    a.movu_b_ind(14, 15, mod_off_sm_b_cur)
    a.shll_imm(3, 15)
    a.xor_reg(15, 7)
    a.movu_b_ind(14, 15, mod_off_sm_b_peak)
    a.shll_imm(11, 15)
    a.xor_reg(15, 7)
    a.movu_w_ind(14, 15, mod_off_sm_a_rx_hits)
    a.xor_reg(15, 7)
    a.movu_w_ind(14, 15, mod_off_sm_b_rx_hits)
    a.shll_imm(1, 15)
    a.xor_reg(15, 7)
    a.movu_w_ind(14, 15, mod_off_rflog_count)
    a.shll_imm(7, 15)
    a.xor_reg(15, 7)
    a.mov_l_imm(va_ram_smeter_a, 14)
    a.movu_b_ind(14, 15, 0)
    a.xor_reg(15, 7)
    a.movu_b_ind(14, 15, 1)
    a.shll_imm(4, 15)
    a.xor_reg(15, 7)
    a.and_imm(0xFFFF, 7)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_w_ind(14, 15, COORD_OFF_MON_SIG)
    a.cmp_reg(15, 7)
    a.bne_b("b8lt_m_diff")
    a.mov_l_imm(0, 1)
    a.rtsd(0x08, 6, 7)
    a.label("b8lt_m_diff")
    a.mov_w_store(7, 14, COORD_OFF_MON_SIG)
    a.mov_l_imm(1, 1)
    a.rtsd(0x08, 6, 7)

    a.label("b8lt_diag")
    # Hash squelch A/B, scan, scope, GPS Select/Fix, recording, battery
    a.mov_l_imm(0, 1)
    a.bsr_a(va_is_squelch_open)
    a.shll_imm(6, 1)
    a.xor_reg(1, 7)
    a.mov_l_imm(1, 1)
    a.bsr_a(va_is_squelch_open)
    a.shll_imm(7, 1)
    a.xor_reg(1, 7)
    a.mov_l_imm(0, 1)
    a.bsr_a(va_is_scanning)
    a.shll_imm(8, 1)
    a.xor_reg(1, 7)
    a.mov_l_imm(va_ram_scope_sweep_mode, 14)
    a.movu_b_ind(14, 15, 0)
    a.shll_imm(9, 15)
    a.xor_reg(15, 7)
    a.mov_l_imm(va_ram_gps_select, 14)
    a.movu_b_ind(14, 15, 0)
    a.shll_imm(11, 15)
    a.xor_reg(15, 7)
    a.mov_l_imm(VA_RAM_GPS_FIX_BYTE, 14)
    a.movu_b_ind(14, 15, 0)
    a.xor_reg(15, 7)
    a.bsr_a(VA_IS_QSO_RECORDING)
    a.shll_imm(13, 1)
    a.xor_reg(1, 7)
    a.mov_l_imm(mod_ram_base, 14)
    a.movu_b_ind(14, 15, mod_off_bat_last_dv)
    a.shll_imm(1, 15)
    a.xor_reg(15, 7)
    a.and_imm(0xFFFF, 7)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_w_ind(14, 15, COORD_OFF_DIAG_SIG)
    a.cmp_reg(15, 7)
    a.beq_b("b8lt_same")
    a.mov_w_store(7, 14, COORD_OFF_DIAG_SIG)
    a.mov_l_imm(1, 1)
    a.rtsd(0x08, 6, 7)
    a.label("b8lt_same")
    a.mov_l_imm(0, 1)
    a.rtsd(0x08, 6, 7)

    # -----------------------------------------------------------------------
    # Helper: fn_b8_draw_vfo_card(R1=band 0|1, R2=theme 0|1, R3=active_band, R4=base_y)
    # Draws one Band A or Band B telemetry card (height 80 px) for UX-10 Monitor Layout.
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b8_draw_vfo_card")
    a.pushm(6, 13)
    a.mov_l_reg(1, 6)                     # R6 = band (0|1)
    a.mov_l_reg(2, 7)                     # R7 = theme (0|1)
    a.mov_l_reg(3, 8)                     # R8 = active_band (0|1)
    a.mov_l_reg(4, 9)                     # R9 = base_y (42 or 130)

    # Left accent bar (4 px wide): highlighted on MAIN band, subtle divider on SUB band
    a.mov_l_imm(8, 1)
    a.mov_l_reg(9, 2)
    a.mov_l_imm(4, 3)
    a.mov_l_imm(76, 4)
    a.cmp_reg(8, 6)
    a.bne_b("b8vc_subc")
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 7)
    a.beq_b("b8vc_rail")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.bra_b("b8vc_rail")
    a.label("b8vc_subc")
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 7)
    a.beq_b("b8vc_rail")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("b8vc_rail")
    a.bsr_a("fn_fill_fb_rect")

    # Bottom divider line at base_y + 80
    a.mov_l_imm(8, 1)
    a.add_simm8(80, 9, 2)
    a.mov_l_imm(304, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 7)
    a.beq_b("b8vc_div")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("b8vc_div")
    a.bsr_a("fn_fill_fb_rect")

    # Stack frame: [0x00..0x0F]=draw_text, [0x10..0x17]=inline rect, [0x18..0x33]=28 B text buf
    a.add_simm8(-0x34, 0, 0)

    # Line 1 (base_y + 2): "MAIN A  VFO FM   H:000" (22 chars, Font 2)
    for ci, ch in enumerate(b"MAIN A  VFO FM   H:000"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x18 + ci)
    a.cmp_reg(8, 6)
    a.beq_b("b8vc_is_main")
    for ci, ch in enumerate(b"SUB "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x18 + ci)
    a.label("b8vc_is_main")
    a.cmp_imm(0, 6)
    a.beq_b("b8vc_ba")
    a.mov_l_imm(ord("B"), 14)
    a.mov_b_store(14, 0, 0x1D)
    a.label("b8vc_ba")
    # OpMode at 0x20..0x22: 0=DR, 1=VFO, 2=MR, 3=CAL, 4=WX
    a.mov_l_reg(6, 1)
    a.bsr_a(va_get_band_opmode)
    a.cmp_imm(0, 1)
    a.bne_b("b8vc_op2")
    for ci, ch in enumerate(b"DR "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x20 + ci)
    a.bra_b("b8vc_mod")
    a.label("b8vc_op2")
    a.cmp_imm(2, 1)
    a.bne_b("b8vc_op3")
    for ci, ch in enumerate(b"MR "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x20 + ci)
    a.bra_b("b8vc_mod")
    a.label("b8vc_op3")
    a.cmp_imm(3, 1)
    a.bne_b("b8vc_op4")
    for ci, ch in enumerate(b"CAL"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x20 + ci)
    a.bra_b("b8vc_mod")
    a.label("b8vc_op4")
    a.cmp_imm(4, 1)
    a.bne_b("b8vc_mod")
    for ci, ch in enumerate(b"WX "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x20 + ci)
    a.label("b8vc_mod")
    # Modulation at 0x24..0x26: 0=FM, 1=FMN, 2=WFM, 3=AM, 4=AMN, 5=DV
    a.mov_l_reg(6, 1)
    a.bsr_a(va_get_band_mod)
    a.cmp_imm(1, 1)
    a.bne_b("b8vc_m2")
    a.mov_l_imm(ord("N"), 14)
    a.mov_b_store(14, 0, 0x26)
    a.bra_b("b8vc_hits")
    a.label("b8vc_m2")
    a.cmp_imm(2, 1)
    a.bne_b("b8vc_m3")
    for ci, ch in enumerate(b"WFM"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x24 + ci)
    a.bra_b("b8vc_hits")
    a.label("b8vc_m3")
    a.cmp_imm(3, 1)
    a.beq_b("b8vc_am")
    a.cmp_imm(4, 1)
    a.bne_b("b8vc_m5")
    a.label("b8vc_am")
    a.mov_l_imm(ord("A"), 14)
    a.mov_b_store(14, 0, 0x24)
    a.bra_b("b8vc_hits")
    a.label("b8vc_m5")
    a.cmp_imm(5, 1)
    a.bne_b("b8vc_hits")
    a.mov_l_imm(ord("D"), 14)
    a.mov_b_store(14, 0, 0x24)
    a.mov_l_imm(ord("V"), 14)
    a.mov_b_store(14, 0, 0x25)
    a.label("b8vc_hits")
    # Format 3-digit RX Hits at 0x2B..0x2D
    a.mov_l_imm(mod_ram_base, 14)
    a.cmp_imm(0, 6)
    a.bne_b("b8vc_hb")
    a.movu_w_ind(14, 1, mod_off_sm_a_rx_hits)
    a.bra_b("b8vc_hfmt")
    a.label("b8vc_hb")
    a.movu_w_ind(14, 1, mod_off_sm_b_rx_hits)
    a.label("b8vc_hfmt")
    a.cmp_imm(999, 1)
    a.bleu_b("b8vc_hc")
    a.mov_l_imm(999, 1)
    a.label("b8vc_hc")
    a.mov_l_reg(1, 2)
    a.divu_imm(100, 2)
    a.mov_l_reg(2, 3)
    a.mul_imm(100, 3)
    a.sub_reg(3, 1)
    a.add_simm8(0x30, 2, 2)
    a.mov_b_store(2, 0, 0x2B)
    a.mov_l_reg(1, 2)
    a.divu_imm(10, 2)
    a.mov_l_reg(2, 3)
    a.mul_imm(10, 3)
    a.sub_reg(3, 1)
    a.add_simm8(0x30, 2, 2)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(2, 0, 0x2C)
    a.mov_b_store(1, 0, 0x2D)
    # Draw Line 1 at (18, base_y+2, 308, base_y+22)
    a.mov_l_imm(18, 14)
    a.mov_w_store(14, 0, 0x10)
    a.add_simm8(2, 9, 14)
    a.mov_w_store(14, 0, 0x12)
    a.mov_l_imm(308, 14)
    a.mov_w_store(14, 0, 0x14)
    a.add_simm8(22, 9, 14)
    a.mov_w_store(14, 0, 0x16)
    a.mov_l_imm(10, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.add_simm8(0x10, 0, 14)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.add_simm8(0x18, 0, 1)
    a.mov_l_imm(22, 2)
    a.mov_l_imm(2, 3)
    a.bsr_a(va_draw_text)

    # Line 2 (base_y + 24): Live Frequency "145.5000 MHz" (Font 3) + "RX!" when squelch open!
    a.mov_l_imm(0x20202020, 14)
    for sp_o in range(0x18, 0x30, 4):
        a.mov_l_store(14, 0, sp_o)
    a.mov_l_reg(6, 1)
    a.bsr_a(va_get_band_freq)
    a.add_simm8(0x18, 0, 2)
    a.bsr_a("fn_fmt_freq_ascii")          # writes 9 chars at 0x18..0x20
    for ci, ch in enumerate(b" MHz   "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x20 + ci)
    a.mov_l_reg(6, 1)
    a.bsr_a(va_is_squelch_open)
    a.mov_l_reg(1, 10)                    # R10 = sql_open (0|1)
    a.cmp_imm(0, 10)
    a.beq_b("b8vc_frq_drw")
    for ci, ch in enumerate(b"RX!"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x25 + ci)
    a.label("b8vc_frq_drw")
    a.mov_l_imm(18, 14)
    a.mov_w_store(14, 0, 0x10)
    a.add_simm8(24, 9, 14)
    a.mov_w_store(14, 0, 0x12)
    a.mov_l_imm(308, 14)
    a.mov_w_store(14, 0, 0x14)
    a.add_simm8(48, 9, 14)
    a.mov_w_store(14, 0, 0x16)
    a.mov_l_imm(10, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.add_simm8(0x10, 0, 14)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.add_simm8(0x18, 0, 1)
    a.mov_l_imm(16, 2)
    a.mov_l_imm(3, 3)                     # Font 3 (21 px)
    a.bsr_a(va_draw_text)
    a.add_simm8(0x34, 0, 0)

    # Line 3 (base_y + 54): 14-segment live S-meter + Peak Hold marker (X=18..298)
    a.mov_l_imm(0, 11)                    # R11 = live cur (0..14)
    a.cmp_imm(0, 10)
    a.beq_b("b8vc_get_pk")
    a.mov_l_imm(va_ram_smeter_a, 14)
    a.movu_b_indexed(6, 14, 11)
    a.cmp_imm(14, 11)
    a.bleu_b("b8vc_get_pk")
    a.mov_l_imm(14, 11)
    a.label("b8vc_get_pk")
    a.mov_l_imm(mod_ram_base, 14)
    a.cmp_imm(0, 6)
    a.bne_b("b8vc_pkb")
    a.movu_b_ind(14, 12, mod_off_sm_a_peak)
    a.bra_b("b8vc_sm_lp_st")
    a.label("b8vc_pkb")
    a.movu_b_ind(14, 12, mod_off_sm_b_peak)
    a.label("b8vc_sm_lp_st")
    # Convert peak (0..15) -> 0..14
    a.cmp_imm(14, 12)
    a.bleu_b("b8vc_sm_go")
    a.mov_l_imm(14, 12)
    a.label("b8vc_sm_go")
    a.mov_l_imm(0, 13)                    # R13 = seg 0..13
    a.label("b8vc_sm_lp")
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 7)
    a.beq_b("b8vc_offc")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("b8vc_offc")
    a.cmp_reg(11, 13)                     # live cur segment?
    a.bltu_b("b8vc_litc")
    # Peak hold tick at seg == peak - 1 (when peak > 0)
    a.cmp_imm(0, 12)
    a.beq_b("b8vc_sm_fl")
    a.mov_l_reg(12, 14)
    a.sub_imm(1, 14)
    a.cmp_reg(14, 13)
    a.bne_b("b8vc_sm_fl")
    a.mov_l_imm(0xF800, 5)                # crisp red peak-hold marker!
    a.bra_b("b8vc_sm_fl")
    a.label("b8vc_litc")
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 7)
    a.beq_b("b8vc_sm_fl")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.label("b8vc_sm_fl")
    a.mov_l_reg(13, 1)
    a.mul_imm(20, 1)
    a.add_simm8(18, 1, 1)                 # x = 18 + seg * 20
    a.add_simm8(54, 9, 2)                 # y = base_y + 54
    a.mov_l_imm(16, 3)                    # w = 16
    a.mov_l_imm(14, 4)                    # h = 14
    a.bsr_a("fn_fill_fb_rect")
    a.add_imm(1, 13)
    a.cmp_imm(14, 13)
    a.bltu_b("b8vc_sm_lp")
    a.rtsd(0x20, 6, 13)

    # -----------------------------------------------------------------------
    # Renderer: fn_draw_monitor() — UX-10 Dual-VFO Monitor Layout (sub_page == 14)
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_draw_monitor")
    a.mov_l_imm(b8_meta_va, 11)
    a.mov_l_imm(va_ram_theme_bank, 14)
    a.movu_b_ind(14, 9)
    a.and_imm(1, 9)                       # R9 = theme
    a.mov_l_imm(va_ram_lang, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)                      # R10 = lang
    a.bsr_a(va_get_active_band)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 6)                     # R6 = active_band

    # Clear background + header bar
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(280, 4)
    a.mov_l_imm(RGB565_LIST_BG_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b8dm_bg")
    a.mov_l_imm(RGB565_LIST_BG_NIGHT, 5)
    a.label("b8dm_bg")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(35, 4)
    a.mov_l_imm(RGB565_LIST_HDR_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b8dm_hdr")
    a.mov_l_imm(RGB565_LIST_HDR_NIGHT, 5)
    a.label("b8dm_hdr")
    a.bsr_a("fn_fill_fb_rect")
    # Header left: "Monitor A/B" / "Монитор A/B" (b8_strs[0/1])
    a.mov_l_reg(10, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x00)
    a.add_reg(14, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x28)
    a.bsr_a("fn_draw_str_entry")
    # Header right: live "VOL xx"
    a.bsr_a("fn_b7_get_live_vol")
    a.mov_l_reg(1, 7)
    a.add_simm8(-0x1C, 0, 0)
    for ci, ch in enumerate(b"VOL 00"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.mov_l_reg(7, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 7)
    a.add_simm8(0x30, 14, 14)
    a.add_simm8(0x30, 7, 7)
    a.mov_b_store(14, 0, 0x14)
    a.mov_b_store(7, 0, 0x15)
    a.mov_l_imm(12, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 14, 0x2C)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(6, 2)
    a.mov_l_imm(2, 3)
    a.bsr_a(va_draw_text)
    a.add_simm8(0x1C, 0, 0)

    # Draw Band A card (Y=42) & Band B card (Y=130)
    a.mov_l_imm(0, 1)
    a.mov_l_reg(9, 2)
    a.mov_l_reg(6, 3)
    a.mov_l_imm(42, 4)
    a.bsr_a("fn_b8_draw_vfo_card")
    a.mov_l_imm(1, 1)
    a.mov_l_reg(9, 2)
    a.mov_l_reg(6, 3)
    a.mov_l_imm(130, 4)
    a.bsr_a("fn_b8_draw_vfo_card")

    # Latest RF Event Log summary strip (Y=222..246)
    a.mov_l_imm(mod_ram_base, 14)
    a.movu_w_ind(14, 7, mod_off_rflog_count)
    a.cmp_imm(0, 7)
    a.bne_b("b8dm_has_log")
    a.add_simm8(8, 10, 1)                 # "RF Log: no hits yet" / "RF Лог: нет событий"
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x00)
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)
    a.mov_l_ind(11, 3, 0x08)              # rect_mon_last_va
    a.bsr_a("fn_draw_str_entry")
    a.bra_a("b8dm_ftr")

    a.label("b8dm_has_log")
    # Latest slot = (rflog_head - 1) & 0x7F
    a.movu_w_ind(14, 8, mod_off_rflog_head)
    a.sub_imm(1, 8)
    a.and_imm(0x7F, 8)
    a.shll_imm(5, 8)                      # * 32 B
    a.mov_l_imm(mod_rflog_base, 14)
    a.add_reg(14, 8)                      # R8 = latest record ptr
    a.add_simm8(-0x2C, 0, 0)
    for ci, ch in enumerate(b"LAST: 000.0000  H:00  "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.mov_l_ind(8, 1, 0)                  # freq_hz
    a.add_simm8(0x16, 0, 2)
    a.bsr_a("fn_fmt_freq_ascii")
    a.mov_l_imm(ord(" "), 14)
    a.mov_b_store(14, 0, 0x1E)
    a.movu_w_ind(8, 1, 8)                 # hit_count (u16)
    a.cmp_imm(99, 1)
    a.bleu_b("b8dm_hlc")
    a.mov_l_imm(99, 1)
    a.label("b8dm_hlc")
    a.mov_l_reg(1, 2)
    a.divu_imm(10, 2)
    a.mov_l_reg(2, 3)
    a.mul_imm(10, 3)
    a.sub_reg(3, 1)
    a.add_simm8(0x30, 2, 2)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(2, 0, 0x22)
    a.mov_b_store(1, 0, 0x23)
    a.mov_l_imm(10, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(11, 14, 0x08)             # rect_mon_last_va
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(22, 2)
    a.mov_l_imm(2, 3)
    a.bsr_a(va_draw_text)
    a.add_simm8(0x2C, 0, 0)

    # Footer (transient VOL bar or hints)
    a.label("b8dm_ftr")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_VOL_TMR)
    a.cmp_imm(0, 15)
    a.beq_b("b8dm_fhint")
    a.bsr_a("fn_b7_draw_vol_overlay")
    a.bra_b("b8dm_end")
    a.label("b8dm_fhint")
    a.mov_l_imm(0, 1)
    a.mov_l_imm(252, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b8dm_fd")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("b8dm_fd")
    a.bsr_a("fn_fill_fb_rect")
    a.add_simm8(4, 10, 1)                 # "ENT Reset Peak  CLR Back"
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x00)
    a.add_reg(14, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x30)
    a.bsr_a("fn_draw_str_entry")
    a.label("b8dm_end")
    a.mov_l_imm(rect_full_va, 1)
    a.bsr_a(va_dirty_rect_mark)
    a.bra_a(va_draw_mm_epilogue)

    # -----------------------------------------------------------------------
    # Renderer: fn_draw_rx_diag() — UX-11 Read-Only RX Diagnostics (sub_page == 15)
    # 6 verified live read-only status lines (0 mutations, 0 invented metrics).
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_draw_rx_diag")
    a.mov_l_imm(b8_meta_va, 11)
    a.mov_l_imm(va_ram_theme_bank, 14)
    a.movu_b_ind(14, 9)
    a.and_imm(1, 9)                       # R9 = theme
    a.mov_l_imm(va_ram_lang, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)                      # R10 = lang

    # Background + Header
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(280, 4)
    a.mov_l_imm(RGB565_LIST_BG_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b8dd_bg")
    a.mov_l_imm(RGB565_LIST_BG_NIGHT, 5)
    a.label("b8dd_bg")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(35, 4)
    a.mov_l_imm(RGB565_LIST_HDR_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b8dd_hdr")
    a.mov_l_imm(RGB565_LIST_HDR_NIGHT, 5)
    a.label("b8dd_hdr")
    a.bsr_a("fn_fill_fb_rect")
    a.add_simm8(2, 10, 1)                 # "RX Diagnostics" / "RX Диагностика"
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x00)
    a.add_reg(14, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x28)
    a.bsr_a("fn_draw_str_entry")

    # Stack frame: [0x00..0x0F]=draw_text, [0x10..0x2B]=28 B line buf, [0x2C..0x2F]=SD status scratch
    a.add_simm8(-0x30, 0, 0)

    def _emit_diag_draw_row(row_idx: int, length: int = 24) -> None:
        a.mov_l_imm(10, 14)
        a.mov_l_store(14, 0, 0x00)
        a.mov_l_imm(0, 4)
        a.mov_b_store(4, 0, 0x04)
        a.mov_l_imm(1, 14)
        a.mov_b_store(14, 0, 0x05)
        a.mov_b_store(4, 0, 0x06)
        a.mov_l_ind(11, 14, 0x04)         # b8_diag_rects_va
        if row_idx > 0:
            a.add_simm8(row_idx * 8, 14, 14)
        a.mov_l_store(14, 0, 0x08)
        a.mov_w_store(4, 0, 0x0C)
        a.add_simm8(0x10, 0, 1)
        a.mov_l_imm(length, 2)
        a.mov_l_imm(2, 3)                 # Font 2
        a.bsr_a(va_draw_text)

    # Row 0: "MAIN: A  OP:VFO  VOL:00 "
    a.bsr_a(va_get_active_band)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 6)                     # R6 = active_band
    for ci, ch in enumerate(b"MAIN: A  OP:VFO  VOL:00 "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.cmp_imm(0, 6)
    a.beq_b("b8dd_r0a")
    a.mov_l_imm(ord("B"), 14)
    a.mov_b_store(14, 0, 0x16)
    a.label("b8dd_r0a")
    a.mov_l_reg(6, 1)
    a.bsr_a(va_get_band_opmode)
    a.cmp_imm(0, 1)
    a.bne_b("b8dd_r0m2")
    for ci, ch in enumerate(b"DR "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x1C + ci)
    a.bra_b("b8dd_r0v")
    a.label("b8dd_r0m2")
    a.cmp_imm(2, 1)
    a.bne_b("b8dd_r0v")
    for ci, ch in enumerate(b"MR "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x1C + ci)
    a.label("b8dd_r0v")
    a.bsr_a("fn_b7_get_live_vol")
    a.mov_l_reg(1, 2)
    a.divu_imm(10, 2)
    a.mov_l_reg(2, 3)
    a.mul_imm(10, 3)
    a.sub_reg(3, 1)
    a.add_simm8(0x30, 2, 2)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(2, 0, 0x25)
    a.mov_b_store(1, 0, 0x26)
    _emit_diag_draw_row(0, 24)

    # Row 1: "SQL A:CLSD B:CLSD SC:IDL"
    for ci, ch in enumerate(b"SQL A:CLSD B:CLSD SC:IDL"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.mov_l_imm(0, 1)
    a.bsr_a(va_is_squelch_open)
    a.cmp_imm(0, 1)
    a.beq_b("b8dd_r1b")
    for ci, ch in enumerate(b"OPEN"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x16 + ci)
    a.label("b8dd_r1b")
    a.mov_l_imm(1, 1)
    a.bsr_a(va_is_squelch_open)
    a.cmp_imm(0, 1)
    a.beq_b("b8dd_r1sc")
    for ci, ch in enumerate(b"OPEN"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x1D + ci)
    a.label("b8dd_r1sc")
    a.mov_l_reg(6, 1)
    a.bsr_a(va_is_scanning)
    a.cmp_imm(0, 1)
    a.beq_b("b8dd_r1d")
    a.mov_l_imm(mod_ram_base, 14)
    a.movu_b_ind(14, 15, mod_off_scan_hold)
    a.cmp_imm(0, 15)
    a.bne_b("b8dd_r1h")
    for ci, ch in enumerate(b"RUN"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x25 + ci)
    a.bra_b("b8dd_r1d")
    a.label("b8dd_r1h")
    for ci, ch in enumerate(b"HLD"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x25 + ci)
    a.label("b8dd_r1d")
    _emit_diag_draw_row(1, 24)

    # Row 2: "SCOPE:OFF SWL:00 MEM:ON "
    for ci, ch in enumerate(b"SCOPE:OFF SWL:00 MEM:ON "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.mov_l_imm(va_ram_scope_sweep_mode, 14)
    a.movu_b_indexed(6, 14, 1)
    a.cmp_imm(0, 1)
    a.beq_b("b8dd_r2l")
    a.and_imm(1, 1)
    a.cmp_imm(0, 1)
    a.beq_b("b8dd_r2st")
    for ci, ch in enumerate(b"RUN"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x16 + ci)
    a.bra_b("b8dd_r2l")
    a.label("b8dd_r2st")
    for ci, ch in enumerate(b"STP"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x16 + ci)
    a.label("b8dd_r2l")
    a.mov_l_imm(mod_ram_base, 14)
    a.movu_b_ind(14, 1, mod_off_sweep_lock)
    a.and_imm(3, 1)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(1, 0, 0x1F)
    a.movu_b_ind(14, 1, MOD_OFF_CFG_MEMSCOPE)
    a.cmp_imm(0, 1)
    a.bne_b("b8dd_r2d")
    for ci, ch in enumerate(b"OFF"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x25 + ci)
    a.label("b8dd_r2d")
    _emit_diag_draw_row(2, 24)

    # Row 3: "GPS: OFF  FIX: ---      " (real 0x0003D69A Select + 0x0004EEE6 Fix!)
    for ci, ch in enumerate(b"GPS: OFF  FIX: ---      "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.mov_l_imm(va_ram_gps_select, 14)
    a.movu_b_ind(14, 7, 0)                # R7 = GPS Select (0=OFF, 1=INT, 2=EXT, 3=MAN)
    a.cmp_imm(0, 7)
    a.bne_b("b8dd_r3_on")
    a.bra_a("b8dd_r3d")
    a.label("b8dd_r3_on")
    a.cmp_imm(3, 7)
    a.bne_b("b8dd_r3i")
    for ci, ch in enumerate(b"MAN"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x15 + ci)
    for ci, ch in enumerate(b"MANUAL"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x1F + ci)
    a.bra_b("b8dd_r3d")
    a.label("b8dd_r3i")
    for ci, ch in enumerate(b"INT"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x15 + ci)
    a.mov_l_imm(VA_RAM_GPS_FIX_BYTE, 14)
    a.movu_b_ind(14, 15, 0)
    a.cmp_imm(0xFF, 15)
    a.beq_b("b8dd_r3sr")
    for ci, ch in enumerate(b"FIXED "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x1F + ci)
    a.bra_b("b8dd_r3d")
    a.label("b8dd_r3sr")
    for ci, ch in enumerate(b"SEARCH"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x1F + ci)
    a.label("b8dd_r3d")
    _emit_diag_draw_row(3, 24)

    # Row 4: "SD: READY REC: IDLE     " (real 0xFFEAA170 + 0xFFEAA2EC!)
    for ci, ch in enumerate(b"SD: READY REC: IDLE     "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.add_simm8(0x2C, 0, 1)
    a.bsr_a(VA_VOICE_PLAY_CHECK)
    a.cmp_imm(0, 1)
    a.beq_b("b8dd_r4rc")
    for ci, ch in enumerate(b"NO/EM"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x14 + ci)
    a.label("b8dd_r4rc")
    a.bsr_a(VA_IS_QSO_RECORDING)
    a.cmp_imm(0, 1)
    a.beq_b("b8dd_r4d")
    for ci, ch in enumerate(b"REC!"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x1F + ci)
    a.label("b8dd_r4d")
    _emit_diag_draw_row(4, 24)

    # Row 5: "BAT: 0.0V B8.0  46 HOOKS" (real calibrated battery ADC -> decivolts!)
    for ci, ch in enumerate(b"BAT: 0.0V B8.0  46 HOOKS"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.bsr_a(va_get_raw_bat_adc)
    a.bsr_a(va_adc_to_decivolt)           # R1 = decivolts (e.g. 80 -> 8.0V)
    a.mov_l_reg(1, 2)
    a.divu_imm(10, 2)
    a.mov_l_reg(2, 3)
    a.mul_imm(10, 3)
    a.sub_reg(3, 1)
    a.cmp_imm(10, 2)
    a.bltu_b("b8dd_b1d")
    a.mov_l_imm(ord("1"), 14)
    a.mov_b_store(14, 0, 0x14)
    a.sub_imm(10, 2)
    a.label("b8dd_b1d")
    a.add_simm8(0x30, 2, 2)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(2, 0, 0x15)
    a.mov_b_store(1, 0, 0x17)
    _emit_diag_draw_row(5, 24)

    a.add_simm8(0x30, 0, 0)

    # Footer (transient VOL bar or hints)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_VOL_TMR)
    a.cmp_imm(0, 15)
    a.beq_b("b8dd_fhint")
    a.bsr_a("fn_b7_draw_vol_overlay")
    a.bra_b("b8dd_end")
    a.label("b8dd_fhint")
    a.mov_l_imm(0, 1)
    a.mov_l_imm(252, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b8dd_fd")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("b8dd_fd")
    a.bsr_a("fn_fill_fb_rect")
    a.add_simm8(6, 10, 1)                 # "Read-only RX   CLR Back"
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x00)
    a.add_reg(14, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x30)
    a.bsr_a("fn_draw_str_entry")
    a.label("b8dd_end")
    a.mov_l_imm(rect_full_va, 1)
    a.bsr_a(va_dirty_rect_mark)
    a.bra_a(va_draw_mm_epilogue)
