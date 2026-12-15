"""Data, KPI and reconciliation checks. Needs only pandas/numpy:  python tests/run_checks.py

Independent re-computation of the KPIs (written separately from bidm_core.compute_kpis) is compared with
the dashboard's numbers, using the definitions in 01_Business_Context_Stakeholders_KPIs.docx section 6.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bidm_core as core  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}  {detail}")


raw = pd.read_csv(ROOT / "data" / core.ORDERS_FILE, parse_dates=["order_date"])
orders = core.load_orders_csv()
rules, seg, pred = core.load_rules(), core.load_segments(), core.load_predictions()

# 1. warehouse-style health checks shipped inside the app
health = core.data_health(orders, rules, seg, pred)
for _, r in health.iterrows():
    check("data_health: " + r["check"], r["passed"], r["detail"])

# 2. independent KPI recomputation from the raw CSV
dl = raw[raw.order_status == "Delivered"]
ret = (raw.order_status == "Returned").sum()
k = core.compute_kpis(orders)
exp = {
    "gross_sales": dl.gross_amount.sum(),
    "discount_amount": dl.discount_amount.sum(),
    "net_revenue": dl.net_amount.sum(),
    "units_sold": dl.quantity.sum(),
    "orders": dl.order_id.nunique(),
    "return_rate": ret / (len(dl) + ret),
    "returned_value": raw.loc[raw.order_status == "Returned", "net_amount"].sum(),
    "cancellation_rate": (raw.order_status == "Cancelled").mean(),
    "active_customers": dl.customer_id.nunique(),
    "repeat_customer_rate": (raw.groupby("customer_id").order_id.nunique() >= 2).mean(),
    "avg_rating": raw.customer_rating.mean(),
    "discounted_share": (raw.discount_pct > 0).mean(),
}
for name, want in exp.items():
    check(f"KPI {name}", np.isclose(k[name], want, rtol=1e-9), f"{k[name]:.4f}")
check("KPI aov = net / orders", np.isclose(k["aov"], exp["net_revenue"] / exp["orders"]), f"{k['aov']:.2f}")
check("KPI discount_rate = discount / gross", np.isclose(k["discount_rate"], exp["discount_amount"] / exp["gross_sales"]), f"{k['discount_rate']:.4f}")
check("KPI revenue_per_customer", np.isclose(k["revenue_per_customer"], exp["net_revenue"] / exp["active_customers"]), f"{k['revenue_per_customer']:.2f}")

# 3. grouped summaries add back to the total (no double counting)
for by in ["category", "customer_country", "device", "payment_method", "order_month_start", "discount_band"]:
    s = core.summarize(orders, by)
    check(f"summarize({by}) revenue sums to total", np.isclose(s.net_revenue.sum(), k["net_revenue"]), f"{s.net_revenue.sum():,.2f}")
    check(f"summarize({by}) lines sum to total", s.lines.sum() == len(orders), f"{s.lines.sum():,}")
check("Orders is NOT additive across categories (distinct count rule)",
      core.summarize(orders, "category").orders.sum() >= k["orders"], "sum of category orders >= distinct orders")

# 4. rules of the business
check("Cancelled lines contribute zero revenue", orders.loc[orders.order_status == "Cancelled", "net_del"].sum() == 0)
check("Returned lines contribute zero revenue", orders.loc[orders.order_status == "Returned", "net_del"].sum() == 0)
check("Return rate excludes Cancelled", np.isclose(k["return_rate"], ret / (len(dl) + ret)))

# 5. filters / prior-year window
w = core.prior_window(pd.Timestamp("2025-01-01"), pd.Timestamp("2025-12-31"), pd.Timestamp("2024-01-01"))
check("prior_window for 2025 is 2024", w == (pd.Timestamp("2024-01-01"), pd.Timestamp("2024-12-31")), str(w))
check("prior_window for 2024 is None", core.prior_window(pd.Timestamp("2024-01-01"), pd.Timestamp("2024-12-31"), pd.Timestamp("2024-01-01")) is None)
y25, y24 = orders[orders.order_year == 2025], orders[orders.order_year == 2024]
check("YoY net revenue 2025 vs 2024", core.pct_change(core.compute_kpis(y25)["net_revenue"], core.compute_kpis(y24)["net_revenue"]) > 0.6,
      f"{core.pct_change(core.compute_kpis(y25)['net_revenue'], core.compute_kpis(y24)['net_revenue']):+.1%}")

# 6. segments / predictions / rules sanity
ss = core.segment_summary(seg)
check("Segment shares sum to 100%", np.isclose(ss.customer_share.sum(), 1) and np.isclose(ss.revenue_share.sum(), 1))
test = pred[pred.data_split == "test"]
m = core.classification_metrics(test)
try:
    from sklearn.metrics import roc_auc_score
    check("AUC matches scikit-learn", np.isclose(m["auc"], roc_auc_score(test.actual_is_returned, test.return_probability)), f"{m['auc']:.4f}")
except ImportError:
    print("[SKIP] scikit-learn not installed - AUC cross-check skipped")
check("Confusion matrix cells sum to n", m["tp"] + m["fp"] + m["fn"] + m["tn"] == len(test))
bands = core.risk_band_table(test)
check("Risk bands are monotonic (Low < Medium < High actual rate)", bands.actual_return_rate.is_monotonic_increasing,
      ", ".join(f"{b}: {r:.1%}" for b, r in zip(bands.risk_band, bands.actual_return_rate)))
g = core.gains_table(test)
check("Gains table ends at 100%", np.isclose(g.cum_returns_share.iloc[-1], 1) and np.isclose(g.cum_lines_share.iloc[-1], 1))
joined = core.predictions_with_orders(pred, orders)
check("Predictions join to orders 1:1 with no missing attributes", len(joined) == len(pred) and joined.payment_method.notna().all())


# 7. filters (pure functions used by the sidebar)
dmin, dmax = orders.order_date.min(), orders.order_date.max()
opts = core.period_options(dmin, dmax)
check("period options: years first, rolling windows after", opts[:2] == ["Year 2025", "Year 2024"] and opts[-1] == core.PERIOD_CUSTOM, str(opts))
rs = lambda *a, **k: [x.date().isoformat() for x in core.resolve_period(*a, **k)]
check("period 'Year 2024'", rs("Year 2024", dmin, dmax) == ["2024-01-01", "2024-12-31"])
check("period 'All time' = full data range", rs(core.PERIOD_ALL, dmin, dmax) == [dmin.date().isoformat(), dmax.date().isoformat()])
check("period 'Last 12 months' = 2025", rs(core.PERIOD_12M, dmin, dmax) == ["2025-01-01", "2025-12-31"], str(rs(core.PERIOD_12M, dmin, dmax)))
check("period 'Last 90 days' spans 90 days", (core.resolve_period(core.PERIOD_90D, dmin, dmax)[1] - core.resolve_period(core.PERIOD_90D, dmin, dmax)[0]).days == 89)
check("custom range is order-insensitive and clamped", rs(core.PERIOD_CUSTOM, dmin, dmax, ("2030-01-01", "2023-01-01")) == ["2024-01-01", "2025-12-31"])
inp = core.filter_dates(orders, pd.Timestamp("2025-03-01"), pd.Timestamp("2025-03-31"))
check("filter_dates is inclusive of both end days", inp.order_date.min() >= pd.Timestamp("2025-03-01") and inp.order_date.max() <= pd.Timestamp("2025-03-31")
      and (inp.order_date == pd.Timestamp("2025-03-31")).any(), f"{len(inp):,} lines")
check("year filters partition the data", sum(len(core.filter_dates(orders, *core.resolve_period(f"Year {y}", dmin, dmax))) for y in (2024, 2025)) == len(orders))
uk = core.apply_dimension_filters(orders, {"customer_country": ["United Kingdom"], "device": []})
check("empty selection = no restriction; one value filters", len(core.apply_dimension_filters(orders, {"device": []})) == len(orders) and set(uk.customer_country) == {"United Kingdom"})
parts = sum(len(core.apply_dimension_filters(orders, {"customer_country": [c]})) for c in orders.customer_country.unique())
check("country filters partition the data", parts == len(orders))
check("filters AND across dimensions, OR within one",
      len(core.apply_dimension_filters(orders, {"customer_country": ["Spain", "Italy"], "device": ["Desktop"]}))
      == ((orders.customer_country.isin(["Spain", "Italy"])) & (orders.device == "Desktop")).sum())
tiny = core.filter_dates(orders, pd.Timestamp("2024-01-01"), pd.Timestamp("2024-01-02"))
hint = core.diagnose_empty(tiny, {"customer_country": ["Netherlands"], "category": ["Beauty"], "payment_method": ["Klarna"]})
check("diagnose_empty reports lines regained per cleared filter", len(hint) == 3 and hint == sorted(hint, key=lambda t: -t[1]), str(hint))
check("sliced KPI equals independent calculation", np.isclose(core.compute_kpis(uk)["net_revenue"], raw[(raw.order_status == "Delivered") & (raw.customer_country == "United Kingdom")].net_amount.sum()))

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)} passed, {len(failed)} failed, {len(results)} total")
sys.exit(1 if failed else 0)
