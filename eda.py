import html
from pathlib import Path

import plotly.express as px
import plotly.io as pio
import polars as pl


ROOT = Path(__file__).resolve().parent
DATA_DIRECTORY = ROOT / "data" / "raw"
REPORT_PATH = ROOT / "eda_report.html"
EXPECTED_MONTHS = {f"{month:02d}" for month in range(1, 13)}
NUMERIC_COLUMNS = [
    "passenger_count",
    "trip_distance",
    "fare_amount",
    "tip_amount",
    "total_amount",
]


def table_html(headers: list[str], rows: list[list[object]]) -> str:
    header_html = "".join(f"<th>{html.escape(header)}</th>" for header in headers)
    body_html = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in row) + "</tr>"
        for row in rows
    )
    return f"<table><thead><tr>{header_html}</tr></thead><tbody>{body_html}</tbody></table>"


def dataframe_table_html(frame: pl.DataFrame) -> str:
    rows = [["null" if value is None else value for value in row] for row in frame.rows()]
    return f'<div class="table-scroll">{table_html(frame.columns, rows)}</div>'


def main() -> None:
    files = sorted(DATA_DIRECTORY.glob("year=2024/month=*/yellow_tripdata_2024-*.parquet"))
    months = {path.parent.name.removeprefix("month=") for path in files}
    if months != EXPECTED_MONTHS or len(files) != 12:
        raise FileNotFoundError(
            "Dataset lengkap Januari-Desember 2024 tidak ditemukan di "
            f"{DATA_DIRECTORY}. Jalankan `python download_dataset.py` terlebih dahulu."
        )

    lazy_data = pl.scan_parquet([str(path) for path in files], hive_partitioning=False)
    schema = lazy_data.collect_schema()

    quality_expressions = [
        pl.len().alias("rows"),
        pl.col("tpep_pickup_datetime").min().alias("min_pickup"),
        pl.col("tpep_pickup_datetime").max().alias("max_pickup"),
        (
            (pl.col("tpep_pickup_datetime") < pl.datetime(2024, 1, 1))
            | (pl.col("tpep_pickup_datetime") >= pl.datetime(2025, 1, 1))
        )
        .fill_null(False)
        .sum()
        .alias("pickup_outside_2024"),
        (pl.col("trip_distance") < 0).fill_null(False).sum().alias("negative_trip_distance"),
        (pl.col("fare_amount") < 0).fill_null(False).sum().alias("negative_fare_amount"),
        (pl.col("total_amount") < 0).fill_null(False).sum().alias("negative_total_amount"),
        (
            (pl.col("tpep_dropoff_datetime") < pl.col("tpep_pickup_datetime"))
            .fill_null(False)
            .sum()
        ).alias("negative_duration"),
    ]
    quality = lazy_data.select(quality_expressions).collect().row(0, named=True)

    nulls = lazy_data.select(
        [pl.col(column).null_count().alias(column) for column in schema.names()]
    ).collect().row(0, named=True)

    numeric_stats = lazy_data.select(
        expression
        for column in NUMERIC_COLUMNS
        for expression in (
            pl.col(column).min().alias(f"{column}_min"),
            pl.col(column).median().alias(f"{column}_median"),
            pl.col(column).mean().alias(f"{column}_mean"),
            pl.col(column).max().alias(f"{column}_max"),
        )
    ).collect().row(0, named=True)

    head_data = lazy_data.head(10).collect()
    tail_data = lazy_data.tail(10).collect()

    monthly_rows = (
        lazy_data.filter(pl.col("tpep_pickup_datetime").dt.year() == 2024)
        .group_by(pl.col("tpep_pickup_datetime").dt.month().alias("month"))
        .len(name="trips")
        .sort("month")
        .collect()
        .to_dicts()
    )
    payment_rows = (
        lazy_data.group_by(pl.col("payment_type").cast(pl.String).fill_null("null"))
        .len(name="trips")
        .sort("trips", descending=True)
        .collect()
        .to_dicts()
    )
    location_rows = (
        lazy_data.group_by("PULocationID")
        .len(name="trips")
        .sort("trips", descending=True)
        .head(10)
        .collect()
        .to_dicts()
    )

    total_bytes = sum(path.stat().st_size for path in files)
    monthly_labels = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    monthly_frame = pl.DataFrame(monthly_rows).with_columns(
        pl.col("month").map_elements(lambda month: monthly_labels[month - 1], return_dtype=pl.String)
    )
    payment_frame = pl.DataFrame(payment_rows)
    location_frame = pl.DataFrame(location_rows).with_columns(
        pl.col("PULocationID").cast(pl.String).fill_null("null")
    )

    figures = [
        px.bar(monthly_frame, x="month", y="trips", title="Perjalanan per Bulan (Pickup 2024)"),
        px.bar(payment_frame, x="payment_type", y="trips", title="Jumlah Perjalanan per Payment Type"),
        px.bar(
            location_frame,
            x="PULocationID",
            y="trips",
            title="10 Pickup Location ID Teratas",
        ),
    ]
    chart_html = "\n".join(
        pio.to_html(figure, full_html=False, include_plotlyjs=index == 0)
        for index, figure in enumerate(figures)
    )

    schema_rows = [[name, str(dtype)] for name, dtype in schema.items()]
    null_rows = [[column, f"{count:,}"] for column, count in nulls.items()]
    quality_rows = [[name, f"{value:,}" if isinstance(value, int) else str(value)] for name, value in quality.items()]
    stats_rows = [
        [
            column,
            *(f"{numeric_stats[f'{column}_{stat}']:,.2f}" for stat in ("min", "median", "mean", "max")),
        ]
        for column in NUMERIC_COLUMNS
    ]

    sections = [
        f"<p><strong>File:</strong> {len(files)} Parquet &nbsp; "
        f"<strong>Baris:</strong> {quality['rows']:,} &nbsp; "
        f"<strong>Ukuran:</strong> {total_bytes:,} bytes ({total_bytes / 1_000_000:.2f} MB)</p>",
        "<h2>Rentang Waktu dan Pemeriksaan Kualitas</h2>"
        + table_html(["Metrik", "Nilai"], quality_rows),
        "<h2>Skema Kolom</h2>" + table_html(["Kolom", "Tipe"], schema_rows),
        "<h2>10 Data Teratas</h2>" + dataframe_table_html(head_data),
        "<h2>10 Data Terbawah</h2>" + dataframe_table_html(tail_data),
        "<h2>Nilai Kosong</h2>" + table_html(["Kolom", "Jumlah null"], null_rows),
        "<h2>Ringkasan Numerik</h2>"
        + table_html(["Kolom", "Min", "Median", "Mean", "Max"], stats_rows),
        "<h2>Visualisasi</h2>" + chart_html,
    ]
    report = f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EDA NYC Yellow Taxi 2024</title>
<style>
body {{ font-family: Arial, sans-serif; margin: 2rem auto; max-width: 1100px; padding: 0 1rem; color: #222; }}
table {{ border-collapse: collapse; margin: 1rem 0 2rem; width: 100%; }}
th, td {{ border: 1px solid #ddd; padding: .5rem; text-align: left; }}
th {{ background: #f2f4f7; }}
tr:nth-child(even) {{ background: #fafafa; }}
.table-scroll {{ overflow-x: auto; }}
.table-scroll table {{ width: max-content; min-width: 100%; font-size: .85rem; }}
</style>
</head>
<body>
<h1>Exploratory Data Analysis: NYC Yellow Taxi 2024</h1>
{''.join(sections)}
</body>
</html>"""
    REPORT_PATH.write_text(report, encoding="utf-8")

    print("EDA selesai")
    print(f"File Parquet: {len(files)}")
    print(f"Jumlah baris: {quality['rows']:,}")
    print(f"Ukuran total: {total_bytes:,} bytes ({total_bytes / 1_000_000:.2f} MB)")
    print(f"Pickup di luar 2024: {quality['pickup_outside_2024']:,}")
    print(f"Jumlah kolom: {len(schema)}")
    print(f"Laporan EDA: {REPORT_PATH}")


if __name__ == "__main__":
    main()