select
    o.order_id,
    o.customer_id,
    o.restaurant_id,
    r.city,
    r.cuisine,
    o.ordered_at,
    o.ordered_at::date as order_date,
    date_trunc('month', o.ordered_at)::date as order_month,
    extract('hour' from o.ordered_at)::integer as order_hour,
    o.status = 'delivered' as is_delivered,
    o.item_total_inr - o.discount_inr + o.delivery_fee_inr as net_value_inr,
    o.distance_km,
    o.promised_minutes,
    o.actual_minutes,
    -- Both stay null for cancelled orders, so averages ignore them.
    greatest(o.actual_minutes - o.promised_minutes, 0) as minutes_late,
    o.actual_minutes > o.promised_minutes as is_late,
    o.rating
from {{ ref('stg_orders') }} as o
inner join {{ ref('stg_restaurants') }} as r using (restaurant_id)
