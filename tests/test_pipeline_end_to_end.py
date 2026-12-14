"""Runs the real load -> dbt build -> report steps on the saved fixture data.

This proves the whole pipeline works together, including every dbt model and data test.
"""

from pathlib import Path

import duckdb

from pipeline.load import load
from pipeline.report import build_report
from run_pipeline import run_dbt

FIXTURES = Path(__file__).parent / "fixtures" / "raw"


def test_full_pipeline_on_fixture_data(tmp_path):
    warehouse = tmp_path / "warehouse.duckdb"
    load(FIXTURES, warehouse)
    run_dbt(warehouse)  # exits with an error if any dbt model or test fails

    con = duckdb.connect(str(warehouse), read_only=True)
    days = con.execute("select count(*) from marts.fct_daily_carbon where is_complete_day").fetchone()[0]
    hours = con.execute("select count(distinct hour_uk) from marts.fct_hourly_profile").fetchone()[0]
    con.close()
    assert days >= 10
    assert hours == 24

    report = build_report(warehouse, tmp_path / "out")
    assert "Key findings" in report
    assert (tmp_path / "out" / "hourly_profile.png").exists()
