"""Run the whole pipeline: extract -> load -> transform and test (dbt) -> report.

Examples:
    uv run python run_pipeline.py              # last 30 days
    uv run python run_pipeline.py --days 90    # last 90 days
    uv run python run_pipeline.py --skip-extract   # rebuild from raw files already saved
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

from pipeline.extract import extract
from pipeline.load import load
from pipeline.report import build_report

ROOT = Path(__file__).resolve().parent


def run_dbt(warehouse: Path) -> None:
    """Build every dbt model and run every data test. Stops the pipeline if a test fails."""
    env = {**os.environ, "WAREHOUSE_PATH": str(warehouse.resolve())}
    transform = ROOT / "transform"
    result = subprocess.run(
        ["dbt", "build", "--project-dir", str(transform), "--profiles-dir", str(transform)],
        env=env,
    )
    if result.returncode != 0:
        sys.exit("dbt build failed: a model or data-quality test did not pass. See the output above.")


def main() -> None:
    parser = argparse.ArgumentParser(description="GB grid carbon intensity pipeline")
    parser.add_argument("--days", type=int, default=30, help="How many past days to make sure are downloaded")
    parser.add_argument("--raw", default="data/raw", help="Folder for raw JSON files")
    parser.add_argument("--warehouse", default="data/warehouse.duckdb", help="DuckDB warehouse file")
    parser.add_argument("--output", default="output", help="Folder for the report and charts")
    parser.add_argument("--skip-extract", action="store_true", help="Don't call the API; use saved raw files")
    args = parser.parse_args()

    raw, warehouse = Path(args.raw), Path(args.warehouse)

    if not args.skip_extract:
        print(f"1/4 Extract: checking the last {args.days} days...")
        stats = extract(raw, args.days)
        print(f"    downloaded {stats['downloaded']} file(s), {stats['skipped']} already complete")

    print("2/4 Load: raw JSON -> DuckDB")
    counts = load(raw, warehouse)
    print(f"    {counts['intensity']} intensity rows, {counts['generation']} generation rows")

    print("3/4 Transform and test with dbt")
    run_dbt(warehouse)

    print("4/4 Report")
    build_report(warehouse, Path(args.output))
    print(f"Done. Open {args.output}/report.md")


if __name__ == "__main__":
    main()
