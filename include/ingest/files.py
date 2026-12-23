"""
files.py
--------
Tujuan  : Mencari file CSV sebuah sumber di folder periode (Data/<folder>/).
Aturan  : Hanya .csv. Nama file dicocokkan dengan regex sumber (config.SOURCES).
          Nama folder tidak peka huruf besar/kecil. Lebih dari satu file cocok = error.
"""
import re
from pathlib import Path

from include.config import DATA_DIR, SOURCES


def _find_dir(root: Path, name: str) -> Path | None:
    if not root.is_dir():
        return None
    for child in root.iterdir():
        if child.is_dir() and child.name.lower() == name.lower():
            return child
    return None


def resolve_file(source: str, folder: str, data_dir: Path | None = None) -> Path | None:
    """Cari file CSV untuk sebuah source di folder. None jika tidak ada.
    Raise ValueError jika ada lebih dari satu kandidat (ambigu)."""
    root = Path(data_dir) if data_dir else DATA_DIR
    d = _find_dir(root, folder)
    if d is None:
        return None
    rx = re.compile(SOURCES[source]["file_regex"], re.IGNORECASE)
    matches = sorted(p for p in d.iterdir()
                     if p.is_file() and p.suffix.lower() == ".csv" and rx.search(p.name))
    if not matches:
        return None
    if len(matches) > 1:
        raise ValueError(f"Ambigu: {len(matches)} file cocok untuk {source} di {d}: "
                         f"{[m.name for m in matches]}. Perketat file_regex di config.py")
    return matches[0]
