# Uji Idempotensi

Folder ini berdiri sendiri: tidak bergantung pada Docker, DAG, atau folder `Data/`.
Ia hanya membaca file `warehouse/marketing.duckdb` setelah DAG selesai.

## Persiapan (sekali)
```bash
pip install duckdb==1.1.3
```

## Cara pakai
```bash
python idempotency/snapshot.py run1     # setelah run pertama DAG selesai
# trigger DAG lagi, tunggu selesai
python idempotency/snapshot.py run2
python idempotency/compare.py run1 run2 # harus PASS
```
Ulangi 2-3 kali untuk keyakinan. Jangan ambil snapshot saat DAG berjalan.
