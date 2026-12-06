"""ST-06: Read-only CI-V telemetry feasibility model, command matrix, and mocked poller.

Baseline: Original Icom ID-52A / ID-52E CI-V Reference Guide (default address 0xA6).
Strictly read-only:
- Only documented read queries (0x03 frequency, 0x04 mode, 0x15 0x01 squelch, 0x15 0x02 S-meter,
  0x19 0x00 transceiver ID) are permitted.
- All TX/PTT (0x1C), retuning (0x00/0x05/0x06/0x07/0x08/0x0E), settings writes (0x14/0x16/0x1A),
  and undocumented commands are hard-blocked with CivWriteBlockedError.
- Falls back cleanly to imported ST-01 logs when live transport is absent or unavailable.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
import time
from typing import Callable, Protocol, Sequence

from id52mod.companion_io import LogEntry

CIV_PREAMBLE = b"\xfe\xfe"
CIV_EOM = 0xFD
CIV_OK = 0xFB
CIV_NG = 0xFA
CIV_DEFAULT_RADIO_ADDR = 0xA6
CIV_DEFAULT_HOST_ADDR = 0xE0

READONLY_ALLOWLIST: frozenset[tuple[int, int | None]] = frozenset(
    {
        (0x03, None),  # Read operating frequency
        (0x04, None),  # Read operating mode
        (0x15, 0x01),  # Read squelch status (noise/S-meter SQL)
        (0x15, 0x02),  # Read relative S-meter level (0000..0255 BCD)
        (0x19, 0x00),  # Read transceiver ID
    }
)

CIV_MODE_TABLE: dict[int, str] = {
    0x02: "AM",
    0x05: "FM",
    0x06: "WFM",
    0x17: "DV",
}

CIV_CAPABILITY_MATRIX: tuple[dict, ...] = (
    {
        "cmd": "0x03",
        "sub": None,
        "name": "Read operating frequency",
        "direction": "read-only",
        "allowed_in_readonly_mode": True,
        "notes": "5-byte LSB-first BCD in Hz; reports active MAIN band on ID-52A/E.",
    },
    {
        "cmd": "0x04",
        "sub": None,
        "name": "Read operating mode",
        "direction": "read-only",
        "allowed_in_readonly_mode": True,
        "notes": "Mode byte (0x02 AM, 0x05 FM, 0x06 WFM, 0x17 DV) + filter byte.",
    },
    {
        "cmd": "0x15",
        "sub": "0x01",
        "name": "Read squelch status",
        "direction": "read-only",
        "allowed_in_readonly_mode": True,
        "notes": "0x00 = closed, 0x01 = open (active band only; Dual-Watch SUB attribution requires hardware verification).",
    },
    {
        "cmd": "0x15",
        "sub": "0x02",
        "name": "Read S-meter level",
        "direction": "read-only",
        "allowed_in_readonly_mode": True,
        "notes": "2-byte BCD 0000..0255 relative scale only (NOT calibrated dBm).",
    },
    {
        "cmd": "0x19",
        "sub": "0x00",
        "name": "Read transceiver ID",
        "direction": "read-only",
        "allowed_in_readonly_mode": True,
        "notes": "Returns configured CI-V address (default 0xA6 for original ID-52A/E).",
    },
    {
        "cmd": "0x05",
        "sub": None,
        "name": "Set operating frequency (retune)",
        "direction": "write",
        "allowed_in_readonly_mode": False,
        "notes": "HARD-BLOCKED: no automatic retuning in companion read-only telemetry.",
    },
    {
        "cmd": "0x06",
        "sub": None,
        "name": "Set operating mode",
        "direction": "write",
        "allowed_in_readonly_mode": False,
        "notes": "HARD-BLOCKED: mutates radio operating mode.",
    },
    {
        "cmd": "0x07",
        "sub": None,
        "name": "Select VFO / swap MAIN-SUB",
        "direction": "write",
        "allowed_in_readonly_mode": False,
        "notes": "HARD-BLOCKED: changes receiver selection on radio.",
    },
    {
        "cmd": "0x0E",
        "sub": None,
        "name": "Scan start / stop",
        "direction": "write",
        "allowed_in_readonly_mode": False,
        "notes": "HARD-BLOCKED: mutates radio scan state.",
    },
    {
        "cmd": "0x14",
        "sub": "*",
        "name": "Set audio / RF / squelch levels",
        "direction": "write",
        "allowed_in_readonly_mode": False,
        "notes": "HARD-BLOCKED: mutates radio settings.",
    },
    {
        "cmd": "0x1A",
        "sub": "*",
        "name": "Memory / menu settings read-write",
        "direction": "mixed/write",
        "allowed_in_readonly_mode": False,
        "notes": "HARD-BLOCKED in telemetry mode to prevent accidental NVRAM/settings writes.",
    },
    {
        "cmd": "0x1C",
        "sub": "0x00",
        "name": "Transmit / PTT control",
        "direction": "tx-control",
        "allowed_in_readonly_mode": False,
        "notes": "HARD-BLOCKED: PTT and transmit commands are strictly prohibited.",
    },
)


class CivWriteBlockedError(ValueError):
    """Raised whenever a non-allowlisted, write, retune, or PTT CI-V command is attempted."""


@dataclass(frozen=True)
class CivFrame:
    dst: int
    src: int
    cmd: int
    sub: int | None
    data: bytes


@dataclass(frozen=True)
class CivTelemetrySample:
    sample_index: int
    source: str  # "civ_live_mock" or "imported_log_fallback"
    frequency_mhz: float | None
    mode: str | None
    squelch_open: bool | None
    smeter_relative_255: int | None
    receiver_attribution: str
    latency_ms: float | None
    complete: bool
    missing_fields: tuple[str, ...]
    timestamp_iso: str | None = None


@dataclass(frozen=True)
class CivPollReport:
    samples: tuple[CivTelemetrySample, ...]
    source: str
    total_polls: int
    complete_polls: int
    missing_sample_count: int
    latency_min_ms: float | None
    latency_avg_ms: float | None
    latency_max_ms: float | None
    receiver_attribution_note: str


class CivTransport(Protocol):
    def exchange(self, frame: bytes) -> tuple[bytes | None, float]:
        """Send a CI-V frame and return (response_frame_or_None_on_timeout, latency_ms)."""


def encode_bcd_frequency_hz(freq_hz: int) -> bytes:
    """Encode a 0..9,999,999,999 Hz frequency into 5-byte LSB-first Icom CI-V BCD."""
    if not isinstance(freq_hz, int) or not (0 <= freq_hz <= 9_999_999_999):
        raise ValueError(f"Frequency Hz out of 10-digit BCD range: {freq_hz!r}")
    digits = f"{freq_hz:010d}"
    out = bytearray(5)
    # Byte 0 holds 10 Hz (high nibble) + 1 Hz (low nibble) -> digits[8], digits[9]
    for i in range(5):
        hi = int(digits[8 - 2 * i])
        lo = int(digits[9 - 2 * i])
        out[i] = (hi << 4) | lo
    return bytes(out)


def decode_bcd_frequency_hz(data: bytes) -> int:
    """Decode a 5-byte LSB-first Icom CI-V BCD frequency payload into Hz."""
    if len(data) != 5:
        raise ValueError(f"Expected 5 BCD frequency bytes, got {len(data)}")
    freq_hz = 0
    mult = 1
    for b in data:
        lo = b & 0x0F
        hi = (b >> 4) & 0x0F
        if lo > 9 or hi > 9:
            raise ValueError(f"Invalid BCD byte 0x{b:02x}")
        freq_hz += lo * mult
        mult *= 10
        freq_hz += hi * mult
        mult *= 10
    return freq_hz


def encode_bcd_u16(value: int) -> bytes:
    """Encode 0..9999 as 2-byte big-endian BCD (used by CI-V 0x15 0x02 S-meter 0000..0255)."""
    if not (0 <= value <= 9999):
        raise ValueError(f"BCD u16 value out of range: {value}")
    s = f"{value:04d}"
    return bytes([(int(s[0]) << 4) | int(s[1]), (int(s[2]) << 4) | int(s[3])])


def decode_bcd_u16(data: bytes) -> int:
    if len(data) != 2:
        raise ValueError(f"Expected 2 BCD bytes, got {len(data)}")
    val = 0
    for b in data:
        hi = (b >> 4) & 0x0F
        lo = b & 0x0F
        if hi > 9 or lo > 9:
            raise ValueError(f"Invalid BCD byte 0x{b:02x}")
        val = val * 100 + hi * 10 + lo
    return val


def decode_civ_mode(data: bytes) -> str:
    if not data:
        raise ValueError("Empty mode payload")
    base = CIV_MODE_TABLE.get(data[0], f"UNKNOWN(0x{data[0]:02x})")
    if len(data) >= 2 and data[1] == 0x02 and base in ("FM", "AM"):
        return f"{base}-N"
    return base


def assert_readonly_command(cmd: int, sub: int | None = None) -> None:
    """Enforce strict read-only CI-V allowlist; reject TX, retune, write, and undocumented commands."""
    if (cmd, sub) not in READONLY_ALLOWLIST:
        sub_txt = f" sub=0x{sub:02x}" if sub is not None else ""
        raise CivWriteBlockedError(
            f"CI-V command 0x{cmd:02x}{sub_txt} is blocked in read-only telemetry mode "
            "(no PTT, retuning, settings writes, or undocumented commands permitted)."
        )


def build_readonly_frame(
    cmd: int,
    sub: int | None = None,
    *,
    radio_addr: int = CIV_DEFAULT_RADIO_ADDR,
    host_addr: int = CIV_DEFAULT_HOST_ADDR,
) -> bytes:
    """Build a read-only CI-V query frame after checking the strict command allowlist."""
    assert_readonly_command(cmd, sub)
    body = bytearray([0xFE, 0xFE, radio_addr & 0xFF, host_addr & 0xFF, cmd & 0xFF])
    if sub is not None:
        body.append(sub & 0xFF)
    body.append(CIV_EOM)
    return bytes(body)


def parse_civ_frame(frame: bytes) -> CivFrame:
    if len(frame) < 6 or not frame.startswith(CIV_PREAMBLE) or frame[-1] != CIV_EOM:
        raise ValueError(f"Malformed CI-V frame: {frame.hex()}")
    if CIV_EOM in frame[:-1]:
        raise ValueError(f"Embedded 0xFD terminator inside CI-V frame: {frame.hex()}")
    if CIV_PREAMBLE in frame[2:]:
        raise ValueError(f"Embedded 0xFE 0xFE preamble inside CI-V frame: {frame.hex()}")
    dst = frame[2]
    src = frame[3]
    cmd = frame[4]
    rest = frame[5:-1]
    if cmd in (0x15, 0x19) and len(rest) >= 1:
        return CivFrame(dst=dst, src=src, cmd=cmd, sub=rest[0], data=rest[1:])
    return CivFrame(dst=dst, src=src, cmd=cmd, sub=None, data=rest)


def validate_readonly_query_frame(frame: bytes) -> tuple[CivFrame, bytes]:
    """Validate an entire outgoing read-only CI-V query frame and return (parsed, canonical_bytes).

    Blocks non-allowlisted commands, unexpected extra payload bytes, and concatenated/embedded
    frames (e.g. a read query concatenated with a prohibited PTT or retune frame).
    """
    try:
        req = parse_civ_frame(frame)
    except ValueError as exc:
        raise CivWriteBlockedError(f"Invalid or concatenated outgoing CI-V frame rejected: {exc}") from exc
    assert_readonly_command(req.cmd, req.sub)
    canonical = build_readonly_frame(req.cmd, req.sub, radio_addr=req.dst, host_addr=req.src)
    if req.data or frame != canonical:
        raise CivWriteBlockedError(
            f"Outgoing read-only CI-V query contains unexpected payload/extra bytes: {frame.hex()}"
        )
    return req, canonical


class MockCivTransport:
    """Deterministic mocked ID-52A/E CI-V transport for offline feasibility & latency testing."""

    def __init__(
        self,
        *,
        radio_addr: int = CIV_DEFAULT_RADIO_ADDR,
        host_addr: int = CIV_DEFAULT_HOST_ADDR,
        frequency_hz: int = 145_500_000,
        mode_byte: int = 0x05,
        filter_byte: int = 0x01,
        squelch_open: bool = True,
        smeter_255: int = 140,
        base_latency_ms: float = 12.5,
        drop_every_n: int = 0,
        nak_commands: frozenset[tuple[int, int | None]] = frozenset(),
    ):
        self.radio_addr = radio_addr
        self.host_addr = host_addr
        self.frequency_hz = frequency_hz
        self.mode_byte = mode_byte
        self.filter_byte = filter_byte
        self.squelch_open = squelch_open
        self.smeter_255 = smeter_255
        self.base_latency_ms = base_latency_ms
        self.drop_every_n = drop_every_n
        self.nak_commands = nak_commands
        self.call_count = 0

    def exchange(self, frame: bytes) -> tuple[bytes | None, float]:
        # Defense-in-depth: validate the complete outgoing frame before processing.
        req, _ = validate_readonly_query_frame(frame)
        self.call_count += 1
        latency = round(self.base_latency_ms + (self.call_count % 3) * 1.5, 2)
        if req.dst != self.radio_addr:
            return None, latency
        if self.drop_every_n > 0 and (self.call_count % self.drop_every_n == 0):
            return None, latency
        if (req.cmd, req.sub) in self.nak_commands:
            return bytes([0xFE, 0xFE, self.host_addr, self.radio_addr, CIV_NG, CIV_EOM]), latency

        if req.cmd == 0x03:
            payload = encode_bcd_frequency_hz(self.frequency_hz)
            resp = bytes([0xFE, 0xFE, self.host_addr, self.radio_addr, 0x03]) + payload + bytes([CIV_EOM])
        elif req.cmd == 0x04:
            resp = bytes([0xFE, 0xFE, self.host_addr, self.radio_addr, 0x04, self.mode_byte, self.filter_byte, CIV_EOM])
        elif req.cmd == 0x15 and req.sub == 0x01:
            val = 0x01 if self.squelch_open else 0x00
            resp = bytes([0xFE, 0xFE, self.host_addr, self.radio_addr, 0x15, 0x01, val, CIV_EOM])
        elif req.cmd == 0x15 and req.sub == 0x02:
            payload = encode_bcd_u16(self.smeter_255)
            resp = bytes([0xFE, 0xFE, self.host_addr, self.radio_addr, 0x15, 0x02]) + payload + bytes([CIV_EOM])
        elif req.cmd == 0x19 and req.sub == 0x00:
            resp = bytes([0xFE, 0xFE, self.host_addr, self.radio_addr, 0x19, 0x00, self.radio_addr, CIV_EOM])
        else:
            resp = bytes([0xFE, 0xFE, self.host_addr, self.radio_addr, CIV_NG, CIV_EOM])
        return resp, latency


class CivTelemetryPoller:
    """Read-only CI-V telemetry poller with latency/missing-sample metrics and ST-01 log fallback."""

    def __init__(
        self,
        transport: CivTransport | None = None,
        *,
        radio_addr: int = CIV_DEFAULT_RADIO_ADDR,
        host_addr: int = CIV_DEFAULT_HOST_ADDR,
    ):
        self.transport = transport
        self.radio_addr = radio_addr
        self.host_addr = host_addr

    def _query(self, cmd: int, sub: int | None = None) -> tuple[CivFrame | None, float]:
        assert self.transport is not None
        frame = build_readonly_frame(cmd, sub, radio_addr=self.radio_addr, host_addr=self.host_addr)
        raw, latency_ms = self.transport.exchange(frame)
        if raw is None:
            return None, latency_ms
        parsed = parse_civ_frame(raw)
        if parsed.cmd == CIV_NG or parsed.cmd != cmd or (sub is not None and parsed.sub != sub):
            return None, latency_ms
        return parsed, latency_ms

    def poll_once(self, sample_index: int = 0) -> CivTelemetrySample:
        if self.transport is None:
            raise RuntimeError("No CI-V transport attached; use poll_or_fallback() with imported ST-01 logs.")

        total_latency = 0.0
        missing: list[str] = []

        freq_mhz: float | None = None
        f_resp, lat = self._query(0x03)
        total_latency += lat
        if f_resp is not None and len(f_resp.data) == 5:
            try:
                freq_mhz = round(decode_bcd_frequency_hz(f_resp.data) / 1_000_000.0, 6)
            except ValueError:
                missing.append("frequency")
        else:
            missing.append("frequency")

        mode: str | None = None
        m_resp, lat = self._query(0x04)
        total_latency += lat
        if m_resp is not None and m_resp.data:
            mode = decode_civ_mode(m_resp.data)
        else:
            missing.append("mode")

        squelch: bool | None = None
        sq_resp, lat = self._query(0x15, 0x01)
        total_latency += lat
        if sq_resp is not None and len(sq_resp.data) >= 1:
            squelch = sq_resp.data[0] != 0
        else:
            missing.append("squelch")

        smeter: int | None = None
        sm_resp, lat = self._query(0x15, 0x02)
        total_latency += lat
        if sm_resp is not None and len(sm_resp.data) == 2:
            try:
                smeter = decode_bcd_u16(sm_resp.data)
            except ValueError:
                missing.append("smeter")
        else:
            missing.append("smeter")

        src_name = getattr(self.transport, "source_name", "civ_live_mock")
        return CivTelemetrySample(
            sample_index=sample_index,
            source=src_name,
            frequency_mhz=freq_mhz,
            mode=mode,
            squelch_open=squelch,
            smeter_relative_255=smeter,
            receiver_attribution="MAIN (unverified SUB attribution in Dual Watch)",
            latency_ms=round(total_latency, 2),
            complete=not missing,
            missing_fields=tuple(missing),
        )

    def poll_or_fallback(
        self,
        *,
        count: int = 5,
        fallback_entries: Sequence[LogEntry] = (),
    ) -> CivPollReport:
        """Poll read-only CI-V when transport is present; otherwise fall back to imported ST-01 logs."""
        if self.transport is None:
            fb_samples = [
                CivTelemetrySample(
                    sample_index=idx,
                    source="imported_log_fallback",
                    frequency_mhz=e.frequency_mhz,
                    mode=e.mode,
                    squelch_open=True if e.frequency_mhz is not None else None,
                    smeter_relative_255=None,
                    receiver_attribution=e.receiver or "unknown (log export)",
                    latency_ms=None,
                    complete=not e.incomplete,
                    missing_fields=("smeter_numeric",) + (("incomplete",) if e.incomplete else ()),
                    timestamp_iso=e.timestamp_iso,
                )
                for idx, e in enumerate(fallback_entries)
            ]
            complete = sum(1 for s in fb_samples if s.complete)
            return CivPollReport(
                samples=tuple(fb_samples),
                source="imported_log_fallback",
                total_polls=len(fb_samples),
                complete_polls=complete,
                missing_sample_count=len(fb_samples) - complete,
                latency_min_ms=None,
                latency_avg_ms=None,
                latency_max_ms=None,
                receiver_attribution_note=(
                    "Live CI-V transport unavailable; using imported ST-01 microSD log fallback."
                ),
            )

        samples = [self.poll_once(i) for i in range(count)]
        latencies = [s.latency_ms for s in samples if s.latency_ms is not None]
        complete = sum(1 for s in samples if s.complete)
        src_name = getattr(self.transport, "source_name", "civ_live_mock")
        return CivPollReport(
            samples=tuple(samples),
            source=src_name,
            total_polls=len(samples),
            complete_polls=complete,
            missing_sample_count=len(samples) - complete,
            latency_min_ms=min(latencies) if latencies else None,
            latency_avg_ms=round(sum(latencies) / len(latencies), 2) if latencies else None,
            latency_max_ms=max(latencies) if latencies else None,
            receiver_attribution_note=(
                "Standard CI-V 0x03/0x04/0x15 queries report the active MAIN band; "
                "Dual-Watch SUB receiver attribution and real USB/BT jitter require owner-approved hardware measurement."
            ),
        )


_VALID_PORT_RE = re.compile(
    r"^(?:COM[1-9]\d{0,2}|/dev/(?:ttyUSB|ttyACM|ttyS|cu\.)[A-Za-z0-9._-]+|mock://[A-Za-z0-9._-]+)$",
    re.IGNORECASE,
)


def validate_serial_port_name(port: str) -> str:
    """Validate a local serial port identifier (COMx on Windows or /dev/tty* on POSIX)."""
    cleaned = (port or "").strip()
    if not cleaned or not _VALID_PORT_RE.match(cleaned):
        raise ValueError(
            f"Unsupported serial port identifier {port!r}; expected COM1..COM256 or /dev/ttyUSB*/ttyACM*/cu.*"
        )
    return cleaned


class SerialPortLike(Protocol):
    is_open: bool

    def write(self, data: bytes) -> int: ...
    def read(self, size: int = 1) -> bytes: ...
    def reset_input_buffer(self) -> None: ...
    def close(self) -> None: ...


class SerialCivTransport:
    """Read-only USB CI-V serial transport with strict allowlist, echo filtering, timeouts, and reconnect.

    Uses optional `pyserial` by default or any injected `port_factory` for deterministic mock tests.
    Hard-blocks all PTT, retuning, settings-write, and undocumented commands before writing a single byte.
    """

    source_name = "civ_usb_serial"

    def __init__(
        self,
        port: str,
        *,
        baudrate: int = 19200,
        timeout_s: float = 0.35,
        radio_addr: int = CIV_DEFAULT_RADIO_ADDR,
        host_addr: int = CIV_DEFAULT_HOST_ADDR,
        auto_reconnect: bool = True,
        port_factory: Callable[[str, int, float], SerialPortLike] | None = None,
    ):
        self.port_name = validate_serial_port_name(port)
        if baudrate not in (4800, 9600, 19200):
            raise ValueError(f"Unsupported ID-52A/E CI-V baudrate {baudrate}; expected 4800, 9600, or 19200")
        if timeout_s <= 0:
            raise ValueError("timeout_s must be positive")
        self.baudrate = baudrate
        self.timeout_s = timeout_s
        self.radio_addr = radio_addr
        self.host_addr = host_addr
        self.auto_reconnect = auto_reconnect
        self._port_factory = port_factory or self._default_pyserial_factory
        self._port: SerialPortLike | None = None

        self.connected = False
        self.disconnect_count = 0
        self.reconnect_count = 0
        self.timeout_count = 0
        self.echo_frames_discarded = 0
        self.queries_sent = 0
        self.last_error: str | None = None

    @staticmethod
    def _default_pyserial_factory(port: str, baudrate: int, timeout_s: float) -> SerialPortLike:
        raise RuntimeError(
            "Live hardware USB serial access is disabled during the offline phase (AGENTS.md). "
            "Use MockCivTransport or pass an injected mock port_factory for offline testing."
        )

    def connect(self) -> None:
        if self._port is not None and getattr(self._port, "is_open", False):
            self.connected = True
            return
        self._port = self._port_factory(self.port_name, self.baudrate, self.timeout_s)
        self.connected = True
        self.last_error = None

    def close(self) -> None:
        if self._port is not None:
            try:
                self._port.close()
            except OSError:
                pass
        self._port = None
        self.connected = False

    def _handle_disconnect(self, reason: str) -> None:
        self.disconnect_count += 1
        self.last_error = reason
        self.close()

    def _read_one_frame(self, max_bytes: int = 96) -> bytes | None:
        assert self._port is not None
        buf = bytearray()
        started = False
        for _ in range(max_bytes):
            chunk = self._port.read(1)
            if not chunk:
                return None
            b = chunk[0]
            if not started:
                if b == 0xFE:
                    buf.append(b)
                    if len(buf) == 2:
                        started = True
                else:
                    buf.clear()
                continue
            if len(buf) == 2 and b == 0xFE:
                # Skip extra leading 0xFE wake-up preamble bytes emitted on real CI-V buses.
                continue
            buf.append(b)
            if b == CIV_EOM:
                return bytes(buf)
        return None

    def exchange(self, frame: bytes) -> tuple[bytes | None, float]:
        # Defense-in-depth: validate complete outgoing frame and emit ONLY canonical bytes.
        _, outgoing = validate_readonly_query_frame(frame)

        t0 = time.perf_counter()
        if not self.connected or self._port is None:
            if not self.auto_reconnect and self.disconnect_count > 0:
                return None, round((time.perf_counter() - t0) * 1000.0, 2)
            try:
                was_disconnected = self.disconnect_count > 0
                self.connect()
                if was_disconnected:
                    self.reconnect_count += 1
            except OSError as exc:
                self._handle_disconnect(f"connect failed: {exc}")
                return None, round((time.perf_counter() - t0) * 1000.0, 2)

        assert self._port is not None
        try:
            self._port.reset_input_buffer()
            self._port.write(outgoing)
            self.queries_sent += 1
            # Discard up to 2 local CI-V echo frames before returning the radio's response.
            for _ in range(3):
                resp = self._read_one_frame()
                if resp is None:
                    self.timeout_count += 1
                    return None, round((time.perf_counter() - t0) * 1000.0, 2)
                try:
                    parsed = parse_civ_frame(resp)
                except ValueError:
                    continue
                if parsed.dst == self.radio_addr and parsed.src == self.host_addr:
                    self.echo_frames_discarded += 1
                    continue
                if parsed.dst in (self.host_addr, 0x00) and parsed.src == self.radio_addr:
                    return resp, round((time.perf_counter() - t0) * 1000.0, 2)
            self.timeout_count += 1
            return None, round((time.perf_counter() - t0) * 1000.0, 2)
        except OSError as exc:
            self._handle_disconnect(f"serial I/O error: {exc}")
            return None, round((time.perf_counter() - t0) * 1000.0, 2)

    def status(self) -> dict:
        return {
            "port": self.port_name,
            "baudrate": self.baudrate,
            "timeout_s": self.timeout_s,
            "connected": self.connected,
            "disconnect_count": self.disconnect_count,
            "reconnect_count": self.reconnect_count,
            "timeout_count": self.timeout_count,
            "echo_frames_discarded": self.echo_frames_discarded,
            "queries_sent": self.queries_sent,
            "last_error": self.last_error,
            "readonly_enforced": True,
        }

