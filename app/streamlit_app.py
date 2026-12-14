"""Interactive dashboard: E-Commerce Funnel, Cohort Retention & Revenue Leakage.

Run locally:   streamlit run app/streamlit_app.py
The app reads exports/dashboard_orders.csv.gz (created by the ETL), so it needs
no raw data or database - which makes it easy to deploy on Streamlit Community Cloud.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DATA = Path(__file__).resolve().parents[1] / "exports" / "dashboard_orders.csv.gz"
BLUE, RED, GREEN, GREY, AMBER = "#2563eb", "#dc2626", "#16a34a", "#94a3b8", "#f59e0b"
LAST_MONTH = pd.Timestamp("2018-08-01")

st.set_page_config(page_title="E-Commerce Funnel, Retention & Leakage", page_icon="📊", layout="wide")


@st.cache_data(show_spinner="Loading data...")
def load() -> pd.DataFrame:
    if not DATA.exists():
        st.error("Data file not found. Run `python src/etl_pipeline.py` first (see SETUP_GUIDE.md).")
        st.stop()
    return pd.read_csv(DATA, parse_dates=["purchase_date", "order_month", "cohort_month"])


df = load()

#sidebar
st.sidebar.title("📊 Filters")
page = st.sidebar.radio("Page", ["1 · Overview", "2 · Funnel & Retention", "3 · Leakage & Delivery"])
dmin, dmax = df.purchase_date.min().date(), df.purchase_date.max().date()
date_range = st.sidebar.date_input("Purchase date", (dmin, dmax), min_value=dmin, max_value=dmax)
if len(date_range) != 2:
    st.info("Pick both a start and an end date.")
    st.stop()
states = st.sidebar.multiselect("Customer state", sorted(df.customer_state.dropna().unique()),
                                placeholder="All states")
pay_opts = sorted(df.payment_type.dropna().unique())
pays = st.sidebar.multiselect("Payment type", pay_opts, placeholder="All payment types")
st.sidebar.caption("Dataset: Olist Brazilian E-Commerce (real orders, Jan 2017 – Aug 2018).")

start, end = map(pd.Timestamp, date_range)
base = df[(df.purchase_date >= start) & (df.purchase_date <= end)]
if states:
    base = base[base.customer_state.isin(states)]
f = base[base.payment_type.isin(pays)] if pays else base
if f.empty:
    st.warning("No orders match these filters.")
    st.stop()


def kpi_row(items):
    for col, (label, value, help_) in zip(st.columns(len(items)), items):
        col.metric(label, value, help=help_)


def money(x):
    return f"R$ {x/1e6:,.2f}M" if abs(x) >= 1e6 else f"R$ {x/1e3:,.0f}K"


def style(fig, h=360):
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=50, b=10), plot_bgcolor="white",
                      font=dict(size=13), title_font_size=15, legend=dict(orientation="h", y=-0.2))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#e2e8f0")
    return fig


# KPIs shared by all pages
gmv, net, leak = f.order_value.sum(), f.net_revenue.sum(), f.leaked_value.sum()
cust_orders = f.groupby("customer_code").size()
repeat_rate = (cust_orders > 1).mean() * 100
conv = f.f_delivered.mean() * 100
kpis = [
    ("GMV", money(gmv), "Total value of all orders placed (items + freight)."),
    ("Net revenue", money(net), "Value of orders that were actually delivered."),
    ("Delivery conversion", f"{conv:.1f}%", "Share of placed orders that reached the customer."),
    ("Repeat customer rate", f"{repeat_rate:.1f}%", "Customers with 2+ orders in the filtered period."),
    ("Revenue leakage", f"{leak/gmv*100:.2f}%", "Canceled + unavailable + stuck orders as % of GMV."),
]

# page 1
if page.startswith("1"):
    st.title("E-Commerce Performance Overview")
    st.caption("Real Olist marketplace orders. Use the sidebar to slice by date, state and payment type.")
    kpi_row(kpis)

    m = f.groupby("order_month").agg(orders=("order_status", "size"), gmv=("order_value", "sum")).reset_index()
    fig = go.Figure()
    fig.add_bar(x=m.order_month, y=m.gmv, name="GMV (R$)", marker_color=BLUE)
    fig.add_scatter(x=m.order_month, y=m.orders, name="Orders", yaxis="y2", line=dict(color=AMBER, width=3))
    fig.update_layout(title="Monthly GMV and order volume", yaxis2=dict(overlaying="y", side="right", showgrid=False))
    st.plotly_chart(style(fig, 380), width="stretch")

    c1, c2 = st.columns(2)
    s = f.groupby("customer_state").net_revenue.sum().nlargest(10).sort_values()
    fig = px.bar(s, orientation="h", title="Top 10 states by net revenue", color_discrete_sequence=[BLUE])
    fig.update_layout(showlegend=False, xaxis_title="Net revenue (R$)", yaxis_title="")
    c1.plotly_chart(style(fig), width="stretch")
    p = f.dropna(subset=["payment_type"]).groupby("payment_type").size().reset_index(name="orders")
    fig = px.pie(p, names="payment_type", values="orders", hole=.55, title="Payment method mix",
                 color_discrete_sequence=[BLUE, AMBER, GREEN, GREY])
    c2.plotly_chart(style(fig), width="stretch")
    st.info("**Insight:** sales spiked on Black Friday (Nov 2017) and then plateaued; São Paulo (SP) alone is "
            "≈37% of net revenue, and credit cards carry ~75% of orders.")

# page 2
elif page.startswith("2"):
    st.title("Order Funnel & Cohort Retention")
    kpi_row(kpis)

    stages = [("Placed", "f_placed"), ("Approved", "f_approved"), ("Shipped", "f_shipped"),
              ("Delivered", "f_delivered"), ("Delivered & reviewed", "f_reviewed")]
    vals = [int(f[c].sum()) for _, c in stages]
    fig = go.Figure(go.Funnel(y=[s for s, _ in stages], x=vals,
                              texttemplate="%{x:,}<br>%{percentInitial:.1%}",
                              marker=dict(color=[BLUE, "#3b82f6", "#60a5fa", "#93c5fd", "#bfdbfe"])))
    fig.update_layout(title="Order lifecycle funnel")
    c1, c2 = st.columns([5, 4])
    c1.plotly_chart(style(fig, 400), width="stretch")
    drops = pd.DataFrame({"Stage": [s for s, _ in stages], "Orders": vals})
    drops["% of placed"] = (drops.Orders / drops.Orders.iloc[0] * 100).round(2)
    drops["Drop %"] = (-drops.Orders.pct_change() * 100).round(2)
    c2.markdown("#### Stage-by-stage drop-off")
    c2.caption("Olist has no browsing/cart data, so the funnel starts at 'order placed'.")
    c2.dataframe(drops, hide_index=True, width="stretch")

    st.subheader("Cohort retention")
    st.caption("A cohort = customers whose first order was in the same month. Retention = % of that cohort "
               "who ordered again N months later. Uses date and state filters (not payment type, because "
               "a customer can pay differently on each order).")
    co = base[(base.cohort_month >= "2017-01-01")]
    size = co[co.order_seq == 1].groupby("cohort_month").customer_code.nunique()
    act = (co[co.months_since_cohort.between(0, 6)].groupby(["cohort_month", "months_since_cohort"])
           .customer_code.nunique().unstack(fill_value=0).reindex(columns=range(7), fill_value=0))
    ret = act.div(size, axis=0).mul(100).round(2)
    ret = ret.reindex(size.index)
    for k in range(7):  # hide cells that fall after the last month of data
        ret.loc[ret.index + pd.DateOffset(months=k) > LAST_MONTH, k] = np.nan
    ret = ret.iloc[:, 1:].dropna(how="all")
    if ret.empty:
        st.warning("Not enough cohort data for this filter selection.")
    else:
        ret.index = ret.index.strftime("%Y-%m")
        fig = px.imshow(ret, text_auto=".2f", aspect="auto", color_continuous_scale="Blues",
                        labels=dict(x="Months since first purchase", y="Cohort", color="Retention %"),
                        title="Monthly cohort retention % (months 1-6)")
        st.plotly_chart(style(fig, 520), width="stretch")
        st.info(f"**Insight:** average month-1 retention is only **{ret[1].mean():.2f}%**. "
                "This is a one-and-done marketplace — ~97% of customers buy exactly once.")

# page 3
else:
    st.title("Revenue Leakage & Delivery Impact")
    at_risk = f.at_risk_value.sum()
    kpi_row(kpis[:2] + [kpis[4],
                        ("At-risk revenue", money(at_risk),
                         "Value of orders delivered LATE that received a 1-2 star review."),
                        ("Late delivery rate", f"{f.is_late.mean()*100:.1f}%", "Late = delivered after the promised date.")])

    lk = f.groupby("leakage_bucket").order_value.sum().drop("None (delivered)", errors="ignore").sort_values(ascending=False)
    fig = go.Figure(go.Waterfall(
        x=["Total order value"] + list(lk.index) + ["Net revenue"],
        y=[gmv] + [-v for v in lk.values] + [0],
        measure=["absolute"] + ["relative"] * len(lk) + ["total"],
        increasing=dict(marker=dict(color=GREEN)), decreasing=dict(marker=dict(color=RED)),
        totals=dict(marker=dict(color=BLUE)), connector=dict(line=dict(color=GREY)),
        text=[money(gmv)] + [f"-{money(v)}" for v in lk.values] + [money(net)], textposition="outside"))
    fig.update_layout(title="Revenue leakage waterfall (axis truncated to show the losses)", showlegend=False,
                      yaxis_title="R$", yaxis_range=[gmv * 0.93, gmv * 1.015])
    c1, c2 = st.columns(2)
    c1.plotly_chart(style(fig, 400), width="stretch")

    ml = f.groupby("order_month").agg(g=("order_value", "sum"), l=("leaked_value", "sum")).reset_index()
    ml["pct"] = ml.l / ml.g * 100
    fig = px.line(ml, x="order_month", y="pct", markers=True, title="Monthly leakage % of GMV",
                  color_discrete_sequence=[RED])
    fig.update_layout(yaxis_title="Leakage %", xaxis_title="")
    c2.plotly_chart(style(fig, 400), width="stretch")

    d = f[(f.is_delivered == 1) & f.delivery_delay_days.notna()].copy()
    d["Delay bucket"] = pd.cut(d.delivery_delay_days, [-np.inf, 0, 3, 7, np.inf],
                               labels=["On time / early", "1-3 days late", "4-7 days late", "8+ days late"])
    g = d.groupby("Delay bucket", observed=True).agg(orders=("order_status", "size"),
                                                     review=("review_score", "mean")).reset_index()
    c3, c4 = st.columns(2)
    fig = px.bar(g, x="Delay bucket", y="review", text=g.review.round(2), title="Average review score by delivery delay",
                 color="Delay bucket", color_discrete_sequence=[BLUE, AMBER, RED, RED])
    fig.update_layout(showlegend=False, yaxis_title="Avg review (1-5)", yaxis_range=[0, 5], xaxis_title="")
    c3.plotly_chart(style(fig), width="stretch")

    sl = (f.groupby("customer_state").agg(orders=("order_status", "size"), late=("is_late", "mean"))
          .query("orders >= 300").sort_values("late", ascending=False).head(10).reset_index())
    sl["late"] *= 100
    fig = px.bar(sl.sort_values("late"), x="late", y="customer_state", orientation="h",
                 title="Top 10 states by late-delivery rate (states with 300+ orders)",
                 color_discrete_sequence=[RED])
    fig.update_layout(xaxis_title="Late deliveries %", yaxis_title="")
    c4.plotly_chart(style(fig), width="stretch")
    st.info("**Insight:** hard leakage is small, but late deliveries destroy satisfaction (≈4.3 → ≈1.7 stars when "
            "8+ days late). A statistical test shows the effect on repeat purchase is *suggestive but not significant*.")
