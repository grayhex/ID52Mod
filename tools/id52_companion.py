#!/usr/bin/env python3
"""Unified host-side CLI for P1 Companion Scanner Tools (ST-01 through ST-07).

Operates strictly offline on owner-exported local microSD logs/CSV/WAV files, synthetic
fixtures, or mocked read-only CI-V telemetry. Never writes to radio hardware, never alters
transmit/calibration parameters, and never issues PTT/retuning commands.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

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
from id52mod.channelbook import ChannelBook, plan_channels_by_location
from id52mod.repeater_merge import merge_repeater_csv_files
from id52mod.civ_telemetry import CIV_CAPABILITY_MATRIX, CivTelemetryPoller, MockCivTransport
from id52mod.companion_io import (
    build_synthetic_memory_csv,
    build_synthetic_nmea_log,
    build_synthetic_qso_log_csv,
    inspect_sd_directory,
    parse_nmea_log,
    parse_qso_log_csv,
    read_csv_text_strict,
    scan_wav_recordings,
)
from id52mod.studio import RFActivityStudio


def _cmd_inventory(args: argparse.Namespace) -> int:
    report = inspect_sd_directory(Path(args.sd_dir))
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


def _cmd_studio(args: argparse.Namespace) -> int:
    studio = RFActivityStudio(wav_tolerance_s=args.wav_tol, gps_tolerance_s=args.gps_tol)
    if args.synthetic:
        _, entries = parse_qso_log_csv(build_synthetic_qso_log_csv())
        studio.import_entries(entries)
        studio.import_gps_fixes(parse_nmea_log(build_synthetic_nmea_log()).fixes)
    else:
        for csv_file in args.logs or []:
            try:
                text, _ = read_csv_text_strict(csv_file, encoding=args.encoding)
            except ValueError as exc:
                raise SystemExit(f"Error: {exc}") from exc
            _, entries = parse_qso_log_csv(text, source_kind="qso_log")
            studio.import_entries(entries)
        for gps_file in args.gps or []:
            text = Path(gps_file).read_text(encoding="utf-8", errors="replace")
            studio.import_gps_fixes(parse_nmea_log(text).fixes)
        if args.wav_dir:
            studio.import_wavs(scan_wav_recordings(Path(args.wav_dir)))

    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "activity.csv").write_text(studio.export_activity_csv(), encoding="utf-8")
    (outdir / "studio.html").write_text(studio.export_studio_html(), encoding="utf-8")
    summary = {
        "sessions": len(studio.sessions()),
        "duplicates_skipped": studio.duplicates_skipped,
        "frequencies": [asdict(h) for h in studio.aggregate_by_frequency()],
        "outputs": {
            "csv": str(outdir / "activity.csv"),
            "html": str(outdir / "studio.html"),
        },
    }
    (outdir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


def _cmd_channelbook(args: argparse.Namespace) -> int:
    source_encoding = "synthetic"
    if args.synthetic:
        book = ChannelBook.from_memory_csv(build_synthetic_memory_csv())
    else:
        if not args.csv:
            raise SystemExit("Error: provide --csv PATH or pass --synthetic")
        try:
            text, source_encoding = read_csv_text_strict(args.csv, encoding=args.encoding)
        except ValueError as exc:
            raise SystemExit(f"Error: {exc}") from exc
        book = ChannelBook.from_memory_csv(text)
    issues = book.validate()
    result = {
        "source_encoding": source_encoding,
        "channel_count": len(book),
        "validation_issues": [asdict(i) for i in issues],
        "search_matches": [asdict(e) for e in book.search(args.query or "")],
    }
    if args.export_csv:
        out_csv = Path(args.export_csv)
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        out_csv.write_text(book.export_compatible_csv(strict=False), encoding="utf-8")
        result["exported_csv"] = str(out_csv)
    print(json.dumps(result, indent=2))
    return 0


def _cmd_plan_location(args: argparse.Namespace) -> int:
    if args.synthetic:
        book = ChannelBook.from_memory_csv(build_synthetic_memory_csv())
        fixes = parse_nmea_log(build_synthetic_nmea_log()).fixes if args.lat is None else ()
    else:
        if not args.csv:
            raise SystemExit("Error: provide --csv PATH or pass --synthetic")
        try:
            csv_text, _ = read_csv_text_strict(args.csv, encoding=args.encoding)
        except ValueError as exc:
            raise SystemExit(f"Error: {exc}") from exc
        book = ChannelBook.from_memory_csv(csv_text)
        fixes = parse_nmea_log(Path(args.gps).read_text(encoding="utf-8", errors="replace")).fixes if args.gps else ()

    plan = plan_channels_by_location(
        book,
        origin_lat=args.lat,
        origin_lon=args.lon,
        gps_fixes=fixes,
        radius_km=args.radius_km,
    )
    payload = {
        "origin_lat": plan.origin_lat,
        "origin_lon": plan.origin_lon,
        "origin_source": plan.origin_source,
        "radius_km": plan.radius_km,
        "suggested_profile_name": plan.suggested_profile_name,
        "skipped_without_coords": plan.skipped_without_coords,
        "deduplicated_count": plan.deduplicated_count,
        "memory_usage": plan.memory_usage,
        "writes_to_radio": plan.writes_to_radio,
        "matched": [
            {"name": e.name, "frequency_mhz": e.frequency_mhz, "mode": e.mode, "distance_km": d}
            for e, d in plan.matched_channels
        ],
    }
    print(json.dumps(payload, indent=2))
    return 0


def _cmd_discovery(args: argparse.Namespace) -> int:
    studio = RFActivityStudio()
    if args.synthetic:
        _, entries = parse_qso_log_csv(build_synthetic_qso_log_csv())
        studio.import_entries(entries)
        book = ChannelBook.from_memory_csv(build_synthetic_memory_csv())
    else:
        if not args.log or not args.catalog:
            raise SystemExit("Error: provide both --log PATH and --catalog PATH, or pass --synthetic")
        try:
            log_text, _ = read_csv_text_strict(args.log, encoding=args.encoding)
            cat_text, _ = read_csv_text_strict(args.catalog, encoding=args.encoding)
        except ValueError as exc:
            raise SystemExit(f"Error: {exc}") from exc
        _, entries = parse_qso_log_csv(log_text)
        studio.import_entries(entries)
        book = ChannelBook.from_memory_csv(cat_text)
        if args.wav_dir:
            studio.import_wavs(scan_wav_recordings(Path(args.wav_dir)))

    report = studio.discovery_report(book)
    print(json.dumps(asdict(report), indent=2))
    return 0


def _cmd_civ_poll(args: argparse.Namespace) -> int:
    if args.fallback:
        _, entries = parse_qso_log_csv(build_synthetic_qso_log_csv())
        poller = CivTelemetryPoller(None)
        report = poller.poll_or_fallback(fallback_entries=entries)
    else:
        transport = MockCivTransport(
            frequency_hz=int(round(args.freq_mhz * 1_000_000)),
            smeter_255=args.smeter,
            drop_every_n=args.drop_every,
        )
        poller = CivTelemetryPoller(transport)
        report = poller.poll_or_fallback(count=args.count)
    payload = {
        "capability_matrix_entries": len(CIV_CAPABILITY_MATRIX),
        "report": asdict(report),
    }
    print(json.dumps(payload, indent=2))
    return 0


def _cmd_repeater_merge(args: argparse.Namespace) -> int:
    try:
        report = merge_repeater_csv_files(
            args.user_csv,
            args.upstream_csv,
            out_csv_path=None if args.dry_run else args.out,
            encoding=args.encoding,
        )
    except ValueError as exc:
        raise SystemExit(f"Error: {exc}") from exc
    payload = report.to_dict()
    payload["dry_run"] = bool(args.dry_run)
    if args.out and not args.dry_run:
        payload["output_csv"] = str(args.out)
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if report.ok else 1


def _cmd_audio_analyze(args: argparse.Namespace) -> int:
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    if args.synthetic:
        wav_path = outdir / "synthetic-af-ctcss.wav"
        generate_synthetic_wav(
            wav_path,
            sample_rate_hz=8000,
            duration_s=1.0,
            tones_hz=((1000.0, 0.5), (1750.0, 0.2)),
            ctcss_hz=88.5,
            ctcss_amp=0.25,
            noise_amp=0.015,
        )
    else:
        if not args.wav:
            raise SystemExit("Error: provide --wav PATH or pass --synthetic")
        wav_path = Path(args.wav)

    audio = read_pcm_wav(wav_path)
    scope = compute_af_scope(audio)
    spec = compute_spectrogram(audio)
    ctcss = detect_ctcss_tone(audio)
    png_path = outdir / f"af-analysis-{args.theme}.png"
    render_audio_analysis_png(audio, scope, spec, ctcss, out_path=png_path, theme=args.theme)
    payload = {
        "wav": str(wav_path),
        "limitations": asdict(audio.limitations()),
        "af_scope": {
            "peak_amplitude": scope.peak_amplitude,
            "rms_amplitude": scope.rms_amplitude,
            "rms_dbfs": scope.rms_dbfs,
            "dominant_af_hz": scope.dominant_af_hz,
        },
        "ctcss": asdict(ctcss),
        "spectrogram_shape": [len(spec.times_s), len(spec.freqs_hz)],
        "png": str(png_path),
    }
    print(json.dumps(payload, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="ID52Mod host-side Companion Scanner Tools (ST-01..ST-07).")
    sub = p.add_subparsers(dest="command", required=True)

    p_inv = sub.add_parser("inventory", help="ST-01: Read-only inventory of a local microSD export folder.")
    p_inv.add_argument("sd_dir", help="Local copied ID-52 microSD directory.")
    p_inv.set_defaults(func=_cmd_inventory)

    p_st = sub.add_parser("studio", help="ST-02: Build offline ID52 Studio RF activity CSV/HTML report.")
    p_st.add_argument("--synthetic", action="store_true", help="Use deterministic synthetic fixtures.")
    p_st.add_argument("--logs", nargs="*", help="QSO/RX log CSV files.")
    p_st.add_argument("--gps", nargs="*", help="NMEA-0183 GPS log files.")
    p_st.add_argument("--wav-dir", help="Local VoiceRec WAV directory.")
    p_st.add_argument("--wav-tol", type=float, default=5.0)
    p_st.add_argument("--gps-tol", type=float, default=60.0)
    p_st.add_argument("--encoding", default="auto", help="CSV input encoding (default: auto [utf-8-sig, cp932]).")
    p_st.add_argument("--out", required=True, help="Output directory for studio.html and activity.csv.")
    p_st.set_defaults(func=_cmd_studio)

    p_cb = sub.add_parser("channelbook", help="ST-03: Validate, search, and export a ChannelBook CSV subset.")
    p_cb.add_argument("--synthetic", action="store_true")
    p_cb.add_argument("--csv", help="Input memory CSV.")
    p_cb.add_argument("--encoding", default="auto", help="CSV input encoding (default: auto [utf-8-sig, cp932]).")
    p_cb.add_argument("--query", default="")
    p_cb.add_argument("--export-csv", help="Optional CS-52-compatible CSV export path.")
    p_cb.set_defaults(func=_cmd_channelbook)

    p_loc = sub.add_parser("plan-location", help="ST-04: Radius-based offline channel planner.")
    p_loc.add_argument("--synthetic", action="store_true")
    p_loc.add_argument("--csv", help="Input memory CSV.")
    p_loc.add_argument("--encoding", default="auto", help="CSV input encoding (default: auto [utf-8-sig, cp932]).")
    p_loc.add_argument("--gps", help="Optional NMEA GPS log for origin fix.")
    p_loc.add_argument("--lat", type=float, default=None)
    p_loc.add_argument("--lon", type=float, default=None)
    p_loc.add_argument("--radius-km", type=float, default=40.0)
    p_loc.set_defaults(func=_cmd_plan_location)

    p_disc = sub.add_parser("discovery", help="ST-05: Compare observed RF logs against a ChannelBook catalog.")
    p_disc.add_argument("--synthetic", action="store_true")
    p_disc.add_argument("--log", help="QSO/RX log CSV.")
    p_disc.add_argument("--catalog", help="ChannelBook memory CSV.")
    p_disc.add_argument("--encoding", default="auto", help="CSV input encoding (default: auto [utf-8-sig, cp932]).")
    p_disc.add_argument("--wav-dir", help="Optional VoiceRec WAV folder.")
    p_disc.set_defaults(func=_cmd_discovery)

    p_civ = sub.add_parser("civ-poll", help="ST-06: Read-only mocked CI-V telemetry poll or ST-01 fallback.")
    p_civ.add_argument("--fallback", action="store_true", help="Demonstrate imported ST-01 log fallback.")
    p_civ.add_argument("--count", type=int, default=3)
    p_civ.add_argument("--freq-mhz", type=float, default=145.5)
    p_civ.add_argument("--smeter", type=int, default=140)
    p_civ.add_argument("--drop-every", type=int, default=0)
    p_civ.set_defaults(func=_cmd_civ_poll)

    p_aud = sub.add_parser("audio-analyze", help="ST-07: Host-side AF Scope, Spectrogram, and CTCSS detector.")
    p_aud.add_argument("--synthetic", action="store_true")
    p_aud.add_argument("--wav", help="Local PCM WAV file to analyze.")
    p_aud.add_argument("--out", required=True, help="Output directory for analysis PNG.")
    p_aud.add_argument("--theme", choices=("night", "day"), default="night")
    p_aud.set_defaults(func=_cmd_audio_analyze)

    p_rm = sub.add_parser(
        "repeater-merge",
        help="Beta 8 (#68 / #64): Order-preserving ID-52 Repeater List CSV import/merge.",
    )
    p_rm.add_argument("--user-csv", required=True, help="Owner-exported ID-52 Repeater List CSV.")
    p_rm.add_argument("--upstream-csv", required=True, help="Upstream Repeater List CSV to merge.")
    p_rm.add_argument("--out", help="Separate output CSV path (original inputs are never modified).")
    p_rm.add_argument("--encoding", default="auto", help="CSV input encoding (default: auto [utf-8-sig, cp932]).")
    p_rm.add_argument("--dry-run", action="store_true", help="Preview matches/conflicts/capacity without writing.")
    p_rm.set_defaults(func=_cmd_repeater_merge)

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
