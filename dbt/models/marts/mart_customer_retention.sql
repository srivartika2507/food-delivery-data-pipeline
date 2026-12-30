with activity as (
    select distinct customer_id, order_month
    from {{ ref('fct_orders') }}
    where is_delivered
),

cohorts as (
    select customer_id, min(order_month) as cohort_month
    from activity
    group by customer_id
),

cohort_sizes as (
    select cohort_month, count(*) as cohort_size
    from cohorts
    group by cohort_month
),

months as (
    select distinct order_month from activity
),

active as (
    select c.cohort_month, a.order_month, count(*) as active_customers
    from activity as a
    inner join cohorts as c using (customer_id)
    group by all
)

-- Joining to every later month keeps a row even when nobody came back.
select
    s.cohort_month,
    date_diff('month', s.cohort_month, m.order_month) as months_since_first_order,
    s.cohort_size,
    coalesce(a.active_customers, 0) as active_customers,
    round(coalesce(a.active_customers, 0) / s.cohort_size, 4) as retention_rate
from cohort_sizes as s
inner join months as m on m.order_month >= s.cohort_month
left join active as a
    on a.cohort_month = s.cohort_month and a.order_month = m.order_month
