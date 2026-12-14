-- Average carbon intensity for each hour of the day (UK time), split into weekdays and weekends.
-- Answers: "When is the best time of day to use electricity?"

select
    hour(period_start_uk)                                                  as hour_uk,
    case when dayofweek(period_start_uk) in (0, 6) then 'weekend' else 'weekday' end as day_type,
    round(avg(intensity_gco2_kwh), 1)                                      as avg_intensity,
    count(*)                                                               as periods
from {{ ref('stg_intensity') }}
group by 1, 2
order by day_type, hour_uk
