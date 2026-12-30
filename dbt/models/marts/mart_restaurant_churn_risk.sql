-- Compares each restaurant's latest 60 days with the 60 days before that.
with bounds as (
    select max(order_date) as last_day from {{ ref('fct_orders') }}
),

windows as (
    select
        f.restaurant_id,
        f.city,
        f.cuisine,
        count(*) filter (where f.order_date > b.last_day - 60) as recent_orders,
        count(*) filter (where f.order_date <= b.last_day - 60) as previous_orders,
        avg(f.is_late::integer) filter (where f.order_date > b.last_day - 60) as recent_late_rate,
        avg(f.rating) filter (where f.order_date > b.last_day - 60) as recent_rating
    from {{ ref('fct_orders') }} as f
    cross join bounds as b
    where f.order_date > b.last_day - 120
    group by all
),

flags as (
    select
        *,
        recent_orders / previous_orders - 1 as order_change,
        (recent_orders / previous_orders <= 0.6)::integer as orders_falling,
        coalesce(recent_late_rate >= 0.30, false)::integer as often_late,
        coalesce(recent_rating < 4.0, false)::integer as poorly_rated
    from windows
    where previous_orders >= {{ var('min_orders_for_churn') }}
)

select
    f.restaurant_id,
    r.restaurant_name,
    f.city,
    f.cuisine,
    f.previous_orders,
    f.recent_orders,
    round(f.order_change, 4) as order_change,
    round(f.recent_late_rate, 4) as recent_late_rate,
    round(f.recent_rating, 2) as recent_rating,
    f.orders_falling + f.often_late + f.poorly_rated as risk_score,
    case
        when f.orders_falling = 1 and f.often_late + f.poorly_rated >= 1 then 'high'
        when f.orders_falling + f.often_late + f.poorly_rated >= 1 then 'medium'
        else 'low'
    end as risk_level
from flags as f
inner join {{ ref('stg_restaurants') }} as r using (restaurant_id)
