"""EXTRACT: download raw data from the National Grid ESO Carbon Intensity API.

Each day is saved as its own JSON file, untouched, in data/raw/<endpoint>/<YYYY-MM-DD>.json.
Keeping the raw data means everything else can always be rebuilt from it.
Days that are already complete are skipped, so running the pipeline again only fetches what is new.
"""

import json
import time
from datetime import date, timedelta
from pathlib import Path

import requests

BASE_URL = "https://api.carbonintensity.org.uk"
ENDPOINTS = ("intensity", "generation")
PERIODS_PER_DAY = 48  # one reading every 30 minutes
REFRESH_DAYS = 7      # actual measurements arrive after the forecasts, so recent days are re-checked


def day_url(endpoint: str, day: date) -> str:
    """API address for one full UTC day, e.g. /intensity/2026-12-01T00:00Z/2026-12-02T00:00Z."""
    start = f"{day:%Y-%m-%d}T00:00Z"
    end = f"{day + timedelta(days=1):%Y-%m-%d}T00:00Z"
    return f"{BASE_URL}/{endpoint}/{start}/{end}"


def raw_path(raw_dir: Path, endpoint: str, day: date) -> Path:
    return Path(raw_dir) / endpoint / f"{day:%Y-%m-%d}.json"


def records_for_day(payload: dict, day: date) -> list[dict]:
    """The API also returns the half-hour that ends at midnight (23:30 the day before).
    Keep only the periods that start on the requested day."""
    prefix = f"{day:%Y-%m-%d}"
    return [r for r in payload.get("data", []) if str(r.get("from", "")).startswith(prefix)]


def is_complete(path: Path, day: date, today: date | None = None) -> bool:
    """A saved day is complete when it has all 48 periods and, for recent days, every
    intensity reading has its actual (measured) value, not just the forecast.
    Days older than REFRESH_DAYS are accepted as they are, so a gap at the source
    doesn't cause endless re-downloads."""
    if not path.exists():
        return False
    try:
        records = records_for_day(json.loads(path.read_text()), day)
    except json.JSONDecodeError:
        return False
    if len(records) < PERIODS_PER_DAY:
        return False
    today = today or date.today()
    if (today - day).days > REFRESH_DAYS:
        return True
    needs_actuals = any("intensity" in r for r in records)
    return not needs_actuals or all((r.get("intensity") or {}).get("actual") is not None for r in records)


def fetch(url: str, retries: int = 3) -> dict:
    """Download one URL, waiting and trying again if the API is briefly unavailable."""
    for attempt in range(1, retries + 1):
        try:
            response = requests.get(url, headers={"Accept": "application/json"}, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.RequestException:
            if attempt == retries:
                raise
            time.sleep(2 * attempt)
    raise RuntimeError("unreachable")


def extract(raw_dir: Path, days: int, today: date | None = None) -> dict:
    """Download the last `days` days (up to and including today) for every endpoint."""
    today = today or date.today()
    stats = {"downloaded": 0, "skipped": 0}
    for offset in range(days, -1, -1):
        day = today - timedelta(days=offset)
        for endpoint in ENDPOINTS:
            path = raw_path(raw_dir, endpoint, day)
            if is_complete(path, day, today):
                stats["skipped"] += 1
                continue
            payload = fetch(day_url(endpoint, day))
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(payload))
            stats["downloaded"] += 1
    return stats
