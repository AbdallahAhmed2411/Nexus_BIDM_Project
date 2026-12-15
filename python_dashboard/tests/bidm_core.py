"""bidm_core.py - data layer for the ASOS BIDM dashboard.

Pure pandas / numpy (no Streamlit import) so every number shown in the app can be
re-computed and tested from a plain Python shell (see tests/run_checks.py).

KPI definitions follow 01_Business_Context_Stakeholders_KPIs.docx, section 6:
  * Revenue KPIs use Delivered lines only.
  * Return Rate = Returned / (Delivered + Returned); Cancelled is excluded.
  * Repeat Customer Rate uses all statuses.
Money columns (gross_amount / discount_amount / net_amount) are used as stored in
the warehouse extract so the dashboard reconciles with Group 1 and Group 2 outputs.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).parent / "data"
ORDERS_FILE = "ASOS_CLean.csv"
RULES_FILE = "association_rules.csv"
SEGMENTS_FILE = "customer_segments.csv"
PREDICTIONS_FILE = "return_predictions.csv"

DELIVERED, RETURNED, CANCELLED = "Delivered", "Returned", "Cancelled"

# Columns a Gold/View extract must expose (same names as ASOS_CLean.csv).
REQUIRED_ORDER_COLS = [
    "order_id", "order_date", "customer_id", "customer_country", "product_id",
    "product_name", "category", "sub_category", "unit_price", "quantity",
    "discount_pct", "payment_method", "device", "order_status", "customer_rating",
    "gross_amount", "discount_amount", "net_amount", "age_group", "discount_band",
    "customer_gender",
]
DISCOUNT_BAND_ORDER = ["No discount", "Low", "Medium", "High"]
AGE_GROUP_ORDER = ["18-24", "25-34", "35-44", "45+", "Unknown"]


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #
def prepare_orders(df: pd.DataFrame) -> pd.DataFrame:
    """Validate the schema and add helper columns used by every aggregation."""
    missing = [c for c in REQUIRED_ORDER_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"Orders data is missing required columns: {missing}")
    df = df.copy()
    df["order_date"] = pd.to_datetime(df["order_date"])
    df["order_month_start"] = df["order_date"].dt.to_period("M").dt.to_timestamp()
    df["order_year"] = df["order_date"].dt.year
    df["order_quarter"] = df["order_date"].dt.quarter
    df["order_month"] = df["order_date"].dt.month

    is_del = df["order_status"].eq(DELIVERED)
    is_ret = df["order_status"].eq(RETURNED)
    is_can = df["order_status"].eq(CANCELLED)
    if "is_returned" not in df.columns:           # e.g. a Gold view without the flag
        df["is_returned"] = is_ret.astype(int)
    df["f_del"], df["f_ret"], df["f_can"] = is_del.astype(int), is_ret.astype(int), is_can.astype(int)
    df["gross_del"] = df["gross_amount"].where(is_del, 0.0)
    df["disc_del"] = df["discount_amount"].where(is_del, 0.0)
    df["net_del"] = df["net_amount"].where(is_del, 0.0)
    df["net_ret"] = df["net_amount"].where(is_ret, 0.0)
    df["units_del"] = df["quantity"].where(is_del, 0)
    df["order_id_del"] = df["order_id"].where(is_del)       # NaN when not delivered
    df["cust_id_del"] = df["customer_id"].where(is_del)
    df["discount_band"] = pd.Categorical(df["discount_band"], DISCOUNT_BAND_ORDER, ordered=True)
    return df


def load_orders_csv(path: Path | str | None = None) -> pd.DataFrame:
    path = Path(path) if path else DATA_DIR / ORDERS_FILE
    return prepare_orders(pd.read_csv(path))


def load_orders_sql(conn_str: str, query: str) -> pd.DataFrame:
    """Load the order-line grain from a Gold view in SQL Server.

    The view must expose the columns in REQUIRED_ORDER_COLS. sqlalchemy and pyodbc
    are imported lazily so the CSV mode has no database dependency.
    """
    from sqlalchemy import create_engine, text  # noqa: WPS433

    engine = create_engine(conn_str)
    with engine.connect() as conn:
        raw = pd.read_sql(text(query), conn)
    return prepare_orders(raw)


def load_rules(path: Path | str | None = None) -> pd.DataFrame:
    df = pd.read_csv(Path(path) if path else DATA_DIR / RULES_FILE)
    df["rule"] = df["antecedents"] + "  →  " + df["consequents"]
    df["pair_key"] = df.apply(lambda r: " + ".join(sorted(
        [i.strip() for i in (r["antecedents"] + " + " + r["consequents"]).split("+")])), axis=1)
    return df


def load_segments(path: Path | str | None = None) -> pd.DataFrame:
    return pd.read_csv(Path(path) if path else DATA_DIR / SEGMENTS_FILE)


def load_predictions(path: Path | str | None = None) -> pd.DataFrame:
    return pd.read_csv(Path(path) if path else DATA_DIR / PREDICTIONS_FILE)


def predictions_with_orders(pred: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    """Attach order-level attributes to each scored line (join key: order_id + product_id)."""
    cols = ["order_id", "product_id", "order_date", "product_name", "discount_pct",
            "discount_band", "payment_method", "device", "customer_country", "age_group"]
    return pred.merge(orders[cols], on=["order_id", "product_id"], how="left", validate="1:1")


# --------------------------------------------------------------------------- #
# KPIs
# --------------------------------------------------------------------------- #
def safe_div(a: float, b: float) -> float:
    return float(a) / float(b) if b else float("nan")


def compute_kpis(df: pd.DataFrame) -> dict:
    """Core KPIs (business-context section 6) for any slice of order lines."""
    delivered = int(df["f_del"].sum())
    returned = int(df["f_ret"].sum())
    gross, disc, net = df["gross_del"].sum(), df["disc_del"].sum(), df["net_del"].sum()
    orders = df["order_id_del"].nunique()
    active = df["cust_id_del"].nunique()
    per_cust = df.groupby("customer_id")["order_id"].nunique()
    return {
        "gross_sales": gross,
        "discount_amount": disc,
        "net_revenue": net,
        "discount_rate": safe_div(disc, gross),
        "units_sold": int(df["units_del"].sum()),
        "orders": int(orders),
        "aov": safe_div(net, orders),
        "return_rate": safe_div(returned, delivered + returned),
        "returned_value": df["net_ret"].sum(),
        "cancellation_rate": safe_div(df["f_can"].sum(), len(df)),
        "active_customers": int(active),
        "repeat_customer_rate": float((per_cust >= 2).mean()) if len(per_cust) else float("nan"),
        "revenue_per_customer": safe_div(net, active),
        "avg_rating": float(df["customer_rating"].mean()),
        "discounted_share": float((df["discount_pct"] > 0).mean()) if len(df) else float("nan"),
    }


def summarize(df: pd.DataFrame, by) -> pd.DataFrame:
    """Vectorised KPI table grouped by one or more columns."""
    g = df.groupby(by, observed=True)
    out = g.agg(
        gross=("gross_del", "sum"), discount=("disc_del", "sum"), net_revenue=("net_del", "sum"),
        units=("units_del", "sum"), orders=("order_id_del", "nunique"),
        active_customers=("cust_id_del", "nunique"), delivered_lines=("f_del", "sum"),
        returned_lines=("f_ret", "sum"), cancelled_lines=("f_can", "sum"), lines=("order_id", "size"),
        returned_value=("net_ret", "sum"), avg_rating=("customer_rating", "mean"),
    ).reset_index()
    resolved = out["delivered_lines"] + out["returned_lines"]
    out["return_rate"] = np.where(resolved > 0, out["returned_lines"] / resolved.replace(0, np.nan), np.nan)
    out["discount_rate"] = np.where(out["gross"] > 0, out["discount"] / out["gross"].replace(0, np.nan), np.nan)
    out["aov"] = np.where(out["orders"] > 0, out["net_revenue"] / out["orders"].replace(0, np.nan), np.nan)
    out["cancellation_rate"] = out["cancelled_lines"] / out["lines"]
    return out


def prior_window(start: pd.Timestamp, end: pd.Timestamp, data_min: pd.Timestamp):
    """Same dates one year earlier; None if that window is not covered by the data."""
    p_start, p_end = start - pd.DateOffset(years=1), end - pd.DateOffset(years=1)
    return (p_start, p_end) if p_start >= data_min else None


def pct_change(cur: float, prev: float) -> float | None:
    if prev is None or not np.isfinite(prev) or prev == 0 or not np.isfinite(cur):
        return None
    return cur / prev - 1.0


# --------------------------------------------------------------------------- #
# Filters (pure functions so they can be unit-tested without Streamlit)
# --------------------------------------------------------------------------- #
PERIOD_ALL, PERIOD_12M, PERIOD_90D, PERIOD_CUSTOM = "All time", "Last 12 months", "Last 90 days", "Custom range"
FILTER_COLUMNS = {                      # column -> label shown in the sidebar
    "customer_country": "Country", "category": "Category",
    "device": "Device", "payment_method": "Payment method",
}


def period_options(dmin: pd.Timestamp, dmax: pd.Timestamp) -> list[str]:
    """Period choices: one entry per calendar year in the data (latest first), then rolling windows."""
    years = [f"Year {y}" for y in range(dmax.year, dmin.year - 1, -1)]
    return years + [PERIOD_ALL, PERIOD_12M, PERIOD_90D, PERIOD_CUSTOM]


def resolve_period(choice: str, dmin: pd.Timestamp, dmax: pd.Timestamp, custom=None) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Start/end (inclusive, midnight) for a period choice, always clamped to the data range."""
    dmin, dmax = pd.Timestamp(dmin).normalize(), pd.Timestamp(dmax).normalize()
    if choice.startswith("Year "):
        y = int(choice.split()[1])
        start, end = pd.Timestamp(y, 1, 1), pd.Timestamp(y, 12, 31)
    elif choice == PERIOD_12M:
        start, end = dmax - pd.DateOffset(years=1) + pd.Timedelta(days=1), dmax
    elif choice == PERIOD_90D:
        start, end = dmax - pd.Timedelta(days=89), dmax
    elif choice == PERIOD_CUSTOM and custom is not None:
        a, b = sorted((pd.Timestamp(custom[0]), pd.Timestamp(custom[1])))
        start, end = a, b
    else:                                # PERIOD_ALL (and any unknown value)
        start, end = dmin, dmax
    return max(start, dmin), min(end, dmax)


def filter_dates(df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """Lines with start <= order_date <= end (end inclusive, robust to time-of-day values)."""
    return df[(df["order_date"] >= start) & (df["order_date"] < pd.Timestamp(end).normalize() + pd.Timedelta(days=1))]


def apply_dimension_filters(df: pd.DataFrame, picks: dict) -> pd.DataFrame:
    """AND across dimensions, OR within one. An empty selection means 'no restriction'."""
    for col, chosen in picks.items():
        if chosen:
            df = df[df[col].isin(chosen)]
    return df


def diagnose_empty(df_in_period: pd.DataFrame, picks: dict) -> list[tuple[str, int]]:
    """When filters leave nothing: how many lines each single filter would give back if it were cleared."""
    out = []
    for col, chosen in picks.items():
        if chosen:
            rest = {c: v for c, v in picks.items() if c != col}
            out.append((FILTER_COLUMNS.get(col, col), len(apply_dimension_filters(df_in_period, rest))))
    return sorted(out, key=lambda t: -t[1])


# --------------------------------------------------------------------------- #
# Customers / segments
# --------------------------------------------------------------------------- #
SEGMENT_ORDER = ["Champions", "Promising / Recent", "At-Risk Regulars",
                 "Lost / One-Time Buyers", "No Delivered Orders"]


def segment_summary(seg: pd.DataFrame) -> pd.DataFrame:
    s = seg.groupby("segment_name").agg(
        customers=("customer_id", "count"), avg_recency_days=("R", "mean"),
        avg_orders=("F", "mean"), revenue=("M", "sum"), avg_revenue=("M", "mean"),
    ).reset_index()
    s["customer_share"] = s["customers"] / s["customers"].sum()
    s["revenue_share"] = s["revenue"] / s["revenue"].sum()
    s["segment_name"] = pd.Categorical(s["segment_name"], SEGMENT_ORDER, ordered=True)
    return s.sort_values("segment_name").reset_index(drop=True)


# --------------------------------------------------------------------------- #
# Return-prediction evaluation (computed from return_predictions.csv)
# --------------------------------------------------------------------------- #
def auc_score(y: pd.Series, p: pd.Series) -> float:
    """ROC-AUC through the rank-sum identity (no sklearn dependency)."""
    y, p = np.asarray(y), np.asarray(p)
    n_pos, n_neg = int((y == 1).sum()), int((y == 0).sum())
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    ranks = pd.Series(p).rank(method="average").to_numpy()
    return float((ranks[y == 1].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def classification_metrics(df: pd.DataFrame) -> dict:
    y, yhat = df["actual_is_returned"].to_numpy(), df["predicted_label"].to_numpy()
    tp = int(((y == 1) & (yhat == 1)).sum()); fp = int(((y == 0) & (yhat == 1)).sum())
    fn = int(((y == 1) & (yhat == 0)).sum()); tn = int(((y == 0) & (yhat == 0)).sum())
    precision, recall = safe_div(tp, tp + fp), safe_div(tp, tp + fn)
    return {
        "n": len(df), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "accuracy": safe_div(tp + tn, len(df)), "precision": precision, "recall": recall,
        "f1": safe_div(2 * precision * recall, precision + recall),
        "auc": auc_score(df["actual_is_returned"], df["return_probability"]),
        "base_rate": float(y.mean()), "flagged_share": float(yhat.mean()),
    }


def risk_band_table(df: pd.DataFrame) -> pd.DataFrame:
    t = df.groupby("risk_band").agg(
        lines=("order_id", "size"), avg_predicted=("return_probability", "mean"),
        actual_return_rate=("actual_is_returned", "mean"),
        returned_value=("net_amount", lambda s: s[df.loc[s.index, "actual_is_returned"] == 1].sum()),
        value=("net_amount", "sum"),
    ).reset_index()
    t["risk_band"] = pd.Categorical(t["risk_band"], ["Low", "Medium", "High"], ordered=True)
    return t.sort_values("risk_band").reset_index(drop=True)


def gains_table(df: pd.DataFrame, bins: int = 10) -> pd.DataFrame:
    """Cumulative share of real returns captured when lines are ranked by predicted risk."""
    d = df.sort_values("return_probability", ascending=False).reset_index(drop=True)
    d["decile"] = (np.arange(len(d)) * bins // len(d)) + 1
    t = d.groupby("decile").agg(lines=("order_id", "size"), returns=("actual_is_returned", "sum")).reset_index()
    t["cum_lines_share"] = t["lines"].cumsum() / t["lines"].sum()
    t["cum_returns_share"] = t["returns"].cumsum() / t["returns"].sum()
    t["lift"] = t["cum_returns_share"] / t["cum_lines_share"]
    return t


# --------------------------------------------------------------------------- #
# Data-health checks (shown in the app and used by tests/run_checks.py)
# --------------------------------------------------------------------------- #
def data_health(orders: pd.DataFrame, rules: pd.DataFrame, seg: pd.DataFrame,
                pred: pd.DataFrame) -> pd.DataFrame:
    checks: list[tuple[str, bool, str]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append((name, bool(ok), detail))

    dup = int(orders.duplicated(["order_id", "product_id"]).sum())
    add("Orders: one row per order line", dup == 0, f"{dup} duplicate (order_id, product_id)")
    bad_status = set(orders["order_status"].unique()) - {DELIVERED, RETURNED, CANCELLED}
    add("Orders: valid statuses", not bad_status, f"unexpected: {sorted(bad_status) or 'none'}")
    add("Orders: period 2024-01-01 .. 2025-12-31",
        orders["order_date"].min() >= pd.Timestamp("2024-01-01") and orders["order_date"].max() <= pd.Timestamp("2025-12-31"),
        f"{orders['order_date'].min().date()} .. {orders['order_date'].max().date()}")
    recomputed = (orders["gross_amount"] - orders["discount_amount"] - orders["net_amount"]).abs().max()
    add("Orders: net = gross - discount (line level)", recomputed < 0.01, f"max abs diff {recomputed:.4f}")
    flag_ok = (orders["is_returned"].eq(1) == orders["order_status"].eq(RETURNED)).all()
    add("Orders: is_returned flag consistent with status", flag_ok, "")

    k = compute_kpis(orders)
    seg_m = seg["M"].sum()
    add("Segments: monetary total = Delivered net revenue", abs(seg_m - k["net_revenue"]) < 1.0,
        f"segments £{seg_m:,.2f} vs orders £{k['net_revenue']:,.2f}")
    add("Segments: unique customers, all known in orders",
        seg["customer_id"].is_unique and set(seg["customer_id"]) >= set(orders["customer_id"]),
        f"{seg['customer_id'].nunique():,} customers")

    keys_o = set(zip(orders.loc[orders["order_status"].ne(CANCELLED), "order_id"],
                     orders.loc[orders["order_status"].ne(CANCELLED), "product_id"]))
    keys_p = set(zip(pred["order_id"], pred["product_id"]))
    add("Predictions: cover exactly Delivered + Returned lines", keys_o == keys_p,
        f"{len(keys_p):,} scored vs {len(keys_o):,} resolved lines")
    add("Predictions: probabilities within [0, 1]",
        pred["return_probability"].between(0, 1).all(), f"min {pred['return_probability'].min():.3f}, max {pred['return_probability'].max():.3f}")
    merged = pred.merge(orders[["order_id", "product_id", "is_returned"]], on=["order_id", "product_id"], how="left")
    add("Predictions: actual label matches orders", (merged["actual_is_returned"] == merged["is_returned"]).all(), "")

    items = {i for s in rules["antecedents"].tolist() + rules["consequents"].tolist() for i in s.split(" + ")}
    add("Rules: every item is a known sub-category", items <= set(orders["sub_category"].unique()),
        f"{len(items)} distinct items")
    add("Rules: lift > 1 and confidence in (0, 1]", bool((rules["lift"] > 1).all() and rules["confidence"].between(0, 1).all()),
        f"{len(rules)} rules")
    out = pd.DataFrame(checks, columns=["check", "passed", "detail"])
    return out
