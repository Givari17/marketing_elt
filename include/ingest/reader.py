"""
reader.py
---------
Tujuan  : Membaca satu file CSV menjadi objek sementara yang siap dimuat.
Alur    : read_csv_to_temp -> column_mapping (memakai normalize_column) -> create_staging_view.
Catatan : Spesifik DuckDB (read_csv, store_rejects, list_value).
          Ini salah satu titik yang diganti saat pindah ke Snowflake.
"""
import re
import unicodedata

from include.ingest.common import CSV_TABLE, STAGING_VIEW, quote_name, quote_text


def normalize_column(name: str, idx: int) -> str:
    """'Kota/Kabupaten' -> 'kota_kabupaten', 'ctr(hypothetical)' -> 'ctr_hypothetical'."""
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode()
    s = re.sub(r"[^0-9a-zA-Z]+", "_", s.strip().lower()).strip("_")
    if not s:
        s = f"col_{idx}"
    if s[0].isdigit():
        s = f"c_{s}"
    return s


def read_csv_to_temp(con, path):
    """Baca CSV sekali. Membuat: CSV_TABLE (baris sehat) dan REJECT_TABLE (baris rusak)."""
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE {CSV_TABLE} AS
        SELECT * FROM read_csv({quote_text(str(path))},
            all_varchar=true, header=true, null_padding=false,
            sample_size=-1, store_rejects=true)
    """)


def column_mapping(con):
    """Pasangan (nama asli, nama baru) untuk tiap kolom. Butuh: CSV_TABLE."""
    rows = con.execute(f"DESCRIBE {CSV_TABLE}").fetchall()
    originals = [row[0] for row in rows]
    mapping, used = [], set()
    for index, original in enumerate(originals):
        new = normalize_column(original, index)
        while new in used:
            new += "_dup"
        used.add(new)
        mapping.append((original, new))
    return mapping


def create_staging_view(con, mapping, file_name, period):
    """Buat STAGING_VIEW: kolom bernama baru + 4 kolom metadata. Butuh: CSV_TABLE."""
    renamed = ", ".join(f"{quote_name(old)} AS {quote_name(new)}" for old, new in mapping)
    originals = ", ".join(quote_name(old) for old, _ in mapping)
    con.execute(f"""
        CREATE OR REPLACE TEMP VIEW {STAGING_VIEW} AS
        SELECT {renamed},
               {quote_text(file_name)} AS _source_file,
               {quote_text(period)} AS _period,
               CAST(current_timestamp AS TIMESTAMP) AS _loaded_at,
               md5(CAST(list_value({originals}) AS VARCHAR)) AS _row_hash
        FROM {CSV_TABLE}
    """)
