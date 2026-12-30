# Food delivery data pipeline

A batch data pipeline for a food delivery business in six Indian cities. It generates order data, loads it into DuckDB, models and tests it with dbt, and shows the results in a Streamlit dashboard. Everything runs on a laptop with no cloud account.

**[Open the live dashboard](https://food-delivery-pipeline.streamlit.app/)**

The dashboard answers three questions:

1. Where and when are deliveries late?
2. How many customers keep ordering after their first month?
3. Which restaurants are at risk of dropping off the platform?

## How it works

```mermaid
flowchart LR
    A[Python generator] --> B[CSV files]
    B --> C[(DuckDB raw)]
    C --> D[dbt staging]
    D --> E[dbt marts]
    E --> F[Streamlit dashboard]
```

| Layer | What it does |
|---|---|
| `raw` | Holds the CSVs exactly as they arrive, with every column as text |
| `analytics_staging` | Sets types, removes duplicate orders and standardises city names |
| `analytics_marts` | Holds the order fact table and three business tables |

## Run it

You need Python 3.12 or newer.

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python scripts/run_pipeline.py
streamlit run dashboard/app.py
```

To run the Python tests, use `pytest`. The dbt tests run as part of the pipeline.

## Tables

| Table | One row per |
|---|---|
| `fct_orders` | Order |
| `mart_late_deliveries` | Month, city and hour of day |
| `mart_customer_retention` | First-order month and months since |
| `mart_restaurant_churn_risk` | Restaurant with enough recent orders to score |

### How churn risk is scored

The model compares each restaurant's last 60 days with the 60 days before. It gives one point for each of these:

- Orders fell by 40% or more
- 30% or more of deliveries were late
- The average rating was below 4.0

A restaurant is **high** risk if its orders fell and at least one other rule applies. Any single point otherwise makes it **medium**. Restaurants with fewer than 15 orders in the earlier window are left out because their percentages swing too much.

## About the data

The data is synthetic and does not come from any real company. The default run creates 60,000 orders, 5,000 customers and 300 restaurants from a fixed seed.

Some patterns are built into the generator, such as rush hour delays, slower traffic in some cities and restaurants that lose orders over time. The dashboard shows that the pipeline can find those patterns. It says nothing about the real market.

The raw files also contain deliberate problems, such as 1% duplicate orders and inconsistent city names, so the staging models have something to clean.

## Limitations

- Each run rebuilds every table. At a larger scale, `fct_orders` should be incremental.
- The churn thresholds are fixed rules chosen by hand. They are not a trained model.
- There is no scheduler, so the pipeline is started by hand.

## Credits

Inspired by Darshil Parmar's [Zomato AI data engineering tutorial](https://youtu.be/kYwaNMQ3XT8). The code, dataset and models here were written separately, with help from Claude.
