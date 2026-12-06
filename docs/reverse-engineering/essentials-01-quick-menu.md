# Essentials 01 — Quick Menu Pro (Issue #29)

> **Status:** Offline trace, prototype, 1× native preview, and test suite complete (**OFFLINE ONLY — NOT FLASHABLE**). Native runtime patching remains gated on verified settings persistence and hardware acceptance ([UI-07](../hardware-acceptance.md)).

## 1. Verified 1.26 & 1.27 Reverse-Engineering Trace

Reproduced across official original ID-52A/E **1.26** (`52E126.dat`, SHA-256 `34be0c4eeb755e3c42dc4822c1b94e566327359fe30a4704f353075ee19dc8f2`) and **1.27** (`52E127.dat`, SHA-256 `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce`) via [tools/ghidra/InspectId52Essentials.py](../../tools/ghidra/InspectId52Essentials.py).

- **Master Quick Menu Table (`0xffe1b8f4`, offset `0x1b8f4`, byte-identical in 1.26 & 1.27):**
  - Referenced by **53** code sites across `0xffe922f4`–`0xffe9686f` and `0xfff2a0a4`–`0xfff2aac9` (`+8` byte code displacement in 1.26).
  - Stride is **`0x3c` (60 bytes)** per item record (`MUL #0x3c, R14` at `0xffe95247`). `extract_quick_menu_records()` parses **208** populated 60-byte records across `0x1bf28`–`0x1efe0`.
- **Active Quick Menu RAM State (`0x0003f754`):**
  - `+0x00`: current Quick Menu index (`u16`).
  - `+0xb0`: active row selection (reset to `-1` at `0xffe922e4`).
- **60-byte (`0x3c`) Stock Item Record Layout (verified on `Band Scope` at `0x1c5f4`):**

| Offset | Field | Example (`Band Scope`, `0x1c5f4`) | Role |
|---:|---|---|---|
| `+0x00` | `visibility_mask` | `0xf8000000` | Context/mode availability bitmask |
| `+0x04` | `flag_ptr1` | `0x0003f756` | Runtime availability RAM flag 1 |
| `+0x08` | `flag_ptr2` | `0x0003f7fc` | Runtime availability RAM flag 2 |
| `+0x0c` | `attr_mask` | `0x80000000` | Row attribute / dynamic-title flag |
| `+0x10` | `title_en` | `0xffe52819` (`"Band Scope"`) | English label pointer (`0` for dynamic-label entries such as `0x1c630`) |
| `+0x14` | `title_jp` | `0xffe52824` (`"バンドスコープ"`) | Japanese/Russian display branch label pointer |
| `+0x20` | `state_ptr` | `0x00040000` | Action/state descriptor |
| `+0x24..+0x34` | `handlers[0..4]` | `0xffe95237`, `0`, `0xffe92bb0`, `0xffe94498`, `0xffe9527b` | Context visibility check, enter, label/draw, execute, exit callbacks |

- **Representative Traced Non-TX Stock Offsets (1.26 & 1.27 identical):** `ATT` (`0x1c2ac`), `SKIP` (`0x1c2e8`), `GPS Position` (`0x1c324`), `GPS Information` (`0x1c360`), `Voltage` (`0x1c3d8`), `Temp Skip Set` (`0x1c414`), `Weather Alert` (`0x1c540`), `Display Type` (`0x1c57c`), `Band Scope` (`0x1c5f4`), `Scope Mode` (`0x1c6a8`), `<<REC Start>>` (`0x1c7d4`), `<<REC Stop>>` (`0x1c810`), `Home CH Set` (`0x1c900`), `<<FM Radio>>` (`0x1c978`), plus Settings-tree shortcuts `Backlight` (`0x2df98`) and `Voice Recorder` (`0x264d8`).
- **Context Handler Proof (`0xffe95237`, Band Scope):** Reads active index `[0x0003f754]`, multiplies by `0x3c`, evaluates radio state via `0xffeaf503` / `0xffeb594d`, and dynamically selects menu ID `0x3b` vs `0x3c` (`BRA.W 0xffe922f0`).

## 2. Offline Prototype, Non-TX Safety & Blockers

Implemented in [src/id52mod/quick_menu_pro.py](../../src/id52mod/quick_menu_pro.py), tested in [tests/test_quick_menu_pro.py](../../tests/test_quick_menu_pro.py), and runnable via:

```sh
python3 tools/id52_essentials.py quick-menu --mode memory --language ru \
  --component1 work/decoded/v127/component1.bin --out work/preview
```

- **Fixed Non-TX Custom Ordering:** `validate_custom_order()` strictly rejects transmit/RF actions (`tx_power`, `dtmf_tx`, `voice_tx`, `dup`, `tone`, `dsql`), duplicates, and unknown IDs.
- **Context Availability & Stock Fallback:** `resolve_quick_menu()` hides unavailable items with explicit reasons (e.g., absent microSD, disabled GPS, wrong operating mode), dynamically switches `<<REC Start>>` / `<<REC Stop>>` (`0x1c7d4` / `0x1c810`), and automatically falls back to `STOCK_FALLBACK_ORDER[mode]` when a custom order is empty or fully unavailable in the active context.
- **Native Runtime Blockers (documented, not assumed):**
  1. **Settings persistence:** EEPROM/FRAM settings checksum and serialization layout for adding a user-editable Quick Menu order remain untraced; a fixed compile-time reordered list is required first.
  2. **Settings-tree bridges (`Backlight`, `Voice Recorder`):** Entering `SET`-tree screens directly from Quick Menu requires tracing the screen-stack transition API (`0xffe922f0` vs `SET` stack) before native integration.
