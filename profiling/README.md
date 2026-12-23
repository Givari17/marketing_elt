# Profiling raw

Mengenali isi tabel raw sebelum membuat model dbt. Hanya membaca `warehouse/marketing.duckdb`.

```bash
python profiling/profile_raw.py                    # ringkasan semua sumber
python profiling/profile_raw.py sales              # detail per kolom satu sumber
python profiling/profile_raw.py sales --keys a,b   # uji apakah kombinasi a,b unik
```

Jalankan saat DAG tidak berjalan (DuckDB hanya boleh satu writer).
