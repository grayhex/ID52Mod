# Complete status-strip resource states

The original ID-52A/E 1.26 and 1.27 component fingerprints are recorded in the [release manifests](../../manifests). The status strip uses opaque widget tables in decoded component 1 and RGB565 rasters in decoded component 4. Data words are big-endian. Mapped component 1 addresses use base `0xffe00000`.

## Call path and state selectors

The status-row dispatcher at `0xfff1684c` in 1.27 invokes each widget helper with current and previous snapshots. Each helper compares its bits, supports a forced refresh, selects an entry in its widget table, and calls the opaque dispatcher at `0xfff11a61` with the stack mode byte zero. The following instruction addresses are eight bytes higher in 1.26. The audited function bytes match across releases after that displacement.

| Helper, 1.27 | Widget table, C1 offset | Snapshot selector | Raster roles | Rectangle offset |
|---|---:|---|---|---:|
| `0xfff165ca` | `0x3d98c` | byte 1, bit 0 | empty, 423 | `0x128` |
| `0xfff165ff` | `0x3d99c` | byte 0, bit 3 | empty, 441 | `0x130` |
| `0xfff16635` | `0x3d9ac` | byte 1, bit 1 | empty, 128 | `0x138` |
| `0xfff1666c` | `0x3d9bc` | byte 1, bit 4 | empty, 405 | `0x140` |
| `0xfff166a3` | `0x3d9cc` | byte 1, bit 3 | empty, 404 | `0x148` |
| `0xfff166da` | `0x3d9dc` | byte 0, bits 1–2 | empty, 236, 237, 238 | `0x150` |
| `0xfff16712` | `0x3d9fc` | byte 1, bit 5 | empty, 243 | `0x158` |
| `0xfff16749` | `0x3da0c` | byte 1, bits 6–7 | empty, 419, 420 | `0x160` |
| `0xfff1678c` | `0x3da24` | byte 1, bit 2 | empty, 20 | `0x168` |

Every empty record uses role 445. The nonempty records have zero origin adjustments. Coordinates come from the inclusive rectangle at `0xffe159a8 + rectangle offset`. The inventory and artwork generator share the [qualified widget registry](../../src/id52mod/status_widgets.py).

## Native assets

| Widget | Bank 0 ID | Bank 1 ID | Dimensions | Native origin |
|---|---:|---:|---|---|
| USB COM | 441 | 821 | 30 × 22 | (40, 1) |
| VOX | 459 | 839 | 35 × 22 | (74, 1) |
| Bluetooth | 146 | 534 | 17 × 22 | (112, 1) |
| Radio | 423 | 803 | 21 × 22 | (132, 1) |
| Picture | 422 | 802 | 21 × 22 | (156, 1) |
| GPS search / receive / fix | 254–256 | 642–644 | 21 × 22 | (180, 1) |
| Sound | 261 | 649 | 11 × 22 | (201, 1) |
| SD active / idle | 437–438 | 817–818 | 18 × 22 | (215, 1) |
| Clock | 38 | 462 | 20 × 22 | (236, 1) |

The radio, picture and sound names describe the stock pictograms. The stock radio IDs 423/803 show an aerial, tuning scale and speaker grille. The stock picture IDs 422/802 show a framed landscape. Their bit selectors and draw calls are qualified here. The setters and the complete feature conditions remain follow-up work. GPS and SD states keep their previously traced roles. The three-entry SD table does not establish a fourth valid state.

The new artwork adds USB COM, VOX, radio, picture, sound and clock treatments in both themes. Every raster retains its exact native dimensions and the RGB565 matte from theme word 0. The white/black operator canvas uses a different matte. The combined recipe now assigns the day-clock image 38 to the operator pass. The standalone chrome example retains its original motif treatment. The clock's second bank at image 462 becomes a new replacement.

## State review and verification

The operator pass exports `widget-states-bank-0.png` and `widget-states-bank-1.png`. Each lists every authored battery, band, mode and status raster next to its stock counterpart at 1×. `widget-states.json` records all 76 image IDs, native dimensions, roles and display states. It includes the distinct red low-battery, blue-filled and lightning rasters, all three GPS states, both SD states, active and idle band labels, and full/compact mode labels.

`status-strip-bank-*.png` composes the stock and patched header fields at their traced origins for three GPS/battery combinations. It checks each icon against the 320 × 24 strip bounds. The combinations are stress fixtures with visible optional indicators. The sample time uses the proof font. On-radio coexistence of those feature states and the runtime clock font remain open.

Reproduce the expanded trace with the [pinned Ghidra setup](ghidra.md), using `InspectId52Operator.py 126` and `InspectId52Operator.py 127` after verifying and unpacking each official archive. The script prints the widget records and disassembles the bounded helpers and the row dispatcher. Follow the [combined artwork workflow](../night-amber.md#current-combined-recipe) for the patch, gallery, apply and byte-exact reverse.
