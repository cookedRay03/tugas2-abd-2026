from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any, Sequence

import duckdb
import polars as pl


DATASET_GLOB = "year=2024/month=*/yellow_tripdata_2024-*.parquet"
YEAR_START = datetime(2024, 1, 1)
YEAR_END = datetime(2025, 1, 1)
PAYMENT_TYPE_LABELS = {
    0: "Tidak tercatat (0)",
    1: "Kartu kredit",
    2: "Tunai",
    3: "Tanpa biaya",
    4: "Sengketa",
    5: "Tidak diketahui",
    6: "Transaksi dibatalkan",
}


def find_dataset_files(data_directory: Path | str) -> tuple[str, ...]:
    """Return all monthly 2024 Parquet files or raise a clear error."""
    directory = Path(data_directory)
    files = tuple(
        str(path.resolve())
        for path in sorted(directory.glob(DATASET_GLOB))
        if path.is_file()
    )
    if len(files) != 12:
        raise FileNotFoundError(
            f"Diperlukan 12 file Parquet Januari-Desember 2024 di {directory}; "
            f"ditemukan {len(files)}. Jalankan `python download_dataset.py`."
        )
    return files


def _connect() -> duckdb.DuckDBPyConnection:
    connection = duckdb.connect()
    connection.execute("SET preserve_insertion_order = false")
    return connection


def _query(
    connection: duckdb.DuckDBPyConnection,
    files: Sequence[str],
    statement: str,
    parameters: Sequence[Any] = (),
) -> pl.DataFrame:
    relation = connection.sql(statement, params=[list(files), *parameters])
    return pl.from_arrow(relation.to_arrow_table())


def _where_clause(
    start_date: date,
    end_date: date,
    months: Sequence[int] | None = None,
    payment_types: Sequence[int] | None = None,
    pickup_locations: Sequence[int] | None = None,
) -> tuple[str, list[Any]]:
    if start_date > end_date:
        raise ValueError("Tanggal mulai tidak boleh setelah tanggal akhir.")
    if start_date < YEAR_START.date() or end_date >= YEAR_END.date():
        raise ValueError("Rentang tanggal harus berada di dalam tahun 2024.")

    predicates = [
        "tpep_pickup_datetime >= ?",
        "tpep_pickup_datetime < ?",
        "tpep_pickup_datetime >= TIMESTAMP '2024-01-01 00:00:00'",
        "tpep_pickup_datetime < TIMESTAMP '2025-01-01 00:00:00'",
    ]
    parameters: list[Any] = [
        datetime.combine(start_date, time.min),
        datetime.combine(end_date + timedelta(days=1), time.min),
    ]

    if months is not None:
        valid_months = sorted(set(months))
        if not valid_months or any(month < 1 or month > 12 for month in valid_months):
            raise ValueError("Pilih setidaknya satu bulan yang valid (1-12).")
        predicates.append(f"month(tpep_pickup_datetime) IN ({','.join('?' for _ in valid_months)})")
        parameters.extend(valid_months)

    if payment_types is not None:
        selected_payments = sorted(set(payment_types))
        if not selected_payments:
            raise ValueError("Pilih setidaknya satu tipe pembayaran.")
        predicates.append(f"payment_type IN ({','.join('?' for _ in selected_payments)})")
        parameters.extend(selected_payments)

    if pickup_locations:
        selected_locations = sorted(set(pickup_locations))
        predicates.append(f"PULocationID IN ({','.join('?' for _ in selected_locations)})")
        parameters.extend(selected_locations)

    return " AND ".join(predicates), parameters


def query_filter_options(files: Sequence[str]) -> dict[str, list[int]]:
    """Read compact filter choices without materializing the trip dataset."""
    with _connect() as connection:
        grouped = _query(
            connection,
            files,
            """
            SELECT
                GROUPING(payment_type) AS payment_omitted,
                GROUPING(PULocationID) AS pickup_omitted,
                payment_type,
                PULocationID AS pickup_location,
                COUNT(*) AS trips
            FROM read_parquet(?, hive_partitioning = false)
            WHERE tpep_pickup_datetime >= TIMESTAMP '2024-01-01'
              AND tpep_pickup_datetime < TIMESTAMP '2025-01-01'
            GROUP BY GROUPING SETS ((), (payment_type), (PULocationID))
            """,
        )
    payments = (
        grouped.filter(
            (pl.col("payment_omitted") == 0)
            & (pl.col("pickup_omitted") == 1)
            & pl.col("payment_type").is_not_null()
        )
        .sort("payment_type")["payment_type"]
        .to_list()
    )
    locations = (
        grouped.filter(
            (pl.col("payment_omitted") == 1)
            & (pl.col("pickup_omitted") == 0)
            & pl.col("pickup_location").is_not_null()
        )
        .sort("trips", descending=True)
        .head(50)["pickup_location"]
        .to_list()
    )
    return {
        "payment_types": [int(value) for value in payments],
        "pickup_locations": [int(value) for value in locations],
    }


def query_data_quality(files: Sequence[str]) -> dict[str, int]:
    """Return row counts and source-quality indicators for the complete dataset."""
    with _connect() as connection:
        quality = _query(
            connection,
            files,
            """
            SELECT
                COUNT(*) AS total_rows,
                COUNT(*) FILTER (
                    WHERE tpep_pickup_datetime >= TIMESTAMP '2024-01-01'
                      AND tpep_pickup_datetime < TIMESTAMP '2025-01-01'
                ) AS pickup_in_2024,
                COUNT(*) FILTER (
                    WHERE tpep_pickup_datetime < TIMESTAMP '2024-01-01'
                       OR tpep_pickup_datetime >= TIMESTAMP '2025-01-01'
                ) AS pickup_outside_2024,
                COUNT(*) FILTER (WHERE fare_amount < 0) AS negative_fares,
                COUNT(*) FILTER (WHERE total_amount < 0) AS negative_totals,
                COUNT(*) FILTER (
                    WHERE tpep_dropoff_datetime < tpep_pickup_datetime
                ) AS negative_durations
            FROM read_parquet(?, hive_partitioning = false)
            """,
        )
    return {name: int(value) for name, value in quality.row(0, named=True).items()}


def query_schema(files: Sequence[str]) -> list[tuple[str, str]]:
    with _connect() as connection:
        schema = _query(
            connection,
            files,
            "DESCRIBE SELECT * FROM read_parquet(?, hive_partitioning = false)",
        )
    return list(zip(schema["column_name"].to_list(), schema["column_type"].to_list()))


def query_dashboard_data(
    files: Sequence[str],
    start_date: date,
    end_date: date,
    months: Sequence[int],
    payment_types: Sequence[int],
    pickup_locations: Sequence[int] = (),
) -> dict[str, pl.DataFrame]:
    """Run filtered aggregations in DuckDB and return only compact results to the UI."""
    where, filters = _where_clause(
        start_date,
        end_date,
        months=months,
        payment_types=payment_types,
        pickup_locations=pickup_locations,
    )
    source = "read_parquet(?, hive_partitioning = false)"
    results: dict[str, pl.DataFrame] = {}

    grouped_statement = f"""
        SELECT
            GROUPING(CAST(tpep_pickup_datetime AS DATE)) AS day_omitted,
            GROUPING(hour(tpep_pickup_datetime)) AS hour_omitted,
            GROUPING(payment_type) AS payment_omitted,
            GROUPING(PULocationID) AS pickup_omitted,
            GROUPING(DOLocationID) AS dropoff_omitted,
            CAST(tpep_pickup_datetime AS DATE) AS trip_date,
            hour(tpep_pickup_datetime) AS pickup_hour,
            payment_type,
            PULocationID,
            DOLocationID,
            COUNT(*) AS trips
        FROM {source}
        WHERE {where}
        GROUP BY GROUPING SETS (
            (),
            (CAST(tpep_pickup_datetime AS DATE)),
            (hour(tpep_pickup_datetime)),
            (payment_type),
            (PULocationID),
            (DOLocationID)
        )
    """
    summary_statement = f"""
        SELECT
            COUNT(*) AS trip_count,
            SUM(total_amount) AS recorded_total_amount,
            APPROX_QUANTILE(total_amount, 0.5) AS median_total_amount,
            APPROX_QUANTILE(trip_distance, 0.5) AS median_trip_distance,
            AVG(fare_amount) FILTER (WHERE fare_amount >= 0) AS mean_fare_amount
        FROM {source}
        WHERE {where}
    """
    sample_statement = f"""
        SELECT payment_type, fare_amount, total_amount, trip_distance
        FROM {source}
        WHERE {where}
          AND fare_amount BETWEEN 0 AND 300
          AND trip_distance BETWEEN 0 AND 100
          AND hash(VendorID, tpep_pickup_datetime) % 2048 = 0
        LIMIT 12000
    """
    selected_months = set(months)
    date_months = set(range(start_date.month, end_date.month + 1))
    eligible_months = selected_months & date_months
    if not eligible_months:
        raise ValueError("Rentang tanggal tidak beririsan dengan bulan yang dipilih.")
    detail_files = tuple(
        path
        for path in files
        if int(Path(path).parent.name.split("=")[1]) in eligible_months
    )
    detail_statement = f"""
        SELECT
            tpep_pickup_datetime,
            tpep_dropoff_datetime,
            passenger_count,
            trip_distance,
            fare_amount,
            tip_amount,
            total_amount,
            payment_type,
            PULocationID,
            DOLocationID
        FROM {source}
        WHERE {where}
        ORDER BY tpep_pickup_datetime DESC
        LIMIT 500
    """

    with _connect() as connection:
        grouped = _query(connection, files, grouped_statement, filters)
        results["kpis"] = _query(connection, files, summary_statement, filters)
        sample = _query(connection, files, sample_statement, filters)
        results["sample"] = _query(connection, detail_files, detail_statement, filters)

    results["daily"] = (
        grouped.filter(pl.col("day_omitted") == 0)
        .select("trip_date", "trips")
        .sort("trip_date")
    )
    results["hourly"] = (
        grouped.filter(pl.col("hour_omitted") == 0)
        .select("pickup_hour", "trips")
        .sort("pickup_hour")
    )
    results["payments"] = (
        grouped.filter(
            (pl.col("payment_omitted") == 0)
            & (pl.col("pickup_omitted") == 1)
            & (pl.col("dropoff_omitted") == 1)
        )
        .select("payment_type", "trips")
        .sort("trips", descending=True)
    )
    results["pickup_locations"] = (
        grouped.filter(
            (pl.col("pickup_omitted") == 0)
            & (pl.col("payment_omitted") == 1)
            & (pl.col("dropoff_omitted") == 1)
            & pl.col("PULocationID").is_not_null()
        )
        .select(pl.col("PULocationID").alias("location_id"), "trips")
        .sort("trips", descending=True)
        .head(15)
    )
    results["dropoff_locations"] = (
        grouped.filter(
            (pl.col("dropoff_omitted") == 0)
            & (pl.col("payment_omitted") == 1)
            & (pl.col("pickup_omitted") == 1)
            & pl.col("DOLocationID").is_not_null()
        )
        .select(pl.col("DOLocationID").alias("location_id"), "trips")
        .sort("trips", descending=True)
        .head(15)
    )
    results["fare_sample"] = sample.select("payment_type", "fare_amount", "total_amount")
    results["distance_sample"] = sample.select("trip_distance", "fare_amount")
    return results


def hitung_moving_average_polars(
    df: pl.DataFrame,
    col_name: str,
    window_size: int = 7,
) -> pl.DataFrame:
    """Add a trailing moving average to an already sorted Polars DataFrame."""
    if window_size < 1:
        raise ValueError("window_size harus lebih besar dari nol.")
    return df.with_columns(
        pl.col(col_name)
        .rolling_mean(window_size=window_size)
        .round(2)
        .alias(f"ma_{window_size}d")
    )
