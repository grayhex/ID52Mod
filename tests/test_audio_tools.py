from importlib.util import find_spec
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.audio_tools import (
    compute_af_scope,
    compute_spectrogram,
    detect_ctcss_tone,
    generate_synthetic_wav,
    read_pcm_wav,
    render_audio_analysis_png,
)


class AudioToolsTests(unittest.TestCase):
    def test_ctcss_detection_af_scope_and_spectrogram_on_synthetic_wav(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "test_1khz_ctcss_88_5.wav"
            generate_synthetic_wav(
                wav_path,
                sample_rate_hz=8000,
                duration_s=1.0,
                tones_hz=((1000.0, 0.55),),
                ctcss_hz=88.5,
                ctcss_amp=0.22,
                noise_amp=0.01,
            )
            audio = read_pcm_wav(wav_path)
            lim = audio.limitations()
            self.assertEqual(lim.sample_rate_hz, 8000)
            self.assertEqual(lim.nyquist_hz, 4000.0)
            self.assertFalse(lim.raw_discriminator_or_iq_available)

            ctcss = detect_ctcss_tone(audio)
            self.assertEqual(ctcss.detected_hz, 88.5)
            self.assertGreater(ctcss.snr_db, 12.0)

            scope = compute_af_scope(audio)
            self.assertIsNotNone(scope.dominant_af_hz)
            self.assertAlmostEqual(scope.dominant_af_hz, 1000.0, delta=6.0)
            self.assertGreater(scope.rms_amplitude, 0.3)

            spec = compute_spectrogram(audio)
            self.assertGreater(len(spec.times_s), 5)
            self.assertGreater(len(spec.freqs_hz), 10)
            # Peak spectrogram bin in middle frame must be near 1000 Hz
            mid_row = spec.power_db[len(spec.power_db) // 2]
            peak_bin = max(range(len(mid_row)), key=lambda idx: mid_row[idx])
            self.assertAlmostEqual(spec.freqs_hz[peak_bin], 1000.0, delta=90.0)

    def test_ctcss_returns_none_on_audio_without_subaudible_tone(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "no_ctcss.wav"
            generate_synthetic_wav(
                wav_path,
                sample_rate_hz=8000,
                duration_s=0.6,
                tones_hz=((1200.0, 0.4),),
                ctcss_hz=None,
                noise_amp=0.02,
            )
            audio = read_pcm_wav(wav_path)
            ctcss = detect_ctcss_tone(audio)
            self.assertIsNone(ctcss.detected_hz)

    @unittest.skipUnless(find_spec("PIL"), "requires Pillow")
    def test_render_audio_analysis_png_both_themes(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "tone.wav"
            generate_synthetic_wav(
                wav_path,
                sample_rate_hz=8000,
                duration_s=0.5,
                tones_hz=((1500.0, 0.5),),
                ctcss_hz=123.0,
            )
            audio = read_pcm_wav(wav_path)
            scope = compute_af_scope(audio)
            spec = compute_spectrogram(audio)
            ctcss = detect_ctcss_tone(audio)
            for theme in ("night", "day"):
                out_png = Path(tmp) / f"analysis-{theme}.png"
                img = render_audio_analysis_png(audio, scope, spec, ctcss, out_path=out_png, theme=theme)
                self.assertEqual(img.size, (640, 420))
                self.assertTrue(out_png.is_file())


if __name__ == "__main__":
    unittest.main()
