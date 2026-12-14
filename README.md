# GB Grid Carbon Pipeline

![tests](https://github.com/Ayomide-Olusegun/gb-grid-carbon-pipeline/actions/workflows/tests.yml/badge.svg)
![daily pipeline](https://github.com/Ayomide-Olusegun/gb-grid-carbon-pipeline/actions/workflows/daily-pipeline.yml/badge.svg)

An automated data pipeline that collects Great Britain's electricity **carbon intensity** and **generation mix** every day, transforms and tests it with **dbt**, and publishes a report showing when electricity is cleanest and how much wind and solar are helping.

It runs itself: a scheduled GitHub Actions job fetches new data every morning, rebuilds the warehouse, runs every data-quality test, and commits the updated report back to this repository.

## Latest findings

**[Read the latest report →](output/report.md)** (updated daily)

![Daily intensity](output/daily_intensity.png)

![Hourly profile](output/hourly_profile.png)

![Fuel mix](output/fuel_mix.png)

## Architecture

```
Carbon Intensity API ──► EXTRACT ──► data/raw/*.json      (raw responses, kept untouched)
                                          │
                                          ▼
                         LOAD ──► DuckDB: raw.intensity, raw.generation
                                          │
                                          ▼
                    TRANSFORM (dbt) ──► staging views ──► mart tables
                                          │   + 20 data-quality tests
                                          ▼
                         REPORT ──► output/report.md + charts
```

| Step | Where | What it does |
|---|---|---|
| **Extract** | `pipeline/extract.py` | Downloads each day from the [National Grid ESO Carbon Intensity API](https://carbonintensity.org.uk/) and saves it as a raw JSON file. Skips days that are already complete, so re-runs only fetch new data (incremental and idempotent). Retries if the API is briefly unavailable. |
| **Load** | `pipeline/load.py` | Flattens the nested JSON into two tables in a local DuckDB warehouse. No cleaning here, so the raw layer always matches the source. |
| **Transform** | `transform/` (dbt) | **Staging** models fix data types, convert UTC to UK time (handling the clock changes), remove duplicate periods and use actual readings where available, otherwise the forecast. **Mart** models produce daily summaries, an hour-of-day profile, the daily fuel mix and an intensity-vs-wind table. |
| **Test** | `transform/models/*/schema.yml`, `transform/tests/` | Uniqueness and not-null checks, allowed values, a custom reusable `value_between` test, fuel shares adding up to 100% per period, and a check for missing half-hours. **If a test fails, the pipeline stops** before publishing bad numbers. |
| **Report** | `pipeline/report.py` | Writes the findings and charts. |

## How to run it

You need [uv](https://docs.astral.sh/uv/) installed.

```bash
uv sync                                    # install dependencies
uv run python run_pipeline.py --days 90    # first run: fetch the last 90 days
uv run python run_pipeline.py              # later runs: only new days are fetched
```

Then open `output/report.md`.

Or with Docker:

```bash
docker build -t grid-carbon .
docker run --rm -v "$(pwd)/data:/app/data" -v "$(pwd)/output:/app/output" grid-carbon
```

To explore the dbt models directly:

```bash
cd transform
uv run dbt build --profiles-dir .      # build all models and run all tests
uv run dbt docs generate --profiles-dir . && uv run dbt docs serve --profiles-dir .   # browse the model documentation and lineage graph
```

## Tests

```bash
uv run pytest
```

- **Unit tests** for extracting and flattening the API data, including skipping completed days, using a fake API so no internet is needed.
- **An end-to-end test** that runs the real load → dbt build → report steps on 10 days of saved sample data (`tests/fixtures/`), including the March clock change.

Both run automatically on every push.

## Project structure

```
gb-grid-carbon-pipeline/
├── run_pipeline.py              # runs all four steps
├── pipeline/
│   ├── extract.py               # API → raw JSON files
│   ├── load.py                  # raw JSON → DuckDB raw tables
│   └── report.py                # mart tables → report and charts
├── transform/                   # dbt project
│   ├── models/staging/          # cleaned, typed, deduplicated views
│   ├── models/marts/            # analysis-ready tables
│   └── tests/                   # custom data-quality tests
├── tests/                       # pytest unit and end-to-end tests
├── data/raw/                    # raw API responses (grows daily)
├── output/                      # latest report and charts
├── Dockerfile
└── .github/workflows/           # CI tests + daily scheduled run
```

## Built with

Python · requests · DuckDB · dbt · SQL · pandas · matplotlib · pytest · Docker · GitHub Actions · uv

## What's next

- Regional data (the API also publishes intensity for 14 GB regions)
- Compare forecasts with actual readings to measure forecast accuracy
- A small API or dashboard showing the best time to use electricity today

Data: [Carbon Intensity API](https://carbonintensity.org.uk/) by National Grid ESO, published under CC BY 4.0.
