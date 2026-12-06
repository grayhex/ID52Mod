# Reusing the Japanese display choice for Russian

The [ID-52A/E Advanced Manual](https://www.icomjapan.com/support/manual/3412/), pages 12-13 and 12-28, distinguishes three settings. **SPEECH Language** controls spoken announcements. **System Language** enables the double-byte character path when set to Japanese. **Display Language** becomes visible in that system mode and selects the English or Japanese UI strings. The existing Japanese display branch can use the Cyrillic glyphs identified in the [font study](localization.md). In the stock flow, Japanese must be selected for both system and display language to use this branch.

## Shared option records & runtime visibility trace

The verified 1.26 and 1.27 `component1.bin` images contain the 68-byte (`0x44`) settings descriptor table starting at `0x2af58` (`VA 0xffe2af58`). Indexing `0x2af58 + idx * 0x44` yields the exact record starts for all three language settings (`SPEECH Language`, `Display Language`, and `System Language`), and disassembly of `0xffe75f74`–`0xffe773a0` establishes their exact RAM bytes, visibility gating, and effective-language logic:

| Setting | Table idx | Record base (`0x2af58 + idx*0x44`) | RAM byte (`0x3bbd4 + off`) | Title pointers (`+0x2c` EN / `+0x38` JP) | Option-table pointer (`+0x40`) |
|---|---:|---:|---:|---|---:|
| `SPEECH Language` | `53` (`0x35`) | `0x2bd6c` | `0x0003d67b` (`+0x1aa7`) | `0xffe5720f` / `0xffe5721f` | `0x2bdac` (`0xffe29d70`) |
| `Display Language` | `209` (`0xd1`) | `0x2e6dc` | `0x0003d683` (`+0x1aaf`) | `0xffe57d99` / `0xffe57daa` | `0x2e71c` (`0xffe29d70`) |
| `System Language` | `210` (`0xd2`) | `0x2e720` | `0x0003d684` (`+0x1ab0`) | `0xffe57db3` / `0xffe57dc3` | `0x2e760` (`0xffe29d70`) |

*(Note: earlier notes shifted record bases by `+0x18`, reading fields from the adjacent record's header; the three option-table pointer file offsets `0x2bdac`, `0x2e71c`, and `0x2e760` are unchanged.)*

### Runtime switching behavior (Ghidra-verified on 1.27)

1. **Visibility gate (`0xffe7606d` inside `0xffe75f74`):** When building the `SET -> Display` list, item `0xd1` (`Display Language`) calls `0xffe77343` (`get_system_language()`, reading RAM `0x3d684`). Whenever `System Language == 0`, `Display Language` is **hidden** from the menu.
2. **Effective display language (`0xffe7738a`):**
   ```c
   uint8_t get_effective_display_language(void) {
       if (RAM[0x3d684] == 0) return 0;   // System Language == English -> force English UI
       return RAM[0x3d683];               // Otherwise use Display Language (0 = English, 1 = localized branch)
   }
   ```
   This explains why selecting `System Language = 1` (`Russian`, formerly `Japanese`) alone does **not** switch the UI immediately: it unlocks `Display Language` directly above it in `SET -> Display`, while `Display Language` still defaults to `0` (`English`). Setting **both** `System Language = Russian` and `Display Language = Russian` activates the Russian display branch immediately with **no reboot required**, and both bytes persist via the normal settings writer (`0xffe89b03`).
3. **Why stock `0xffe29d70` cannot be edited in place:** All three option-table pointers (`0x2bdac`, `0x2e71c`, `0x2e760`) reference `0xffe29d70` (`component1.bin` offset `0x29d70`), which holds the four 32-bit pointers `["English", "Japanese", "英語", "日本語"]`. Immediately following those 16 bytes are the option tables for `Date` and `GPS Information`, and editing `0xffe29d70` or its strings in place would also rename `SPEECH Language`.

### Data-only isolation implemented in Beta 2 ([Issue #48](https://github.com/grayhex/ID52Mod/issues/48))

1. **Full 2 MiB reference audit of `0x18fe00`–`0x18fe7f` (`VA 0xfff8fe00`):** Across the entire 2,097,152-byte `component1.bin` image (including startup/data `0xffe00000`–`0xffe80000`, executable code `0xffe80000`–`0xfff90000`, and resident boot block `0xffffe000`–`0xffffffff`) in **both** official `1.26` and `1.27`:
   - `0x18fe00`–`0x18fe7f` is 100% pure `0xFF` erased flash (well below the `0xffffe000` resident boot block).
   - There are **0** big-endian or little-endian 32-bit references to `0xfff8fe00`–`0xfff8fe7f` or `0x18fe00`–`0x18fe7f`, and **0** code literals referencing `0xffe29d70`.
   - In data space, `0xffe29d70` is referenced **exclusively** by the three `+0x40` option-table pointer words (`0x2bdac`, `0x2e71c`, `0x2e760`).
2. **48-byte isolated option table at `0x18fe00` (`VA 0xfff8fe00`):**
   - `0x18fe00..0x18fe0f`: 4 big-endian 32-bit string pointers (`en[0]`, `en[1]`, `ru[0]`, `ru[1]`) pointing to:
     - `0x18fe10`: `"English\0"` (ASCII, keeps recovery always readable in both branches)
     - `0x18fe18`: `"Russian\0"` (ASCII)
     - `0x18fe20`: `"Русский\0"` (Shift-JIS `84 51 84 84 84 82 84 82 84 7b 84 79 84 7a 00`, 15 bytes, all glyphs verified in Inter Font 3)
   - `en[0]` and `ru[0]` both point to `0xfff8fe10` (`"English\0"`), `en[1]` points to `0xfff8fe18` (`"Russian\0"`), and `ru[1]` points to `0xfff8fe20` (`"Русский\0"`).
3. **Surgical pointer isolation (`0` code changes):**
   - `0x2e71c` (`Display Language +0x40`): `0xffe29d70` → `0xfff8fe00`
   - `0x2e760` (`System Language +0x40`): `0xffe29d70` → `0xfff8fe00`
   - `0x2bdac` (`SPEECH Language +0x40`): **untouched** (`0xffe29d70`), verified automatically by `ui_regression.py` (`clipping_and_labels`).
4. **Hardware status:** Verified offline across both official `1.26` and `1.27` with 1× native list proofs (`list-proof-lang-bank-{0,1}.png`), automated 10-gate UI-06 regression audit, and updater/rollback simulation; pending physical hardware confirmation in Beta 2 ([UI-07](../hardware-acceptance.md)).

## Bounded Russian label patch

The Night Amber recipe now includes six substitutions in independently referenced Japanese UI label spans. The option directory, the English labels, the speech record, the stored settings fields and executable code remain outside the edit ranges. The native selector still reads **Japanese**. Selecting the Japanese display branch on the experimental decoded input is the intended route to the partial Russian strings. This route has been checked against the manual and static records, with bitmap previews rendered offline.

| UI title | JP pointer word | Original string offset | Capacity with NUL | Replacement |
|---|---:|---:|---:|---|
| Backlight | `0x2dfa4` | `0x57a83` | 13 | Подсв. |
| Background Color | `0x2e13c` | `0x57b2a` | 7 | Фон |
| Contrast | `0x2e180` | `0x57b3a` | 13 | Контр. |
| Display Language | `0x2e714` | `0x57daa` | 9 | Язык |
| System Language | `0x2e758` | `0x57dc3` | 13 | Сис. яз |
| Opening Picture | `0x20cc4` | `0x53751` | 17 | Заставка |

In both verified components, each Japanese span has one aligned pointer to its start and no aligned pointer into its interior. Each replacement uses Shift-JIS, adds a NUL and zero-fills only the rest of the original span. The [operator trace](operator.md#russian-text) lists 11 additional verified titles for Quick and scope settings. Russian labels that exceed these spans require shorter wording or a separately verified relocation.

## Reproduce the offline selector

Unpack a verified official release and run the following command using fresh private output storage. Open the generated `index.html`. Use Up/Down to move, Enter to confirm and Escape to restore the previous highlight. The prototype switches between English and Russian, including the language-menu title. It stores no radio setting.

```sh
python3 tools/id52_research.py language-menu \
  "$lab/original/component1.bin" "$lab/original/component4.bin" "$lab/language"
```

The generated `language-records.json` includes the stock records and prototype choices. The [Night Amber patch review](../night-amber.md) also writes `labels.json` and `labels.png` showing the actual six byte-level substitutions. The two-option prototype models the desired future name and the byte patch provides the partial Russian display path. Renaming the native selector while preserving speech remains a separate step.
