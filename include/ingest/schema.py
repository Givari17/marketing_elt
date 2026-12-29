"""
schema.py
---------
Tujuan  : Menyelaraskan tabel raw.<source> dengan kolom file yang sedang dimuat.
Aturan  : Kolom baru ditambahkan ke tabel. Kolom hilang tidak menghentikan load (diisi NULL),
          hanya dicatat sebagai peringatan.
"""
from include.config import SOURCES
from include.ingest.common import META_COLS, STAGING_VIEW, quote_name


def table_columns(con, source):
    """Kolom tabel raw.<source>; None jika tabel belum ada."""
    rows = con.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = 'raw' AND table_name = ? ORDER BY ordinal_position",
        [source],
    ).fetchall()
    return [row[0] for row in rows] or None


def prepare_table(con, source, new_columns):
    """Buat tabel raw bila belum ada; tambah kolom baru. Return daftar warning.

    Butuh: STAGING_VIEW (bentuk tabel baru mengikuti view ini).
    """
    warnings = []
    existing = table_columns(con, source)
    if existing is None:
        sql = f"CREATE TABLE raw.{source} AS SELECT * FROM {STAGING_VIEW} WHERE false"
        con.execute(sql)
        return warnings
    for column in new_columns:
        if column not in existing:
            con.execute(f"ALTER TABLE raw.{source} ADD COLUMN {quote_name(column)} VARCHAR")
            warnings.append(f"kolom baru ditambahkan ke tabel: {column}")
    return warnings


def check_columns(con, source, new_columns):
    """Kolom hilang tidak menghentikan load (diisi NULL), hanya dicatat sebagai warning."""
    warnings = []
    table_cols = [c for c in table_columns(con, source) if c not in META_COLS]
    missing = [c for c in table_cols if c not in new_columns]
    if missing:
        warnings.append(f"kolom hilang di file (diisi NULL): {missing}")
    required = SOURCES[source]["required_columns"]
    required_missing = [c for c in required if c not in new_columns]
    if required_missing:
        raise ValueError(f"kolom WAJIB hilang: {required_missing}")
    return warnings
