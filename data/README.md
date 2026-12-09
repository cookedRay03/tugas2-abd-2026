# Panduan Dataset — Tugas 2 (Data Product)

Folder ini digunakan untuk menempatkan dataset yang dipakai dalam dashboard analitik.

> **PENTING:** Jangan pernah melakukan `git commit` atau `git push` file dataset besar (>100MB) langsung ke repository GitHub! File data besar harus diabaikan melalui `.gitignore`.

---

## Informasi Dataset Kelompok

- **Nama Dataset:** NYC Yellow Taxi Trip Records 2024
- **Sumber Data:** NYC Taxi & Limousine Commission (TLC) | https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
- **Ukuran File Mentah:** ±693 MB (berdasarkan metadata salinan dataset)
- **Jumlah Baris:** 41.169.720 baris
- **Format File:** Parquet

---

## Instruksi Pengunduhan & Penyiapan Data

Tuliskan perintah atau script untuk mengunduh dataset secara otomatis:

```bash
# Contoh pengunduhan menggunakan curl / wget:
# curl -L -o data/dataset_mentah.parquet https://url-sumber-data.com/data.parquet
```

---

## Skema Struktur Kolom Data

| Nama Kolom | Tipe Data | Deskripsi Makna Bisnis |
|------------|:---------:|------------------------|
| `timestamp` | Datetime | Waktu pencatatan observasi |
| `wilayah` | Utf8 | Nama provinsi / kota / stasiun |
| `kategori` | Utf8 | Pengelompokan jenis data |
| `nilai_metrik` | Float64 | Angka pengukuran utama |
