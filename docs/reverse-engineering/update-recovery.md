# Vendor guidance for interrupted updates

The original ID-52A/E Advanced Manual documents the consequence of a power interruption during firmware updating on printed page **16-4**, PDF page **252**. It directs the owner to send a damaged transceiver to the nearest Icom distributor for repair and describes that repair as outside warranty. The manual's update procedure covers the normal microSD update and automatic restart. This is the documented repair route for an interrupted update found in the reviewed sources. [Advanced Manual, download page 3412](https://www.icomjapan.com/support/manual/3412/)

The official 1.23, 1.25, 1.26 and 1.27 download pages describe backing up settings, normal firmware updating and loading saved settings after a reset. **Load Setting** restores settings on an operating radio. The interruption caution concerns damaged firmware and refers to distributor repair. [Official 1.27 instructions](https://www.icomjapan.com/support/firmware_driver/4273/)

## Reviewed documents

| Document | Vendor download page | SHA-256 of reviewed PDF |
|---|---|---|
| ID-52A/E Advanced Manual, English | [3412](https://www.icomjapan.com/support/manual/3412/) | `7cc984d9f9f0e0c0c3328517a63d0003dced973729d1fee354e1895037367d76` |
| Firmware Update Information | [4249](https://www.icomjapan.com/support/manual/4249/) | `a4e392c04d3b53fefc2c05cf688ad1735ba958b11b7c24c9b1cdb59d067502fe` |

Retrieved on 2026-12-06 from the original ID-52A product's documentation links. Keep downloaded manuals and text extracts private. To reproduce the document search, use `pdftotext -layout` and inspect the Advanced Manual section **16 UPDATING THE FIRMWARE**. The update-information sheet describes changes for the original model and supplies no additional recovery sequence. The reviewed documents leave an owner-performed interrupted-update recovery sequence unestablished.
