"""Qualified opaque status-strip widget records for original ID-52 1.26/1.27."""

from dataclasses import dataclass


@dataclass(frozen=True)
class StatusWidget:
    table_offset: int
    role: int
    name: str
    size: tuple[int, int]
    rectangle_offset: int


STATUS_WIDGETS = (
    StatusWidget(0x3D994, 423, "usb-com", (30, 22), 0x128),
    StatusWidget(0x3D9A4, 441, "vox", (35, 22), 0x130),
    StatusWidget(0x3D9B4, 128, "bt", (17, 22), 0x138),
    StatusWidget(0x3D9C4, 405, "keyboard", (21, 22), 0x140),
    StatusWidget(0x3D9D4, 404, "picture", (21, 22), 0x148),
    StatusWidget(0x3D9E4, 236, "gps-search", (21, 22), 0x150),
    StatusWidget(0x3D9EC, 237, "gps-receive", (21, 22), 0x150),
    StatusWidget(0x3D9F4, 238, "gps-fix", (21, 22), 0x150),
    StatusWidget(0x3DA04, 243, "sound", (11, 22), 0x158),
    StatusWidget(0x3DA14, 419, "sd", (18, 22), 0x160),
    StatusWidget(0x3DA1C, 420, "sd-idle", (18, 22), 0x160),
    StatusWidget(0x3DA2C, 20, "clock", (20, 22), 0x168),
)
