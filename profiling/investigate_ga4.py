"""
investigate_ga4.py
------------------
Tujuan  : Mencari tahu mengapa sebagian baris GA4 masuk karantina (MISSING COLUMNS).
Langkah : 1. Baca file dengan modul csv Python sebagai patokan: apakah file ini CSV yang valid?
          2. Baca file dengan DuckDB memakai beberapa pengaturan, lalu bandingkan hasilnya.
          3. Ringkas raw._quarantine untuk GA4 dan tampilkan teks di sekitar baris pertama.
Cara    : python profiling/investigate_ga4.py
Catatan : Hanya membaca (isi warehouse tidak diubah). Jalankan saat DAG tidak berjalan.
"""
import csv
import sys
from collections import Counter
from pathlib import Path

import duckdb

# --- Konfigurasi ---
ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "Data" / "G4" / "Google Analytics Dataset.csv"
DB_PATH = ROOT / "warehouse" / "marketing.duckdb"
EXPERIMENTS = {
    "baseline (seperti loader)": "",
    "parallel=false": ", parallel=false",
    "escape backslash": ", escape='\\'",
}


# ---------------------------------------------------------------- langkah 1: patokan Python
def audit_with_python_csv(path):
    """Hitung record dan jumlah kolom tiap record (modul csv mengerti sel multi-baris)."""
    csv.field_size_limit(sys.maxsize)
    columns_per_record = Counter()
    odd_records = []
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.reader(file)
        header = next(reader)
        for number, row in enumerate(reader, start=1):
            columns_per_record[len(row)] += 1
            if len(row) != len(header) and len(odd_records) < 5:
                odd_records.append((number, reader.line_num, len(row), row[0][:50]))

    print("1. Patokan: modul csv Python")
    print(f"   kolom di header : {len(header)}")
    print(f"   jumlah record   : {sum(columns_per_record.values())}")
    print(f"   kolom per record: {dict(columns_per_record)}")
    for number, end_line, columns, start in odd_records:
        print(f"   janggal: record {number} (berakhir di baris {end_line}): "
              f"{columns} kolom, awal {start!r}")


# ---------------------------------------------------------------- langkah 2: percobaan DuckDB
def read_with_duckdb(path, extra_options):
    con = duckdb.connect()
    file_name = str(path).replace("'", "''")
    con.execute(f"""
        CREATE TEMP TABLE t AS
        SELECT * FROM read_csv('{file_name}', all_varchar=true, header=true,
                               null_padding=false, sample_size=-1, store_rejects=true
                               {extra_options})
    """)
    loaded = con.execute("SELECT count(*) FROM t").fetchone()[0]
    sql = "SELECT count(DISTINCT line), count(*) FROM reject_errors"
    rejected_lines, error_entries = con.execute(sql).fetchone()
    con.close()
    return loaded, rejected_lines, error_entries


def run_experiments(path):
    print("\n2. Percobaan DuckDB")
    for name, options in EXPERIMENTS.items():
        try:
            loaded, lines, entries = read_with_duckdb(path, options)
            print(f"   {name:<26} dimuat {loaded}, ditolak {lines} baris ({entries} entri)")
        except duckdb.Error as error:
            print(f"   {name:<26} gagal: {str(error)[:90]}")


# ---------------------------------------------------------------- langkah 3: karantina
def consecutive_blocks(numbers):
    """[1935, 1936, 2100] -> [[1935, 1936], [2100, 2100]]"""
    blocks = []
    for number in numbers:
        if blocks and number == blocks[-1][1] + 1:
            blocks[-1][1] = number
        else:
            blocks.append([number, number])
    return blocks


def summarize_quarantine(db_path):
    con = duckdb.connect(str(db_path), read_only=True)
    sql = "SELECT DISTINCT line_number FROM raw._quarantine WHERE source = 'ga4' ORDER BY 1"
    lines = [row[0] for row in con.execute(sql).fetchall()]
    sql = "SELECT error_type, count(*) FROM raw._quarantine WHERE source = 'ga4' GROUP BY 1"
    error_types = con.execute(sql).fetchall()
    con.close()

    print("\n3. Karantina GA4 di warehouse")
    if not lines:
        print("   kosong")
        return None
    blocks = consecutive_blocks(lines)
    print(f"   {len(lines)} baris ditolak, dari baris {lines[0]} sampai {lines[-1]}")
    print(f"   jenis error: {error_types}")
    print(f"   {len(blocks)} blok berurutan, 8 pertama: {blocks[:8]}")
    return lines[0]


def show_context(path, line, before=4, after=2):
    print(f"\n   teks di sekitar baris {line} (dipotong 100 karakter):")
    with open(path, newline="", encoding="utf-8-sig") as file:
        for number, text in enumerate(file, start=1):
            if line - before <= number <= line + after:
                print(f"   {number:>6} | {text.rstrip()[:100]}")
            if number > line + after:
                break


# ---------------------------------------------------------------- titik masuk
def main():
    audit_with_python_csv(CSV_PATH)
    run_experiments(CSV_PATH)
    first_line = summarize_quarantine(DB_PATH)
    if first_line:
        show_context(CSV_PATH, first_line)


if __name__ == "__main__":
    main()
