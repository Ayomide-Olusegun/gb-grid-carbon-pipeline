"""Create a small, realistic set of raw API files for testing, so tests never need the internet.

Run once (the generated files are committed):  uv run python tests/make_fixtures.py
"""

import json
import math
import random
from datetime import datetime, timedelta
from pathlib import Path

OUT = Path(__file__).parent / "fixtures" / "raw"
START = datetime(2026, 3, 23)  # includes the switch to British Summer Time on 29 March
DAYS = 10
FUELS = ["biomass", "coal", "imports", "gas", "nuclear", "other", "hydro", "solar", "wind"]


def index_for(value: int) -> str:
    for limit, name in ((40, "very low"), (120, "low"), (200, "moderate"), (290, "high")):
        if value < limit:
            return name
    return "very high"


def main() -> None:
    random.seed(7)
    for d in range(DAYS):
        day = START + timedelta(days=d)
        intensity, generation = [], []
        wind_base = random.uniform(10, 45)
        for p in range(48):
            start = day + timedelta(minutes=30 * p)
            end = start + timedelta(minutes=30)
            hour = start.hour + start.minute / 60
            solar = max(0.0, 12 * math.sin(math.pi * (hour - 6) / 12)) if 6 <= hour <= 18 else 0.0
            wind = max(2.0, wind_base + random.uniform(-4, 4))
            nuclear, biomass, hydro, imports, other, coal = 14.0, 6.0, 1.5, 9.0, 0.5, 0.0
            gas = max(0.0, 100 - (solar + wind + nuclear + biomass + hydro + imports + other + coal))
            shares = dict(zip(FUELS, [biomass, coal, imports, gas, nuclear, other, hydro, solar, wind]))
            value = int(round(gas * 3.9 + biomass * 1.2 + imports * 1.0))
            fmt = "%Y-%m-%dT%H:%MZ"
            intensity.append({
                "from": start.strftime(fmt), "to": end.strftime(fmt),
                "intensity": {"forecast": value + random.randint(-8, 8), "actual": value, "index": index_for(value)},
            })
            generation.append({
                "from": start.strftime(fmt), "to": end.strftime(fmt),
                "generationmix": [{"fuel": f, "perc": round(s, 1)} for f, s in shares.items()],
            })
        for endpoint, data in (("intensity", intensity), ("generation", generation)):
            path = OUT / endpoint / f"{day:%Y-%m-%d}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"data": data}))


if __name__ == "__main__":
    main()
