select
    order_month,
    city,
    order_hour,
    count(*) as delivered_orders,
    count(*) filter (where is_late) as late_orders,
    round(count(*) filter (where is_late) / count(*), 4) as late_rate,
    round(avg(minutes_late) filter (where is_late), 1) as avg_minutes_late
from {{ ref('fct_orders') }}
where is_delivered
group by all
