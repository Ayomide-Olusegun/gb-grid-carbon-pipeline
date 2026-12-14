-- Joins intensity and wind share per half-hour, to measure how strongly wind lowers carbon intensity.

select
    i.period_start_utc,
    i.intensity_gco2_kwh,
    g.share_pct as wind_share_pct
from {{ ref('stg_intensity') }} as i
join {{ ref('stg_generation') }} as g
  on g.period_start_utc = i.period_start_utc
 and g.fuel = 'wind'
