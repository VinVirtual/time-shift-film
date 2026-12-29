"""A contact sheet: small frames in a grid, each with its number, time and era."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence


def make_sheet(files: Sequence[Path], labels: Sequence[str], out: Path, columns: int = 4) -> tuple[int, int]:
    from PIL import Image, ImageDraw, ImageFont

    if not files or len(files) != len(labels):
        raise ValueError("a sheet needs frames, and one label for each")
    with Image.open(files[0]) as first:
        w, h = first.size
    columns = min(columns, len(files))
    rows = -(-len(files) // columns)
    gap, strip = 6, 20
    sheet = Image.new("RGB", (columns * (w + gap) + gap, rows * (h + strip + gap) + gap), (24, 24, 26))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=13)
    for i, (file, label) in enumerate(zip(files, labels)):
        x, y = gap + (i % columns) * (w + gap), gap + (i // columns) * (h + strip + gap)
        with Image.open(file) as im:
            sheet.paste(im.convert("RGB").resize((w, h)), (x, y))
        draw.text((x + 2, y + h + 2), label, fill=(225, 225, 220), font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return sheet.size
