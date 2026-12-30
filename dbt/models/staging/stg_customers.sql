select
    customer_id::integer as customer_id,
    trim(city) as city,
    signup_date::date as signup_date,
    acquisition_channel
from {{ source('raw', 'customers') }}
