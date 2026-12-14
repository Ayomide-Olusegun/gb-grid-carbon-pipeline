-- One clean row per half-hour period per fuel.

with source as (
    select * from {{ source('raw', 'generation') }}
),

typed as (
    select
        cast(strptime(period_from, '%Y-%m-%dT%H:%MZ') as timestamp)  as period_start_utc,
        lower(trim(fuel))                                             as fuel,
        cast(perc as double)                                          as share_pct,
        source_file
    from source
    where period_from is not null and fuel is not null
)

select period_start_utc, fuel, share_pct
from typed
qualify row_number() over (partition by period_start_utc, fuel order by source_file desc) = 1
