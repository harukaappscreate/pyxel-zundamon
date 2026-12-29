"""Makes the files in docs/ that come from other files.

Usage: python web/build.py
- docs/zundamon.zip and docs/pyxel_voice.zip: the Python packages
- docs/kanji/files.json and docs/voice/files.json: size and SHA-256 of each large file
Run it after every change of the packages, the dictionary or the voice (the tests notice if you forget).

SPDX-License-Identifier: MIT
"""

import hashlib
import io
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
PACKAGES = ("pyxel_voice", "zundamon")
LISTS = {"kanji": "*.gz", "voice": "*.bin"}


def package(name):
    """The bytes of the zip with this package."""
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w", zipfile.ZIP_DEFLATED) as pack:
        for path in sorted((ROOT / name).glob("*.py")):
            # A fixed date, so that the same content always gives the same file
            info = zipfile.ZipInfo(path.relative_to(ROOT).as_posix(), (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            pack.writestr(info, path.read_bytes())
    return result.getvalue()


def listed(folder):
    """The text of files.json."""
    files = {
        path.name: {"size": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        for path in sorted((DOCS / folder).glob(LISTS[folder]))
    }
    return json.dumps(files, indent=1) + "\n"


def main():
    for name in PACKAGES:
        (DOCS / f"{name}.zip").write_bytes(package(name))
    for folder in LISTS:
        (DOCS / folder / "files.json").write_text(listed(folder), encoding="utf-8")
    print("docs/ is up to date")


if __name__ == "__main__":
    main()
