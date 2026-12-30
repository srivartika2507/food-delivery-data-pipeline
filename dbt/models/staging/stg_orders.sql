select
    order_id::integer as order_id,
    customer_id::integer as customer_id,
    restaurant_id::integer as restaurant_id,
    ordered_at::timestamp as ordered_at,
    status,
    item_total_inr::decimal(10, 2) as item_total_inr,
    discount_inr::decimal(10, 2) as discount_inr,
    delivery_fee_inr::decimal(10, 2) as delivery_fee_inr,
    distance_km::double as distance_km,
    promised_minutes::integer as promised_minutes,
    actual_minutes::double as actual_minutes,
    rating::integer as rating
from {{ source('raw', 'orders') }}
-- The raw file repeats some orders, so keep one row for each id.
qualify row_number() over (partition by order_id order by ordered_at) = 1
