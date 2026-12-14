-- Average share of each fuel per day (UK time), with low-carbon sources grouped.

with mix as (
    select
        cast(timezone('Europe/London', period_start_utc::timestamptz) as date) as day_uk,
        fuel,
        share_pct
    from {{ ref('stg_generation') }}
)

select
    day_uk,
    fuel,
    round(avg(share_pct), 2) as avg_share_pct,
    fuel in ('wind', 'solar', 'nuclear', 'hydro', 'biomass') as is_low_carbon
from mix
group by day_uk, fuel
order by day_uk, fuel
