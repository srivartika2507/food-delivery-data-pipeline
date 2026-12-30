select
    restaurant_id::integer as restaurant_id,
    restaurant_name,
    -- ' MUMBAI ' and 'Mumbai' both become 'Mumbai'.
    upper(left(trim(city), 1)) || lower(substr(trim(city), 2)) as city,
    area,
    cuisine,
    avg_prep_minutes::double as avg_prep_minutes,
    typical_basket_inr::decimal(10, 2) as typical_basket_inr
from {{ source('raw', 'restaurants') }}
