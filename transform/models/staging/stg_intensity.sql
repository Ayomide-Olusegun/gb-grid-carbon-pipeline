-- One clean row per half-hour period.
-- Converts text timestamps to real timestamps, adds UK local time,
-- and uses the actual measurement when available (otherwise the forecast).

with source as (
    select * from {{ source('raw', 'intensity') }}
),

typed as (
    select
        cast(strptime(period_from, '%Y-%m-%dT%H:%MZ') as timestamp)  as period_start_utc,
        cast(strptime(period_to,   '%Y-%m-%dT%H:%MZ') as timestamp)  as period_end_utc,
        cast(forecast as integer)                                     as forecast_gco2_kwh,
        cast(actual   as integer)                                     as actual_gco2_kwh,
        lower(intensity_index)                                        as intensity_index,
        source_file
    from source
    where period_from is not null
),

deduplicated as (
    -- A period can appear in two daily files at the boundary; keep one copy.
    select *
    from typed
    qualify row_number() over (partition by period_start_utc order by source_file desc) = 1
)

select
    period_start_utc,
    period_end_utc,
    timezone('Europe/London', period_start_utc::timestamptz)        as period_start_uk,
    forecast_gco2_kwh,
    actual_gco2_kwh,
    coalesce(actual_gco2_kwh, forecast_gco2_kwh)                    as intensity_gco2_kwh,
    actual_gco2_kwh is not null                                     as is_actual,
    intensity_index
from deduplicated
