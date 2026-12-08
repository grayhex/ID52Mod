"""Beta 7 Native RXv2 Modules (#62): Unified Sweep Coordinator, MR/DR Memory Scope & Waterfall,
Smart Scan Quick Groups, Channel Browser Pro (UX-05), Frequency Editor (UX-06),
Tone/Squelch Panel (UX-07), and Instant Replay Lite (SC-05 / #32).

Strictly targets official original Icom ID-52A/E release 1.27 (non-RF, non-TX, non-calibration,
non-boot-block). Every hook and runtime routine is 100% gated by Boot [SQL] Safe Mode and
uses strictly bounded static SRAM (0 B heap) and verified stock 1.27 APIs.
"""

from __future__ import annotations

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

# ---------------------------------------------------------------------------
# Verified Beta 7 Static SRAM Layout (inside verified free 0x0005F000..0x0006FFFF)
# ---------------------------------------------------------------------------
# Unified Scan/Sweep Coordinator & Beta 7 UI Tool State: 0x0005F080..0x0005F0FF (128 B)
MOD_COORD_BASE = 0x0005F080
MOD_COORD_SIZE = 0x80

COORD_OFF_SMART_GRP = 0x00     # u8: 0=All, 1=GrpLink1(0..3), 2=GrpLink2(4..7), 3=GrpLink3(8..11), 4=Fav
COORD_OFF_TEMP_AVOID = 0x01    # u8: visible session temp-avoid count (0..32)
COORD_OFF_AVOID_TICK = 0x02    # u16 BE: monotonic tick when last temp-avoid was set
COORD_OFF_CB_GRP = 0x04        # u8: UX-05 Channel Browser MR group (0..99)
COORD_OFF_CB_FILTER = 0x05     # u8: UX-05 filter (0=All, 1=Fav, 2=Recent)
COORD_OFF_CB_SEL = 0x06        # u16 BE: UX-05 selected channel index (0..99)
COORD_OFF_CB_TOP = 0x08        # u16 BE: UX-05 scroll top index
COORD_OFF_CB_FAV_BM = 0x0A     # 16 B (0x0A..0x19): 128-bit channel favorites bitmap (ch 0..99)
COORD_OFF_FE_CUR = 0x1A        # u8: UX-06 Freq Editor digit cursor (0..6 for XXX.XXXX MHz)
COORD_OFF_FE_BAND = 0x1B       # u8: UX-06 target band captured on open (0=A, 1=B)
COORD_OFF_FE_EDIT_HZ = 0x1C    # u32 BE: UX-06 edited frequency in Hz
COORD_OFF_FE_ORIG_HZ = 0x20    # u32 BE: UX-06 original frequency saved for Cancel safety
COORD_OFF_FE_ERR = 0x24        # u8: UX-06 validation flag (0=OK, 1=Out of Range)
COORD_OFF_TONE_SEL = 0x25      # u8: UX-07 Tone & Squelch row cursor (0..3)
COORD_OFF_REPLAY_ST = 0x26     # u8: SC-05 Instant Replay status (0=Ready, 1=No SD/Empty, 2=Rec Active)
COORD_OFF_SCAN_TOP = 0x27      # u8: UX-01 Scanner Pro 10-action list scroll top (0..4)
COORD_OFF_MS_PREV_GRP_A = 0x28 # u8: Memory Scope previous MR group Band A (0xFF=none)
COORD_OFF_MS_PREV_GRP_B = 0x29 # u8: Memory Scope previous MR group Band B (0xFF=none)
COORD_OFF_MS_PREV_CH_A = 0x2A  # u16 BE: Memory Scope previous center ch Band A (0xFFFF=none)
COORD_OFF_MS_PREV_CH_B = 0x2C  # u16 BE: Memory Scope previous center ch Band B (0xFFFF=none)
COORD_OFF_MS_MODE_A = 0x2E     # u8: Memory Scope mode Band A (0=off, 1=MR, 2=DR)
COORD_OFF_MS_MODE_B = 0x2F     # u8: Memory Scope mode Band B (0=off, 1=MR, 2=DR)

# SC-06 Spectrum Pro + #62 Memory Scope Static SRAM Map: 0x00060100..0x000603FF (768 B)
# Per-band 41 x 4 B = 164 B entry: {u8 grp, u8 flags, u16 ch_idx}
#   ch_idx == 0xFFFF => empty/unmapped bin
#   flags bit0 (0x01) => 1=DR repeater, 0=MR channel
#   flags bit7 (0x80) => 1=invalid / hardware-excluded (WFM or Band-B AM/AM-N)
MOD_MEMSCOPE_BASE = 0x00060100
MOD_MEMSCOPE_SIZE = 0x300
MOD_MEMSCOPE_BAND_STRIDE = 164         # 41 * 4 B
MOD_MEMSCOPE_DR_FREQ_BASE = 0x00060248 # 2 * 41 * 4 B = 328 B cached DR freqs (ends 0x0006038F)

# Control-block extensions inside existing MOD_RAM_BASE (0x0005F000..0x0005F07F)
MOD_OFF_CFG_MEMSCOPE = 0x4D    # u8: Scope & UI toggle: Memory Scope in MR/DR (1=ON, 0=OFF)
MOD_OFF_MEMSCOPE_ACT = 0x4E    # u8: live active bitmask (bit0=Band A, bit1=Band B)

# ---------------------------------------------------------------------------
# Verified Official 1.27 Firmware Addresses (Ghidra 11.3.2 on id52-v127)
# ---------------------------------------------------------------------------
VA_SCOPE_SET_SWEEP_HOOK = 0xFFEB59A0   # stock: CMP #2,R1; MOV.L #0x3BBD4,R14 (8 B)
VA_SCOPE_SET_SWEEP_CONT = 0xFFEB59A8   # stock: BEQ.B ...
VA_SCOPE_ON_TUNE_HOOK = 0xFFEB6164     # stock: PUSHM R6-R13; ADD #-0x24,SP,SP (5 B)
VA_SCOPE_ON_TUNE_CONT = 0xFFEB6169     # stock: MOV.L R1,R6
VA_SCOPE_GET_FREQ_HOOK = 0xFFEB5BFF    # stock: PUSHM R6-R8; ADD #-0x10,SP,SP (5 B)
VA_SCOPE_GET_FREQ_CONT = 0xFFEB5C04    # stock: MOV.L R1,R6
VA_SCOPE_BIN_VALID_HOOK = 0xFFEB5FAB   # stock: PUSH.L R6; MOV.L R1,R6 (4 B)
VA_SCOPE_BIN_VALID_CONT = 0xFFEB5FAF   # stock: BSR.W 0xFFEB5BFF
VA_SCOPE_GET_MOD_HOOK = 0xFFEFC84C     # stock: MOV.L R1,R14; MOV.L #0x3F1F0,R15 (8 B)
VA_SCOPE_GET_MOD_CONT = 0xFFEFC854     # stock: MUL #0x78,R14

VA_SCOPE_IS_41 = 0xFFEB5825            # () -> R1 = 1 if 41-bin, 0 if 31-bin
VA_SCOPE_WF_CLEAR = 0xFFEB5A6C         # () -> clears 0x00FF9471 40x123 B waterfall ring
VA_SCOPE_WF_SHIFT = 0xFFEB5A8C         # (dir=R1, shift=R2, start=R3, end=R4) -> pans 0x00FF9471 waterfall!
VA_SCOPE_HW_GATE = 0xFFEB1D0E          # (band=R1, mode=R2, freq=R3) -> 0=allowed, nonzero=blocked (Band B AM / WFM)
VA_RAM_SCOPE_STRUCT = 0x00040118       # per-band scope struct (stride 0x4C; +0x01=cursor, +0x02=sweep_bin, +0x12=41B RSSI)
SCOPE_STRUCT_STRIDE = 0x4C

VA_GET_MR_FREQ = 0xFFE9BAD2            # (grp=R1, ch=R2) -> R1 = u32 freq_hz (0 if empty) [O(1) RAM]
VA_GET_MR_MODE = 0xFFE9BB84            # (grp=R1, ch=R2) -> R1 = u8 mod_mode [O(1) RAM]
VA_GET_MR_SKIP = 0xFFE98DD3            # (grp=R1, ch=R2) -> R1 = 0=norm, 1=SKIP, 2=P-SKIP [O(1) RAM]
VA_SET_MR_GRP = 0xFFE98D28             # (grp=R1, band=R2, save_prev=R3) -> sets active MR group
VA_SET_MR_CH = 0xFFE98CD2              # (ch=R1, band=R2) -> sets active MR channel
VA_APPLY_MR_TUNE = 0xFFEB1E2C          # (band=R1) -> commits MR/DR channel & refreshes RF + UI

VA_GET_ACTIVE_DR_IDX = 0xFFEEE402      # (band=R1) -> R1 = u16 active DR repeater index
VA_GET_DR_COUNT = 0xFFEECFED           # () -> R1 = u16 total DR repeater count

VA_FREQ_IN_BAND_CHK = 0xFFE6D673       # (freq=R1, band=R2, flag3=R3, flag4=R4) -> 0=valid in band!
VA_SET_VFO_FREQ = 0xFFE98B90           # (freq_hz=R1, step=R2, band=R3) -> updates VFO freq & scope
VA_COMMIT_VFO_FREQ = 0xFFEB31A6        # (freq_hz=R1, band=R2) -> updates VFO DSP/band cache
VA_APPLY_RF_TUNE = 0xFFF05D74          # (band=R1) -> programs RF PLL/hardware

VA_TEMP_SKIP_CANCEL = 0xFFE72333       # (band=R1) -> clears all 3 Temp Skip lists & shows toast 0x62
VA_GET_TONE_MODE = 0xFFE988D0          # (band=R1) -> R1 = 0=OFF, 1=TONE, 2=TSQL, 3=DTCS, ...
VA_GET_TONE_IDX = 0xFFE98F14           # (band=R1) -> R1 = CTCSS index (0..49)
VA_GET_DTCS_CODE = 0xFFE98F3B          # (band=R1) -> R1 = DTCS code index
VA_IS_TONE_SCAN = 0xFFE70B65           # (band=R1) -> R1 = 1 if Tone Scan active

VA_VOICE_PLAY_CHECK = 0xFFEAA170       # (status_ptr=R1) -> R1 = 0 iff SD & recordings ready & not recording
VA_VOICE_PLAY_ENTER = 0xFFEAA56E       # () -> enters stock Voice Player screen 0x14 (blocks if recording!)
VA_IS_QSO_RECORDING = 0xFFEAA2EC       # () -> R1 = 1 if recording active on Band A/B

# Sub-page IDs for Beta 7 Scanner Pro productivity tools
SUB_PAGE_CHANNEL_BROWSER = 10
SUB_PAGE_FREQ_EDITOR = 11
SUB_PAGE_TONE_SQL = 12


def emit_beta7_init(a, mod_ram_base: int) -> None:
    """Fast-init Beta 7 coordinator & Memory Scope flags inside fn_boot_init (0 B stack, <45 insns)."""
    # R14 already holds mod_ram_base (0x0005F000)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, MOD_OFF_CFG_MEMSCOPE)  # Memory Scope ON by default
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, MOD_OFF_MEMSCOPE_ACT)  # inactive until MR/DR scope starts
    # Zero key coordinator fields (0x00..0x2F = 48 B -> 12 x u32; fast & deterministic!)
    a.mov_l_imm(MOD_COORD_BASE, 1)
    for off in range(0, 0x30, 4):
        a.mov_l_store(15, 1, off)
    # Sentinels for Memory Scope previous MR group (0xFF) & ch (0xFFFF)
    a.mov_l_imm(0xFF, 2)
    a.mov_b_store(2, 1, COORD_OFF_MS_PREV_GRP_A)
    a.mov_b_store(2, 1, COORD_OFF_MS_PREV_GRP_B)
    a.mov_l_imm(0xFFFF, 2)
    a.mov_w_store(2, 1, COORD_OFF_MS_PREV_CH_A)
    a.mov_w_store(2, 1, COORD_OFF_MS_PREV_CH_B)


def emit_beta7_scope_and_coordinator(
    a,
    *,
    mod_ram_base: int,
    mod_off_safe_mode: int,
    mod_off_sweep_lock: int,
    va_settings_base: int,
    va_get_active_band: int,
    va_get_band_freq: int,
    va_get_band_opmode: int,
    va_get_band_mem_grp: int,
    va_get_band_mem_ch: int,
    va_scope_sweep_mode: int,
) -> None:
    """Emit P0 Unified Scan/Sweep Coordinator & SC-06 / #62 MR/DR Memory Scope hooks."""

    # -----------------------------------------------------------------------
    # Hook #38: fn_scope_sweep_lock (hooks 0xFFEB59A0: set_scope_sweep_mode(R1=mode, R2=band))
    # Binds MOD_OFF_SWEEP_LOCK (0x0005F043) to ALL 4 real stock Band Scope lifecycle callers!
    # 0 B stack usage; preserves exact R1/R2/R14 & PSW flags for 0xFFEB59A8 (BEQ.B)!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_scope_sweep_lock")
    a.mov_l_imm(mod_ram_base, 14)
    a.movu_b_ind(14, 15, mod_off_safe_mode)
    a.cmp_imm(0, 15)
    a.bne_b("b7_ssl_stock")
    a.movu_b_ind(14, 15, mod_off_sweep_lock)
    a.cmp_imm(0, 2)                       # band == 0 (Band A) or 1 (Band B)?
    a.bne_b("b7_ssl_band_b")
    a.and_imm(0xFE, 15)                   # clear bit 0
    a.cmp_imm(0, 1)
    a.beq_b("b7_ssl_store")
    a.add_imm(1, 15)                      # set bit 0 (Band A sweep active!)
    a.bra_b("b7_ssl_store")
    a.label("b7_ssl_band_b")
    a.and_imm(0xFD, 15)                   # clear bit 1
    a.cmp_imm(0, 1)
    a.beq_b("b7_ssl_store")
    a.add_imm(2, 15)                      # set bit 1 (Band B sweep active!)
    a.label("b7_ssl_store")
    a.mov_b_store(15, 14, mod_off_sweep_lock)
    a.label("b7_ssl_stock")
    a.mov_l_imm(va_settings_base, 14)     # stock: MOV.L #0x3BBD4, R14
    a.cmp_imm(2, 1)                       # stock: CMP #0x2, R1 (sets flags for 0xFFEB59A8!)
    a.bra_a(VA_SCOPE_SET_SWEEP_CONT)

    # -----------------------------------------------------------------------
    # Helper: fn_b7_ms_band_base(R1=band) -> R1=MOD_MEMSCOPE_BASE + band*164
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_ms_band_base")
    a.cmp_imm(0, 1)
    a.bne_b("b7_msbb_b")
    a.mov_l_imm(MOD_MEMSCOPE_BASE, 1)
    a.rts()
    a.label("b7_msbb_b")
    a.mov_l_imm(MOD_MEMSCOPE_BASE + MOD_MEMSCOPE_BAND_STRIDE, 1)
    a.rts()

    # -----------------------------------------------------------------------
    # Helper: fn_b7_ms_dr_base(R1=band) -> R1=MOD_MEMSCOPE_DR_FREQ_BASE + band*164
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_ms_dr_base")
    a.cmp_imm(0, 1)
    a.bne_b("b7_msdrb_b")
    a.mov_l_imm(MOD_MEMSCOPE_DR_FREQ_BASE, 1)
    a.rts()
    a.label("b7_msdrb_b")
    a.mov_l_imm(MOD_MEMSCOPE_DR_FREQ_BASE + MOD_MEMSCOPE_BAND_STRIDE, 1)
    a.rts()

    # -----------------------------------------------------------------------
    # Helper: fn_b7_mr_ch_ok(R1=band, R2=grp, R3=ch) -> R1=1 if valid+hw-allowed, 0 else
    # Enforces stock 0xFFEB1D0E (Band B AM/AM-N & WFM exclusion) and non-zero freq!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_mr_ch_ok")
    a.pushm(6, 9)
    a.mov_l_reg(1, 6)                     # R6 = band
    a.mov_l_reg(2, 7)                     # R7 = grp
    a.mov_l_reg(3, 8)                     # R8 = ch
    a.mov_l_reg(7, 1)
    a.mov_l_reg(8, 2)
    a.bsr_a(VA_GET_MR_FREQ)               # R1 = freq_hz (0 if empty)
    a.cmp_imm(0, 1)
    a.beq_b("b7_mco_no")
    a.mov_l_reg(1, 9)                     # R9 = freq_hz
    a.mov_l_reg(7, 1)
    a.mov_l_reg(8, 2)
    a.bsr_a(VA_GET_MR_MODE)               # R1 = mod_mode (2=WFM, 3=AM, 4=AM-N)
    a.mov_l_reg(1, 2)                     # R2 = mod_mode
    a.mov_l_reg(6, 1)                     # R1 = band
    a.mov_l_reg(9, 3)                     # R3 = freq_hz
    a.bsr_a(VA_SCOPE_HW_GATE)             # 0 == allowed, nonzero == hardware excluded!
    a.cmp_imm(0, 1)
    a.bne_b("b7_mco_no")
    a.mov_l_imm(1, 1)
    a.rtsd(0x10, 6, 9)
    a.label("b7_mco_no")
    a.mov_l_imm(0, 1)
    a.rtsd(0x10, 6, 9)

    # -----------------------------------------------------------------------
    # Helper: fn_b7_set_ms_act(R1=band, R2=on_0_or_1)
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_set_ms_act")
    a.mov_l_imm(mod_ram_base, 14)
    a.movu_b_ind(14, 15, MOD_OFF_MEMSCOPE_ACT)
    a.cmp_imm(0, 1)
    a.bne_b("b7_sma_b")
    a.and_imm(0xFE, 15)
    a.cmp_imm(0, 2)
    a.beq_b("b7_sma_st")
    a.add_imm(1, 15)
    a.bra_b("b7_sma_st")
    a.label("b7_sma_b")
    a.and_imm(0xFD, 15)
    a.cmp_imm(0, 2)
    a.beq_b("b7_sma_st")
    a.add_imm(2, 15)
    a.label("b7_sma_st")
    a.mov_b_store(15, 14, MOD_OFF_MEMSCOPE_ACT)
    a.rts()

    # -----------------------------------------------------------------------
    # Helper: fn_b7_shift_scope_bars_wf(R1=band, R2=delta_signed, R3=bin_count)
    # delta > 0: new center was to the RIGHT -> shift bars & waterfall LEFT by delta (dir=0)
    # delta < 0: new center was to the LEFT  -> shift bars & waterfall RIGHT by -delta (dir=1)
    # Shifts both 0x00040118[band]+0x12 (RSSI bars) and 0x00FF9471 (40x123B waterfall via 0xFFEB5A8C)!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_shift_scope_bars_wf")
    a.pushm(6, 10)
    a.mov_l_reg(1, 6)                     # R6 = band
    a.mov_l_reg(2, 7)                     # R7 = delta (signed 32-bit)
    a.mov_l_reg(3, 8)                     # R8 = bin_count (31 or 41)
    a.cmp_imm(0, 7)
    a.beq_b("b7_ssbw_done_t")
    # Compute RSSI array base: 0x00040118 + band*0x4C + 0x12 -> R9
    a.mov_l_imm(VA_RAM_SCOPE_STRUCT + 0x12, 9)
    a.cmp_imm(0, 6)
    a.beq_b("b7_ssbw_base_ok")
    a.mov_l_imm(VA_RAM_SCOPE_STRUCT + SCOPE_STRUCT_STRIDE + 0x12, 9)
    a.label("b7_ssbw_base_ok")
    # Test sign of R7 (bit 31 -> if >= 0x80000000, negative!)
    a.mov_l_imm(0x7FFF, 14)
    a.cmp_reg(14, 7)                      # R7 > 0x7FFF (unsigned) => negative!
    a.bgtu_b("b7_ssbw_neg")
    # Positive delta (R7 = 1..40): shift bars LEFT: dst[i] = src[i + delta] for i = 0 .. N-1-delta
    a.cmp_reg(8, 7)
    a.bgeu_b("b7_ssbw_clear_all")
    a.mov_l_imm(0, 10)                    # i = 0
    a.label("b7_ssbw_l_loop")
    a.mov_l_reg(10, 14)
    a.add_reg(7, 14)                      # src = i + delta
    a.cmp_reg(8, 14)
    a.bgeu_b("b7_ssbw_l_zero")
    a.movu_b_indexed(14, 9, 15)
    a.bra_b("b7_ssbw_l_st")
    a.label("b7_ssbw_l_zero")
    a.mov_l_imm(0, 15)
    a.label("b7_ssbw_l_st")
    a.mov_l_reg(9, 1)
    a.add_reg(10, 1)
    a.mov_b_store(15, 1, 0)
    a.add_imm(1, 10)
    a.cmp_reg(8, 10)
    a.bltu_b("b7_ssbw_l_loop")
    # Call stock VA_SCOPE_WF_SHIFT(dir=0, shift=delta, start=0, end=bin_count)
    a.mov_l_imm(0, 1)
    a.mov_l_reg(7, 2)
    a.mov_l_imm(0, 3)
    a.mov_l_reg(8, 4)
    a.bsr_a(VA_SCOPE_WF_SHIFT)
    a.label("b7_ssbw_done_t")
    a.rtsd(0x14, 6, 10)

    a.label("b7_ssbw_neg")
    # Negative delta: abs_delta = 0 - R7 -> R7
    a.mov_l_imm(0, 14)
    a.sub_reg(7, 14)
    a.mov_l_reg(14, 7)
    a.cmp_reg(8, 7)
    a.bgeu_b("b7_ssbw_clear_all")
    # Shift bars RIGHT: for i = N-1 down to 0: dst[i] = (i >= abs_delta) ? src[i - abs_delta] : 0
    a.mov_l_reg(8, 10)
    a.sub_imm(1, 10)                      # i = N - 1
    a.label("b7_ssbw_r_loop")
    a.cmp_reg(7, 10)                      # i >= abs_delta?
    a.bltu_b("b7_ssbw_r_zero")
    a.mov_l_reg(10, 14)
    a.sub_reg(7, 14)
    a.movu_b_indexed(14, 9, 15)
    a.bra_b("b7_ssbw_r_st")
    a.label("b7_ssbw_r_zero")
    a.mov_l_imm(0, 15)
    a.label("b7_ssbw_r_st")
    a.mov_l_reg(9, 1)
    a.add_reg(10, 1)
    a.mov_b_store(15, 1, 0)
    a.cmp_imm(0, 10)
    a.beq_b("b7_ssbw_r_wf")
    a.sub_imm(1, 10)
    a.bra_b("b7_ssbw_r_loop")
    a.label("b7_ssbw_r_wf")
    # Call stock VA_SCOPE_WF_SHIFT(dir=1, shift=abs_delta, start=0, end=bin_count)
    a.mov_l_imm(1, 1)
    a.mov_l_reg(7, 2)
    a.mov_l_imm(0, 3)
    a.mov_l_reg(8, 4)
    a.bsr_a(VA_SCOPE_WF_SHIFT)
    a.rtsd(0x14, 6, 10)

    a.label("b7_ssbw_clear_all")
    a.mov_l_imm(0, 10)
    a.mov_l_imm(0, 15)
    a.label("b7_ssbw_clr_loop")
    a.mov_l_reg(9, 1)
    a.add_reg(10, 1)
    a.mov_b_store(15, 1, 0)
    a.add_imm(1, 10)
    a.cmp_imm(41, 10)
    a.bltu_b("b7_ssbw_clr_loop")
    a.bsr_a(VA_SCOPE_WF_CLEAR)
    a.rtsd(0x14, 6, 10)

    # -----------------------------------------------------------------------
    # Hook #39: fn_memscope_on_tune (hooks 0xFFEB6164: scope_on_tune_or_start(R1=band))
    # Builds centered 31/41-bin MR/DR Memory Scope table at MOD_MEMSCOPE_BASE,
    # shifts bars & shared waterfall on dial pan, and cleanly falls back to stock VFO Band Scope!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_memscope_on_tune")
    a.mov_l_imm(mod_ram_base, 14)
    a.movu_b_ind(14, 15, mod_off_safe_mode)
    a.cmp_imm(0, 15)
    a.bne_b("b7_mot_stock_fast")
    a.movu_b_ind(14, 15, MOD_OFF_CFG_MEMSCOPE)
    a.cmp_imm(0, 15)
    a.beq_b("b7_mot_clear_stock")
    # Save R6..R13 + 0x10 stack scratch; R6 = band (0 or 1)
    a.pushm(6, 13)
    a.add_simm8(-0x10, 0, 0)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 6)                     # R6 = band (0|1)
    a.bsr_a(va_get_band_opmode)           # 0=DR, 1=VFO, 2=MR, 3=CALL, 4=WX
    a.cmp_imm(2, 1)                       # MR?
    a.beq_b("b7_mot_is_mr")
    a.cmp_imm(0, 1)                       # DR?
    a.bne_b("b7_mot_not_mem")
    a.bra_a("b7_mot_is_dr")

    a.label("b7_mot_not_mem")
    a.mov_l_reg(6, 1)
    a.mov_l_imm(0, 2)
    a.bsr_a("fn_b7_set_ms_act")
    a.mov_l_reg(6, 1)
    a.add_simm8(0x10, 0, 0)
    a.popm(6, 13)
    a.bra_b("b7_mot_stock_fast")

    a.label("b7_mot_clear_stock")
    a.push_l(1)
    a.mov_l_imm(0, 2)
    a.bsr_a("fn_b7_set_ms_act")
    a.pop_l(1)
    a.label("b7_mot_stock_fast")
    a.pushm(6, 13)                        # stock prologue 0xFFEB6164
    a.add_simm8(-0x24, 0, 0)
    a.bra_a(VA_SCOPE_ON_TUNE_CONT)

    # --- MR Memory Scope table builder (opmode == 2) ---
    a.label("b7_mot_is_mr")
    a.mov_l_reg(6, 1)
    a.mov_l_imm(1, 2)
    a.bsr_a("fn_b7_set_ms_act")
    a.bsr_a(VA_SCOPE_IS_41)
    a.mov_l_imm(31, 7)                    # R7 = bin_count (31 or 41)
    a.mov_l_imm(15, 8)                    # R8 = center bin (15 or 20)
    a.cmp_imm(0, 1)
    a.beq_b("b7_mot_mr_bc_ok")
    a.mov_l_imm(41, 7)
    a.mov_l_imm(20, 8)
    a.label("b7_mot_mr_bc_ok")
    a.mov_l_reg(6, 1)
    a.bsr_a(va_get_band_mem_grp)
    a.mov_l_reg(1, 9)                     # R9 = cur_grp (0..99)
    a.mov_l_reg(6, 1)
    a.bsr_a(va_get_band_mem_ch)
    a.mov_l_reg(1, 10)                    # R10 = cur_ch (0..99)
    a.mov_l_reg(6, 1)
    a.bsr_a("fn_b7_ms_band_base")
    a.mov_l_reg(1, 11)                    # R11 = &MOD_MEMSCOPE_BASE[band][0]

    # Check if (cur_grp, cur_ch) existed in previous table -> compute dial-pan delta!
    # Store delta in 0x00[SP] (0x7FFF = full reset/new group, else signed delta)
    a.mov_l_imm(0x7FFF, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_MS_MODE_A)
    a.cmp_imm(0, 6)
    a.beq_b("b7_mot_pm_ok")
    a.movu_b_ind(14, 15, COORD_OFF_MS_MODE_B)
    a.label("b7_mot_pm_ok")
    a.cmp_imm(1, 15)                      # was already MR Memory Scope?
    a.bne_b("b7_mot_delta_done")
    a.mov_l_imm(0, 12)                    # search old bins 0..bin_count-1
    a.label("b7_mot_find_old")
    a.mov_l_reg(12, 14)
    a.shll_imm(2, 14)
    a.add_reg(11, 14)                     # &old_table[R12]
    a.movu_b_ind(14, 15, 0)               # old.grp
    a.cmp_reg(9, 15)
    a.bne_b("b7_mot_fo_next")
    a.movu_w_ind(14, 15, 2)               # old.ch_idx
    a.cmp_reg(10, 15)
    a.bne_b("b7_mot_fo_next")
    # Found at old bin R12! delta = R12 - center(R8)
    a.mov_l_reg(12, 14)
    a.sub_reg(8, 14)
    a.mov_l_store(14, 0, 0x00)
    a.bra_b("b7_mot_delta_done")
    a.label("b7_mot_fo_next")
    a.add_imm(1, 12)
    a.cmp_reg(7, 12)
    a.bltu_b("b7_mot_find_old")
    a.label("b7_mot_delta_done")

    # Fill all 41 slots with empty sentinel {0xFF, 0x80, 0xFFFF} first
    a.mov_l_imm(0, 12)
    a.mov_l_imm(0xFF80FFFF, 15)
    a.label("b7_mot_clr_tbl")
    a.mov_l_reg(12, 14)
    a.shll_imm(2, 14)
    a.add_reg(11, 14)
    a.mov_l_store(15, 14, 0)
    a.add_imm(1, 12)
    a.cmp_imm(41, 12)
    a.bltu_b("b7_mot_clr_tbl")

    # Populate center bin R8 with (cur_grp, cur_ch) — mark flags=0 if valid, 0x80 if hw-blocked/empty
    a.mov_l_reg(6, 1)
    a.mov_l_reg(9, 2)
    a.mov_l_reg(10, 3)
    a.bsr_a("fn_b7_mr_ch_ok")
    a.mov_l_imm(0x80, 15)
    a.cmp_imm(0, 1)
    a.beq_b("b7_mot_cf_ok")
    a.mov_l_imm(0, 15)
    a.label("b7_mot_cf_ok")
    a.mov_l_reg(8, 14)
    a.shll_imm(2, 14)
    a.add_reg(11, 14)
    a.mov_b_store(9, 14, 0)               # grp
    a.mov_b_store(15, 14, 1)              # flags
    a.mov_w_store(10, 14, 2)              # ch_idx

    # Walk LEFT from center-1 down to 0: scan ch = cur_ch - 1 down to 0 for valid MR channels
    a.mov_l_reg(8, 12)                    # R12 = bin cursor
    a.mov_l_reg(10, 13)                   # R13 = cand_ch
    a.label("b7_mot_left_loop")
    a.cmp_imm(0, 12)
    a.beq_b("b7_mot_right_start")
    a.cmp_imm(0, 13)
    a.beq_b("b7_mot_right_start")
    a.sub_imm(1, 13)
    a.mov_l_reg(6, 1)
    a.mov_l_reg(9, 2)
    a.mov_l_reg(13, 3)
    a.bsr_a("fn_b7_mr_ch_ok")
    a.cmp_imm(0, 1)
    a.beq_b("b7_mot_left_loop")
    a.sub_imm(1, 12)
    a.mov_l_reg(12, 14)
    a.shll_imm(2, 14)
    a.add_reg(11, 14)
    a.mov_b_store(9, 14, 0)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, 1)
    a.mov_w_store(13, 14, 2)
    a.bra_b("b7_mot_left_loop")

    # Walk RIGHT from center+1 up to bin_count-1: scan ch = cur_ch + 1 .. 99 for valid MR channels
    a.label("b7_mot_right_start")
    a.mov_l_reg(8, 12)
    a.add_imm(1, 12)                      # R12 = bin cursor (center + 1)
    a.mov_l_reg(10, 13)                   # R13 = cand_ch
    a.label("b7_mot_right_loop")
    a.cmp_reg(7, 12)
    a.bgeu_b("b7_mot_mr_commit")
    a.add_imm(1, 13)
    a.cmp_imm(100, 13)
    a.bgeu_b("b7_mot_mr_commit")
    a.mov_l_reg(6, 1)
    a.mov_l_reg(9, 2)
    a.mov_l_reg(13, 3)
    a.bsr_a("fn_b7_mr_ch_ok")
    a.cmp_imm(0, 1)
    a.beq_b("b7_mot_right_loop")
    a.mov_l_reg(12, 14)
    a.shll_imm(2, 14)
    a.add_reg(11, 14)
    a.mov_b_store(9, 14, 0)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, 1)
    a.mov_w_store(13, 14, 2)
    a.add_imm(1, 12)
    a.bra_b("b7_mot_right_loop")

    # Commit MR Memory Scope state, pan bars/waterfall, update stock scope struct cursor/freq!
    a.label("b7_mot_mr_commit")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_imm(1, 15)                    # mode 1 = MR Memory Scope
    a.cmp_imm(0, 6)
    a.bne_b("b7_mot_save_b")
    a.mov_b_store(15, 14, COORD_OFF_MS_MODE_A)
    a.mov_b_store(9, 14, COORD_OFF_MS_PREV_GRP_A)
    a.mov_w_store(10, 14, COORD_OFF_MS_PREV_CH_A)
    a.bra_b("b7_mot_do_pan")
    a.label("b7_mot_save_b")
    a.mov_b_store(15, 14, COORD_OFF_MS_MODE_B)
    a.mov_b_store(9, 14, COORD_OFF_MS_PREV_GRP_B)
    a.mov_w_store(10, 14, COORD_OFF_MS_PREV_CH_B)

    a.label("b7_mot_do_pan")
    a.mov_l_ind(0, 2, 0x00)               # R2 = saved delta
    a.mov_l_reg(6, 1)                     # R1 = band
    a.mov_l_reg(7, 3)                     # R3 = bin_count
    a.bsr_a("fn_b7_shift_scope_bars_wf")
    # Update stock scope struct 0x00040118 + band*0x4C (+0x01=center, +0x04=freq, +0x0C=freq)
    a.mov_l_reg(6, 1)
    a.bsr_a(va_get_band_freq)
    a.mov_l_imm(VA_RAM_SCOPE_STRUCT, 14)
    a.cmp_imm(0, 6)
    a.beq_b("b7_mot_st_ok")
    a.mov_l_imm(VA_RAM_SCOPE_STRUCT + SCOPE_STRUCT_STRIDE, 14)
    a.label("b7_mot_st_ok")
    a.mov_b_store(8, 14, 0x01)            # cursor bin = center
    a.mov_l_store(1, 14, 0x04)            # base freq
    a.mov_l_store(1, 14, 0x0C)            # tuned freq
    a.add_simm8(0x10, 0, 0)
    a.rtsd(0x20, 6, 13)

    # --- DR Memory Scope table builder (opmode == 0) ---
    a.label("b7_mot_is_dr")
    a.mov_l_reg(6, 1)
    a.mov_l_imm(1, 2)
    a.bsr_a("fn_b7_set_ms_act")
    a.bsr_a(VA_SCOPE_IS_41)
    a.mov_l_imm(31, 7)
    a.mov_l_imm(15, 8)
    a.cmp_imm(0, 1)
    a.beq_b("b7_mot_dr_bc")
    a.mov_l_imm(41, 7)
    a.mov_l_imm(20, 8)
    a.label("b7_mot_dr_bc")
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_GET_ACTIVE_DR_IDX)
    a.mov_l_reg(1, 10)                    # R10 = active_dr_idx
    a.bsr_a(VA_GET_DR_COUNT)
    a.mov_l_reg(1, 9)                     # R9 = total dr_count
    a.mov_l_reg(6, 1)
    a.bsr_a("fn_b7_ms_band_base")
    a.mov_l_reg(1, 11)                    # R11 = &MOD_MEMSCOPE_BASE[band][0]
    a.mov_l_reg(6, 1)
    a.bsr_a("fn_b7_ms_dr_base")
    a.mov_l_reg(1, 12)                    # R12 = &MOD_MEMSCOPE_DR_FREQ_BASE[band][0]
    # Compute delta vs previous DR center if already in DR mode
    a.mov_l_imm(0x7FFF, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_MS_MODE_A)
    a.movu_w_ind(14, 4, COORD_OFF_MS_PREV_CH_A)
    a.cmp_imm(0, 6)
    a.beq_b("b7_mot_dr_pm")
    a.movu_b_ind(14, 15, COORD_OFF_MS_MODE_B)
    a.movu_w_ind(14, 4, COORD_OFF_MS_PREV_CH_B)
    a.label("b7_mot_dr_pm")
    a.cmp_imm(2, 15)                      # was already DR Memory Scope?
    a.bne_b("b7_mot_dr_fill")
    a.mov_l_reg(10, 14)
    a.sub_reg(4, 14)                      # delta = new_dr_idx - old_dr_idx
    a.mov_l_store(14, 0, 0x00)
    a.label("b7_mot_dr_fill")
    # Clear 41 entries to empty & cache center active DR repeater frequency honestly!
    a.mov_l_imm(0, 13)
    a.mov_l_imm(0xFF80FFFF, 15)
    a.label("b7_mot_dr_clr")
    a.mov_l_reg(13, 14)
    a.shll_imm(2, 14)
    a.add_reg(11, 14)
    a.mov_l_store(15, 14, 0)
    a.add_imm(1, 13)
    a.cmp_imm(41, 13)
    a.bltu_b("b7_mot_dr_clr")
    # Populate center bin R8 with active DR repeater (flags=0x01 if freq valid, else 0x81)
    a.mov_l_reg(6, 1)
    a.bsr_a(va_get_band_freq)
    a.mov_l_reg(1, 5)                     # R5 = active DR freq_hz
    a.mov_l_reg(8, 14)
    a.shll_imm(2, 14)
    a.add_reg(12, 14)
    a.mov_l_store(5, 14, 0)               # cache DR freq at [center]
    a.mov_l_reg(8, 14)
    a.shll_imm(2, 14)
    a.add_reg(11, 14)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, 0)              # grp = 0
    a.mov_l_imm(0x01, 15)                 # flags = DR valid
    a.cmp_imm(0, 5)
    a.bne_b("b7_mot_dr_cf")
    a.mov_l_imm(0x81, 15)                 # DR empty/invalid
    a.label("b7_mot_dr_cf")
    a.mov_b_store(15, 14, 1)
    a.mov_w_store(10, 14, 2)              # ch_idx = active_dr_idx
    # Store mode=2 (DR) & prev_ch=active_dr_idx, then pan & update scope struct!
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_imm(2, 15)
    a.cmp_imm(0, 6)
    a.bne_b("b7_mot_dr_sb")
    a.mov_b_store(15, 14, COORD_OFF_MS_MODE_A)
    a.mov_w_store(10, 14, COORD_OFF_MS_PREV_CH_A)
    a.bra_a("b7_mot_do_pan")
    a.label("b7_mot_dr_sb")
    a.mov_b_store(15, 14, COORD_OFF_MS_MODE_B)
    a.mov_w_store(10, 14, COORD_OFF_MS_PREV_CH_B)
    a.bra_a("b7_mot_do_pan")

    # -----------------------------------------------------------------------
    # Hook #40: fn_memscope_get_freq (hooks 0xFFEB5BFF: get_sweep_freq(R1=band))
    # Returns exact MR/DR channel frequency for current sweep bin when Memory Scope is active!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_memscope_get_freq")
    a.mov_l_imm(mod_ram_base, 14)
    a.movu_b_ind(14, 15, mod_off_safe_mode)
    a.cmp_imm(0, 15)
    a.bne_b("b7_mgf_stock")
    a.movu_b_ind(14, 15, MOD_OFF_MEMSCOPE_ACT)
    a.cmp_imm(0, 1)
    a.bne_b("b7_mgf_chk_b")
    a.and_imm(1, 15)
    a.bra_b("b7_mgf_chk_act")
    a.label("b7_mgf_chk_b")
    a.and_imm(2, 15)
    a.label("b7_mgf_chk_act")
    a.cmp_imm(0, 15)
    a.beq_b("b7_mgf_stock")
    # Memory Scope active on band R1: read cur_bin from 0x00040118 + band*0x4C + 0x02
    a.mov_l_imm(VA_RAM_SCOPE_STRUCT, 14)
    a.cmp_imm(0, 1)
    a.beq_b("b7_mgf_sb_ok")
    a.mov_l_imm(VA_RAM_SCOPE_STRUCT + SCOPE_STRUCT_STRIDE, 14)
    a.label("b7_mgf_sb_ok")
    a.movu_b_ind(14, 2, 0x02)             # R2 = cur_bin (0..40)
    a.cmp_imm(41, 2)
    a.bgeu_b("b7_mgf_ret0")
    a.mov_l_imm(MOD_MEMSCOPE_BASE, 14)
    a.cmp_imm(0, 1)
    a.beq_b("b7_mgf_tb_ok")
    a.mov_l_imm(MOD_MEMSCOPE_BASE + MOD_MEMSCOPE_BAND_STRIDE, 14)
    a.label("b7_mgf_tb_ok")
    a.shll_imm(2, 2)
    a.add_reg(2, 14)                      # R14 = &entry[cur_bin]
    a.movu_w_ind(14, 3, 2)                # R3 = ch_idx
    a.mov_l_imm(0xFFFF, 15)
    a.cmp_reg(15, 3)
    a.beq_b("b7_mgf_ret0")
    a.movu_b_ind(14, 4, 1)                # R4 = flags
    a.and_imm(0x80, 4)
    a.cmp_imm(0, 4)
    a.bne_b("b7_mgf_ret0")
    a.movu_b_ind(14, 4, 1)
    a.and_imm(0x01, 4)                    # DR mode?
    a.bne_b("b7_mgf_dr")
    # MR mode -> tail call VA_GET_MR_FREQ(R1=grp, R2=ch_idx)!
    a.movu_b_ind(14, 1, 0)                # R1 = grp
    a.mov_l_reg(3, 2)                     # R2 = ch_idx
    a.bra_a(VA_GET_MR_FREQ)
    a.label("b7_mgf_dr")
    a.mov_l_imm(MOD_MEMSCOPE_DR_FREQ_BASE, 14)
    a.cmp_imm(0, 1)
    a.beq_b("b7_mgf_dr_ok")
    a.mov_l_imm(MOD_MEMSCOPE_DR_FREQ_BASE + MOD_MEMSCOPE_BAND_STRIDE, 14)
    a.label("b7_mgf_dr_ok")
    a.add_reg(2, 14)
    a.mov_l_ind(14, 1, 0)                 # cached DR freq_hz
    a.rts()
    a.label("b7_mgf_ret0")
    a.mov_l_imm(0, 1)
    a.rts()
    a.label("b7_mgf_stock")
    a.pushm(6, 8)                         # stock prologue 0xFFEB5BFF
    a.add_simm8(-0x10, 0, 0)
    a.bra_a(VA_SCOPE_GET_FREQ_CONT)

    # -----------------------------------------------------------------------
    # Hook #41: fn_memscope_bin_valid (hooks 0xFFEB5FAB: is_sweep_bin_valid(R1=band))
    # Returns 0 immediately for empty (0xFFFF) or hardware-excluded (flags&0x80) bins!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_memscope_bin_valid")
    a.mov_l_imm(mod_ram_base, 14)
    a.movu_b_ind(14, 15, mod_off_safe_mode)
    a.cmp_imm(0, 15)
    a.bne_b("b7_mbv_stock")
    a.movu_b_ind(14, 15, MOD_OFF_MEMSCOPE_ACT)
    a.cmp_imm(0, 1)
    a.bne_b("b7_mbv_chk_b")
    a.and_imm(1, 15)
    a.bra_b("b7_mbv_chk_act")
    a.label("b7_mbv_chk_b")
    a.and_imm(2, 15)
    a.label("b7_mbv_chk_act")
    a.cmp_imm(0, 15)
    a.beq_b("b7_mbv_stock")
    a.mov_l_imm(VA_RAM_SCOPE_STRUCT, 14)
    a.cmp_imm(0, 1)
    a.beq_b("b7_mbv_sb_ok")
    a.mov_l_imm(VA_RAM_SCOPE_STRUCT + SCOPE_STRUCT_STRIDE, 14)
    a.label("b7_mbv_sb_ok")
    a.movu_b_ind(14, 2, 0x02)             # cur_bin
    a.cmp_imm(41, 2)
    a.bgeu_b("b7_mbv_invalid")
    a.mov_l_imm(MOD_MEMSCOPE_BASE, 14)
    a.cmp_imm(0, 1)
    a.beq_b("b7_mbv_tb_ok")
    a.mov_l_imm(MOD_MEMSCOPE_BASE + MOD_MEMSCOPE_BAND_STRIDE, 14)
    a.label("b7_mbv_tb_ok")
    a.shll_imm(2, 2)
    a.add_reg(2, 14)
    a.movu_w_ind(14, 3, 2)
    a.mov_l_imm(0xFFFF, 15)
    a.cmp_reg(15, 3)
    a.beq_b("b7_mbv_invalid")
    a.movu_b_ind(14, 3, 1)
    a.and_imm(0x80, 3)
    a.cmp_imm(0, 3)
    a.beq_b("b7_mbv_stock")               # valid entry -> run stock freq_in_band_check too!
    a.label("b7_mbv_invalid")
    a.mov_l_imm(0, 1)
    a.rts()
    a.label("b7_mbv_stock")
    a.push_l(6)                           # stock prologue 0xFFEB5FAB
    a.mov_l_reg(1, 6)
    a.bra_a(VA_SCOPE_BIN_VALID_CONT)

    # -----------------------------------------------------------------------
    # Hook #42: fn_memscope_get_mod (hooks 0xFFEFC84C: get_sweep_mod_mode(R1=band))
    # Returns per-bin MR modulation mode during active Memory Scope sweep!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_memscope_get_mod")
    a.mov_l_imm(mod_ram_base, 14)
    a.movu_b_ind(14, 15, mod_off_safe_mode)
    a.cmp_imm(0, 15)
    a.bne_b("b7_mgm_stock")
    a.movu_b_ind(14, 15, MOD_OFF_MEMSCOPE_ACT)
    a.cmp_imm(0, 1)
    a.bne_b("b7_mgm_chk_b")
    a.and_imm(1, 15)
    a.bra_b("b7_mgm_chk_act")
    a.label("b7_mgm_chk_b")
    a.and_imm(2, 15)
    a.label("b7_mgm_chk_act")
    a.cmp_imm(0, 15)
    a.beq_b("b7_mgm_stock")
    # Only override modulation mode while actually sweeping (VA_SCOPE_SWEEP_MODE(band) != 0)!
    a.push_l(6)
    a.mov_l_reg(1, 6)
    a.bsr_a(va_scope_sweep_mode)
    a.cmp_imm(0, 1)
    a.beq_b("b7_mgm_pop_stock")
    a.mov_l_imm(VA_RAM_SCOPE_STRUCT, 14)
    a.cmp_imm(0, 6)
    a.beq_b("b7_mgm_sb_ok")
    a.mov_l_imm(VA_RAM_SCOPE_STRUCT + SCOPE_STRUCT_STRIDE, 14)
    a.label("b7_mgm_sb_ok")
    a.movu_b_ind(14, 2, 0x02)
    a.cmp_imm(41, 2)
    a.bgeu_b("b7_mgm_pop_stock")
    a.mov_l_imm(MOD_MEMSCOPE_BASE, 14)
    a.cmp_imm(0, 6)
    a.beq_b("b7_mgm_tb_ok")
    a.mov_l_imm(MOD_MEMSCOPE_BASE + MOD_MEMSCOPE_BAND_STRIDE, 14)
    a.label("b7_mgm_tb_ok")
    a.shll_imm(2, 2)
    a.add_reg(2, 14)
    a.movu_w_ind(14, 3, 2)
    a.mov_l_imm(0xFFFF, 15)
    a.cmp_reg(15, 3)
    a.beq_b("b7_mgm_pop_stock")
    a.movu_b_ind(14, 4, 1)
    a.and_imm(0x81, 4)                    # skip invalid (0x80) or DR (0x01)
    a.cmp_imm(0, 4)
    a.bne_b("b7_mgm_pop_stock")
    a.movu_b_ind(14, 1, 0)                # grp
    a.mov_l_reg(3, 2)                     # ch_idx
    a.pop_l(6)
    a.bra_a(VA_GET_MR_MODE)
    a.label("b7_mgm_pop_stock")
    a.mov_l_reg(6, 1)
    a.pop_l(6)
    a.label("b7_mgm_stock")
    a.mov_l_reg(1, 14)                    # stock prologue 0xFFEFC84C
    a.mov_l_imm(0x0003F1F0, 15)
    a.bra_a(VA_SCOPE_GET_MOD_CONT)

    # -----------------------------------------------------------------------
    # Helper: fn_scope_edge_memlabel(R1=side 0=left|1=right, R9=7-byte ASCII buf)
    # Replaces MHz span edge labels with "MGG-CC " / "DR 001 " / "  ---  " in Memory Scope!
    # Preserves R6..R13 cleanly!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_scope_edge_memlabel")
    a.pushm(6, 8)
    a.mov_l_reg(1, 6)                     # R6 = side (0=left, 1=right)
    a.bsr_a(va_get_active_band)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 7)                     # R7 = active_band
    a.mov_l_imm(mod_ram_base, 14)
    a.movu_b_ind(14, 15, MOD_OFF_MEMSCOPE_ACT)
    a.cmp_imm(0, 7)
    a.bne_b("b7_eml_chk_b")
    a.and_imm(1, 15)
    a.bra_b("b7_eml_chk_act")
    a.label("b7_eml_chk_b")
    a.and_imm(2, 15)
    a.label("b7_eml_chk_act")
    a.cmp_imm(0, 15)
    a.beq_b("b7_eml_done")                # VFO Band Scope -> leave stock MHz edge label untouched!
    # Determine edge bin: 0 (left) or 30/40 (right)
    a.mov_l_imm(0, 8)
    a.cmp_imm(0, 6)
    a.beq_b("b7_eml_bin_ok")
    a.bsr_a(VA_SCOPE_IS_41)
    a.mov_l_imm(30, 8)
    a.cmp_imm(0, 1)
    a.beq_b("b7_eml_bin_ok")
    a.mov_l_imm(40, 8)
    a.label("b7_eml_bin_ok")
    a.mov_l_reg(7, 1)
    a.bsr_a("fn_b7_ms_band_base")
    a.shll_imm(2, 8)
    a.add_reg(8, 1)                       # R1 = &entry[edge_bin]
    a.movu_w_ind(1, 3, 2)                 # R3 = ch_idx
    a.mov_l_imm(0xFFFF, 15)
    a.cmp_reg(15, 3)
    a.bne_b("b7_eml_valid")
    # Empty outer bin -> "  ---  " (7 bytes)
    for ci, ch in enumerate(b"  ---  "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 9, ci)
    a.label("b7_eml_done")
    a.rtsd(0x0C, 6, 8)

    a.label("b7_eml_valid")
    a.movu_b_ind(1, 4, 1)                 # flags
    a.and_imm(1, 4)
    a.bne_b("b7_eml_dr")
    # MR channel -> "MGG-CC " (7 bytes)
    a.movu_b_ind(1, 2, 0)                 # R2 = grp (0..99)
    a.mov_l_imm(ord("M"), 14)
    a.mov_b_store(14, 9, 0)
    a.mov_l_reg(2, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 2)
    a.add_simm8(0x30, 14, 14)
    a.add_simm8(0x30, 2, 2)
    a.mov_b_store(14, 9, 1)
    a.mov_b_store(2, 9, 2)
    a.mov_l_imm(ord("-"), 14)
    a.mov_b_store(14, 9, 3)
    a.mov_l_reg(3, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 3)
    a.add_simm8(0x30, 14, 14)
    a.add_simm8(0x30, 3, 3)
    a.mov_b_store(14, 9, 4)
    a.mov_b_store(3, 9, 5)
    a.mov_l_imm(ord(" "), 14)
    a.mov_b_store(14, 9, 6)
    a.rtsd(0x0C, 6, 8)

    a.label("b7_eml_dr")
    # DR repeater -> "DR 000 " (7 bytes, 3-digit index 0..999)
    for ci, ch in enumerate(b"DR 000 "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 9, ci)
    a.cmp_imm(999, 3)
    a.bleu_b("b7_eml_dr_c")
    a.mov_l_imm(999, 3)
    a.label("b7_eml_dr_c")
    a.mov_l_reg(3, 14)
    a.divu_imm(100, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(100, 15)
    a.sub_reg(15, 3)
    a.add_simm8(0x30, 14, 14)
    a.mov_b_store(14, 9, 3)
    a.mov_l_reg(3, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 3)
    a.add_simm8(0x30, 14, 14)
    a.add_simm8(0x30, 3, 3)
    a.mov_b_store(14, 9, 4)
    a.mov_b_store(3, 9, 5)
    a.rtsd(0x0C, 6, 8)


def emit_beta7_productivity_pages(
    a,
    *,
    mod_ram_base: int,
    mod_off_stub_open: int,
    mod_off_sub_page: int,
    mod_off_opt_sel: int,
    mod_off_qm_launch: int,
    mod_off_direct_app: int,
    mod_off_scan_hold: int,
    mod_off_scan_tick: int,
    va_ram_theme_bank: int,
    va_ram_lang: int,
    va_draw_text: int,
    va_dirty_rect_mark: int,
    va_draw_mm_epilogue: int,
    va_req_redraw: int,
    va_get_active_band: int,
    va_get_band_freq: int,
    va_get_band_opmode: int,
    va_get_band_mem_grp: int,
    va_get_band_mem_ch: int,
    va_switch_opmode: int,
    va_is_squelch_open: int,
    va_set_mr_scan_type: int,
    list_meta_va: int,
    b7_meta_va: int,
    rect_full_va: int,
) -> None:
    """Emit P1 Beta 7 Productivity Screens & Actions:
    - SC-03 Smart Scan Quick Groups & Temp Avoid Cancel
    - UX-05 Channel Browser Pro (sub_page 10)
    - UX-06 Frequency Editor (sub_page 11)
    - UX-07 Tone & Squelch Panel (sub_page 12)
    - SC-05 Instant Replay Lite (#32)
    """

    # -----------------------------------------------------------------------
    # SC-03 Helper: fn_b7_smart_grp_cycle(R1=band)
    # Cycles COORD_OFF_SMART_GRP 0(All)->1(Lnk1:G00-03)->2(Lnk2:G04-07)->3(Lnk3:G08-11)->4(Fav)->0
    # and configures stock MR scan type cleanly (4 + base_grp for Links, 0=ALL for All/Fav)!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_smart_grp_cycle")
    a.push_l(6)
    a.mov_l_reg(1, 6)                     # R6 = band
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 2, COORD_OFF_SMART_GRP)
    a.add_imm(1, 2)
    a.cmp_imm(5, 2)
    a.bltu_b("b7_sgc_ok")
    a.mov_l_imm(0, 2)
    a.label("b7_sgc_ok")
    a.mov_b_store(2, 14, COORD_OFF_SMART_GRP)
    # Map preset -> stock MR scan type: 0->0(ALL), 1->4(G00), 2->8(G04), 3->12(G08), 4->2(SEL/Fav)
    a.mov_l_imm(0, 1)
    a.cmp_imm(0, 2)
    a.beq_b("b7_sgc_apply")
    a.mov_l_imm(4, 1)
    a.cmp_imm(1, 2)
    a.beq_b("b7_sgc_apply")
    a.mov_l_imm(8, 1)
    a.cmp_imm(2, 2)
    a.beq_b("b7_sgc_apply")
    a.mov_l_imm(12, 1)
    a.cmp_imm(3, 2)
    a.beq_b("b7_sgc_apply")
    a.mov_l_imm(2, 1)                     # 2 = SEL (favorites/selected)
    a.label("b7_sgc_apply")
    a.mov_l_reg(6, 2)
    a.bsr_a(va_set_mr_scan_type)
    a.rtsd(4, 6, 6)

    # -----------------------------------------------------------------------
    # SC-03 Helper: fn_b7_temp_avoid_cancel(R1=band)
    # Cancels active Temp Skips via real stock VA_TEMP_SKIP_CANCEL (0xFFE72333) & clears counter!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_temp_avoid_cancel")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, COORD_OFF_TEMP_AVOID)
    a.mov_w_store(15, 14, COORD_OFF_AVOID_TICK)
    a.bra_a(VA_TEMP_SKIP_CANCEL)

    # -----------------------------------------------------------------------
    # SC-05 / #32: fn_b7_instant_replay() -> R1 = 0 if launched stock player 0x14, nonzero if blocked
    # Guards against: active recording (0xFFEAA2EC) & no SD / empty recordings (0xFFEAA170)!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_instant_replay")
    a.push_l(6)
    a.add_simm8(-4, 0, 0)                 # 4 B status scratch on SP
    a.bsr_a(VA_IS_QSO_RECORDING)
    a.cmp_imm(0, 1)
    a.beq_b("b7_ir_not_rec")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_imm(2, 15)                    # 2 = Recording Active!
    a.mov_b_store(15, 14, COORD_OFF_REPLAY_ST)
    a.mov_l_imm(2, 1)
    a.add_simm8(4, 0, 0)
    a.rtsd(4, 6, 6)
    a.label("b7_ir_not_rec")
    a.mov_l_reg(0, 1)                     # &status on SP
    a.bsr_a(VA_VOICE_PLAY_CHECK)          # 0 == SD present & recordings available!
    a.cmp_imm(0, 1)
    a.beq_b("b7_ir_launch")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_imm(1, 15)                    # 1 = No SD / No recordings!
    a.mov_b_store(15, 14, COORD_OFF_REPLAY_ST)
    a.mov_l_imm(1, 1)
    a.add_simm8(4, 0, 0)
    a.rtsd(4, 6, 6)
    a.label("b7_ir_launch")
    # Ready -> clear overlay state cleanly & invoke stock Voice Player (screen 0x14)!
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, COORD_OFF_REPLAY_ST)
    a.mov_l_imm(mod_ram_base, 14)
    a.mov_b_store(15, 14, mod_off_stub_open)
    a.mov_b_store(15, 14, mod_off_sub_page)
    a.mov_b_store(15, 14, mod_off_qm_launch)
    a.mov_b_store(15, 14, mod_off_direct_app)
    a.bsr_a(VA_VOICE_PLAY_ENTER)
    a.mov_l_imm(0, 1)
    a.add_simm8(4, 0, 0)
    a.rtsd(4, 6, 6)

    # -----------------------------------------------------------------------
    # UX-05 Channel Browser Pro (sub_page == 10): Open, Navigate, Tune & Draw
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_cb_open")
    a.push_l(6)
    a.bsr_a(va_get_active_band)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 6)
    a.bsr_a(va_get_band_mem_grp)
    a.cmp_imm(100, 1)
    a.bltu_b("b7_cbo_gok")
    a.mov_l_imm(0, 1)
    a.label("b7_cbo_gok")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_b_store(1, 14, COORD_OFF_CB_GRP)
    a.mov_l_reg(6, 1)
    a.bsr_a(va_get_band_mem_ch)
    a.cmp_imm(100, 1)
    a.bltu_b("b7_cbo_cok")
    a.mov_l_imm(0, 1)
    a.label("b7_cbo_cok")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_w_store(1, 14, COORD_OFF_CB_SEL)
    # Clamp cb_top <= cb_sel and cb_sel <= cb_top + 4
    a.mov_l_imm(0, 2)
    a.cmp_imm(4, 1)
    a.bleu_b("b7_cbo_tok")
    a.mov_l_reg(1, 2)
    a.sub_imm(4, 2)
    a.label("b7_cbo_tok")
    a.mov_w_store(2, 14, COORD_OFF_CB_TOP)
    a.mov_l_imm(mod_ram_base, 14)
    a.mov_l_imm(SUB_PAGE_CHANNEL_BROWSER, 15)
    a.mov_b_store(15, 14, mod_off_sub_page)
    a.rtsd(4, 6, 6)

    # fn_b7_cb_nav(R1=dir: 0=DOWN, 1=UP, 2=LEFT prev group, 3=RIGHT next group)
    a.align(4)
    a.label("fn_b7_cb_nav")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.cmp_imm(2, 1)
    a.bltu_b("b7_cbn_ud")
    # LEFT(2): cycle filter 0(ALL)->1(FAV)->2(REC)->0; RIGHT(3): next MR group (0..99)
    a.cmp_imm(2, 1)
    a.bne_b("b7_cbn_grp")
    a.movu_b_ind(14, 2, COORD_OFF_CB_FILTER)
    a.add_imm(1, 2)
    a.cmp_imm(3, 2)
    a.bltu_b("b7_cbn_fst")
    a.mov_l_imm(0, 2)
    a.label("b7_cbn_fst")
    a.mov_b_store(2, 14, COORD_OFF_CB_FILTER)
    a.rts()
    a.label("b7_cbn_grp")
    a.movu_b_ind(14, 2, COORD_OFF_CB_GRP)
    a.add_imm(1, 2)
    a.cmp_imm(26, 2)                      # groups 00..25 (standard ID-52 MR banks)
    a.bltu_b("b7_cbn_gst")
    a.mov_l_imm(0, 2)
    a.label("b7_cbn_gst")
    a.mov_b_store(2, 14, COORD_OFF_CB_GRP)
    a.mov_l_imm(0, 2)
    a.mov_w_store(2, 14, COORD_OFF_CB_SEL)
    a.mov_w_store(2, 14, COORD_OFF_CB_TOP)
    a.rts()
    a.label("b7_cbn_ud")
    a.movu_w_ind(14, 2, COORD_OFF_CB_SEL)
    a.cmp_imm(0, 1)                       # DOWN (+1)
    a.bne_b("b7_cbn_up")
    a.add_imm(1, 2)
    a.cmp_imm(100, 2)
    a.bltu_b("b7_cbn_clamp")
    a.mov_l_imm(0, 2)
    a.bra_b("b7_cbn_clamp")
    a.label("b7_cbn_up")
    a.cmp_imm(0, 2)
    a.bne_b("b7_cbn_dec")
    a.mov_l_imm(100, 2)
    a.label("b7_cbn_dec")
    a.sub_imm(1, 2)
    a.label("b7_cbn_clamp")
    a.mov_w_store(2, 14, COORD_OFF_CB_SEL)
    a.movu_w_ind(14, 3, COORD_OFF_CB_TOP)
    a.cmp_reg(3, 2)
    a.bgeu_b("b7_cbn_chi")
    a.mov_l_reg(2, 3)
    a.bra_b("b7_cbn_tst")
    a.label("b7_cbn_chi")
    a.add_simm8(4, 3, 4)
    a.cmp_reg(4, 2)
    a.bleu_b("b7_cbn_tst")
    a.mov_l_reg(2, 3)
    a.sub_imm(4, 3)
    a.label("b7_cbn_tst")
    a.mov_w_store(3, 14, COORD_OFF_CB_TOP)
    a.rts()

    # fn_b7_cb_ent(): Tunes active band directly to selected non-empty MR channel via stock setters!
    # Returns R1=1 if tuned, 0 if selected channel slot is empty (safe no-op)!
    a.align(4)
    a.label("fn_b7_cb_ent")
    a.pushm(6, 8)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 6, COORD_OFF_CB_GRP)   # R6 = grp
    a.movu_w_ind(14, 7, COORD_OFF_CB_SEL)   # R7 = ch_idx
    a.mov_l_reg(6, 1)
    a.mov_l_reg(7, 2)
    a.bsr_a(VA_GET_MR_FREQ)
    a.cmp_imm(0, 1)
    a.beq_b("b7_cbe_empty")               # refuse to tune empty MR slot!
    a.bsr_a(va_get_active_band)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 8)                     # R8 = active_band
    a.bsr_a(va_get_band_opmode)
    a.cmp_imm(2, 1)                       # already MR?
    a.beq_b("b7_cbe_is_mr")
    a.mov_l_imm(1, 1)                     # 1 = MR mode
    a.mov_l_imm(0, 2)
    a.bsr_a(va_switch_opmode)
    a.label("b7_cbe_is_mr")
    a.mov_l_reg(6, 1)                     # R1 = grp
    a.mov_l_reg(8, 2)                     # R2 = band
    a.mov_l_imm(0, 3)                     # R3 = 0 (exact stock 0xFFE6E5D7 call!)
    a.bsr_a(VA_SET_MR_GRP)
    a.mov_l_reg(7, 1)                     # R1 = ch_idx
    a.mov_l_reg(8, 2)                     # R2 = band
    a.bsr_a(VA_SET_MR_CH)
    a.mov_l_reg(8, 1)
    a.bsr_a(VA_APPLY_MR_TUNE)             # commits channel + refreshes RF & Memory Scope!
    a.mov_l_imm(1, 1)
    a.rtsd(0x0C, 6, 8)
    a.label("b7_cbe_empty")
    a.mov_l_imm(0, 1)
    a.rtsd(0x0C, 6, 8)

    # fn_draw_channel_browser(): Procedural 5-row MR Channel Browser Pro (sub_page == 10)
    a.align(4)
    a.label("fn_draw_channel_browser")
    a.mov_l_imm(b7_meta_va, 11)
    a.mov_l_imm(va_ram_theme_bank, 14)
    a.movu_b_ind(14, 9)
    a.and_imm(1, 9)                       # R9 = theme
    a.mov_l_imm(va_ram_lang, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)                      # R10 = lang
    # Clear screen
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(280, 4)
    a.mov_l_imm(RGB565_LIST_BG_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b7_dcb_bg")
    a.mov_l_imm(RGB565_LIST_BG_NIGHT, 5)
    a.label("b7_dcb_bg")
    a.bsr_a("fn_fill_fb_rect")
    # Header bar (Y=0..35)
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(35, 4)
    a.mov_l_imm(RGB565_LIST_HDR_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b7_dcb_hdr")
    a.mov_l_imm(RGB565_LIST_HDR_NIGHT, 5)
    a.label("b7_dcb_hdr")
    a.bsr_a("fn_fill_fb_rect")
    # Header title: b7_hdr_strs[0/1] ("Channel Browser" / "Каналы MR")
    a.mov_l_reg(10, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x00)             # b7_hdr_strs_va
    a.add_reg(14, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x28)              # rect_hdr_title_va
    a.bsr_a("fn_draw_str_entry")
    # Header right badge: "G00 ALL" (7 chars)
    a.add_simm8(-0x1C, 0, 0)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 6, COORD_OFF_CB_GRP)
    a.movu_b_ind(14, 7, COORD_OFF_CB_FILTER)
    for ci, ch in enumerate(b"G00 ALL"):
        a.mov_l_imm(ch, 15)
        a.mov_b_store(15, 0, 0x10 + ci)
    a.mov_l_reg(6, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.mov_l_reg(6, 1)
    a.sub_reg(15, 1)
    a.add_simm8(0x30, 14, 14)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(14, 0, 0x11)
    a.mov_b_store(1, 0, 0x12)
    a.cmp_imm(1, 7)
    a.bne_b("b7_dcb_f2")
    for ci, ch in enumerate(b"FAV"):
        a.mov_l_imm(ch, 15)
        a.mov_b_store(15, 0, 0x14 + ci)
    a.bra_b("b7_dcb_fdrw")
    a.label("b7_dcb_f2")
    a.cmp_imm(2, 7)
    a.bne_b("b7_dcb_fdrw")
    for ci, ch in enumerate(b"REC"):
        a.mov_l_imm(ch, 15)
        a.mov_b_store(15, 0, 0x14 + ci)
    a.label("b7_dcb_fdrw")
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(7, 2)
    a.mov_l_imm(2, 3)
    a.mov_l_imm(0, 4)
    a.mov_l_imm(12, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 14, 0x2C)             # rect_hdr_cnt_va
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(va_draw_text)
    a.add_simm8(0x1C, 0, 0)

    # Draw 5 visible MR channel rows (Y = 42 + row * 40, height 38)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_w_ind(14, 7, COORD_OFF_CB_TOP)   # R7 = cb_top
    a.mov_l_imm(0, 8)                       # R8 = row 0..4
    a.label("b7_dcb_loop")
    a.mov_l_reg(7, 12)
    a.add_reg(8, 12)                        # R12 = ch_idx = cb_top + row
    a.mov_l_reg(8, 13)
    a.mul_imm(40, 13)
    a.add_simm8(42, 13, 13)                 # R13 = ry
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_w_ind(14, 15, COORD_OFF_CB_SEL)
    a.cmp_reg(15, 12)
    a.bne_b("b7_dcb_norm")
    a.mov_l_imm(4, 1)
    a.mov_l_reg(13, 2)
    a.mov_l_imm(312, 3)
    a.mov_l_imm(38, 4)
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b7_dcb_sc")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.label("b7_dcb_sc")
    a.bsr_a("fn_fill_fb_rect")
    a.bra_b("b7_dcb_fmt")
    a.label("b7_dcb_norm")
    a.mov_l_imm(4, 1)
    a.add_simm8(38, 13, 2)
    a.mov_l_imm(312, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b7_dcb_dc")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("b7_dcb_dc")
    a.bsr_a("fn_fill_fb_rect")

    # Format 27-char row: "00-01  145.5000  FM   ---  " (or "00-01  --- EMPTY ---       ")
    a.label("b7_dcb_fmt")
    a.add_simm8(-0x30, 0, 0)
    a.mov_l_imm(0x20202020, 14)
    for sp_o in range(0x10, 0x30, 4):
        a.mov_l_store(14, 0, sp_o)
    # "GG-CC" at 0x10..0x14
    a.mov_l_reg(6, 1)
    a.mov_l_reg(1, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 1)
    a.add_simm8(0x30, 14, 14)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(14, 0, 0x10)
    a.mov_b_store(1, 0, 0x11)
    a.mov_l_imm(ord("-"), 14)
    a.mov_b_store(14, 0, 0x12)
    a.mov_l_reg(12, 1)
    a.mov_l_reg(1, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 1)
    a.add_simm8(0x30, 14, 14)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(14, 0, 0x13)
    a.mov_b_store(1, 0, 0x14)
    # Lookup real stock MR freq via VA_GET_MR_FREQ(grp=R6, ch=R12)
    a.mov_l_reg(6, 1)
    a.mov_l_reg(12, 2)
    a.bsr_a(VA_GET_MR_FREQ)
    a.cmp_imm(0, 1)
    a.bne_b("b7_dcb_hasf")
    for ci, ch in enumerate(b"--- EMPTY ---"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x17 + ci)
    a.bra_a("b7_dcb_drw")
    a.label("b7_dcb_hasf")
    a.add_simm8(0x17, 0, 2)
    a.bsr_a("fn_fmt_freq_ascii")          # writes "145.50000" at 0x17..0x1F
    a.mov_l_imm(ord(" "), 14)
    a.mov_b_store(14, 0, 0x1F)
    # Lookup MR mode via VA_GET_MR_MODE(grp=R6, ch=R12) -> "FM "/"FN "/"AM "/"AN "/"DV " at 0x21..0x22
    a.mov_l_reg(6, 1)
    a.mov_l_reg(12, 2)
    a.bsr_a(VA_GET_MR_MODE)
    a.mov_l_imm(ord("F"), 14)
    a.mov_l_imm(ord("M"), 15)
    a.cmp_imm(0, 1)
    a.beq_b("b7_dcb_ms")
    a.cmp_imm(1, 1)
    a.bne_b("b7_dcb_m2")
    a.mov_l_imm(ord("N"), 15)
    a.bra_b("b7_dcb_ms")
    a.label("b7_dcb_m2")
    a.cmp_imm(3, 1)
    a.bne_b("b7_dcb_m3")
    a.mov_l_imm(ord("A"), 14)
    a.bra_b("b7_dcb_ms")
    a.label("b7_dcb_m3")
    a.cmp_imm(4, 1)
    a.bne_b("b7_dcb_m4")
    a.mov_l_imm(ord("A"), 14)
    a.mov_l_imm(ord("N"), 15)
    a.bra_b("b7_dcb_ms")
    a.label("b7_dcb_m4")
    a.mov_l_imm(ord("D"), 14)
    a.mov_l_imm(ord("V"), 15)
    a.label("b7_dcb_ms")
    a.mov_b_store(14, 0, 0x21)
    a.mov_b_store(15, 0, 0x22)
    # Lookup persistent SKIP / P-SKIP badge via stock VA_GET_MR_SKIP(R6, R12) at 0x25..0x28
    a.mov_l_reg(6, 1)
    a.mov_l_reg(12, 2)
    a.bsr_a(VA_GET_MR_SKIP)
    a.cmp_imm(1, 1)
    a.bne_b("b7_dcb_sk2")
    for ci, ch in enumerate(b"SKIP"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x25 + ci)
    a.bra_b("b7_dcb_drw")
    a.label("b7_dcb_sk2")
    a.cmp_imm(2, 1)
    a.bne_b("b7_dcb_drw")
    for ci, ch in enumerate(b"PSKP"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x25 + ci)
    a.label("b7_dcb_drw")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_w_ind(14, 15, COORD_OFF_CB_SEL)
    a.mov_l_imm(10, 14)
    a.cmp_reg(15, 12)
    a.bne_b("b7_dcb_rmp")
    a.mov_l_imm(12, 14)
    a.label("b7_dcb_rmp")
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_reg(8, 14)
    a.shll_imm(3, 14)
    a.mov_l_ind(11, 15, 0x0C)             # b7_row_rects_va (5 rows)
    a.add_reg(15, 14)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(27, 2)
    a.mov_l_imm(2, 3)
    a.bsr_a(va_draw_text)
    a.add_simm8(0x30, 0, 0)
    a.add_imm(1, 8)
    a.cmp_imm(5, 8)
    a.bgeu_b("b7_dcb_ftr")
    a.bra_a("b7_dcb_loop")

    # Footer
    a.label("b7_dcb_ftr")
    a.mov_l_imm(0, 1)
    a.mov_l_imm(252, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b7_dcb_fd")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("b7_dcb_fd")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_reg(10, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x04)             # b7_misc_strs[0/1]: "[ENT] Tune [R] Grp [L] Flt"
    a.add_reg(14, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x30)
    a.bsr_a("fn_draw_str_entry")
    a.mov_l_imm(rect_full_va, 1)
    a.bsr_a(va_dirty_rect_mark)
    a.bra_a(va_draw_mm_epilogue)

    # -----------------------------------------------------------------------
    # UX-06 Frequency Editor (sub_page == 11): Open, Digit Nav, Validate/Apply & Draw
    # Explicit [ENT] Apply via stock 0xFFE98B90 + 0xFFEB31A6 + 0xFFF05D74; [CLR] = 0 mutation!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_fe_open")
    a.push_l(6)
    a.bsr_a(va_get_active_band)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 6)
    a.bsr_a(va_get_band_freq)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_b_store(6, 14, COORD_OFF_FE_BAND)
    a.mov_l_store(1, 14, COORD_OFF_FE_EDIT_HZ)
    a.mov_l_store(1, 14, COORD_OFF_FE_ORIG_HZ)
    a.mov_l_imm(2, 15)                    # default cursor = 1 MHz digit (index 2)
    a.mov_b_store(15, 14, COORD_OFF_FE_CUR)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, COORD_OFF_FE_ERR)
    a.mov_l_imm(mod_ram_base, 14)
    a.mov_l_imm(SUB_PAGE_FREQ_EDITOR, 15)
    a.mov_b_store(15, 14, mod_off_sub_page)
    a.rtsd(4, 6, 6)

    # fn_b7_fe_nav(R1=dir: 0=DOWN dec digit, 1=UP inc digit, 2=LEFT cur-1, 3=RIGHT cur+1)
    a.align(4)
    a.label("fn_b7_fe_nav")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, COORD_OFF_FE_ERR)
    a.movu_b_ind(14, 2, COORD_OFF_FE_CUR)
    a.cmp_imm(2, 1)
    a.bltu_b("b7_fen_ud")
    a.cmp_imm(2, 1)
    a.bne_b("b7_fen_r")
    a.cmp_imm(0, 2)
    a.beq_b("b7_fen_cs")
    a.sub_imm(1, 2)
    a.bra_b("b7_fen_cs")
    a.label("b7_fen_r")
    a.cmp_imm(6, 2)
    a.bgeu_b("b7_fen_cs")
    a.add_imm(1, 2)
    a.label("b7_fen_cs")
    a.mov_b_store(2, 14, COORD_OFF_FE_CUR)
    a.rts()
    a.label("b7_fen_ud")
    # Load step from b7_meta.fe_steps_va[cur]
    a.mov_l_imm(b7_meta_va, 15)
    a.mov_l_ind(15, 15, 0x08)             # fe_steps_va (7 x u32 BE)
    a.mov_l_indexed(2, 15, 3)             # R3 = step_hz
    a.mov_l_ind(14, 4, COORD_OFF_FE_EDIT_HZ)
    a.cmp_imm(1, 1)                       # 1 = UP (+step), 0 = DOWN (-step)
    a.bne_b("b7_fen_dec")
    a.add_reg(3, 4)
    a.mov_l_imm(999_999_900, 5)
    a.cmp_reg(5, 4)
    a.bleu_b("b7_fen_st")
    a.mov_l_reg(5, 4)
    a.bra_b("b7_fen_st")
    a.label("b7_fen_dec")
    a.cmp_reg(3, 4)
    a.bltu_b("b7_fen_min")
    a.sub_reg(3, 4)
    a.bra_b("b7_fen_st")
    a.label("b7_fen_min")
    a.mov_l_imm(100_000, 4)
    a.label("b7_fen_st")
    a.mov_l_store(4, 14, COORD_OFF_FE_EDIT_HZ)
    a.rts()

    # fn_b7_fe_ent(): Validates fe_edit_hz via stock 0xFFE6D673; if valid applies to VFO via
    # VA_SET_VFO_FREQ + VA_COMMIT_VFO_FREQ + VA_APPLY_RF_TUNE + VA_REQ_REDRAW! Returns R1=1 if applied, 0 if invalid!
    a.align(4)
    a.label("fn_b7_fe_ent")
    a.pushm(6, 7)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_ind(14, 6, COORD_OFF_FE_EDIT_HZ)
    a.movu_b_ind(14, 7, COORD_OFF_FE_BAND)
    # Stock band-limit validation: 0xFFE6D673(freq=R1, band=R2, 0, 0) -> 0 == valid!
    a.mov_l_reg(6, 1)
    a.mov_l_reg(7, 2)
    a.mov_l_imm(0, 3)
    a.mov_l_imm(0, 4)
    a.bsr_a(VA_FREQ_IN_BAND_CHK)
    a.cmp_imm(0, 1)
    a.beq_b("b7_fee_ok")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, COORD_OFF_FE_ERR)
    a.mov_l_imm(0, 1)
    a.rtsd(0x08, 6, 7)
    a.label("b7_fee_ok")
    # Ensure band is in VFO mode (opmode == 1) before applying VFO frequency
    a.mov_l_reg(7, 1)
    a.bsr_a(va_get_band_opmode)
    a.cmp_imm(1, 1)
    a.beq_b("b7_fee_vfo")
    a.mov_l_imm(0, 1)                     # 0 = VFO
    a.mov_l_imm(0, 2)
    a.bsr_a(va_switch_opmode)
    a.label("b7_fee_vfo")
    a.mov_l_reg(6, 1)                     # freq_hz
    a.mov_l_imm(0, 2)                     # keep step
    a.mov_l_reg(7, 3)                     # band
    a.bsr_a(VA_SET_VFO_FREQ)
    a.mov_l_reg(6, 1)
    a.mov_l_reg(7, 2)
    a.bsr_a(VA_COMMIT_VFO_FREQ)
    a.mov_l_reg(7, 1)
    a.bsr_a(VA_APPLY_RF_TUNE)
    a.bsr_a(va_req_redraw)
    a.mov_l_imm(1, 1)
    a.rtsd(0x08, 6, 7)

    # fn_draw_freq_editor(): Procedural UX-06 Frequency Editor screen (sub_page == 11)
    a.align(4)
    a.label("fn_draw_freq_editor")
    a.mov_l_imm(b7_meta_va, 11)
    a.mov_l_imm(va_ram_theme_bank, 14)
    a.movu_b_ind(14, 9)
    a.and_imm(1, 9)
    a.mov_l_imm(va_ram_lang, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)
    # Clear screen + header
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(280, 4)
    a.mov_l_imm(RGB565_LIST_BG_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b7_dfe_bg")
    a.mov_l_imm(RGB565_LIST_BG_NIGHT, 5)
    a.label("b7_dfe_bg")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(35, 4)
    a.mov_l_imm(RGB565_LIST_HDR_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b7_dfe_hdr")
    a.mov_l_imm(RGB565_LIST_HDR_NIGHT, 5)
    a.label("b7_dfe_hdr")
    a.bsr_a("fn_fill_fb_rect")
    # Title b7_hdr_strs[2/3] ("Freq Editor" / "Ввод частоты")
    a.add_simm8(2, 10, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x00)
    a.add_reg(14, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x28)
    a.bsr_a("fn_draw_str_entry")
    # Draw formatted edited freq "145.5000 MHz" + active cursor underline bar!
    a.add_simm8(-0x24, 0, 0)
    a.mov_l_imm(0x20202020, 14)
    for sp_o in range(0x10, 0x24, 4):
        a.mov_l_store(14, 0, sp_o)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_ind(14, 1, COORD_OFF_FE_EDIT_HZ)
    a.add_simm8(0x10, 0, 2)
    a.bsr_a("fn_fmt_freq_ascii")          # writes "145.50000" (9 B)
    for ci, ch in enumerate(b" MHz"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x18 + ci)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_imm(4, 3)                     # Font 4 (large crisp)
    a.mov_l_imm(0, 4)
    a.mov_l_store(4, 0, 0x00)             # Ramp 0
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(11, 14, 0x10)             # rect_fe_freq_va
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(va_draw_text)
    a.add_simm8(0x24, 0, 0)
    # Draw active digit highlight bar under fe_cursor (0..6; skip '.' after digit 2!)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 6, COORD_OFF_FE_CUR)
    a.mov_l_reg(6, 1)
    a.cmp_imm(3, 1)
    a.bltu_b("b7_dfe_cx")
    a.add_imm(1, 1)                       # skip decimal point slot
    a.label("b7_dfe_cx")
    a.mul_imm(15, 1)
    a.add_simm8(46, 1, 1)                 # x = 46 + slot * 15
    a.mov_l_imm(132, 2)
    a.mov_l_imm(13, 3)
    a.mov_l_imm(5, 4)
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b7_dfe_cc")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.label("b7_dfe_cc")
    a.bsr_a("fn_fill_fb_rect")
    # Status line: b7_misc_strs[2/3] ("Range OK — [ENT] Apply") OR [4/5] ("OUT OF BAND RANGE!")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_FE_ERR)
    a.add_simm8(2, 10, 1)
    a.cmp_imm(0, 15)
    a.beq_b("b7_dfe_st")
    a.add_simm8(4, 10, 1)
    a.label("b7_dfe_st")
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x04)
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)
    a.mov_l_ind(11, 3, 0x14)              # rect_fe_stat_va
    a.bsr_a("fn_draw_str_entry")
    # Footer
    a.mov_l_imm(0, 1)
    a.mov_l_imm(252, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b7_dfe_fd")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("b7_dfe_fd")
    a.bsr_a("fn_fill_fb_rect")
    a.add_simm8(6, 10, 1)                 # "[ENT] Apply [CLR] Cancel"
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x04)
    a.add_reg(14, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x30)
    a.bsr_a("fn_draw_str_entry")
    a.mov_l_imm(rect_full_va, 1)
    a.bsr_a(va_dirty_rect_mark)
    a.bra_a(va_draw_mm_epilogue)

    # -----------------------------------------------------------------------
    # UX-07 Tone & Squelch Panel (sub_page == 12): Read-only RX inspection (zero TX mutation!)
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_draw_tone_panel")
    a.mov_l_imm(b7_meta_va, 11)
    a.mov_l_imm(va_ram_theme_bank, 14)
    a.movu_b_ind(14, 9)
    a.and_imm(1, 9)
    a.mov_l_imm(va_ram_lang, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)
    # Clear screen + header
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(280, 4)
    a.mov_l_imm(RGB565_LIST_BG_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b7_dtp_bg")
    a.mov_l_imm(RGB565_LIST_BG_NIGHT, 5)
    a.label("b7_dtp_bg")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(35, 4)
    a.mov_l_imm(RGB565_LIST_HDR_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b7_dtp_hdr")
    a.mov_l_imm(RGB565_LIST_HDR_NIGHT, 5)
    a.label("b7_dtp_hdr")
    a.bsr_a("fn_fill_fb_rect")
    a.add_simm8(4, 10, 1)                 # b7_hdr_strs[4/5] ("Tone & Squelch" / "Тон и шумоподав")
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x00)
    a.add_reg(14, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x28)
    a.bsr_a("fn_draw_str_entry")

    # Query active band + live squelch + tone mode + CTCSS idx + DTCS code + Tone Scan!
    a.bsr_a(va_get_active_band)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 6)                     # R6 = band (0=A, 1=B)
    a.bsr_a(va_is_squelch_open)
    a.mov_l_reg(1, 7)                     # R7 = sq_open (0|1)
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_GET_TONE_MODE)
    a.mov_l_reg(1, 8)                     # R8 = tone_mode (0=OFF,1=TONE,2=TSQL,3=DTCS)
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_GET_TONE_IDX)
    a.mov_l_reg(1, 12)                    # R12 = tone_idx
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_IS_TONE_SCAN)
    a.mov_l_reg(1, 13)                    # R13 = is_tone_scan (0|1)

    # Format 2 summary lines onto stack:
    # Line 0: "BAND: A   SQL: CLOSED  " / "BAND: B   SQL: OPEN    "
    # Line 1: "RX TONE: TSQL  IDX:08  " + Line 2: "TONE SCAN: OFF (RX)    "
    a.add_simm8(-0x2C, 0, 0)
    for ci, ch in enumerate(b"BAND: A   SQL: CLOSED "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.cmp_imm(0, 6)
    a.beq_b("b7_dtp_ba")
    a.mov_l_imm(ord("B"), 14)
    a.mov_b_store(14, 0, 0x16)
    a.label("b7_dtp_ba")
    a.cmp_imm(0, 7)
    a.beq_b("b7_dtp_l0")
    for ci, ch in enumerate(b"OPEN  "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x1F + ci)
    a.label("b7_dtp_l0")
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(22, 2)
    a.mov_l_imm(3, 3)
    a.mov_l_imm(0, 4)
    a.mov_l_imm(10, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(11, 14, 0x0C)             # b7_row_rects[0]
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(va_draw_text)

    # Line 1: "MODE: OFF   TONE #:00 "
    for ci, ch in enumerate(b"MODE: OFF   TONE #:00 "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.cmp_imm(1, 8)
    a.bne_b("b7_dtp_m2")
    for ci, ch in enumerate(b"TONE"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x16 + ci)
    a.bra_b("b7_dtp_tnum")
    a.label("b7_dtp_m2")
    a.cmp_imm(2, 8)
    a.bne_b("b7_dtp_m3")
    for ci, ch in enumerate(b"TSQL"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x16 + ci)
    a.bra_b("b7_dtp_tnum")
    a.label("b7_dtp_m3")
    a.cmp_imm(3, 8)
    a.bltu_b("b7_dtp_tnum")
    for ci, ch in enumerate(b"DTCS"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x16 + ci)
    a.label("b7_dtp_tnum")
    a.mov_l_reg(12, 1)
    a.divu_imm(10, 1)
    a.mov_l_reg(1, 14)
    a.mul_imm(10, 14)
    a.sub_reg(14, 12)
    a.add_simm8(0x30, 1, 1)
    a.add_simm8(0x30, 12, 12)
    a.mov_b_store(1, 0, 0x23)
    a.mov_b_store(12, 0, 0x24)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(22, 2)
    a.mov_l_imm(3, 3)
    a.mov_l_imm(0, 4)
    a.mov_l_imm(10, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(11, 14, 0x0C)
    a.add_simm8(8, 14, 14)                # b7_row_rects[1]
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(va_draw_text)

    # Line 2: "TONE SCAN: OFF (RX)   " / "TONE SCAN: ON  (RX)   "
    for ci, ch in enumerate(b"TONE SCAN: OFF (RX)   "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.cmp_imm(0, 13)
    a.beq_b("b7_dtp_l2")
    for ci, ch in enumerate(b"ON "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x1B + ci)
    a.label("b7_dtp_l2")
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(22, 2)
    a.mov_l_imm(3, 3)
    a.mov_l_imm(0, 4)
    a.mov_l_imm(10, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(11, 14, 0x0C)
    a.add_simm8(16, 14, 14)               # b7_row_rects[2]
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(va_draw_text)
    a.add_simm8(0x2C, 0, 0)

    # Footer
    a.mov_l_imm(0, 1)
    a.mov_l_imm(252, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("b7_dtp_fd")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("b7_dtp_fd")
    a.bsr_a("fn_fill_fb_rect")
    a.add_simm8(8, 10, 1)                 # "[CLR] Back (TX Stock)"
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x04)
    a.add_reg(14, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x30)
    a.bsr_a("fn_draw_str_entry")
    a.mov_l_imm(rect_full_va, 1)
    a.bsr_a(va_dirty_rect_mark)
    a.bra_a(va_draw_mm_epilogue)
