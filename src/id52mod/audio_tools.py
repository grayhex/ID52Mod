"""ST-07: Host-side Audio Tools — AF Scope, Spectrogram, and CTCSS / Tone Visualization.

Pure-Python DSP (zero numpy/scipy dependency) operating on synthetic signals, owner-supplied
local WAV files, or documented USB audio captures.

Explicit signal-path boundary:
- Operates strictly on demodulated audio (AF), NOT raw discriminator output or RF I/Q samples.
- Frequency visibility is bounded by Nyquist (sample_rate_hz / 2) and the transceiver's
  voice-bandpass audio path (~300–3000 Hz; sub-audible CTCSS 67.0–254.1 Hz may be attenuated
  by the stock radio high-pass audio filter unless captured pre-HPF).
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
import struct
from typing import Sequence
import wave

# All 50 standard EIA / ID-52A/E CTCSS sub-audible tones (Hz)
CTCSS_TONES_HZ: tuple[float, ...] = (
    67.0, 69.3, 71.9, 74.4, 77.0, 79.7, 82.5, 85.4, 88.5, 91.5,
    94.8, 97.4, 100.0, 103.5, 107.2, 110.9, 114.8, 118.8, 123.0, 127.3,
    131.8, 136.5, 141.3, 146.2, 151.4, 156.7, 159.8, 162.2, 165.5, 167.9,
    171.3, 173.8, 177.3, 179.9, 183.5, 186.2, 189.9, 192.8, 196.6, 199.5,
    203.5, 206.5, 210.7, 218.1, 225.7, 229.1, 233.6, 241.8, 250.3, 254.1,
)


@dataclass(frozen=True)
class AudioPathLimitations:
    sample_rate_hz: int
    nyquist_hz: float
    channels: int
    sample_width_bytes: int
    duration_s: float
    raw_discriminator_or_iq_available: bool = False
    bandpass_caveat: str = (
        "Host-side AF analysis only (no raw discriminator or RF I/Q access). "
        "Stock radio AF/USB voice bandpass (~300-3000 Hz) may attenuate sub-audible "
        "CTCSS tones (<255 Hz) and cuts off frequencies above Nyquist."
    )


@dataclass(frozen=True)
class PcmAudio:
    sample_rate_hz: int
    channels: int
    sample_width_bytes: int
    samples: tuple[float, ...]  # mono normalized [-1.0, 1.0]

    @property
    def duration_s(self) -> float:
        return len(self.samples) / self.sample_rate_hz if self.sample_rate_hz > 0 else 0.0

    def limitations(self) -> AudioPathLimitations:
        return AudioPathLimitations(
            sample_rate_hz=self.sample_rate_hz,
            nyquist_hz=self.sample_rate_hz / 2.0,
            channels=self.channels,
            sample_width_bytes=self.sample_width_bytes,
            duration_s=round(self.duration_s, 4),
        )


@dataclass(frozen=True)
class CtcssDetection:
    detected_hz: float | None
    snr_db: float
    candidate_powers: tuple[tuple[float, float], ...]  # top 5 (hz, power)
    note: str


@dataclass(frozen=True)
class AfScopeResult:
    peak_amplitude: float
    rms_amplitude: float
    rms_dbfs: float
    dominant_af_hz: float | None
    envelope_min: tuple[float, ...]
    envelope_max: tuple[float, ...]


@dataclass(frozen=True)
class SpectrogramResult:
    times_s: tuple[float, ...]
    freqs_hz: tuple[float, ...]
    power_db: tuple[tuple[float, ...], ...]  # shape: [time_frames][freq_bins]


def generate_synthetic_wav(
    path: Path,
    *,
    sample_rate_hz: int = 8000,
    duration_s: float = 1.0,
    tones_hz: Sequence[tuple[float, float]] = ((1000.0, 0.5),),
    ctcss_hz: float | None = None,
    ctcss_amp: float = 0.25,
    noise_amp: float = 0.0,
) -> Path:
    """Synthesize a deterministic 16-bit mono PCM WAV fixture for offline AF/CTCSS tests."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    nframes = max(1, int(round(sample_rate_hz * duration_s)))
    # Deterministic simple LCG for reproducible low-level noise if requested
    seed = 0x12345678
    frames = bytearray(nframes * 2)
    two_pi = 2.0 * math.pi
    for i in range(nframes):
        t = i / sample_rate_hz
        val = 0.0
        for freq, amp in tones_hz:
            val += amp * math.sin(two_pi * freq * t)
        if ctcss_hz is not None:
            val += ctcss_amp * math.sin(two_pi * ctcss_hz * t)
        if noise_amp > 0.0:
            seed = (1103515245 * seed + 12345) & 0x7FFFFFFF
            val += noise_amp * ((seed / 0x7FFFFFFF) * 2.0 - 1.0)
        clamped = max(-1.0, min(1.0, val))
        struct.pack_into("<h", frames, i * 2, int(round(clamped * 32767)))

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate_hz)
        wf.writeframes(bytes(frames))
    return path


def read_pcm_wav(path: Path) -> PcmAudio:
    """Read an uncompressed 8-bit or 16-bit PCM WAV file into mono normalized floats."""
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    if sw not in (1, 2):
        raise ValueError(f"Unsupported WAV sample width {sw} bytes (expected 1 or 2)")

    samples: list[float] = []
    if sw == 2:
        ints = struct.unpack(f"<{nframes * ch}h", raw)
        if ch == 1:
            samples = [v / 32768.0 for v in ints]
        else:
            for i in range(0, len(ints), ch):
                samples.append(sum(ints[i:i + ch]) / (ch * 32768.0))
    else:
        if ch == 1:
            samples = [(b - 128) / 128.0 for b in raw]
        else:
            for i in range(0, len(raw), ch):
                samples.append(sum(raw[i:i + ch]) / (ch * 128.0) - 1.0)

    return PcmAudio(sample_rate_hz=sr, channels=ch, sample_width_bytes=sw, samples=tuple(samples))


def goertzel_power(samples: Sequence[float], sample_rate_hz: int, target_hz: float) -> float:
    """Compute Hann-windowed normalized Goertzel power at an exact arbitrary frequency (Hz)."""
    n = len(samples)
    if n < 4 or sample_rate_hz <= 0 or target_hz <= 0 or target_hz >= sample_rate_hz / 2.0:
        return 0.0
    omega = 2.0 * math.pi * target_hz / sample_rate_hz
    coeff = 2.0 * math.cos(omega)
    s1 = 0.0
    s2 = 0.0
    inv_nm1 = 2.0 * math.pi / (n - 1)
    for i, x in enumerate(samples):
        w = 0.5 * (1.0 - math.cos(inv_nm1 * i))
        s0 = x * w + coeff * s1 - s2
        s2 = s1
        s1 = s0
    power = s1 * s1 + s2 * s2 - coeff * s1 * s2
    return max(0.0, power) / (n * n)


def detect_ctcss_tone(
    audio: PcmAudio,
    *,
    min_snr_db: float = 8.0,
    max_samples: int = 8000,
) -> CtcssDetection:
    """Detect the strongest standard EIA CTCSS tone (67.0-254.1 Hz) using Goertzel SNR."""
    if not audio.samples or audio.sample_rate_hz < 600:
        return CtcssDetection(None, 0.0, (), "Audio too short or sample rate too low for CTCSS.")

    seg = audio.samples[:max_samples]
    scored = [(tone, goertzel_power(seg, audio.sample_rate_hz, tone)) for tone in CTCSS_TONES_HZ]
    scored.sort(key=lambda pair: pair[1], reverse=True)
    best_hz, best_pwr = scored[0]

    # Estimate sub-audible floor using median of non-adjacent CTCSS bins
    other_pwrs = sorted(p for hz, p in scored[1:] if abs(hz - best_hz) >= 5.0)
    noise_floor = other_pwrs[len(other_pwrs) // 2] if other_pwrs else 1e-12
    snr_db = 10.0 * math.log10((best_pwr + 1e-15) / (noise_floor + 1e-15))
    top5 = tuple((hz, round(p, 8)) for hz, p in scored[:5])

    if best_pwr < 1e-6 or snr_db < min_snr_db:
        return CtcssDetection(
            detected_hz=None,
            snr_db=round(snr_db, 2),
            candidate_powers=top5,
            note="No clear CTCSS tone above threshold (may be absent or attenuated by AF high-pass filter).",
        )
    return CtcssDetection(
        detected_hz=best_hz,
        snr_db=round(snr_db, 2),
        candidate_powers=top5,
        note=f"Detected EIA CTCSS {best_hz:.1f} Hz ({snr_db:.1f} dB over sub-audible floor).",
    )


def compute_af_scope(audio: PcmAudio, *, buckets: int = 128) -> AfScopeResult:
    """Compute AF Scope peak/RMS levels, waveform envelope, and dominant voice-band tone."""
    samples = audio.samples
    if not samples:
        return AfScopeResult(0.0, 0.0, -120.0, None, (), ())

    peak = max(abs(x) for x in samples)
    rms = math.sqrt(sum(x * x for x in samples) / len(samples))
    rms_dbfs = round(20.0 * math.log10(max(rms, 1e-6)), 2)

    n = len(samples)
    b = max(1, min(buckets, n))
    env_min: list[float] = []
    env_max: list[float] = []
    for i in range(b):
        s0 = (i * n) // b
        s1 = max(s0 + 1, ((i + 1) * n) // b)
        chunk = samples[s0:s1]
        env_min.append(round(min(chunk), 4))
        env_max.append(round(max(chunk), 4))

    # Dominant audible frequency via coarse+fine Goertzel sweep in 300..min(3400, Nyquist-100) Hz
    seg = samples[: min(len(samples), 2048)]
    hi_hz = min(3400.0, audio.sample_rate_hz * 0.48)
    best_hz: float | None = None
    best_pwr = 0.0
    if hi_hz > 320.0:
        freq = 300.0
        while freq <= hi_hz:
            p = goertzel_power(seg, audio.sample_rate_hz, freq)
            if p > best_pwr:
                best_pwr = p
                best_hz = freq
            freq += 25.0
        if best_hz is not None and best_pwr >= 1e-5:
            # Fine refinement +-25 Hz in 2 Hz steps
            fine_best = best_hz
            for df in range(-24, 25, 2):
                cand = best_hz + df
                if 300.0 <= cand <= hi_hz:
                    p = goertzel_power(seg, audio.sample_rate_hz, cand)
                    if p > best_pwr:
                        best_pwr = p
                        fine_best = cand
            best_hz = round(fine_best, 1)
        else:
            best_hz = None

    return AfScopeResult(
        peak_amplitude=round(peak, 4),
        rms_amplitude=round(rms, 4),
        rms_dbfs=rms_dbfs,
        dominant_af_hz=best_hz,
        envelope_min=tuple(env_min),
        envelope_max=tuple(env_max),
    )


def compute_spectrogram(
    audio: PcmAudio,
    *,
    window_size: int = 256,
    hop_size: int = 128,
    freq_bins: int = 48,
    max_freq_hz: float = 3500.0,
) -> SpectrogramResult:
    """Compute a pure-Python Hann-windowed spectrogram matrix (dB) over audible AF frequencies."""
    samples = audio.samples
    sr = audio.sample_rate_hz
    if len(samples) < window_size or sr <= 0:
        return SpectrogramResult((), (), ())

    nyquist = sr / 2.0
    top_hz = min(max_freq_hz, nyquist * 0.95)
    freqs = tuple(round((i + 1) * top_hz / freq_bins, 1) for i in range(freq_bins))
    # Cap time frames so host execution remains fast and deterministic on longer WAVs.
    total_frames = 1 + (len(samples) - window_size) // hop_size
    stride = max(1, total_frames // 96)

    times: list[float] = []
    matrix: list[tuple[float, ...]] = []
    for frame_idx in range(0, total_frames, stride):
        start = frame_idx * hop_size
        win = samples[start : start + window_size]
        times.append(round((start + window_size / 2.0) / sr, 4))
        row_db = tuple(
            round(10.0 * math.log10(goertzel_power(win, sr, f) + 1e-12), 2)
            for f in freqs
        )
        matrix.append(row_db)

    return SpectrogramResult(times_s=tuple(times), freqs_hz=freqs, power_db=tuple(matrix))


def render_audio_analysis_png(
    audio: PcmAudio,
    scope: AfScopeResult,
    spec: SpectrogramResult,
    ctcss: CtcssDetection,
    *,
    out_path: Path | None = None,
    theme: str = "night",
):
    """Render a host-side AF Scope + Spectrogram + CTCSS visualization PNG using Pillow."""
    from PIL import Image, ImageDraw, ImageFont

    day = theme == "day"
    bg = (250, 252, 251) if day else (14, 17, 22)
    panel = (238, 244, 243) if day else (22, 27, 34)
    border = (140, 165, 164) if day else (72, 82, 94)
    accent = (13, 122, 122) if day else (245, 166, 35)
    ink = (20, 32, 36) if day else (238, 220, 184)
    muted = (90, 110, 114) if day else (150, 148, 142)

    width, height = 640, 420
    img = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default()

    # Header & telemetry readout
    draw.rectangle((0, 0, width - 1, 30), fill=(216, 226, 224) if day else (34, 39, 46))
    ctcss_str = f"CTCSS: {ctcss.detected_hz:.1f} Hz ({ctcss.snr_db:.1f} dB)" if ctcss.detected_hz else "CTCSS: None"
    dom_str = f"Peak AF: {scope.dominant_af_hz:.0f} Hz" if scope.dominant_af_hz else "Peak AF: --"
    hdr = f"ID52 AF TOOLS · {audio.sample_rate_hz} Hz · {audio.duration_s:.2f}s · RMS {scope.rms_dbfs:.1f} dBFS · {dom_str} · {ctcss_str}"
    draw.text((10, 9), hdr, font=font, fill=ink)

    # Panel 1: AF Scope waveform (y=42..172)
    wx0, wy0, wx1, wy1 = 16, 42, 624, 172
    draw.rectangle((wx0, wy0, wx1, wy1), fill=panel, outline=border)
    mid_y = (wy0 + wy1) // 2
    draw.line((wx0 + 1, mid_y, wx1 - 1, mid_y), fill=border)
    draw.text((wx0 + 6, wy0 + 4), "AF SCOPE (TIME DOMAIN)", font=font, fill=muted)
    nb = len(scope.envelope_min)
    if nb > 0:
        inner_w = wx1 - wx0 - 4
        half_h = (wy1 - wy0) // 2 - 14
        for i in range(nb):
            x = wx0 + 2 + (i * inner_w) // nb
            y_top = int(mid_y - scope.envelope_max[i] * half_h)
            y_bot = int(mid_y - scope.envelope_min[i] * half_h)
            draw.line((x, y_top, x, max(y_top, y_bot)), fill=accent)

    # Panel 2: Spectrogram heatmap (y=186..378)
    sx0, sy0, sx1, sy1 = 16, 186, 624, 378
    draw.rectangle((sx0, sy0, sx1, sy1), fill=panel, outline=border)
    nt = len(spec.power_db)
    nf = len(spec.freqs_hz)
    if nt > 0 and nf > 0:
        flat = [v for row in spec.power_db for v in row]
        vmax = max(flat)
        vmin = max(vmax - 55.0, min(flat))
        span = max(1.0, vmax - vmin)
        pw = sx1 - sx0 - 2
        ph = sy1 - sy0 - 18
        for ti, row in enumerate(spec.power_db):
            x0 = sx0 + 1 + (ti * pw) // nt
            x1 = max(x0, sx0 + 1 + ((ti + 1) * pw) // nt - 1)
            for fi, db in enumerate(row):
                norm = max(0.0, min(1.0, (db - vmin) / span))
                # High-contrast Amber (night) or Teal (day) intensity ramp
                if day:
                    col = (
                        int(238 - norm * 220),
                        int(244 - norm * 120),
                        int(243 - norm * 115),
                    )
                else:
                    col = (
                        int(20 + norm * 235),
                        int(24 + (norm ** 1.2) * 165),
                        int(30 + (norm ** 2.4) * 70),
                    )
                y_bot = sy1 - 1 - (fi * ph) // nf
                y_top = min(y_bot, sy1 - 1 - ((fi + 1) * ph) // nf + 1)
                draw.rectangle((x0, y_top, x1, y_bot), fill=col)
    draw.text((sx0 + 6, sy0 + 3), f"SPECTROGRAM (0..{int(spec.freqs_hz[-1]) if nf else 0} Hz AF)", font=font, fill=ink)

    # Footer: Explicit hardware/signal-path caveat
    lim = audio.limitations()
    draw.text(
        (16, 392),
        f"AF ONLY (Nyquist {lim.nyquist_hz:.0f} Hz) · No raw discriminator/IQ · Radio AF HPF may attenuate CTCSS <255 Hz",
        font=font,
        fill=muted,
    )
    if out_path is not None:
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        img.save(out_path)
    return img
