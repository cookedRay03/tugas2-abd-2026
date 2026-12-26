---
title: NYC Yellow Taxi Analytics 2024
emoji: 🚕
colorFrom: blue
colorTo: green
sdk: docker
app_port: 8501
pinned: false
---

# NYC Yellow Taxi Trip Analytics 2024

Produk data interaktif untuk mengeksplorasi catatan perjalanan taksi kuning New York pada 2024. Dashboard menggunakan Streamlit, DuckDB, Polars, dan Plotly untuk menganalisis 12 file Parquet bulanan tanpa memuat seluruh data mentah ke memori antarmuka.

## Tujuan dan Pengguna

Dashboard ditujukan untuk mahasiswa, pengajar, dan analis transportasi yang ingin mengeksplorasi volume perjalanan, pola jam pickup, tarif, metode pembayaran, dan Location ID yang sering digunakan. Hasilnya bersifat eksploratif, bukan analisis kausal atau rekomendasi kebijakan.

## Dataset

- **Nama:** NYC Yellow Taxi Trip Records 2024
- **Sumber resmi:** [NYC Taxi & Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)
- **Mirror:** [dknoxon/nyc-tlc-yellow-2024-25](https://huggingface.co/datasets/dknoxon/nyc-tlc-yellow-2024-25)
- **Periode partisi:** Januari-Desember 2024
- **Jumlah file:** 12 Parquet
- **Ukuran aktual:** 693,001,713 bytes (693.00 MB desimal)
- **Jumlah baris:** 41,169,720

Dataset disimpan di `data/raw/year=2024/month=NN/` dan tidak dimasukkan ke Git. Untuk mengunduh:

```bash
python download_dataset.py
```

Jika file belum tersedia, aplikasi juga menjalankan pengunduhan dari mirror publik ketika mulai. Detail skema ada di [data/README.md](data/README.md).

## Fitur Dashboard

- Filter bulan, rentang tanggal pickup, tipe pembayaran, dan pickup Location ID.
- KPI jumlah perjalanan, median aproksimasi total tarif dan jarak, serta rata-rata fare nonnegatif.
- Tren harian dengan moving average 7 hari serta volume pickup per jam.
- Komposisi pembayaran, distribusi fare, dan hubungan jarak dengan fare.
- Peringkat 15 pickup dan dropoff Location ID teratas.
- Tabel cuplikan maksimal 500 perjalanan terfilter, opsi unduh CSV, serta pemeriksaan kualitas.

File yang tersedia tidak menyertakan koordinat atau lookup zona, sehingga lokasi disajikan sebagai ID dan bukan peta. Grafik tarif menggunakan sampel deterministik dan membatasi fare ke 0-300 USD agar nilai ekstrem tidak menutupi pola.

## Arsitektur

1. `download_dataset.py` mengambil hanya file Parquet tahun 2024 dari Hugging Face.
2. DuckDB membaca dan mengagregasi file Parquet secara langsung dengan filter pushdown.
3. Polars mengolah hasil ringkas, termasuk moving average.
4. Streamlit menyimpan hasil query/cache berdasarkan filter dengan `st.cache_data`.
5. Plotly menampilkan grafik interaktif.

Diagram dan penjelasan lengkap: [docs/architecture.md](docs/architecture.md).

## Catatan Kualitas Data

Validasi menemukan 41,169,664 baris dengan timestamp pickup pada 2024. Ada 56 timestamp pickup di luar tahun tersebut, 731,024 nilai fare negatif, 609,344 nilai total tarif negatif, dan 1,575 waktu dropoff sebelum pickup. Baris sumber tidak diubah; analisis dashboard membatasi tanggal pickup ke 2024 dan menampilkan catatan kualitas.

## Kepatuhan UU Pelindungan Data Pribadi (UU PDP)

Penggunaan dataset pada proyek ini memperhatikan prinsip **Undang-Undang Nomor 27 Tahun 2022 tentang Pelindungan Data Pribadi (UU PDP)**:

- **Data publik & tanpa identitas pribadi (PII):** Dataset NYC Yellow Taxi Trip Records merupakan data terbuka resmi dari NYC TLC yang tidak memuat identitas pribadi penumpang maupun pengemudi (tidak ada nama, NIK, nomor telepon, nomor kartu pembayaran, alamat spesifik, ataupun koordinat GPS presisi; lokasi hanya direpresentasikan oleh `PULocationID` dan `DOLocationID`).
- **Pembatasan tujuan & minimalisasi data:** Pemrosesan hanya ditujukan untuk eksplorasi statistik akademik (volume perjalanan, jam sibuk, tarif, dan metode pembayaran), bukan untuk pelacakan atau pembuatan profil individu.
- **Keamanan & tata kelola:** File data mentah dikecualikan dari repository Git (`.gitignore`), dan antarmuka hanya menampilkan hasil agregasi serta cuplikan maksimal 500 baris untuk meminimalkan eksposur data mentah.

## Menjalankan Lokal

```bash
pip install -r requirements.txt
python download_dataset.py
streamlit run app.py
```

Buka `http://localhost:8501`. Untuk menjalankan dengan Docker:

```bash
docker build -t bigdata-dashboard .
docker run -p 8501:8501 bigdata-dashboard
```

`.dockerignore` mencegah file dataset mentah dimasukkan ke build context; container mengunduh data publik saat aplikasi dimulai.

## Hugging Face Spaces dan Demo

- **Space yang tercantum:** [WiraYudha/ABD-Tugas2](https://huggingface.co/spaces/WiraYudha/ABD-Tugas2)
- **Status deploy aplikasi Streamlit:** belum terverifikasi. Space saat ini tercatat sebagai `static`; Space perlu dikonfigurasi sebagai Docker sebelum dashboard ini dapat berjalan di sana.
- **Video demo 3-5 menit:** [Tonton Demo di YouTube](https://youtu.be/1_rrvfVNtQs)

## Struktur Proyek

```text
.
├── data/
│   ├── raw/                  # File Parquet (diabaikan Git)
│   └── README.md             # Sumber, skema, dan hasil validasi data
├── docs/
│   └── architecture.md       # Pitch dan arsitektur data
├── src/
│   ├── queries.py            # Query DuckDB dan transformasi Polars
│   └── utils.py              # Utilitas pemformatan dan data
├── app.py                    # Aplikasi Streamlit
├── download_dataset.py       # Unduh data 2024 dari Hugging Face
├── eda.py                    # Analisis eksplorasi dataset
├── Dockerfile
├── requirements.txt
└── README.md
```

## Kelompok

Identitas anggota dicatat di [identitas.md](identitas.md).

## Pernyataan Penggunaan AI

- **AI yang digunakan:** ChatGPT, Claude, dan GitHub Copilot (Fusion/Copilot SDK).
- **Bantuan AI:** saran dataset dan prompt pengunduhan; pembuatan skrip pengunduhan dan EDA; serta bantuan implementasi query, dashboard, arsitektur, dan dokumentasi.
- **Komitmen:** anggota tim memahami kode yang diserahkan dan bertanggung jawab atas integritas serta fungsionalitasnya.
