# Panduan Dataset - Tugas 2 (Data Product)

Folder ini digunakan untuk menempatkan dataset yang dipakai dalam dashboard analitik.

> **PENTING:** Jangan pernah melakukan `git commit` atau `git push` file dataset besar (>100MB) langsung ke repository GitHub! File data besar diabaikan melalui `.gitignore`.

## Informasi Dataset

- **Nama:** NYC Yellow Taxi Trip Records 2024
- **Sumber resmi:** https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
- **Mirror:** https://huggingface.co/datasets/dknoxon/nyc-tlc-yellow-2024-25
- **Repository ID:** `dknoxon/nyc-tlc-yellow-2024-25`
- **Format:** Parquet bulanan
- **Jumlah file:** 12
- **Ukuran aktual:** 693,001,713 bytes (693.00 MB desimal)
- **Jumlah baris aktual:** 41,169,720
- **Rentang partisi:** Januari-Desember 2024 (`year=2024/month=01` sampai `month=12`)

Unduh atau lanjutkan unduhan (file yang sudah tersedia akan menggunakan cache Hugging Face):

```bash
python download_dataset.py
```

File disimpan di `data/raw/year=2024/month=NN/`.

## Validasi Dataset

Skema Parquet (Polars):

| Kolom | Tipe |
|---|---|
| `VendorID` | Int32 |
| `tpep_pickup_datetime` | Datetime(us) |
| `tpep_dropoff_datetime` | Datetime(us) |
| `passenger_count` | Int64 |
| `trip_distance` | Float64 |
| `RatecodeID` | Int64 |
| `store_and_fwd_flag` | String |
| `PULocationID` | Int32 |
| `DOLocationID` | Int32 |
| `payment_type` | Int64 |
| `fare_amount` | Float64 |
| `extra` | Float64 |
| `mta_tax` | Float64 |
| `tip_amount` | Float64 |
| `tolls_amount` | Float64 |
| `improvement_surcharge` | Float64 |
| `total_amount` | Float64 |
| `congestion_surcharge` | Float64 |
| `Airport_fee` | Float64 |

Sebanyak 41,169,664 baris memiliki tahun pickup 2024. Ada 56 baris dengan timestamp pickup di luar 2024 (tahun 2002, 2008, 2009, 2023, 2025, dan 2026); data sumber tidak diubah atau dibuang.
