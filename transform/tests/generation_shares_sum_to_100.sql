-- Fuel shares for each half-hour should add up to roughly 100%.
-- Returns the periods that don't (allowing 1.5 points for rounding in the published figures).
select
    period_start_utc,
    round(sum(share_pct), 2) as total_pct
from {{ ref('stg_generation') }}
group by period_start_utc
having abs(sum(share_pct) - 100) > 1.5
