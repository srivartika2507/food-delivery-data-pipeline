"""Streamlit dashboard on top of the dbt marts."""

import subprocess
import sys
from pathlib import Path

import duckdb
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "food_delivery.duckdb"
TEAL = "#0F766E"

st.set_page_config(page_title="Food delivery analytics", layout="wide")


@st.cache_data
def query(sql, params=()):
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        return con.execute(sql, list(params)).df()


@st.cache_resource(show_spinner="Building the data. The first start takes about a minute.")
def build_database():
    """Run the pipeline if there is no database yet, as on a fresh deployment."""
    if DB_PATH.exists():
        return
    script = ROOT / "scripts" / "run_pipeline.py"
    result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
    if result.returncode != 0:
        # Remove a half-built database so the next start tries again.
        DB_PATH.unlink(missing_ok=True)
        raise RuntimeError(result.stdout[-2000:] + result.stderr[-2000:])


build_database()

st.title("Food delivery analytics")
st.caption("Synthetic data for six Indian cities, December 2025 to November 2026.")

cities = query("select distinct city from analytics_marts.fct_orders order by city")["city"].tolist()
city = st.selectbox("City", ["All cities", *cities])
where, params = ("", ()) if city == "All cities" else ("and city = ?", (city,))

kpi = query(
    f"""
    select count(*) as orders,
           sum(net_value_inr) filter (where is_delivered)::double as net_value,
           avg(is_late::integer) as late_rate,
           avg((not is_delivered)::integer) as cancel_rate
    from analytics_marts.fct_orders where true {where}
    """,
    params,
).iloc[0]

cols = st.columns(4)
cols[0].metric("Orders", f"{kpi.orders:,.0f}")
cols[1].metric("Delivered value", f"₹{kpi.net_value / 1e7:.2f} crore")
cols[2].metric("Late deliveries", f"{kpi.late_rate:.1%}")
cols[3].metric("Cancelled", f"{kpi.cancel_rate:.1%}")

left, right = st.columns(2)

with left:
    st.subheader("Late rate by hour")
    hourly = query(
        f"""
        select order_hour, sum(late_orders) / sum(delivered_orders) as late_rate
        from analytics_marts.mart_late_deliveries where true {where}
        group by order_hour having sum(delivered_orders) >= 30 order by order_hour
        """,
        params,
    )
    fig = px.bar(hourly, x="order_hour", y="late_rate", color_discrete_sequence=[TEAL])
    fig.update_layout(
        margin_t=10, xaxis_title="Hour of day", yaxis_title=None, yaxis_tickformat=".0%"
    )
    st.plotly_chart(fig, key="hourly")

with right:
    st.subheader("Late rate by city")
    by_city = query(
        """
        select city, sum(late_orders) / sum(delivered_orders) as late_rate
        from analytics_marts.mart_late_deliveries group by city order by late_rate
        """
    )
    fig = px.bar(by_city, x="late_rate", y="city", orientation="h", color_discrete_sequence=[TEAL])
    fig.update_layout(margin_t=10, xaxis_title=None, yaxis_title=None, xaxis_tickformat=".0%")
    st.plotly_chart(fig, key="by_city")

st.subheader("Customer retention by first-order month (all cities)")
retention = query(
    """
    select strftime(cohort_month, '%Y-%m') as cohort, months_since_first_order, retention_rate
    from analytics_marts.mart_customer_retention
    where months_since_first_order > 0
    """
)
grid = retention.pivot(index="cohort", columns="months_since_first_order", values="retention_rate")
fig = px.imshow(grid, text_auto=".0%", color_continuous_scale="Teal", aspect="auto")
fig.update_layout(
    margin_t=10,
    xaxis_title="Months since first order",
    yaxis_title=None,
    coloraxis_showscale=False,
)
fig.update_xaxes(dtick=1)
fig.update_yaxes(type="category")
st.plotly_chart(fig, key="retention")

st.subheader("Restaurants at risk")
st.caption("Last 60 days compared with the 60 days before.")
risk = query(
    f"""
    select restaurant_name, city, cuisine, previous_orders, recent_orders,
           order_change * 100 as order_change, recent_late_rate * 100 as recent_late_rate,
           recent_rating, risk_level
    from analytics_marts.mart_restaurant_churn_risk
    where risk_level = 'high' {where}
    order by risk_score desc, order_change
    """,
    params,
)
st.dataframe(
    risk,
    hide_index=True,
    column_config={
        "restaurant_name": "Restaurant",
        "city": "City",
        "cuisine": "Cuisine",
        "previous_orders": "Previous orders",
        "recent_orders": "Recent orders",
        "order_change": st.column_config.NumberColumn("Order change", format="%.0f%%"),
        "recent_late_rate": st.column_config.NumberColumn("Late rate", format="%.0f%%"),
        "recent_rating": st.column_config.NumberColumn("Rating", format="%.2f"),
        "risk_level": "Risk",
    },
)
