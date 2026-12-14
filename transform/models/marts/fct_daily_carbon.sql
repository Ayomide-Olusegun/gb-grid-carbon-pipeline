-- One row per day (UK time): average, cleanest and dirtiest half-hour.

with periods as (
    select
        cast(period_start_uk as date) as day_uk,
        period_start_uk,
        intensity_gco2_kwh,
        is_actual
    from {{ ref('stg_intensity') }}
)

select
    day_uk,
    count(*)                                                   as periods,
    round(avg(intensity_gco2_kwh), 1)                          as avg_intensity,
    min(intensity_gco2_kwh)                                    as min_intensity,
    max(intensity_gco2_kwh)                                    as max_intensity,
    arg_min(period_start_uk, intensity_gco2_kwh)               as cleanest_period_uk,
    arg_max(period_start_uk, intensity_gco2_kwh)               as dirtiest_period_uk,
    round(100.0 * avg(case when is_actual then 1 else 0 end), 1) as pct_actual_readings,
    -- A UK day has 46, 48 or 50 half-hours depending on the clock change.
    count(*) >= 46                                             as is_complete_day
from periods
group by day_uk
order by day_uk
