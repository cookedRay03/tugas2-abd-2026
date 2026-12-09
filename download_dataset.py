import re
import sys
from pathlib import Path

from huggingface_hub import HfApi, snapshot_download


REPOSITORY_ID = "dknoxon/nyc-tlc-yellow-2024-25"
DATA_DIRECTORY = Path(__file__).resolve().parent / "data" / "raw"
PARQUET_PATTERN = re.compile(r"^year=2024/month=(?:0[1-9]|1[0-2])/[^/]+\.parquet$")


def main() -> int:
    DATA_DIRECTORY.mkdir(parents=True, exist_ok=True)

    try:
        repository_files = HfApi().list_repo_files(
            repo_id=REPOSITORY_ID,
            repo_type="dataset",
        )
        parquet_files = sorted(
            path
            for path in repository_files
            if PARQUET_PATTERN.fullmatch(path)
        )
        if not parquet_files:
            raise RuntimeError("Repository tidak berisi file Parquet tahun 2024.")

        print(
            f"Mengunduh {len(parquet_files)} file Parquet 2024 "
            f"dari {REPOSITORY_ID} ke {DATA_DIRECTORY}"
        )
        snapshot_download(
            repo_id=REPOSITORY_ID,
            repo_type="dataset",
            allow_patterns=parquet_files,
            local_dir=DATA_DIRECTORY,
        )

        downloaded_files = [DATA_DIRECTORY / path for path in parquet_files]
        missing_files = [path for path in downloaded_files if not path.is_file()]
        if missing_files:
            missing = ", ".join(str(path) for path in missing_files)
            raise RuntimeError(f"File berikut belum tersedia setelah unduhan: {missing}")

        total_size = 0
        print("\nFile Parquet yang tersedia:")
        for path in downloaded_files:
            size = path.stat().st_size
            total_size += size
            print(f"- {path.relative_to(DATA_DIRECTORY)}: {size:,} bytes ({size / 1_000_000:.2f} MB)")

        print(f"Total ukuran: {total_size:,} bytes ({total_size / 1_000_000:.2f} MB)")
        print("Unduhan selesai.")
        return 0
    except Exception as error:
        print(f"Gagal mengunduh dataset {REPOSITORY_ID}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
