"""Unified ID52Mod release pipeline: Builder + DAT Packer + BYOF .id52patch + Manifest (Issue #54)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil

from .beta_firmware import RadioFlashState, build_beta_dat, simulate_radio_update
from .builder import build as build_ui_artifacts, verify_source
from .byof_patch import apply_byof_patch, create_byof_patch
from .container import digest, read_source
from .release_config import get_release_entry, load_registry

RELEASE_MANIFEST_SCHEMA = 1


def build_release_bundle(
    source_path: Path,
    font_path: Path,
    out_dir: Path,
    *,
    release_id: str | None = None,
    registry_path: Path | None = None,
    accept_hardware_risk: bool = False,
    prev_beta_dat_path: Path | None = None,
) -> dict:
    """Run the unified end-to-end release build, BYOF patch generation, and verification.

    Outputs written to ``out_dir`` (which MUST be under ignored ``work/`` or a private temp dir):
      - ``<dat_filename>``          (local experimental DAT, never committed to Git)
      - ``<patch_filename>``        (compact zero-proprietary .id52patch BYOF package)
      - ``release-manifest.json``   (schema v1 release metadata, checksums, verification results)
      - ``build-report.json``       (detailed UI + native RX + radio updater simulation audit)
    """
    if not accept_hardware_risk:
        raise ValueError(
            "Building a flashable beta DAT requires explicit --accept-hardware-risk acknowledgement"
        )

    registry, entry = get_release_entry(release_id, path=registry_path)
    if bool(entry["native_beta4"]) and entry["id"] != registry["current_release"]:
        raise ValueError(
            f"Historical native release {entry['id']!r} cannot be rebuilt from the current "
            f"{registry['current_release']!r} native overlay (reusing historical Bank-0/Bank-1 markers "
            "for different code bytes breaks updater bank selection). Check out the corresponding "
            "release tag/commit to reproduce historical native builds."
        )
    src_release, _, src_manifest = verify_source(Path(source_path))
    stock_dat_raw = read_source(Path(source_path))
    if src_release != entry["base_release"]:
        raise ValueError(
            f"Release {entry['id']!r} targets official {entry['base_release']!r}, "
            f"but source is {src_release!r}"
        )
    expected_src_sha = registry["official_sources"][src_release]["dat_sha256"]
    if src_manifest["input_sha256"] != expected_src_sha:
        raise ValueError(
            f"Source DAT SHA-256 {src_manifest['input_sha256']} does not match registry "
            f"({expected_src_sha})"
        )

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ui_work = out_dir / "ui_artifacts"
    if ui_work.exists():
        shutil.rmtree(ui_work)

    # 1. Run UI Builder (generates patch.json, previews, UI-06 regression audit)
    prev_label = os.environ.get("ID52_BETA_LABEL")
    os.environ["ID52_BETA_LABEL"] = entry["label"]
    try:
        build_ui_artifacts(
            Path(source_path),
            Path(font_path),
            ui_work,
            profile=entry["profile"],
        )
    finally:
        if prev_label is None:
            os.environ.pop("ID52_BETA_LABEL", None)
        else:
            os.environ["ID52_BETA_LABEL"] = prev_label
    patch = json.loads((ui_work / "patch.json").read_text(encoding="utf-8"))

    # 2. Pack target DAT + run full radio-exact forward install & rollback simulation
    beta_dat, pack_report = build_beta_dat(
        Path(source_path),
        patch,
        bank0_version=entry["bank0_version"],
        bank1_version=entry["bank1_version"],
        native_beta4=bool(entry["native_beta4"]),
        font_path=Path(font_path),
        beta_label=entry["label"],
    )

    dat_path = out_dir / entry["dat_filename"]
    dat_path.write_bytes(beta_dat)

    # 3. Generate compact zero-proprietary .id52patch BYOF container
    patch_bytes, patch_header = create_byof_patch(
        stock_dat_raw,
        beta_dat,
        mod_version=entry["label"],
        release=src_release,
        native_rx_enabled=bool(entry["native_beta4"]),
        safe_mode_key=entry.get("safe_mode_key"),
    )
    patch_path = out_dir / entry["patch_filename"]
    patch_path.write_bytes(patch_bytes)

    # 4. Automated Python BYOF round-trip parity verification (bit-exact SHA-256)
    reconstructed_dat, roundtrip_info = apply_byof_patch(stock_dat_raw, patch_bytes)
    if reconstructed_dat != beta_dat:
        raise RuntimeError("BYOF .id52patch round-trip DAT does not match reference build bit-for-bit")

    # 5. Optional direct upgrade simulation from a prior beta DAT (e.g. Beta 4.5 -> Beta 4.9)
    prev_upgrade_sim = None
    if prev_beta_dat_path is not None:
        prev_raw = Path(prev_beta_dat_path).read_bytes()
        prev_state = RadioFlashState.from_dat(prev_raw)
        up_state, up_sim = simulate_radio_update(beta_dat, prev_state)
        if not up_sim["boot_block_untouched"] or not up_sim["post_boot_version_audit"]["passed"]:
            raise ValueError(f"Direct upgrade simulation from {prev_beta_dat_path.name} failed")
        if up_state.component1 != RadioFlashState.from_dat(beta_dat).component1:
            raise ValueError("Direct upgrade simulation final component1 mismatch")
        if up_state.component4 != RadioFlashState.from_dat(beta_dat).component4:
            raise ValueError("Direct upgrade simulation final component4 mismatch")
        prev_upgrade_sim = {
            "from_file": prev_beta_dat_path.name,
            "from_sha256": digest(prev_raw),
            "dirty_flags": up_sim["dirty_flags"],
            "boot_block_untouched": up_sim["boot_block_untouched"],
            "post_boot_version_audit_passed": up_sim["post_boot_version_audit"]["passed"],
            "bit_exact_final_flash": True,
        }

    # 6. Write versioned release-manifest.json (schema v1)
    release_manifest = {
        "schema": RELEASE_MANIFEST_SCHEMA,
        "format": "id52mod-release-manifest-v1",
        "project": registry["project"],
        "target_models": registry["target_models"],
        "release_id": entry["id"],
        "mod_version": entry["label"],
        "base_release": src_release,
        "profile": entry["profile"],
        "native_rx_enabled": bool(entry["native_beta4"]),
        "safe_mode_key": entry.get("safe_mode_key"),
        "hardware_status": entry["hardware_status"],
        "header_versions": pack_report["header_versions"],
        "bank0_version": entry["bank0_version"],
        "bank1_version": entry["bank1_version"],
        "rollback_floor": pack_report["rollback_floor_preserved"],
        "source": {
            "dat_name": registry["official_sources"][src_release]["dat_name"],
            "dat_sha256": src_manifest["input_sha256"],
        },
        "artifacts": {
            "patch_filename": entry["patch_filename"],
            "patch_size_bytes": len(patch_bytes),
            "patch_sha256": digest(patch_bytes),
            "patch_edit_count": patch_header["edit_count"],
            "patch_total_changed_bytes": patch_header["total_patched_bytes"],
            "zero_proprietary_bytes_policy": True,
            "output_dat_filename": entry["dat_filename"],
            "output_dat_size_bytes": len(beta_dat),
            "output_dat_sha256": pack_report["beta_dat_sha256"],
            "output_dat_md5": pack_report["beta_dat_md5"],
            "distribute_dat_in_releases": False,
        },
        "verification": {
            "ui_regression_passed": pack_report["ui_regression_passed"],
            "byof_python_roundtrip_bit_exact": roundtrip_info["bit_exact_match"],
            "forward_install_simulated": pack_report["forward_install_simulation"]["post_boot_version_audit"]["passed"],
            "stock_rollback_simulated_bit_exact": pack_report["stock_rollback_simulation"]["post_boot_version_audit"]["passed"],
            "boot_block_untouched": pack_report["forward_install_simulation"]["boot_block_untouched"],
            "components_2_3_verbatim": pack_report["components_2_3_stored_blocks_verbatim"],
            "direct_upgrade_from_prev_beta": prev_upgrade_sim,
        },
        "modifications": entry["modifications"],
    }

    (out_dir / "release-manifest.json").write_text(
        json.dumps(release_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (out_dir / "build-report.json").write_text(
        json.dumps(pack_report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return release_manifest


def verify_registry_cli(registry_path: Path | None = None) -> dict:
    reg = load_registry(registry_path)
    return {
        "schema": reg["schema"],
        "project": reg["project"],
        "current_release": reg["current_release"],
        "official_sources": sorted(reg["official_sources"]),
        "release_count": len(reg["releases"]),
        "status": "ok",
    }
