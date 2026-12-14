"""Unit tests for the extract and load steps (no internet needed)."""

import json
from datetime import date

import duckdb

from pipeline.extract import PERIODS_PER_DAY, day_url, extract, is_complete, raw_path, records_for_day
from pipeline.load import flatten_generation, flatten_intensity, load

SAMPLE_INTENSITY = {
    "data": [
        {"from": "2026-12-01T00:00Z", "to": "2026-12-01T00:30Z",
         "intensity": {"forecast": 150, "actual": 148, "index": "moderate"}},
        {"from": "2026-12-01T00:30Z", "to": "2026-12-01T01:00Z",
         "intensity": {"forecast": 140, "actual": None, "index": "moderate"}},
    ]
}
SAMPLE_GENERATION = {
    "data": [
        {"from": "2026-12-01T00:00Z", "to": "2026-12-01T00:30Z",
         "generationmix": [{"fuel": "wind", "perc": 40.0}, {"fuel": "gas", "perc": 60.0}]}
    ]
}


def test_day_url_covers_one_full_utc_day():
    assert day_url("intensity", date(2026, 12, 1)) == (
        "https://api.carbonintensity.org.uk/intensity/2026-12-01T00:00Z/2026-12-02T00:00Z"
    )


def day_payload(day, actual=100, extra_previous_evening=True):
    """48 half-hours for `day`, plus the 23:30 period from the evening before, like the real API."""
    records = []
    if extra_previous_evening:
        records.append({"from": "2026-11-30T23:30Z", "to": f"{day}T00:00Z",
                        "intensity": {"forecast": 1, "actual": 1, "index": "low"}})
    for p in range(PERIODS_PER_DAY):
        h, m = divmod(p * 30, 60)
        records.append({"from": f"{day}T{h:02d}:{m:02d}Z", "to": "x",
                        "intensity": {"forecast": 100, "actual": actual, "index": "low"}})
    return {"data": records}


def test_records_for_day_drops_the_previous_evening():
    payload = day_payload("2026-12-01")
    assert len(payload["data"]) == 49
    assert len(records_for_day(payload, date(2026, 12, 1))) == 48


def test_is_complete_needs_48_periods(tmp_path):
    path = tmp_path / "day.json"
    path.write_text(json.dumps({"data": day_payload("2026-12-01")["data"][:10]}))
    assert not is_complete(path, date(2026, 12, 1), today=date(2026, 12, 3))
    path.write_text(json.dumps(day_payload("2026-12-01")))
    assert is_complete(path, date(2026, 12, 1), today=date(2026, 12, 3))
    assert not is_complete(tmp_path / "missing.json", date(2026, 12, 1))


def test_recent_day_without_actuals_is_downloaded_again(tmp_path):
    path = tmp_path / "day.json"
    path.write_text(json.dumps(day_payload("2026-12-01", actual=None)))
    # Two days later the actual values may now be published, so fetch again
    assert not is_complete(path, date(2026, 12, 1), today=date(2026, 12, 3))
    # A month later, accept what we have instead of re-downloading forever
    assert is_complete(path, date(2026, 12, 1), today=date(2027, 1, 1))


def test_extract_skips_days_already_complete(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr("pipeline.extract.fetch", lambda url: calls.append(url) or {"data": []})
    today = date(2026, 12, 2)
    for endpoint in ("intensity", "generation"):
        path = raw_path(tmp_path, endpoint, date(2026, 12, 1))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(day_payload("2026-12-01")))
    stats = extract(tmp_path, days=1, today=today)
    assert stats == {"downloaded": 2, "skipped": 2}  # only today is fetched
    assert all("2026-12-02T00:00Z" in url for url in calls)


def test_flatten_intensity_keeps_missing_actuals_as_none():
    rows = flatten_intensity(SAMPLE_INTENSITY, "f.json")
    assert len(rows) == 2
    assert rows[1]["actual"] is None
    assert rows[0]["intensity_index"] == "moderate"


def test_flatten_generation_gives_one_row_per_fuel():
    rows = flatten_generation(SAMPLE_GENERATION, "f.json")
    assert [r["fuel"] for r in rows] == ["wind", "gas"]


def test_load_creates_raw_tables(tmp_path):
    for endpoint, payload in (("intensity", SAMPLE_INTENSITY), ("generation", SAMPLE_GENERATION)):
        folder = tmp_path / "raw" / endpoint
        folder.mkdir(parents=True)
        (folder / "2026-12-01.json").write_text(json.dumps(payload))
        # The real API adds the 23:30 period from the evening before; it must not be loaded
        extra = {"data": [{**payload["data"][0], "from": "2026-11-30T23:30Z"}] + payload["data"]}
        (folder / "2026-12-01.json").write_text(json.dumps(extra))
    db = tmp_path / "w.duckdb"
    counts = load(tmp_path / "raw", db)
    assert counts == {"intensity": 2, "generation": 2}
    con = duckdb.connect(str(db))
    assert con.execute("select count(*) from raw.intensity").fetchone()[0] == 2
