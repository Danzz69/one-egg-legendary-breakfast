"""Entry point for One Egg, One Legendary Breakfast.

Reads the plated breakfast image asset shipped in the repository, validates
its image format (PNG or JPEG), dimensions (<= 1024x1024), and byte size
(<= 1 MiB), and writes /output/entry.png.
"""

from __future__ import annotations

import os
import struct
from pathlib import Path

MAX_BYTES = 1_048_576
MAX_WIDTH = 1024
MAX_HEIGHT = 1024


def read_png_dimensions(data: bytes) -> tuple[int, int]:
    """Return (width, height) from a whole PNG buffer."""
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Invalid PNG signature")
    if data[12:16] != b"IHDR":
        raise ValueError("Missing PNG IHDR chunk")
    if b"IEND" not in data[-16:]:
        raise ValueError("Missing PNG IEND chunk")
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def read_jpeg_dimensions(data: bytes) -> tuple[int, int]:
    """Return (width, height) from a whole JPEG buffer."""
    if len(data) < 4 or data[:2] != b"\xff\xd8" or data[-2:] != b"\xff\xd9":
        raise ValueError("Invalid or truncated JPEG buffer")
    idx = 2
    size = len(data)
    while idx < size:
        if data[idx] != 0xFF:
            idx += 1
            continue
        while idx < size and data[idx] == 0xFF:
            idx += 1
        if idx >= size:
            break
        marker = data[idx]
        idx += 1
        if marker in (0xD8, 0xD9) or (0xD0 <= marker <= 0xD7) or marker == 0x01:
            continue
        if idx + 2 > size:
            break
        seg_len = struct.unpack(">H", data[idx : idx + 2])[0]
        if seg_len < 2 or idx + seg_len > size:
            raise ValueError("Malformed JPEG segment")
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if seg_len < 7:
                raise ValueError("Truncated JPEG SOF segment")
            height, width = struct.unpack(">HH", data[idx + 3 : idx + 7])
            return width, height
        idx += seg_len
    raise ValueError("JPEG SOF frame dimensions not found")


def validate_image(data: bytes) -> tuple[str, int, int]:
    """Validate PNG or JPEG bytes against competition gate bounds."""
    if len(data) > MAX_BYTES:
        raise ValueError(f"Artifact exceeds {MAX_BYTES} bytes: {len(data)}")
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        width, height = read_png_dimensions(data)
        fmt = "PNG"
    elif data.startswith(b"\xff\xd8"):
        width, height = read_jpeg_dimensions(data)
        fmt = "JPEG"
    else:
        raise ValueError("Unsupported image format; expected PNG or JPEG")
    if width <= 0 or height <= 0 or width > MAX_WIDTH or height > MAX_HEIGHT:
        raise ValueError(f"Dimensions {width}x{height} out of bounds (1..{MAX_WIDTH}x{MAX_HEIGHT})")
    return fmt, width, height


def resolve_asset(repo_dir: Path) -> Path:
    """Locate the shipped breakfast image asset."""
    for name in ("entry.jpg", "entry.jpeg", "entry.png"):
        candidate = repo_dir / "assets" / name
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("No entry image asset found under assets/")


def main() -> None:
    repo_dir = Path(__file__).resolve().parent
    asset_path = resolve_asset(repo_dir)
    data = asset_path.read_bytes()
    fmt, width, height = validate_image(data)

    os.umask(0o022)
    output_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    if not output_dir.exists():
        output_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(output_dir, 0o755)

    tmp_path = output_dir / ".entry.png.tmp"
    out_path = output_dir / "entry.png"
    tmp_path.write_bytes(data)
    os.chmod(tmp_path, 0o644)
    os.replace(tmp_path, out_path)
    os.chmod(out_path, 0o644)
    print(f"Wrote {out_path} ({fmt} {width}x{height}, {len(data)} bytes)")


if __name__ == "__main__":
    main()
