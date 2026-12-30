"""Generate a synthetic food delivery dataset for six Indian cities.

Nothing here is real company data. Patterns are built in on purpose (rush hour
delays, slower cities, restaurants that lose orders over time) so the models
downstream have something to find. A little mess is added too: duplicate order
rows and inconsistent city names, which the staging models clean up.
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
START = pd.Timestamp("2025-12-01")
END = pd.Timestamp("2026-11-30")
DAYS = (END - START).days + 1

# city: (share of customers, extra traffic minutes)
CITIES = {
    "Bengaluru": (0.24, 8.0),
    "Mumbai": (0.22, 6.0),
    "Delhi": (0.21, 5.0),
    "Hyderabad": (0.14, 3.0),
    "Pune": (0.11, 2.0),
    "Lucknow": (0.08, 0.5),
}
CUISINES = ["North Indian", "South Indian", "Biryani", "Chinese", "Pizza", "Desserts"]
AREAS = ["Central", "North", "South", "East", "West"]

# Relative demand for each hour of the day, with lunch and dinner peaks.
HOUR_WEIGHTS = np.array(
    [1, 0.5, 0.2, 0, 0, 0, 0.3, 1, 2, 2.5, 3, 5, 9, 10, 6, 3, 3, 4, 6, 10, 13, 11, 6, 3]
)
RUSH_HOURS = [12, 13, 19, 20, 21]


def make_restaurants(rng, n):
    names = list(CITIES)
    share = [CITIES[c][0] for c in names]
    declining = rng.random(n) < 0.15
    decline_day = rng.integers(200, 320, n)
    return pd.DataFrame(
        {
            "restaurant_id": np.arange(1, n + 1),
            "restaurant_name": [f"Restaurant {i:03d}" for i in range(1, n + 1)],
            # The first few rows cover every city so none is left empty.
            "city": np.concatenate([names, rng.choice(names, n - len(names), p=share)]),
            "area": rng.choice(AREAS, n),
            "cuisine": rng.choice(CUISINES, n),
            "avg_prep_minutes": rng.normal(16, 4, n).clip(7, 30).round(1),
            "typical_basket_inr": rng.lognormal(5.95, 0.35, n).round(0),
            "_popularity": rng.lognormal(0, 0.7, n),
            "_decline_day": np.where(declining, decline_day, DAYS + 1),
        }
    )


def make_customers(rng, n):
    names = list(CITIES)
    share = [CITIES[c][0] for c in names]
    signup_offset = rng.integers(-150, DAYS - 20, n)
    return pd.DataFrame(
        {
            "customer_id": np.arange(1, n + 1),
            "city": rng.choice(names, n, p=share),
            "signup_date": START + pd.to_timedelta(signup_offset, unit="D"),
            "acquisition_channel": rng.choice(
                ["organic", "referral", "paid_social", "search"], n, p=[0.4, 0.2, 0.25, 0.15]
            ),
            "_activity": rng.gamma(0.9, 1.0, n) + 0.05,
        }
    )


def make_orders(rng, n, customers, restaurants):
    picked = customers.iloc[
        rng.choice(len(customers), n, p=customers["_activity"] / customers["_activity"].sum())
    ].reset_index(drop=True)

    # Orders happen after signup and lean towards the early weeks of a customer's life.
    first_day = (picked["signup_date"] - START).dt.days.clip(lower=0).to_numpy()
    # This is an exponential decay cut off at the end date, so orders never fade to zero.
    progress = -np.log(1 - rng.random(n) * (1 - np.exp(-1)))
    day = (first_day + progress * (DAYS - first_day)).astype(int).clip(0, DAYS - 1)

    restaurant_ids = np.zeros(n, dtype=int)
    for city, pool in restaurants.groupby("city"):
        rows = np.flatnonzero(picked["city"].to_numpy() == city)
        weights = (pool["_popularity"] / pool["_popularity"].sum()).to_numpy()
        choice = rng.choice(len(pool), len(rows), p=weights)
        # A declining restaurant loses about 70% of its orders to others in the city.
        lost = (day[rows] > pool["_decline_day"].to_numpy()[choice]) & (rng.random(len(rows)) < 0.7)
        choice[lost] = rng.choice(len(pool), lost.sum(), p=weights)
        restaurant_ids[rows] = pool["restaurant_id"].to_numpy()[choice]

    r = restaurants.set_index("restaurant_id").loc[restaurant_ids].reset_index()
    hour = rng.choice(24, n, p=HOUR_WEIGHTS / HOUR_WEIGHTS.sum())
    ordered_at = (
        START
        + pd.to_timedelta(day, unit="D")
        + pd.to_timedelta(hour * 3600 + rng.integers(0, 3600, n), unit="s")
    )

    distance = rng.gamma(3.0, 1.3, n).clip(0.4, 14).round(1)
    traffic = r["city"].map(lambda c: CITIES[c][1]).to_numpy()
    rush = np.isin(hour, RUSH_HOURS)
    struggling = day > r["_decline_day"].to_numpy()
    actual = (
        r["avg_prep_minutes"].to_numpy()
        + 3.1 * distance
        + traffic
        + rush * rng.gamma(3, 2.2, n)
        + struggling * 6
        + rng.normal(0, 5, n)
    ).clip(8)
    promised = np.ceil((26 + 3.1 * distance) / 5) * 5

    cancelled = rng.random(n) < np.where(struggling, 0.10, 0.04)
    delay = np.maximum(actual - promised, 0)
    rating = np.rint(rng.normal(4.4, 0.7, n) - delay * 0.07 - struggling * 0.5).clip(1, 5)
    rated = ~cancelled & (rng.random(n) < 0.55)

    items = (r["typical_basket_inr"].to_numpy() * rng.lognormal(0, 0.3, n)).round(0)
    discount = np.where(rng.random(n) < 0.35, (items * 0.15).clip(max=120), 0).round(0)

    orders = pd.DataFrame(
        {
            "customer_id": picked["customer_id"],
            "restaurant_id": restaurant_ids,
            "ordered_at": ordered_at,
            "status": np.where(cancelled, "cancelled", "delivered"),
            "item_total_inr": items,
            "discount_inr": discount,
            "delivery_fee_inr": (15 + 6 * distance).round(0),
            "distance_km": distance,
            "promised_minutes": promised.astype(int),
            "actual_minutes": pd.Series(actual.round(1)).mask(cancelled),
            "rating": pd.Series(rating).where(rated).astype("Int64"),
        }
    ).sort_values("ordered_at", ignore_index=True)
    orders.insert(0, "order_id", np.arange(1, n + 1))
    return orders


def add_mess(rng, orders, restaurants):
    dupes = orders.sample(frac=0.01, random_state=int(rng.integers(1_000_000)))
    orders = pd.concat([orders, dupes], ignore_index=True)
    restaurants = restaurants.copy()
    messy = rng.random(len(restaurants)) < 0.2
    restaurants.loc[messy, "city"] = " " + restaurants.loc[messy, "city"].str.upper() + " "
    return orders, restaurants


def generate(out_dir, n_orders=60_000, n_customers=5_000, n_restaurants=300, seed=42):
    rng = np.random.default_rng(seed)
    restaurants = make_restaurants(rng, n_restaurants)
    customers = make_customers(rng, n_customers)
    orders = make_orders(rng, n_orders, customers, restaurants)
    orders, restaurants = add_mess(rng, orders, restaurants)

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tables = {"restaurants": restaurants, "customers": customers, "orders": orders}
    for name, df in tables.items():
        visible = df[[c for c in df.columns if not c.startswith("_")]]
        visible.to_csv(out_dir / f"{name}.csv", index=False)
        print(f"{name}: {len(visible):,} rows")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--orders", type=int, default=60_000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    generate(ROOT / "data" / "raw", n_orders=args.orders, seed=args.seed)
