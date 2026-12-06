"""Shared, local-only orchestration for verified ID-52 UI patch builds."""

import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import threading

from .container import digest, read_source, unpack
from .ui_artwork import compile_artwork
from .ui_patch import Layout, checked_patch, create_patch
from .ui_regression import audit_patch

ROOT = Path(__file__).resolve().parents[2]
STATUS = "OFFLINE ONLY — NOT FLASHABLE"
VERSION = 1
PROFILES = {"current": "--current", "main-menu": "--main-menu", "operator": "--operator", "chrome": None}
DEPENDENCIES = {"Pillow": "12.3.0", "CairoSVG": "2.8.2", "cairocffi": "1.7.1"}


class BuildCancelled(Exception):
    pass


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def references():
    return {f"1.{version - 100}": json.loads((ROOT / f"manifests/52E{version}.json").read_text())
            for version in (126, 127)}


def verify_source(source):
    raw = read_source(Path(source))
    sha = digest(raw)
    matches = [(release, reference) for release, reference in references().items()
               if reference["input_sha256"] == sha]
    if len(matches) != 1:
        raise ValueError("Unsupported or modified firmware. Supply the official original ID-52A/E 1.26 or 1.27 ZIP/DAT.")
    release, reference = matches[0]
    images, manifest = unpack(raw)
    if manifest != reference:
        raise ValueError("The complete decoded manifest differs from the release reference")
    return release, dict(images), manifest


def environment():
    result = os.environ.copy()
    if result.get("ID52_CAIRO_BIN"):
        directory = Path(result["ID52_CAIRO_BIN"]).resolve(strict=True)
        if not directory.is_dir():
            raise ValueError("ID52_CAIRO_BIN must name the Cairo DLL directory")
        result["CAIROCFFI_DLL_DIRECTORIES"] = str(directory)
        entries = [entry for entry in result.get("PATH", "").split(os.pathsep) if entry != str(directory)]
        result["PATH"] = os.pathsep.join([str(directory), *entries])
    return result


def doctor(font):
    env = environment()
    if env.get("CAIROCFFI_DLL_DIRECTORIES"):
        os.environ["CAIROCFFI_DLL_DIRECTORIES"] = env["CAIROCFFI_DLL_DIRECTORIES"]
        os.environ["PATH"] = env["PATH"]
    try:
        versions = {name: importlib.metadata.version(name) for name in DEPENDENCIES}
        import PIL.Image
        import cairosvg
        import cairocffi
    except (ImportError, OSError) as error:
        raise ValueError("Artwork dependencies are unavailable. Install requirements-builder.txt and Cairo. "
                         "On Windows set ID52_CAIRO_BIN to the Cairo DLL directory. " + str(error)) from error
    if versions != DEPENDENCIES:
        raise ValueError(f"Use requirements-builder.txt. Expected {DEPENDENCIES}, found {versions}")
    manifest_path = ROOT / "examples/night-amber/main-menu/manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    font_hash = digest(Path(font).read_bytes())
    if font_hash != manifest["rasterization"]["label_font_sha256"]:
        raise ValueError("Expected the pinned Inter 4.1 extras/otf/Inter-SemiBold.otf. See docs/builder.md.")
    assets = {}
    for concept in manifest["concepts"]:
        icon = concept["icon"]
        for file_key, sha_key in (("file", "sha256"), ("file_night", "sha256_night")):
            if file_key not in icon:
                continue
            path = manifest_path.parent / icon[file_key]
            sha = digest(path.read_bytes())
            if sha != icon[sha_key]:
                raise ValueError(f"Pinned artwork differs: {icon[file_key]}")
            assets[str(path.relative_to(ROOT)).replace(os.sep, "/")] = sha
    return {"python": platform.python_version(), "platform": platform.platform(),
            "dependencies": versions, "cairo": cairocffi.cairo_version_string(),
            "font_sha256": font_hash, "assets": assets}


def run_process(arguments, log, cancel):
    with log.open("wb") as stream:
        process = subprocess.Popen([sys.executable, *map(str, arguments)], cwd=ROOT,
                                   stdout=stream, stderr=subprocess.STDOUT, env=environment())
        try:
            while process.poll() is None:
                if cancel.wait(0.1):
                    raise BuildCancelled("Build cancelled")
            if process.returncode:
                detail = log.read_text(encoding="utf-8", errors="replace")[-3000:]
                raise ValueError(f"Artwork/review command failed. {detail}")
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def source_tree_hash():
    paths = []
    for directory in ("src", "tools", "examples", "manifests", "builder"):
        paths.extend(path for path in (ROOT / directory).rglob("*")
                     if path.is_file() and path.suffix in (".py", ".json", ".svg", ".html"))
    records = [(path.relative_to(ROOT).as_posix(), digest(path.read_bytes())) for path in sorted(paths, key=lambda item: item.relative_to(ROOT).as_posix())]
    return digest(json.dumps(records, separators=(",", ":")).encode())


def unchanged_outside(before, after, edits, component):
    end = 0
    for edit in sorted((edit for edit in edits if edit["component"] == component), key=lambda edit: edit["offset"]):
        start = edit["offset"]
        if before[end:start] != after[end:start]:
            raise ValueError(f"Unexpected bytes outside UI spans in {component}")
        end = start + edit["size"]
    if len(before) != len(after) or before[end:] != after[end:]:
        raise ValueError(f"Unexpected bytes or size outside UI spans in {component}")


def build(source, font, output, *, profile="current", cancel=None, progress=None):
    cancel = cancel or threading.Event()
    progress = progress or (lambda stage, **detail: None)
    output = Path(output).absolute()
    if not isinstance(profile, str) or profile not in PROFILES:
        raise ValueError("Select one independent profile: " + ", ".join(PROFILES))
    if output.exists():
        raise ValueError("Output directory already exists. Choose a fresh private directory.")

    def stage(name, **detail):
        if cancel.is_set():
            raise BuildCancelled("Build cancelled")
        progress(name, **detail)

    stage("Verifying official source")
    release, images, manifest = verify_source(source)
    stage("Checking artwork dependencies", release=release)
    tools = doctor(font)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.mkdir(mode=0o700)  # Atomic ownership of this fresh directory, including concurrent callers.
    try:
        (output / "OFFLINE-ONLY.txt").write_text(STATUS + "\n", encoding="utf-8")
        original = output / "original"
        original.mkdir()
        for name, data in images.items():
            (original / name).write_bytes(data)
        write_json(original / "manifest.json", manifest)
        c1, c4 = original / "component1.bin", original / "component4.bin"
        layout = Layout({"component1": images["component1.bin"], "component4": images["component4.bin"]})

        def artwork(destination, log):
            arguments = [ROOT / "examples/night-amber/artwork.py", c1, c4,
                         "--font", Path(font).resolve(), "--out", destination]
            if PROFILES[profile]:
                arguments.append(PROFILES[profile])
            run_process(arguments, log, cancel)
            recipe = json.loads((destination / "recipe.json").read_text(encoding="utf-8"))
            return recipe, create_patch(layout, compile_artwork(layout, recipe, destination))

        stage("Generating artwork")
        recipe, patch = artwork(output / "artwork", output / "artwork.log")
        stage("Checking reproducibility")
        _, repeated = artwork(output / ".repeat", output / "repeat.log")
        if repeated != patch:
            raise ValueError("Repeated artwork generation produced a different patch")
        shutil.rmtree(output / ".repeat")
        write_json(output / "patch.json", patch)
        stage("Applying and reversing UI patch")
        originals, modified, _ = checked_patch(layout.originals, patch)
        restored, _, _ = checked_patch(modified, patch, reverse=True)
        if restored != originals:
            raise ValueError("Reverse did not restore the original components byte for byte")
        stage("Running UI regression audit")
        regression = audit_patch(layout.originals, patch, strict=True)
        write_json(output / "regression-report.json", regression)
        edited = output / "edited"
        edited.mkdir()
        for number in range(1, 5):
            name = f"component{number}"
            data = modified.get(name, images[name + ".bin"])
            unchanged_outside(images[name + ".bin"], data, patch["edits"], name)
            (edited / (name + ".bin")).write_bytes(data)
        stage("Rendering before/after review")
        run_process([ROOT / "tools/id52_ui.py", "preview", c1, c4,
                     output / "patch.json", output / "review"], output / "review.log", cancel)
        stage("Writing verified build report")
        output_hashes = {path.relative_to(output).as_posix(): digest(path.read_bytes())
                         for path in sorted(output.rglob("*")) if path.is_file()}
        report = {"schema": VERSION, "builder_version": "0.1.0", "status": STATUS, "release": release, "profile": profile,
                  "input_sha256": manifest["input_sha256"], "input_manifest": manifest,
                  "tools": tools, "source_tree_sha256": source_tree_hash(),
                  "recipe_sha256": digest(json.dumps(recipe, sort_keys=True).encode()),
                  "modified_spans": [{key: edit[key] for key in ("selector", "component", "offset", "size")}
                                     for edit in patch["edits"]],
                  "verification": {"reference_manifest": True, "reproducible_patch": True,
                                   "byte_exact_reverse": True, "outside_ui_spans_unchanged": True,
                                   "components_2_3_unchanged": True, "ui_regression_audit": True},
                  "regression_summary": regression["summary"],
                  "output_sha256": output_hashes}
        write_json(output / "build-report.json", report)
        stage("Complete", release=release)
        return report
    except BaseException:
        shutil.rmtree(output)
        raise
