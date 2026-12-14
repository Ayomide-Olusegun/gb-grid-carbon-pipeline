{{ config(severity='warn') }}
-- Every completed day should have 48 half-hour readings. Lists days that have gaps.
-- (A warning rather than an error, because the API occasionally misses a period.)
select
    cast(period_start_utc as date) as day_utc,
    count(*)                       as periods
from {{ ref('stg_intensity') }}
where cast(period_start_utc as date) < (select max(cast(period_start_utc as date)) from {{ ref('stg_intensity') }})
group by 1
having count(*) < 48
