import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from generate_data import generate  # noqa: E402


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    out = tmp_path_factory.mktemp("raw")
    generate(out, n_orders=5_000, n_customers=500, n_restaurants=60)
    return {f.stem: pd.read_csv(f) for f in out.glob("*.csv")}


def test_same_seed_gives_same_data(tmp_path):
    generate(tmp_path / "a", n_orders=500, n_customers=100, n_restaurants=30)
    generate(tmp_path / "b", n_orders=500, n_customers=100, n_restaurants=30)
    assert (tmp_path / "a/orders.csv").read_text() == (tmp_path / "b/orders.csv").read_text()


def test_orders_never_come_before_signup(data):
    merged = data["orders"].merge(data["customers"], on="customer_id")
    assert (pd.to_datetime(merged["ordered_at"]) >= pd.to_datetime(merged["signup_date"])).all()


def test_customers_order_within_their_city(data):
    restaurants = data["restaurants"].assign(city=lambda d: d["city"].str.strip().str.title())
    merged = data["orders"].merge(data["customers"], on="customer_id")
    merged = merged.merge(restaurants, on="restaurant_id", suffixes=("_customer", "_restaurant"))
    assert (merged["city_customer"] == merged["city_restaurant"]).all()


def test_cancelled_orders_have_no_delivery_or_rating(data):
    cancelled = data["orders"].query("status == 'cancelled'")
    assert len(cancelled) > 0
    assert cancelled[["actual_minutes", "rating"]].isna().all().all()


def test_raw_file_contains_duplicates_for_staging_to_clean(data):
    assert data["orders"]["order_id"].duplicated().any()
