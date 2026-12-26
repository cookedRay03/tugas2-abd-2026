from datetime import date
from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
import polars as pl
import streamlit as st

from download_dataset import download_dataset
from src.queries import (
    PAYMENT_TYPE_LABELS,
    find_dataset_files,
    hitung_moving_average_polars,
    query_dashboard_data,
    query_data_quality,
    query_filter_options,
    query_schema,
)
from src.utils import format_angka_ringkas, format_usd


ROOT = Path(__file__).resolve().parent
DATA_DIRECTORY = ROOT / "data" / "raw"
MONTH_LABELS = {
    1: "Januari",
    2: "Februari",
    3: "Maret",
    4: "April",
    5: "Mei",
    6: "Juni",
    7: "Juli",
    8: "Agustus",
    9: "September",
    10: "Oktober",
    11: "November",
    12: "Desember",
}

st.set_page_config(
    page_title="NYC Yellow Taxi 2024",
    page_icon="🚕",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data(show_spinner=False)
def cached_filter_options(files: tuple[str, ...]) -> dict[str, list[int]]:
    return query_filter_options(files)


@st.cache_data(show_spinner=False)
def cached_data_quality(files: tuple[str, ...]) -> dict[str, int]:
    return query_data_quality(files)


@st.cache_data(show_spinner=False)
def cached_schema(files: tuple[str, ...]) -> list[tuple[str, str]]:
    return query_schema(files)


@st.cache_data(show_spinner=False, max_entries=24)
def cached_dashboard_data(
    files: tuple[str, ...],
    start_date: date,
    end_date: date,
    months: tuple[int, ...],
    payment_types: tuple[int, ...],
    pickup_locations: tuple[int, ...],
) -> dict[str, pl.DataFrame]:
    return query_dashboard_data(
        files,
        start_date,
        end_date,
        months,
        payment_types,
        pickup_locations,
    )


st.title("🚕 NYC Yellow Taxi Trip Records 2024")
st.markdown(
    "Dashboard analitik perjalanan taksi kuning New York sepanjang 2024. "
    "Filter dan visualisasi dihitung dari Parquet menggunakan DuckDB dan Polars."
)

try:
    dataset_files = find_dataset_files(DATA_DIRECTORY)
except FileNotFoundError as error:
    st.warning(f"{error} Mengunduh dataset publik untuk lingkungan ini...")
    with st.spinner("Mengunduh data NYC Yellow Taxi 2024..."):
        download_dataset(DATA_DIRECTORY)
    dataset_files = find_dataset_files(DATA_DIRECTORY)

with st.spinner("Menyiapkan pilihan filter dari data Parquet..."):
    filter_options = cached_filter_options(dataset_files)

with st.sidebar:
    st.header("Filter Analisis")
    selected_months = st.multiselect(
        "Bulan pickup",
        options=list(MONTH_LABELS),
        default=list(MONTH_LABELS),
        format_func=lambda month: MONTH_LABELS[month],
    )
    date_range = st.date_input(
        "Rentang tanggal pickup",
        value=(date(2024, 1, 1), date(2024, 12, 31)),
        min_value=date(2024, 1, 1),
        max_value=date(2024, 12, 31),
    )
    selected_payment_types = st.multiselect(
        "Tipe pembayaran",
        options=filter_options["payment_types"],
        default=filter_options["payment_types"],
        format_func=lambda code: PAYMENT_TYPE_LABELS.get(code, f"Kode {code}"),
    )
    selected_pickups = st.multiselect(
        "Pickup Location ID (50 teratas)",
        options=filter_options["pickup_locations"],
        default=[],
        help="Tidak memilih lokasi berarti seluruh lokasi pickup.",
    )
    st.caption(
        "Sumber: NYC TLC Yellow Taxi 2024, disalin dari mirror Hugging Face. "
        "Timestamp pickup di luar 2024 dikecualikan dari analisis."
    )

if not selected_months or not selected_payment_types:
    st.warning("Pilih setidaknya satu bulan dan satu tipe pembayaran.")
    st.stop()

if isinstance(date_range, tuple):
    if len(date_range) == 0:
        st.warning("Pilih rentang tanggal pickup.")
        st.stop()
    if len(date_range) == 1:
        st.info("Pilih tanggal akhir pada rentang tanggal pickup.")
        st.stop()
    start_date, end_date = date_range[0], date_range[1]
else:
    start_date = end_date = date_range

if not set(selected_months) & set(range(start_date.month, end_date.month + 1)):
    st.warning("Rentang tanggal tidak beririsan dengan bulan yang dipilih.")
    st.stop()

with st.spinner("Menghitung ringkasan dengan DuckDB..."):
    dashboard_data = cached_dashboard_data(
        dataset_files,
        start_date,
        end_date,
        tuple(sorted(selected_months)),
        tuple(sorted(selected_payment_types)),
        tuple(sorted(selected_pickups)),
    )

summary = dashboard_data["kpis"].row(0, named=True)
trip_count = int(summary["trip_count"] or 0)
if trip_count == 0:
    st.info("Tidak ada perjalanan yang cocok dengan filter yang dipilih.")
    st.stop()

metric_columns = st.columns(4)
metric_columns[0].metric("Jumlah Perjalanan", f"{trip_count:,}")
metric_columns[1].metric(
    "Median Total Tarif (aproks.)",
    format_usd(summary["median_total_amount"] or 0),
)
metric_columns[2].metric(
    "Median Jarak (aproks.)",
    f"{summary['median_trip_distance'] or 0:.2f} mil",
)
metric_columns[3].metric(
    "Rata-rata Tarif Nonnegatif",
    format_usd(summary["mean_fare_amount"] or 0),
)

tab_trends, tab_distribution, tab_locations, tab_data = st.tabs(
    ["Tren Perjalanan", "Tarif & Pembayaran", "Lokasi", "Data & Kualitas"]
)

with tab_trends:
    st.subheader("Jumlah Perjalanan per Hari")
    daily = hitung_moving_average_polars(
        dashboard_data["daily"].sort("trip_date"),
        col_name="trips",
        window_size=7,
    )
    daily_plot = daily.to_pandas()
    trend_figure = go.Figure()
    trend_figure.add_trace(
        go.Scatter(
            x=daily_plot["trip_date"],
            y=daily_plot["trips"],
            mode="lines",
            name="Perjalanan harian",
            line={"color": "#93c5fd", "width": 1},
        )
    )
    trend_figure.add_trace(
        go.Scatter(
            x=daily_plot["trip_date"],
            y=daily_plot["ma_7d"],
            mode="lines",
            name="Rata-rata bergerak 7 hari",
            line={"color": "#1d4ed8", "width": 2.5},
        )
    )
    trend_figure.update_layout(
        template="plotly_white",
        hovermode="x unified",
        xaxis={"rangeslider": {"visible": True}},
        yaxis_title="Jumlah perjalanan",
    )
    st.plotly_chart(trend_figure, use_container_width=True)

    hourly = dashboard_data["hourly"].to_pandas()
    st.subheader("Waktu Pickup per Jam")
    hourly_figure = px.bar(
        hourly,
        x="pickup_hour",
        y="trips",
        labels={"pickup_hour": "Jam pickup", "trips": "Perjalanan"},
        template="plotly_white",
    )
    hourly_figure.update_xaxes(dtick=1)
    st.plotly_chart(hourly_figure, use_container_width=True)

with tab_distribution:
    payment_data = dashboard_data["payments"].with_columns(
        pl.col("payment_type").map_elements(
            lambda code: PAYMENT_TYPE_LABELS.get(code, f"Kode {code}"),
            return_dtype=pl.String,
        ).alias("payment_label")
    ).to_pandas()

    chart_columns = st.columns(2)
    payment_figure = px.pie(
        payment_data,
        names="payment_label",
        values="trips",
        hole=0.45,
        title="Komposisi Tipe Pembayaran",
    )
    chart_columns[0].plotly_chart(payment_figure, use_container_width=True)

    fare_sample = dashboard_data["fare_sample"].with_columns(
        pl.col("payment_type").map_elements(
            lambda code: PAYMENT_TYPE_LABELS.get(code, f"Kode {code}"),
            return_dtype=pl.String,
        ).alias("payment_label")
    ).to_pandas()
    fare_figure = px.box(
        fare_sample,
        x="payment_label",
        y="fare_amount",
        points=False,
        title="Distribusi Fare Amount (sampel; 0-300 USD)",
        labels={"payment_label": "Tipe pembayaran", "fare_amount": "Fare (USD)"},
    )
    chart_columns[1].plotly_chart(fare_figure, use_container_width=True)

    distance_sample = dashboard_data["distance_sample"].to_pandas()
    st.subheader("Jarak Perjalanan dan Fare")
    distance_figure = px.scatter(
        distance_sample,
        x="trip_distance",
        y="fare_amount",
        opacity=0.45,
        render_mode="webgl",
        labels={"trip_distance": "Jarak (mil)", "fare_amount": "Fare (USD)"},
        title="Sampel deterministik perjalanan (maksimum 12.000 titik)",
    )
    st.plotly_chart(distance_figure, use_container_width=True)
    st.caption(
        "Box plot dan scatter memakai sampel deterministik dan membatasi fare pada 0-300 USD "
        "agar anomali nilai ekstrem tidak menutupi pola utama."
    )

with tab_locations:
    pickup_data = dashboard_data["pickup_locations"].to_pandas()
    dropoff_data = dashboard_data["dropoff_locations"].to_pandas()
    location_columns = st.columns(2)
    pickup_figure = px.bar(
        pickup_data.sort_values("trips"),
        x="trips",
        y="location_id",
        orientation="h",
        title="15 Pickup Location ID Teratas",
        labels={"location_id": "Pickup Location ID", "trips": "Perjalanan"},
    )
    dropoff_figure = px.bar(
        dropoff_data.sort_values("trips"),
        x="trips",
        y="location_id",
        orientation="h",
        title="15 Dropoff Location ID Teratas",
        labels={"location_id": "Dropoff Location ID", "trips": "Perjalanan"},
    )
    location_columns[0].plotly_chart(pickup_figure, use_container_width=True)
    location_columns[1].plotly_chart(dropoff_figure, use_container_width=True)
    st.info(
        "Dataset perjalanan menyediakan Location ID, bukan geometri atau nama zona. "
        "Karena itu lokasi ditampilkan sebagai peringkat ID, bukan peta."
    )

with tab_data:
    st.subheader("Cuplikan Maksimum 500 Perjalanan Terbaru")
    sample_data = dashboard_data["sample"]
    st.dataframe(sample_data, use_container_width=True, hide_index=True)
    st.download_button(
        "Unduh cuplikan terfilter sebagai CSV",
        data=sample_data.write_csv(),
        file_name="nyc_yellow_taxi_2024_sample.csv",
        mime="text/csv",
    )

    with st.expander("Kualitas dan kelengkapan data"):
        if st.button("Hitung indikator kualitas lengkap", key="run_quality_check"):
            quality = cached_data_quality(dataset_files)
            quality_columns = st.columns(3)
            quality_columns[0].metric("Baris pada semua file", f"{quality['total_rows']:,}")
            quality_columns[1].metric("Pickup bertanggal 2024", f"{quality['pickup_in_2024']:,}")
            quality_columns[2].metric("Pickup di luar 2024", f"{quality['pickup_outside_2024']:,}")
            st.write(
                {
                    "Fare negatif": f"{quality['negative_fares']:,}",
                    "Total tarif negatif": f"{quality['negative_totals']:,}",
                    "Dropoff sebelum pickup": f"{quality['negative_durations']:,}",
                }
            )
            st.caption(
                "Baris dengan pickup di luar tahun 2024 dan nilai anomali tetap ada di sumber; "
                "rentang tanggal dashboard membatasi analisis ke pickup tahun 2024."
            )
        else:
            st.caption("Pemeriksaan lengkap memindai seluruh Parquet; klik tombol untuk menjalankannya.")
        st.subheader("Skema Kolom")
        st.dataframe(
            pl.DataFrame(cached_schema(dataset_files), schema=["Kolom", "Tipe"], orient="row"),
            use_container_width=True,
            hide_index=True,
        )

st.caption(
    f"Data terfilter: {format_angka_ringkas(trip_count)} perjalanan. "
    "Agregasi dijalankan pada file Parquet dengan DuckDB; hasil ringkas disajikan melalui Polars."
)
