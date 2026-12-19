"""
test_column_mapping.py
----------------------
Tujuan  : Menguji normalize_column (nama kolom CSV -> nama kolom tabel raw).
Jenis   : unit (fungsi murni, tanpa DuckDB).
Catatan : Fungsi column_mapping (memakai DuckDB) ditambahkan di Langkah 2.
"""
import pytest

from include.config import normalize_column


@pytest.mark.parametrize("name, expected", [
    ("Kota/Kabupaten", "kota_kabupaten"),
    ("ctr(hypothetical)", "ctr_hypothetical"),
    ("  Total Diskon ", "total_diskon"),
    ("", "col_3"),
    ("7days", "c_7days"),
])
def test_normalize_column(name, expected):
    assert normalize_column(name, 3) == expected
