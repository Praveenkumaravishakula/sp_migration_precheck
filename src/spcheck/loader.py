from __future__ import annotations

import csv
from pathlib import Path

from .models import Item


def load_csv(path: str | Path) -> list[Item]:
    """Read an inventory CSV with columns: path, size_bytes (optional), type (optional: file|folder)."""
    items: list[Item] = []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames or "path" not in reader.fieldnames:
            raise ValueError("CSV must have a 'path' column")
        for n, row in enumerate(reader, start=2):
            raw_size = (row.get("size_bytes") or "0").strip() or "0"
            try:
                size = int(raw_size)
            except ValueError:
                raise ValueError(f"line {n}: size_bytes must be an integer, got {raw_size!r}") from None
            items.append(Item(
                path=row["path"].replace("\\", "/").strip("/"),
                size_bytes=size,
                is_folder=(row.get("type") or "").strip().lower() == "folder",
            ))
    return items


def scan_directory(root: str | Path) -> list[Item]:
    """Build an inventory straight from a local/mapped folder."""
    root = Path(root)
    items = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_dir():
            items.append(Item(rel, 0, True))
        else:
            items.append(Item(rel, p.stat().st_size, False))
    return items
