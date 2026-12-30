-- fct_orders must hold exactly the distinct orders found in the raw file.
with counts as (
    select
        (select count(distinct order_id) from {{ source('raw', 'orders') }}) as raw_orders,
        (select count(*) from {{ ref('fct_orders') }}) as fact_orders
)

select * from counts where raw_orders != fact_orders
