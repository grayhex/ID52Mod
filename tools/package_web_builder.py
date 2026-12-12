#!/usr/bin/env python3
"""Stage the GitHub Pages firmware builder and explicitly approved release bundles."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

import _id52_bootstrap  # noqa: F401
from id52mod.release_config import HEX64_RE, get_release_entry, load_registry


ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
SITE_FILES = ("index.html", "style.css", "icon.svg", "app.js", "worker.js", "firmware.js")
OFFICIAL_DOWNLOADS = {"1.26": "4247", "1.27": "4273"}


def public_release(bundle, seen):
    manifest = json.loads((bundle / "release-manifest.json").read_text(encoding="utf-8"))
    registry, entry = get_release_entry(manifest["release_id"])
    release_id = entry["id"]
    base = entry["base_release"]
    source_sha = registry["official_sources"][base]["dat_sha256"]
    artifacts = manifest["artifacts"]
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", release_id) or release_id in seen:
        raise ValueError(f"Invalid or duplicate release ID: {release_id}")
    if (
        manifest["schema"] != 1
        or manifest["format"] != "id52mod-release-manifest-v1"
        or manifest["release_id"] != release_id
        or manifest["mod_version"] != entry["label"]
        or manifest["base_release"] != base
        or manifest["source"]["dat_sha256"] != source_sha
        or manifest["hardware_status"] != "hardware_verified"
        or entry["hardware_status"] != "hardware_verified"
    ):
        raise ValueError(f"Release manifest does not match the hardware-verified registry: {release_id}")
    for check in (
        "byof_python_roundtrip_bit_exact", "forward_install_simulated",
        "stock_rollback_simulated_bit_exact", "boot_block_untouched", "components_2_3_verbatim",
        "ui_regression_passed",
    ):
        if manifest["verification"].get(check) is not True:
            raise ValueError(f"{release_id}: Missing required verification: {check}")

    patch_name = artifacts["patch_filename"]
    output_name = artifacts["output_dat_filename"]
    if (
        patch_name != entry["patch_filename"] or output_name != entry["dat_filename"]
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.id52patch", patch_name)
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.dat", output_name)
    ):
        raise ValueError(f"Unexpected artifact name: {release_id}")
    output_sha = artifacts["output_dat_sha256"]
    output_size = artifacts["output_dat_size_bytes"]
    if not HEX64_RE.fullmatch(output_sha) or type(output_size) is not int or output_size <= 0:
        raise ValueError(f"Invalid output fingerprint: {release_id}")
    patch = (bundle / patch_name).read_bytes()
    patch_sha = hashlib.sha256(patch).hexdigest()
    if len(patch) != artifacts["patch_size_bytes"] or patch_sha != artifacts["patch_sha256"]:
        raise ValueError(f"Patch does not match the release manifest: {release_id}")
    from id52mod.byof_patch import parse_byof_patch
    header, _ = parse_byof_patch(patch)
    if (
        header["source_dat_sha256"] != source_sha or header["target_dat_sha256"] != output_sha
        or header["release"] != base or header["mod_version"] != entry["label"]
    ):
        raise ValueError(f"Patch header does not match the release manifest: {release_id}")
    rel_obj = {
        "id": release_id,
        "label": entry["label"],
        "base": base,
        "sourceSha256": source_sha,
        "patchPath": f"patches/{release_id}/{patch_name}",
        "patchSize": len(patch),
        "patchSha256": patch_sha,
        "outputName": output_name,
        "outputSize": output_size,
        "outputSha256": output_sha,
    }
    opt = (header.get("optional_features") or {}).get("preload_packs_mr")
    if isinstance(opt, dict) and HEX64_RE.fullmatch(opt.get("enabled_dat_sha256", "")):
        rel_obj["optionalFeatures"] = {
            "preloadPacksMr": {
                "outputSize": int(opt["enabled_dat_size"]),
                "outputSha256": opt["enabled_dat_sha256"],
            }
        }
    return rel_obj, patch


def stage_site(output, bundles=()):
    registry = load_registry()
    bundles_to_publish = {}
    for bundle in bundles:
        release, patch = public_release(bundle, bundles_to_publish)
        bundles_to_publish[release["id"]] = (release, patch)
    sources = []
    for version, vendor_id in OFFICIAL_DOWNLOADS.items():
        stock = registry["official_sources"][version]
        sources.append({
            "version": version,
            "sha256": stock["dat_sha256"],
            "download": f"https://www.icomjapan.com/support/firmware_driver/{vendor_id}/",
        })
    output.mkdir()
    for name in SITE_FILES:
        shutil.copyfile(WEB / "builder" / name, output / name)
    shutil.copyfile(WEB / "byof-poc/id52_patcher.js", output / "id52_patcher.js")
    (output / ".nojekyll").touch()
    for release, patch in bundles_to_publish.values():
        path = output / release["patchPath"]
        path.parent.mkdir(parents=True)
        path.write_bytes(patch)
    catalog = {
        "schema": 1,
        "enabled": bool(bundles_to_publish),
        "sources": sources,
        "releases": [release for release, _ in bundles_to_publish.values()],
    }
    (output / "catalog.json").write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Fresh Pages staging directory")
    parser.add_argument("--public-release", type=Path, action="append", default=[],
                        help="Owner-approved directory containing a release manifest and its BYOF patch")
    args = parser.parse_args()
    try:
        stage_site(args.output, args.public_release)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
