"""Registry sumber data + helper penemu file.

Struktur folder (relatif terhadap DATA_DIR):
    Oktober/  November/  Desember/   -> 4 dataset bulanan (sales, inventory, meta_ads, google_ads)
    G4/                              -> 1 file GA4 periode Q4
    Email marketing/                 -> 1 file email periode Q4

Partisi idempotensi = (source, period):
    bulanan -> "<YEAR>-10", "<YEAR>-11", "<YEAR>-12"
    Q4      -> "<YEAR>-Q4"
"""
from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path

DATA_DIR = Path(os.getenv("DATA_DIR", "/opt/airflow/data"))
DUCKDB_PATH = os.getenv("DUCKDB_PATH", "/opt/airflow/warehouse/marketing.duckdb")
DATA_YEAR = os.getenv("DATA_YEAR", "2025")

POOL_NAME = "duckdb_writer"

# Nama folder bulan -> nomor bulan (pencocokan case-insensitive)
MONTH_FOLDERS = {"Oktober": "10", "November": "11", "Desember": "12"}

# file_regex dicocokkan (case-insensitive, re.search) ke nama file .csv di folder.
# required_columns memakai NAMA TERNORMALISASI (lihat normalize_column).
SOURCES: dict[str, dict] = {
    "meta_ads": {
        "kind": "monthly",
        "file_regex": r"meta",
        "required_columns": ["ad_id", "date", "impressions", "spend", "purchases", "revenue"],
    },
    "google_ads": {
        "kind": "monthly",
        "file_regex": r"google",
        "required_columns": ["ad_id", "ad_date", "clicks", "impressions", "cost", "conversions"],
    },
    "sales": {
        "kind": "monthly",
        "file_regex": r"sales|penjualan",
        "required_columns": ["status_pesanan", "waktu_pesanan_dibuat", "total_pembayaran"],
    },
    "inventory": {
        "kind": "monthly",
        "file_regex": r"inventor",
        "required_columns": ["store_id", "product_id", "date", "inventory_level", "units_sold"],
    },
    "ga4": {
        "kind": "quarterly",
        "folder": "G4",
        "file_regex": r".*",
        "required_columns": ["event_date", "event_name", "user_pseudo_id"],
    },
    "email_marketing": {
        "kind": "quarterly",
        "folder": "Email marketing",
        "file_regex": r".*",
        "required_columns": ["email_id", "subject"],
    },
}


def build_jobs() -> list[dict]:
    """Daftar partisi (source, period) yang harus dimuat. Dipakai oleh dynamic task mapping."""
    jobs = []
    for source, cfg in SOURCES.items():
        if cfg["kind"] == "monthly":
            for folder, month in MONTH_FOLDERS.items():
                jobs.append({"source": source, "period": f"{DATA_YEAR}-{month}", "folder": folder})
        else:
            jobs.append({"source": source, "period": f"{DATA_YEAR}-Q4", "folder": cfg["folder"]})
    return jobs


# ---------------------------------------------------------------- helper file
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


# -------------------------------------------------------------- normalisasi
def normalize_column(name: str, idx: int) -> str:
    """'Kota/Kabupaten' -> 'kota_kabupaten', 'ctr(hypothetical)' -> 'ctr_hypothetical'."""
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode()
    s = re.sub(r"[^0-9a-zA-Z]+", "_", s.strip().lower()).strip("_")
    if not s:
        s = f"col_{idx}"
    if s[0].isdigit():
        s = f"c_{s}"
    return s
