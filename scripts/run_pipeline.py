"""Run the whole pipeline: generate CSVs, load them into DuckDB, run dbt."""

import argparse
import subprocess
import sys
from pathlib import Path

import duckdb

from generate_data import ROOT, generate

RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "food_delivery.duckdb"


def load_raw():
    """Load every CSV as text. Types are set in the dbt staging models."""
    with duckdb.connect(str(DB_PATH)) as con:
        con.execute("create schema if not exists raw")
        for csv in sorted(RAW_DIR.glob("*.csv")):
            con.execute(
                f"create or replace table raw.{csv.stem} as "
                "select * from read_csv(?, all_varchar = true, header = true)",
                [str(csv)],
            )
            print(f"loaded raw.{csv.stem}")


def run_dbt():
    dbt = Path(sys.executable).parent / "dbt"
    command = [str(dbt) if dbt.exists() else "dbt", "build", "--profiles-dir", "."]
    subprocess.run(command, cwd=ROOT / "dbt", check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--orders", type=int, default=60_000)
    args = parser.parse_args()
    generate(RAW_DIR, n_orders=args.orders)
    load_raw()
    run_dbt()
