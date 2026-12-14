"""REPORT: read the finished dbt tables and write charts plus a short findings report."""

from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

COLOURS = {
    "wind": "#2E86AB", "solar": "#F6C343", "nuclear": "#8E6CBF", "hydro": "#4FB3BF",
    "biomass": "#6A994E", "gas": "#C0504D", "coal": "#3D3D3D", "imports": "#A0A0A0", "other": "#D8D8D8",
}


def build_report(db_path: Path, out: Path) -> str:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path), read_only=True)

    # Only full days, so a half-finished today doesn't distort the daily figures.
    daily = con.execute("select * from marts.fct_daily_carbon where is_complete_day order by day_uk").df()
    hourly = con.execute("select * from marts.fct_hourly_profile").df()
    mix = con.execute("select * from marts.fct_daily_fuel_mix").df()
    wind_corr = con.execute(
        "select corr(intensity_gco2_kwh, wind_share_pct) from marts.fct_intensity_vs_wind"
    ).fetchone()[0]
    low_carbon = con.execute(
        """
        select round(avg(daily_low), 1) from (
            select day_uk, sum(avg_share_pct) as daily_low
            from marts.fct_daily_fuel_mix where is_low_carbon group by day_uk
        )
        """
    ).fetchone()[0]
    con.close()

    # Chart 1: daily average intensity
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(daily["day_uk"], daily["avg_intensity"], color="#1F3A5F", linewidth=1.8)
    ax.fill_between(daily["day_uk"], daily["min_intensity"], daily["max_intensity"], color="#1F3A5F", alpha=0.12,
                    label="daily range")
    ax.set_title("GB grid carbon intensity: daily average and range")
    ax.set_ylabel("gCO2 per kWh")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.autofmt_xdate()
    plt.tight_layout()
    plt.savefig(out / "daily_intensity.png", dpi=120)
    plt.close()

    # Chart 2: average by hour of day
    fig, ax = plt.subplots(figsize=(10, 4.5))
    for day_type, colour in (("weekday", "#1F3A5F"), ("weekend", "#C0504D")):
        part = hourly[hourly["day_type"] == day_type].sort_values("hour_uk")
        ax.plot(part["hour_uk"], part["avg_intensity"], marker="o", markersize=3, color=colour, label=day_type)
    ax.set_title("Average carbon intensity by hour of day (UK time)")
    ax.set_xlabel("Hour of day")
    ax.set_ylabel("gCO2 per kWh")
    ax.set_xticks(range(0, 24, 2))
    ax.legend()
    ax.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(out / "hourly_profile.png", dpi=120)
    plt.close()

    # Chart 3: fuel mix over time
    pivot = mix.pivot(index="day_uk", columns="fuel", values="avg_share_pct").fillna(0)
    order = [f for f in COLOURS if f in pivot.columns] + [f for f in pivot.columns if f not in COLOURS]
    pivot = pivot[order]
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.stackplot(pivot.index, pivot.T.values, labels=pivot.columns,
                 colors=[COLOURS.get(f, "#999999") for f in pivot.columns])
    ax.set_title("Daily generation mix")
    ax.set_ylabel("% of generation")
    ax.set_ylim(0, 100)
    ax.legend(loc="upper left", bbox_to_anchor=(1, 1), fontsize=8)
    fig.autofmt_xdate()
    plt.tight_layout()
    plt.savefig(out / "fuel_mix.png", dpi=120)
    plt.close()

    weekday = hourly[hourly["day_type"] == "weekday"]
    best_hour = weekday.loc[weekday["avg_intensity"].idxmin()]
    worst_hour = weekday.loc[weekday["avg_intensity"].idxmax()]
    cleanest = daily.loc[daily["avg_intensity"].idxmin()]
    dirtiest = daily.loc[daily["avg_intensity"].idxmax()]

    text = "\n".join([
        "# GB grid carbon report",
        "",
        f"Period: {daily['day_uk'].min():%d %b %Y} to {daily['day_uk'].max():%d %b %Y} ({len(daily)} days)",
        "",
        "## Key findings",
        "",
        f"- Average carbon intensity: **{daily['avg_intensity'].mean():.0f} gCO2/kWh**.",
        f"- Measured (actual) readings: **{daily['pct_actual_readings'].mean():.0f}%**; the rest are the "
        "official forecasts, used until the measurement is published.",
        f"- Cleanest day: **{cleanest['day_uk']:%a %d %b}** ({cleanest['avg_intensity']:.0f} gCO2/kWh). "
        f"Dirtiest day: **{dirtiest['day_uk']:%a %d %b}** ({dirtiest['avg_intensity']:.0f} gCO2/kWh).",
        f"- On weekdays, the cleanest hour to use electricity was **{int(best_hour['hour_uk']):02d}:00** "
        f"({best_hour['avg_intensity']:.0f} gCO2/kWh) and the dirtiest was **{int(worst_hour['hour_uk']):02d}:00** "
        f"({worst_hour['avg_intensity']:.0f} gCO2/kWh).",
        f"- Low-carbon sources (wind, solar, nuclear, hydro, biomass) supplied **{low_carbon}%** of generation on average.",
        f"- Correlation between wind share and carbon intensity: **{wind_corr:.2f}** "
        "(negative means more wind goes with cleaner electricity).",
        "",
        "## Charts",
        "",
        "![Daily intensity](daily_intensity.png)",
        "",
        "![Hourly profile](hourly_profile.png)",
        "",
        "![Fuel mix](fuel_mix.png)",
        "",
    ])
    (out / "report.md").write_text(text)
    daily.to_csv(out / "daily_carbon.csv", index=False)
    return text
