"""
test_load_partition.py
----------------------
Tujuan  : Menguji alur load satu partisi: load pertama, file hilang, file kosong.
Jenis   : integration (file DuckDB + CSV sementara).
"""


def test_first_load_inserts_rows(env):
    env.write_csv("Oktober", env.rows)

    result = env.load()

    assert result["status"] == "SUCCESS"
    assert result["row_count"] == 3
    assert env.fingerprint("2025-10")[0] == 3


def test_missing_file_keeps_old_data(env):
    file = env.write_csv("Oktober", env.rows)
    env.load()
    file.unlink()

    result = env.load()

    assert result["status"] == "MISSING_FILE"
    assert env.fingerprint("2025-10")[0] == 3


def test_empty_file_clears_partition(env):
    file = env.write_csv("Oktober", env.rows)
    env.load()
    file.write_text("")

    result = env.load()

    assert result["status"] == "EMPTY"
    assert env.fingerprint("2025-10")[0] == 0
