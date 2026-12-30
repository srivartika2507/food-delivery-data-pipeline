-- Everyone in a cohort ordered in month 0, and no later month can exceed 100%.
select *
from {{ ref('mart_customer_retention') }}
where (months_since_first_order = 0 and retention_rate != 1)
    or retention_rate > 1
