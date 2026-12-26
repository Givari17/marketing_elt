# dbt - staging (Iterasi 2)

Dijalankan Airflow: DAG `transform_dbt_marketing` otomatis jalan setelah `ingest_raw_marketing` sukses
(Asset `duckdb://marketing/raw`). Urutan task: dbt_run_staging >> dbt_test_staging.

Transformasi yang disengaja (raw tidak diubah):
- Inventory: tahun 2023 digeser ke 2024; tanggal asli di `original_date`.
- GA4: digeser 1430 hari ke Q4 2024 (sintetis, hari dalam minggu bergeser).
- Google Ads: nama lokasi India dikosongkan (baris dan metrik dipertahankan).
