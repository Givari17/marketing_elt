"""
conftest.py
-----------
Tujuan  : Fixture bersama untuk semua tes loader.
Isi     : fixture `env` = database DuckDB sementara + folder data sementara.
Catatan : - Tiap tes mendapat environment sendiri (tmp_path), jadi tes saling terpisah.
          - Semua tes memakai sumber meta_ads (regex nama file: "meta").
"""
import duckdb
import pytest

from include import loaders


class Env:
    """Database + folder data sementara, dengan helper kecil untuk tes."""

    header = "ad_id,date,impressions,spend,purchases,revenue"
    rows = [
        "A1,2024-10-01,100,5.0,2,20.0",
        "A2,2024-10-02,200,8.0,3,30.0",
        "A3,2024-10-03,300,9.0,4,40.0",
    ]
    bad_row = "A4,2024-10-04,400"  # kolom kurang dari header

    def __init__(self, tmp_path):
        self.db_path = str(tmp_path / "test.duckdb")
        self.data_dir = tmp_path / "data"
        self.data_dir.mkdir()
        loaders.init_warehouse(self.db_path)

    def write_csv(self, folder, rows, header=None):
        """Tulis meta_ads_test.csv di <data_dir>/<folder>/."""
        month_dir = self.data_dir / folder
        month_dir.mkdir(exist_ok=True)
        file = month_dir / "meta_ads_test.csv"
        header = header or self.header
        file.write_text("\n".join([header] + rows) + "\n")
        return file

    def load(self, folder="Oktober", period="2024-10"):
        return loaders.load_partition(
            "meta_ads", period, folder, "test-run",
            db_path=self.db_path, data_dir=self.data_dir,
        )

    def query(self, sql):
        con = duckdb.connect(self.db_path, read_only=True)
        result = con.execute(sql).fetchall()
        con.close()
        return result

    def fingerprint(self, period):
        """Jumlah baris + checksum isi satu partisi."""
        sql = f"""
            SELECT count(*), md5(string_agg(_row_hash, '' ORDER BY _row_hash))
            FROM raw.meta_ads WHERE _period = '{period}'
        """
        return self.query(sql)[0]


@pytest.fixture
def env(tmp_path):
    return Env(tmp_path)
