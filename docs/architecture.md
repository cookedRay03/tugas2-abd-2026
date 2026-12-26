# Proposal dan Arsitektur Data Product

**Mata Kuliah:** Analisis Big Data
**Nama Tim:** Wira Pratama
**Judul Produk:** NYC Yellow Taxi Trip Analytics 2024
**Status:** Implementasi dashboard lokal menggunakan data tahun 2024.

## 1. Pitch Produk

### Latar belakang

NYC Taxi and Limousine Commission (TLC) menerbitkan catatan perjalanan taksi dalam volume besar. Data mentah bulanan sulit dijelajahi secara manual, sedangkan pola jumlah perjalanan, jam sibuk, tarif, pembayaran, dan lokasi pickup/dropoff berguna untuk memahami aktivitas layanan taksi.

Dashboard ini menyaring catatan berdasarkan tanggal, bulan, tipe pembayaran, dan pickup location ID. Pengguna dapat membandingkan pola perjalanan tanpa harus memuat puluhan juta baris ke memori antarmuka.

### Sasaran pengguna

- Mahasiswa dan pengajar yang mempelajari analisis data skala besar.
- Analis transportasi yang membutuhkan eksplorasi awal atas pola perjalanan dan tarif.
- Pengguna umum yang ingin melihat pola historis taksi New York.

Dashboard bersifat eksploratif; temuan tidak dimaksudkan sebagai estimasi kausal atau rekomendasi kebijakan.

### Pertanyaan analitik

- Bagaimana volume perjalanan berubah menurut tanggal dan jam pickup?
- Bagaimana komposisi metode pembayaran dan nilai tarif?
- Pickup dan dropoff Location ID mana yang paling sering muncul pada filter yang dipilih?
- Apa anomali kualitas data yang perlu diperhatikan sebelum analisis lanjutan?

## 2. Dataset dan Skala

| Parameter | Keterangan |
|---|---|
| Dataset | NYC Yellow Taxi Trip Records 2024 |
| Sumber resmi | [NYC TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) |
| Mirror yang digunakan | [dknoxon/nyc-tlc-yellow-2024-25](https://huggingface.co/datasets/dknoxon/nyc-tlc-yellow-2024-25) |
| Format | 12 file Parquet, satu file per bulan |
| Ukuran hasil unduh | 693,001,713 bytes (693.00 MB desimal) |
| Baris | 41,169,720 |
| Periode partisi | Januari-Desember 2024 |
| Pickup bertanggal 2024 | 41,169,664 |

Kolom analitik utama mencakup `tpep_pickup_datetime`, `tpep_dropoff_datetime`, `passenger_count`, `trip_distance`, `fare_amount`, `tip_amount`, `total_amount`, `payment_type`, `PULocationID`, dan `DOLocationID`. Skema lengkap dan hasil pemeriksaan data tercatat di [data/README.md](../data/README.md).

Data sumber memiliki 56 baris dengan timestamp pickup di luar 2024, 731,024 nilai `fare_amount` negatif, 609,344 nilai `total_amount` negatif, dan 1,575 waktu dropoff sebelum pickup. Dashboard membatasi timestamp pickup ke 2024 dan menampilkan indikator anomali; file sumber tidak dimodifikasi.

## 3. Arsitektur dan Aliran Data

```mermaid
flowchart TD
    A[NYC TLC public records] --> B[Hugging Face dataset mirror]
    B --> C[download_dataset.py: pilih 12 partisi 2024]
    C --> D[data/raw/year=2024/month=NN/*.parquet]
    D --> E[DuckDB: filter dan agregasi SQL]
    E --> F[Polars: moving average dan hasil ringkas]
    F --> G[Streamlit @st.cache_data]
    G --> H[Filter tanggal, bulan, pembayaran, pickup ID]
    H --> I[Plotly: tren, tarif, pembayaran, lokasi]
    I --> J[Hugging Face Spaces / Docker]
```

`data/raw/` dan seluruh file Parquet dikecualikan dari Git. Jika file tidak tersedia (misalnya pada container Space yang baru), aplikasi mengunduh partisi tahun 2024 dari mirror publik. Mekanisme `snapshot_download` menggunakan cache lokal Hugging Face ketika file sudah tersedia.

## 4. Pipeline, Query Engine, dan Caching

### Ekstraksi

`download_dataset.py` memeriksa file di repository, memilih hanya pola `year=2024/month=NN/*.parquet`, mengunduh ke `data/raw/`, menampilkan progres dan ukuran, serta melaporkan kegagalan. Folder dan partisi tujuan dibuat otomatis.

### DuckDB

DuckDB membaca file Parquet secara langsung dengan proyeksi kolom dan filter pushdown. Query menghitung KPI (median memakai `APPROX_QUANTILE` untuk mengurangi biaya komputasi), deret waktu harian/jam, komposisi pembayaran, peringkat lokasi, sampel tarif, cuplikan data, serta indikator kualitas. Baris mentah tidak dimuat sekaligus ke state Streamlit.

### Polars

Hasil agregasi DuckDB dikonversi ke Polars untuk transformasi ringan, termasuk rata-rata bergerak tujuh hari. Hasil ringkas tersebut kemudian digunakan untuk visualisasi dan tabel.

### Cache dan memori

Fungsi pembacaan opsi filter, kualitas, skema, dan hasil query dibungkus `st.cache_data`. Data mentah tetap di disk; cache menyimpan hanya hasil ringkasan berdasarkan file dan parameter filter.

## 5. Fitur Dashboard

- **Tren Perjalanan:** jumlah perjalanan per hari dengan rata-rata bergerak 7 hari dan jumlah pickup per jam.
- **Tarif & Pembayaran:** komposisi tipe pembayaran, box plot fare, dan hubungan jarak dengan fare.
- **Lokasi:** peringkat 15 pickup dan dropoff Location ID teratas.
- **Data & Kualitas:** cuplikan maksimal 500 perjalanan terfilter, unduhan CSV, skema, jumlah baris, serta indikator anomali.
- **Filter:** bulan, rentang tanggal pickup, tipe pembayaran, dan pickup Location ID.

Dataset yang digunakan tidak menyertakan koordinat atau lookup nama zona. Karena itu dashboard menampilkan Location ID dan tidak mengklaim menyediakan peta geografis.

## 6. Menjalankan Secara Lokal

```bash
pip install -r requirements.txt
python download_dataset.py
streamlit run app.py
```

Dashboard dibuka pada `http://localhost:8501`. Untuk membangun container:

```bash
docker build -t bigdata-dashboard .
docker run -p 8501:8501 bigdata-dashboard
```

## 7. Pembagian Peran

Informasi anggota tercatat di [identitas.md](../identitas.md). Tanggung jawab implementasi proyek mencakup perancangan arsitektur, pipeline dan query, dashboard, pengujian, serta deployment.
