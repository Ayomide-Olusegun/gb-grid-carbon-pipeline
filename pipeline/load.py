"""LOAD: flatten the raw JSON files into tables in the DuckDB warehouse (schema `raw`).

The tables are rebuilt from the raw files on every run, so running it twice gives the same result.
Cleaning and business logic are NOT done here; that is dbt's job in the transform step.
"""

import json
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd

from .extract import records_for_day


def flatten_intensity(payload: dict, source_file: str) -> list[dict]:
    rows = []
    for record in payload.get("data", []):
        intensity = record.get("intensity") or {}
        rows.append(
            {
                "period_from": record.get("from"),
                "period_to": record.get("to"),
                "forecast": intensity.get("forecast"),
                "actual": intensity.get("actual"),
                "intensity_index": intensity.get("index"),
                "source_file": source_file,
            }
        )
    return rows


def flatten_generation(payload: dict, source_file: str) -> list[dict]:
    rows = []
    for record in payload.get("data", []):
        for fuel in record.get("generationmix") or []:
            rows.append(
                {
                    "period_from": record.get("from"),
                    "period_to": record.get("to"),
                    "fuel": fuel.get("fuel"),
                    "perc": fuel.get("perc"),
                    "source_file": source_file,
                }
            )
    return rows


FLATTENERS = {"intensity": flatten_intensity, "generation": flatten_generation}


def read_raw(raw_dir: Path, endpoint: str) -> pd.DataFrame:
    rows = []
    for path in sorted((Path(raw_dir) / endpoint).glob("*.json")):
        payload = json.loads(path.read_text())
        # Each file is named after its day; keep only periods starting on that day,
        # so the 23:30 period from the evening before isn't loaded twice.
        day = date.fromisoformat(path.stem)
        payload = {"data": records_for_day(payload, day)}
        rows.extend(FLATTENERS[endpoint](payload, path.name))
    return pd.DataFrame(rows)


def load(raw_dir: Path, db_path: Path) -> dict:
    """Create raw.intensity and raw.generation in the warehouse. Returns row counts."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    counts = {}
    for endpoint in FLATTENERS:
        df = read_raw(raw_dir, endpoint)
        if df.empty:
            raise FileNotFoundError(f"No raw {endpoint} files found in {raw_dir}/{endpoint}/")
        con.register("incoming", df)
        con.execute(f"CREATE OR REPLACE TABLE raw.{endpoint} AS SELECT * FROM incoming")
        con.unregister("incoming")
        counts[endpoint] = len(df)
    con.close()
    return counts
