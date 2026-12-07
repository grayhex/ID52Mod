#!/usr/bin/env python3
"""Package tracked project sources and licensed assets into a portable ZIP."""

import argparse
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def _is_forbidden_artifact(name: str) -> bool:
    suffix = Path(name).suffix.lower()
    if suffix in (".dat", ".bin", ".zip", ".pdf", ".id52patch"):
        return True
    if suffix == ".png" and not name.startswith("docs/media/"):
        return True
    return False


def package(output):
    names = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    files = sorted(name for name in names if name)
    if any(_is_forbidden_artifact(name) for name in files):
        raise ValueError("Source distribution contains a binary/research artifact; review tracked files")
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    stream = Path(output).open("xb")
    try:
        with stream:
            with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
                for name in files:
                    path = (ROOT / name).resolve()
                    if not path.is_relative_to(ROOT) or not path.is_file():
                        raise ValueError("Invalid tracked source path")
                    entry = zipfile.ZipInfo("ID52Mod/" + name, date_time=(2026, 1, 1, 0, 0, 0))
                    entry.compress_type = zipfile.ZIP_DEFLATED
                    entry.external_attr = 0o100644 << 16
                    archive.writestr(entry, path.read_bytes())
    except BaseException:
        Path(output).unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        package(args.output)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, str(error) + "\n")
