"""
profile_raw.py
--------------
Tujuan  : Mengenali isi tabel raw sebelum membuat model dbt.
Isi     : dugaan tipe kolom, nilai kosong, kandidat kunci, baris duplikat.
Cara    : python profiling/profile_raw.py                    -> ringkasan semua sumber
          python profiling/profile_raw.py sales              -> detail per kolom satu sumber
          python profiling/profile_raw.py sales --keys a,b   -> uji apakah kombinasi a,b unik
Catatan : - Hanya membaca. Jalankan saat DAG tidak berjalan (DuckDB hanya boleh satu writer).
          - Kosong = NULL atau teks kosong.
          - Tipe adalah dugaan dari isi kolom: kolom ID bisa tampak BIGINT padahal
            sebaiknya tetap teks.
"""
import argparse
import sys
from pathlib import Path

import duckdb

# --- Konfigurasi ---
HERE = Path(__file__).resolve().parent
DB_PATH = HERE.parent / "warehouse" / "marketing.duckdb"
META_COLS = ["_source_file", "_period", "_loaded_at", "_row_hash"]
TYPE_ORDER = ["BIGINT", "DOUBLE", "DATE", "TIMESTAMP"]  # dicoba berurutan
MIN_SHARE = 0.99  # minimal 99% nilai terisi harus cocok dengan tipenya


# ---------------------------------------------------------------- helper
def quote(name):
    return '"' + name.replace('"', '""') + '"'


def list_sources(con):
    sql = "SELECT table_name FROM information_schema.tables WHERE table_schema = 'raw'"
    names = [row[0] for row in con.execute(sql).fetchall()]
    return sorted(name for name in names if not name.startswith("_"))


def data_columns(con, source):
    sql = ("SELECT column_name FROM information_schema.columns "
           "WHERE table_schema = 'raw' AND table_name = ? ORDER BY ordinal_position")
    names = [row[0] for row in con.execute(sql, [source]).fetchall()]
    return [name for name in names if name not in META_COLS]


# ---------------------------------------------------------------- statistik kolom
def column_stats(con, source, column):
    """Satu baris statistik: jumlah kosong, unik, JSON, dan nilai yang bisa jadi tiap tipe."""
    col = quote(column)
    casts = ", ".join(f"count(try_cast({col} AS {t})) AS as_{t.lower()}" for t in TYPE_ORDER)
    looks_json = f"trim({col}) LIKE '{{%' OR trim({col}) LIKE '[%'"
    sql = f"""
        SELECT count(*) AS total,
               count(*) FILTER (WHERE {col} IS NULL OR trim({col}) = '') AS empty,
               count(DISTINCT NULLIF(trim({col}), '')) AS distinct_values,
               count(*) FILTER (WHERE {looks_json}) AS as_json,
               count(*) FILTER (WHERE {col} LIKE '%:%') AS has_time,
               {casts},
               min(NULLIF(trim({col}), '')) AS example
        FROM raw.{source}
    """
    cursor = con.execute(sql)
    names = [item[0] for item in cursor.description]
    return dict(zip(names, cursor.fetchone()))


def refine_date_type(type_name, stats):
    """Nilai yang bisa jadi DATE tetapi memuat jam (ada ':') sebenarnya TIMESTAMP."""
    if type_name == "DATE" and stats["has_time"] > 0:
        return "TIMESTAMP"
    return type_name


def guess_type(stats):
    filled = stats["total"] - stats["empty"]
    if filled == 0:
        return "kosong"
    if stats["as_json"] >= MIN_SHARE * filled:
        return "JSON"
    for type_name in TYPE_ORDER:
        if stats[f"as_{type_name.lower()}"] >= MIN_SHARE * filled:
            return refine_date_type(type_name, stats)
    return "TEXT"


def is_unique_key(stats):
    return (stats["total"] > 0
            and stats["empty"] == 0
            and stats["distinct_values"] == stats["total"])


# ---------------------------------------------------------------- mode 1: ringkasan
def show_summary(con, source):
    columns = data_columns(con, source)
    period_sql = (f"SELECT _period, count(*) FROM raw.{source} "
                  "GROUP BY _period ORDER BY _period")
    periods = con.execute(period_sql).fetchall()
    total = sum(rows for _, rows in periods)
    dup_sql = f"SELECT count(*) - count(DISTINCT _row_hash) FROM raw.{source}"
    duplicates = con.execute(dup_sql).fetchone()[0]
    keys = [c for c in columns if is_unique_key(column_stats(con, source, c))]

    print(f"== {source}: {total} baris, {len(columns)} kolom, {duplicates} baris duplikat")
    print("   periode: " + " | ".join(f"{period}: {rows}" for period, rows in periods))
    print("   kandidat kunci: " + (", ".join(keys) or "-"))


# ---------------------------------------------------------------- mode 2: detail satu sumber
def show_detail(con, source):
    print(f"== {source}")
    print(f"{'kolom':<36}{'kosong%':>8}{'unik':>8}  {'tipe':<10}contoh")
    for column in data_columns(con, source):
        stats = column_stats(con, source, column)
        if stats["total"] == 0:
            print(f"{column:<36}(tabel kosong)")
            continue
        empty_pct = 100 * stats["empty"] / stats["total"]
        example = (stats["example"] or "")[:24].replace("\n", " ")
        print(f"{column:<36}{empty_pct:>8.1f}{stats['distinct_values']:>8}"
              f"  {guess_type(stats):<10}{example}")


# ---------------------------------------------------------------- mode 3: uji kunci
def show_key_check(con, source, keys):
    columns = data_columns(con, source)
    unknown = [key for key in keys if key not in columns]
    if unknown:
        sys.exit(f"Kolom tidak ada: {unknown}. Kolom tersedia: {columns}")

    key_sql = ", ".join(quote(key) for key in keys)
    total = con.execute(f"SELECT count(*) FROM raw.{source}").fetchone()[0]
    unique = con.execute(
        f"SELECT count(*) FROM (SELECT DISTINCT {key_sql} FROM raw.{source})"
    ).fetchone()[0]
    print(f"== {source}: kunci ({', '.join(keys)})")
    print(f"   {total} baris, {unique} kombinasi unik, {total - unique} duplikat")

    examples = con.execute(
        f"SELECT {key_sql}, count(*) FROM raw.{source} "
        f"GROUP BY {key_sql} HAVING count(*) > 1 ORDER BY count(*) DESC LIMIT 3"
    ).fetchall()
    for row in examples:
        print(f"   contoh duplikat: {row[:-1]} muncul {row[-1]}x")


# ---------------------------------------------------------------- titik masuk
def main():
    parser = argparse.ArgumentParser(description="Profiling tabel raw (hanya membaca).")
    parser.add_argument("source", nargs="?", help="nama sumber, mis. sales")
    parser.add_argument("--keys", help="kolom kunci dipisah koma, mis. ad_id,date")
    args = parser.parse_args()

    con = duckdb.connect(str(DB_PATH), read_only=True)
    sources = list_sources(con)
    if args.source and args.source not in sources:
        sys.exit(f"Sumber tidak ada. Pilihan: {sources}")
    if args.keys and not args.source:
        sys.exit("--keys butuh nama sumber, mis. sales --keys a,b")

    if args.source is None:
        for source in sources:
            show_summary(con, source)
    elif args.keys:
        show_key_check(con, args.source, args.keys.split(","))
    else:
        show_detail(con, args.source)
    con.close()


if __name__ == "__main__":
    main()
