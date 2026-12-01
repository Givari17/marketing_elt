# ETL Marketing - Iterasi 1 (Extract & Load)

CSV -> DuckDB (`raw` schema) lewat Airflow di Docker.

## Struktur
```
Data/                    <- taruh data kamu di sini (Oktober/, November/, Desember/, G4/, Email marketing/)
dags/ingest_raw_dag.py   <- DAG + dynamic task mapping (6 sumber x periode = 18 partisi)
include/config.py        <- registry sumber, regex nama file, kolom wajib
include/loaders.py       <- logika load idempoten
idempotency/             <- uji idempotensi (terpisah dari infra; lihat idempotency/README.md)
warehouse/marketing.duckdb
```

## Menjalankan (Airflow 3.3.2 + CeleryExecutor)
```bash
cp .env.example .env
# isi FERNET_KEY di .env:
python3 -c "import base64,os;print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
# sesuaikan AIRFLOW_UID (id -u) dan DATA_YEAR

docker compose build
docker compose up airflow-init      # migrate DB, buat user, buat pool duckdb_writer
docker compose up -d
docker compose ps                   # tunggu semua service healthy
# UI: http://localhost:8080  (airflow / airflow) -> trigger DAG `ingest_raw_marketing`
# Flower (opsional): docker compose --profile flower up -d  -> http://localhost:5555
```

Service: postgres, redis, airflow-apiserver, airflow-scheduler, airflow-dag-processor,
airflow-worker, airflow-triggerer (+ flower opsional).

## Hasil yang diharapkan
- Tabel `raw.meta_ads`, `raw.google_ads`, `raw.sales`, `raw.inventory`, `raw.ga4`, `raw.email_marketing`
- Kolom metadata: `_source_file`, `_period`, `_loaded_at`, `_row_hash`
- Log per partisi: `raw._load_audit` (status: SUCCESS / EMPTY / MISSING_FILE / FAILED; kolom `quarantined_rows`)
- Karantina baris rusak: `raw._quarantine` (nomor baris, teks asli, jenis & pesan error)

## Pengujian

Pengujian dibagi dua. Uji manual sekarang hanya untuk Tahap 1 dan idempotensi.
Skenario handling missing dikerjakan sebagai tes otomatis di Iterasi 2.

### Tahap 1: run pertama
1. Jalankan infrastruktur sesuai bagian "Menjalankan" sampai UI `localhost:8080` muncul.
2. Trigger DAG `ingest_raw_marketing` dan tunggu selesai. Task hijau belum cukup: buka log task `summarize`
   dan cek status, jumlah baris, kolom `quarantine`, dan warning per partisi.

### Tahap 2: uji idempotensi (folder `idempotency/`)
Berjalan di luar Docker dan hanya membaca `warehouse/marketing.duckdb` setelah DAG selesai.
```bash
pip install duckdb==1.1.3
python idempotency/snapshot.py run1      # setelah run pertama selesai
# trigger DAG lagi, tunggu selesai
python idempotency/snapshot.py run2
python idempotency/compare.py run1 run2  # harus PASS
```
Ulangi 2-3 kali. Jangan ambil snapshot saat DAG berjalan.

### Iterasi 2: Pytest & Soda
- **Pytest** menguji logika kode (tanpa Docker): file hilang, file kosong, kolom hilang, baris rusak
  dikarantina, data berubah hanya mengubah partisinya.
- **Soda** menguji isi tabel di warehouse: kolom wajib kosong, duplikat, jumlah baris.

## Catatan
- **DuckDB single-writer & pool.** DuckDB tidak mengizinkan proses lain membuka file `.duckdb` selama ada
  proses yang memegang koneksi tulis, termasuk koneksi `read_only=True`. Pool `duckdb_writer` (1 slot) hanya
  mengatur task Airflow, sehingga 18 partisi + `init_warehouse` + `summarize` berjalan berurutan walaupun worker
  Celery punya banyak proses. Proses di luar Airflow (DBeaver, python di terminal, `snapshot.py`) tidak terlihat
  oleh pool, jadi **jangan membuka file `.duckdb` saat DAG berjalan**. Tunggu DAG selesai, lalu buka
  (`read_only=True` aman setelah itu).
- Jika task menunggu terus di status `scheduled`, cek Admin -> Pools di UI: pool `duckdb_writer` harus ada
  (dibuat oleh `airflow-init`).
- Hanya container `airflow-worker` yang menyentuh file DuckDB. File berada di bind mount satu host
  (`./warehouse`); jangan letakkan di network filesystem.
- **Karantina** memakai fitur `store_rejects` DuckDB dan hanya menangkap kerusakan struktur CSV (kolom kurang/lebih,
  kutip tak tertutup, baris terlalu panjang, encoding). `null_padding=false`, jadi baris dengan kolom kurang dari header
  ikut dikarantina, tidak diisi NULL. Nilai kosong yang sah (sel kosong dengan jumlah kolom benar) tetap dimuat apa adanya.
- Google Ads: katalogmu menyebut header & sample row tidak sejajar. Raw layer memuat apa adanya; perbaikan di staging (Iterasi 2).
