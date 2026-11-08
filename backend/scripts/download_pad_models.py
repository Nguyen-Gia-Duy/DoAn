#!/usr/bin/env python3
"""Download pinned Silent-Face-Anti-Spoofing weights with SHA-256 verification."""

from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path
from urllib.request import urlopen


UPSTREAM_COMMIT = "b6d5f04ad78778917853b25c778acef6d5626d15"
MODELS = {
    "2.7_80x80_MiniFASNetV2.pth": "a5eb02e1843f19b5386b953cc4c9f011c3f985d0ee2bb9819eea9a142099bec0",
    "4_0_0_80x80_MiniFASNetV1SE.pth": "84ee1d37d96894d5e82de5a57df044ef80a58be2b218b5ed7cdfd875ec2f5990",
}
DESTINATION = Path(__file__).resolve().parents[1] / "models" / "pad"


def download_verified(filename: str, expected_sha256: str) -> Path:
    DESTINATION.mkdir(parents=True, exist_ok=True)
    target = DESTINATION / filename
    url = (
        "https://raw.githubusercontent.com/minivision-ai/"
        f"Silent-Face-Anti-Spoofing/{UPSTREAM_COMMIT}/resources/"
        f"anti_spoof_models/{filename}"
    )
    digest = hashlib.sha256()
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{filename}.", suffix=".part", dir=DESTINATION
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(fd, "wb") as output, urlopen(url, timeout=60) as response:
            while chunk := response.read(1024 * 1024):
                digest.update(chunk)
                output.write(chunk)
            output.flush()
            os.fsync(output.fileno())
        actual_sha256 = digest.hexdigest()
        if actual_sha256 != expected_sha256:
            raise RuntimeError(
                f"Checksum mismatch for {filename}: expected "
                f"{expected_sha256}, got {actual_sha256}"
            )
        temporary_path.replace(target)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise
    return target


def main() -> None:
    for filename, checksum in MODELS.items():
        path = download_verified(filename, checksum)
        print(f"verified {path} sha256={MODELS[filename]}")


if __name__ == "__main__":
    main()
