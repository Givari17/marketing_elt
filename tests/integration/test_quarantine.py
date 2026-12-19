"""
test_quarantine.py
------------------
Tujuan  : Menguji karantina baris rusak (jumlah kolom kurang dari header).
Jenis   : integration (file DuckDB + CSV sementara).
"""


def test_bad_row_goes_to_quarantine(env):
    env.write_csv("Oktober", env.rows + [env.bad_row])

    result = env.load()

    assert result["row_count"] == 3
    assert result["quarantined"] == 1
    lines = [row[0] for row in env.query("SELECT csv_line FROM raw._quarantine")]
    assert any("A4" in line for line in lines)


def test_quarantine_is_not_duplicated_on_reload(env):
    env.write_csv("Oktober", env.rows + [env.bad_row])
    env.load()
    count_sql = "SELECT count(*) FROM raw._quarantine"
    first = env.query(count_sql)[0][0]

    env.load()

    assert first > 0
    assert env.query(count_sql)[0][0] == first
