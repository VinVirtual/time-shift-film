"""Which frames exist, which are missing, and whether they belong to this plan."""

from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path
from typing import Any, Iterable

PNG = b"\x89PNG\r\n\x1a\n"
END = b"\x00\x00\x00\x00IEND\xaeB`\x82"
STAMP = "stamp.json"


def frame_name(i: int) -> str:
    return f"f_{i:05d}.png"


def png_size(path: Path) -> tuple[int, int] | None:
    """Width and height of a complete PNG, or None if it is missing, cut short or something else."""
    try:
        with path.open("rb") as f:
            head = f.read(24)
            if len(head) < 24 or head[:8] != PNG or head[12:16] != b"IHDR":
                return None
            f.seek(-len(END), 2)
            if f.read() != END:
                return None
    except OSError:
        return None
    return struct.unpack(">II", head[16:24])


def missing(folder: Path, wanted: Iterable[int], size: tuple[int, int]) -> list[int]:
    return [i for i in wanted if png_size(folder / frame_name(i)) != tuple(size)]


def batches(frames: list[int], size: int) -> list[list[int]]:
    if size < 1:
        raise ValueError("a batch needs at least one frame")
    return [frames[i:i + size] for i in range(0, len(frames), size)]


def spread(total: int, count: int, loop: bool = False) -> list[int]:
    """count frame numbers spread over the shot, first and last included."""
    count = max(1, min(count, total))
    if count == 1:
        return [total // 2]
    step = total / count if loop else (total - 1) / (count - 1)
    return sorted({min(total - 1, round(i * step)) for i in range(count)})


def fingerprint(plan: dict[str, Any], **more: Any) -> str:
    """Changes when anything that affects the picture changes. Threads do not."""
    look = json.loads(json.dumps(plan))
    look["render"].pop("threads", None)
    look.pop("title", None)
    text = json.dumps({"plan": look, **more}, sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def read_stamp(folder: Path) -> str | None:
    try:
        return json.loads((folder / STAMP).read_text(encoding="utf-8")).get("plan")
    except (OSError, ValueError, AttributeError):
        return None


def write_stamp(folder: Path, value: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / STAMP).write_text(json.dumps({"plan": value}) + "\n", encoding="utf-8")


def clear(folder: Path) -> int:
    """Remove rendered frames, and only those."""
    n = 0
    for path in folder.glob("*.png"):
        stem = path.stem
        if stem[:2] == "f_" and stem[2:].isdigit() or stem[:5] == "part_" and stem[5:].isdigit():
            path.unlink()
            n += 1
    return n
