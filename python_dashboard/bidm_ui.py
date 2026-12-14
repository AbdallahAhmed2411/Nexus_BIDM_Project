"""bidm_ui.py - Streamlit helpers shared by Overview.py and every page."""
from __future__ import annotations

import html
import os
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import streamlit as st

import bidm_core as core

# ---- palette (dark navy theme: teal -> violet signature, pink-red for returns/risk) ----
INK = "#8B5CF6"      # primary series colour (was near-black on the light theme) -> violet
ACCENT = "#F43F5E"   # returns / risk (pink-red)
TEAL = "#2DD4BF"     # good / growth
SAND = "#FBBF24"     # medium / warning
GREY = "#8B93B5"     # neutral / muted
CYAN, BLUE, PINK, LAVENDER = "#22D3EE", "#3B82F6", "#F472B6", "#A78BFA"
COLORWAY = [TEAL, INK, BLUE, PINK, SAND, CYAN, LAVENDER, ACCENT]
BG, CARD, MUTED, TEXT = "#0B1020", "#141A33", "#8B93B5", "#E6E9FF"
GRID = "rgba(255,255,255,0.06)"
SEGMENT_COLORS = {
    "Champions": TEAL, "Promising / Recent": "#60A5FA", "At-Risk Regulars": SAND,
    "Lost / One-Time Buyers": ACCENT, "No Delivered Orders": GREY,
}
RISK_COLORS = {"Low": TEAL, "Medium": SAND, "High": ACCENT}
RISK_SCALE = [TEAL, SAND, ACCENT]            # continuous scale: good -> bad
GBP = "£"

_TEMPLATE = "plotly_dark"
try:  # make every px/go figure dark by default, including px's automatic series colours
    import plotly.graph_objects as _go
    import plotly.io as _pio

    _pio.templates["bidm_dark"] = _go.layout.Template(layout=dict(
        colorway=COLORWAY,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=TEXT),
        colorscale=dict(sequential=[[0, "#1B2145"], [0.5, "#7C3AED"], [1, TEAL]]),
        hoverlabel=dict(bgcolor=BG, bordercolor=INK, font=dict(color=TEXT)),
    ))
    _TEMPLATE = "plotly_dark+bidm_dark"
    _pio.templates.default = _TEMPLATE
except Exception:  # noqa: BLE001
    pass

_CSS = """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
  :root {--bg:#0B1020; --card:#141A33; --line:rgba(124,92,255,0.25); --muted:#8B93B5; --text:#E6E9FF;}
  .stApp {font-family: 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif; color: var(--text);
      background: radial-gradient(1100px 520px at 88% -8%, rgba(124,92,255,0.14), transparent 60%), var(--bg);}
  [data-testid="stHeader"] {background: transparent;}
  .block-container {padding-top: 1.6rem; padding-bottom: 2rem; max-width: 1280px;}
  hr {border-color: rgba(124,92,255,0.20) !important;}

  /* sidebar logo: centred, and the header always grows to fit it so it never covers the page links.
     !important + :has() are needed because Streamlit's internal wrappers and sizes differ between versions. */
  [data-testid="stSidebarHeader"] {position: relative; display: flex; justify-content: center; align-items: center;
      height: auto !important; min-height: max-content; flex-shrink: 0; margin-bottom: 0.75rem;
      padding: 1.2rem 0.5rem 0.4rem 0.5rem !important;}
  [data-testid="stSidebarHeader"] a, [data-testid="stSidebarHeader"] div:has(img) {display: flex !important;
      justify-content: center; align-items: center; width: 100%; height: auto !important; max-height: none !important;
      margin: 0 !important;}
  [data-testid="stSidebarHeader"] img {height: 9.5rem !important; max-height: none !important; max-width: 100% !important;
      width: auto !important; object-fit: contain; margin: 0 auto !important;}
  [data-testid="stSidebarCollapseButton"] {position: absolute !important; top: 0.5rem; right: 0.5rem; z-index: 2;
      width: auto !important;}

  /* sidebar */
  section[data-testid="stSidebar"] {background: #0A0E1C; border-right: 1px solid var(--line);}
  [data-testid="stSidebarNav"] a, [data-testid="stSidebarNavLink"] {border-radius: 10px;}
  [data-testid="stSidebarNav"] a[aria-current="page"], [data-testid="stSidebarNavLink"][aria-current="page"] {
      background: linear-gradient(90deg, #7C5CFF, #3B82F6); box-shadow: 0 4px 16px rgba(124,92,255,0.35);}
  [data-testid="stSidebarNav"] a[aria-current="page"] *, [data-testid="stSidebarNavLink"][aria-current="page"] * {
      color: #FFFFFF !important; font-weight: 600;}

  /* headings */
  h1, h2, h3 {letter-spacing: -0.01em; color: #FFFFFF;}
  .stApp h1 {font-weight: 700; background: linear-gradient(90deg, #FFFFFF 0%, #C4B5FD 60%, #67E8F9 100%);
      -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent;}
  [data-testid="stCaptionContainer"], .stApp small {color: var(--muted);}

  /* KPI cards */
  div[data-testid="stMetric"] {background: var(--card); border: 1px solid var(--line); border-radius: 14px;
      padding: 14px 16px; box-shadow: 0 8px 28px rgba(5,8,22,0.45);}
  div[data-testid="stMetricLabel"] p {font-size: 0.74rem; color: var(--muted); text-transform: uppercase;
      letter-spacing: 0.06em;}
  div[data-testid="stMetricValue"] {color: #FFFFFF; font-weight: 700; font-size: 1.85rem;}
  div[data-testid="stMetricDelta"] {display: inline-flex; width: fit-content; border-radius: 999px; padding: 1px 9px;
      font-size: 0.78rem; font-weight: 600; background: rgba(255,255,255,0.07);
      background: color-mix(in srgb, currentColor 16%, transparent);}

  /* charts, tables, expanders = cards */
  div[data-testid="stPlotlyChart"] {background: var(--card); border: 1px solid var(--line); border-radius: 14px;
      padding: 8px 8px 2px; box-shadow: 0 8px 28px rgba(5,8,22,0.45);}
  div[data-testid="stDataFrame"] {border: 1px solid var(--line); border-radius: 12px; overflow: hidden;}
  div[data-testid="stExpander"] details {background: var(--card); border: 1px solid var(--line); border-radius: 14px;}

  /* alerts (st.info / warning / success / error) */
  div[data-testid="stAlert"] {background: rgba(124,92,255,0.10); border: 1px solid var(--line);
      border-left: 4px solid #7C5CFF; border-radius: 12px; color: var(--text);}
  div[data-testid="stAlert"] > div {background: transparent !important;}
  .bi-alert {background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.08); border-left: 4px solid;
      border-radius: 12px; padding: 12px 16px; margin: 0 0 1rem 0; color: var(--text); line-height: 1.5;
      box-shadow: 0 6px 20px rgba(5,8,22,0.35);}

  /* tabs, pills, inputs, buttons */
  button[data-baseweb="tab"] {color: var(--muted); border-radius: 10px 10px 0 0;}
  button[data-baseweb="tab"][aria-selected="true"] {color: #FFFFFF; font-weight: 600;}
  [data-baseweb="tab-highlight"] {background: linear-gradient(90deg, #7C5CFF, #22D3EE) !important; height: 3px !important;}
  [data-baseweb="tab-border"] {background-color: rgba(124,92,255,0.20) !important;}
  div[role="radiogroup"] > label {background: var(--card); border: 1px solid var(--line); border-radius: 999px;
      padding: 2px 14px;}
  span[data-baseweb="tag"] {background: rgba(124,92,255,0.28) !important; border-radius: 999px; color: var(--text);}
  [data-testid="stSlider"] [role="slider"] {box-shadow: 0 0 0 5px rgba(124,92,255,0.25);}
  .stButton button, .stDownloadButton button {background: linear-gradient(90deg, #7C5CFF, #3B82F6); color: #FFFFFF;
      border: 0; border-radius: 10px; font-weight: 600; box-shadow: 0 4px 16px rgba(124,92,255,0.35);}
  .stButton button:hover, .stDownloadButton button:hover {filter: brightness(1.12); color: #FFFFFF;}

  .bq-tag {display: inline-block; background: rgba(124,92,255,0.18); border: 1px solid rgba(124,92,255,0.55);
      color: #C4B5FD; border-radius: 999px; padding: 1px 11px; font-size: 0.74rem; font-weight: 600; margin-right: 6px;}
</style>
"""


LOGO_PATH = Path(__file__).parent / "assets" / "nexus_logo.png"


def setup_page(title: str, icon: str = "🛍️") -> None:
    """Must be the first Streamlit call of every page."""
    st.set_page_config(page_title=f"{title} | ASOS BI", page_icon=icon, layout="wide")
    st.markdown(_CSS, unsafe_allow_html=True)
    if LOGO_PATH.exists():                      # team logo at the top of the sidebar (above the page list)
        st.logo(str(LOGO_PATH), icon_image=str(LOGO_PATH), size="large")


def bq(*ids: str) -> None:
    """Show which Business Questions the current section answers."""
    st.markdown(" ".join(f'<span class="bq-tag">{i}</span>' for i in ids), unsafe_allow_html=True)


# ---- thin wrappers: one place to change if Streamlit renames width args ----
def show(fig, key: str | None = None) -> None:
    fig.update_layout(template=_TEMPLATE, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=10, r=10, t=50, b=10),
                      font=dict(family="Inter, system-ui, sans-serif", size=13, color=TEXT),
                      title_font=dict(size=15, color="#FFFFFF"),
                      hoverlabel=dict(bgcolor=BG, bordercolor=INK, font=dict(color=TEXT)),
                      legend=dict(orientation="h", yanchor="bottom", y=-0.25, x=0, font=dict(color=TEXT)))
    fig.update_xaxes(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID, tickfont=dict(color=MUTED), title_font=dict(color=MUTED))
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID, tickfont=dict(color=MUTED), title_font=dict(color=MUTED))
    st.plotly_chart(fig, use_container_width=True, key=key)


def table(df: pd.DataFrame, **kwargs) -> None:
    st.dataframe(df, use_container_width=True, hide_index=True, **kwargs)


def pct100(df: pd.DataFrame, *cols: str) -> pd.DataFrame:
    """Copy of df with rate columns x100 so tables can show 'Return rate (%)' with a plain %.1f format."""
    out = df.copy()
    for c in cols:
        out[c] = out[c] * 100
    return out


_ALERT_COLORS = {"info": "#60A5FA", "warn": "#FBBF24", "good": "#34D399", "bad": "#F87171"}


def insight(text: str, kind: str = "info") -> None:
    """Dark translucent callout with a coloured left border (same text and kinds as before)."""
    st.markdown(f'<div class="bi-alert" style="border-left-color:{_ALERT_COLORS[kind]}">{html.escape(text)}</div>',
                unsafe_allow_html=True)


def download_csv(df: pd.DataFrame, label: str, filename: str, key: str) -> None:
    st.download_button(label, df.to_csv(index=False).encode("utf-8"), file_name=filename,
                       mime="text/csv", key=key)


# ---- number formatting ------------------------------------------------------
def money(x: float, decimals: int = 0) -> str:
    return f"{GBP}{x:,.{decimals}f}"


def pct(x: float, decimals: int = 1) -> str:
    return "n/a" if x is None or pd.isna(x) else f"{x * 100:.{decimals}f}%"


# ---- cached data loading ----------------------------------------------------
def _sql_settings():
    """SQL Server settings from env vars or .streamlit/secrets.toml ([sql] conn_str, query)."""
    conn, query = os.environ.get("BIDM_SQL_CONN"), os.environ.get("BIDM_SQL_QUERY")
    if conn and query:
        return conn, query
    try:
        return st.secrets["sql"]["conn_str"], st.secrets["sql"]["query"]
    except Exception:  # no secrets file / no [sql] section -> CSV mode
        return None


@st.cache_data(show_spinner="Loading order lines...")
def _load_orders_cached(source: str, conn: str | None, query: str | None) -> pd.DataFrame:
    if source == "sql":
        return core.load_orders_sql(conn, query)
    return core.load_orders_csv()


def get_orders() -> pd.DataFrame:
    """Order-line data from SQL Server Gold view when configured, else data/ASOS_CLean.csv."""
    settings = _sql_settings()
    if settings:
        try:
            df = _load_orders_cached("sql", *settings)
            st.session_state["data_source"] = "SQL Server (Gold view)"
            return df
        except Exception as exc:  # never fail silently: tell the user we fell back
            st.warning(f"SQL connection failed ({type(exc).__name__}); showing the bundled CSV instead.")
    st.session_state["data_source"] = "CSV files in data/"
    return _load_orders_cached("csv", None, None)


@st.cache_data(show_spinner=False)
def get_rules() -> pd.DataFrame:
    return core.load_rules()


@st.cache_data(show_spinner=False)
def get_segments() -> pd.DataFrame:
    return core.load_segments()


@st.cache_data(show_spinner=False)
def get_predictions() -> pd.DataFrame:
    return core.load_predictions()


# ---- sidebar filters (OLAP slice / dice) -------------------------------------
@dataclass
class Scope:
    cur: pd.DataFrame            # lines inside the selected period + filters
    prior: pd.DataFrame | None   # same filters, same dates one year earlier (None if not available)
    start: pd.Timestamp
    end: pd.Timestamp
    filtered_label: str          # human description of active filters
    base: pd.DataFrame           # dimension filters applied, ALL dates (for seasonality views)
    period_label: str = ""       # e.g. "Year 2025", "Last 90 days"


# widget key -> dataframe column, in sidebar order
_DIM_KEYS = {"f_country": "customer_country", "f_category": "category", "f_device": "device", "f_payment": "payment_method"}
_STATE_KEYS = ["f_period", "f_date", *_DIM_KEYS]


def _restore_filters() -> None:
    """Streamlit drops widget state on pages that do not draw the widget (pages 3-5), which used to reset every
    filter. Each selection is therefore also kept under a '_keep_' key (never a widget key) and re-seeded here."""
    for k in _STATE_KEYS:
        if k == "f_period":      # restored through the selectbox `index` instead (see sidebar_filters)
            continue
        if k not in st.session_state and f"_keep_{k}" in st.session_state:
            st.session_state[k] = st.session_state[f"_keep_{k}"]


def _remember_filters() -> None:
    for k in _STATE_KEYS:
        if k in st.session_state:
            st.session_state[f"_keep_{k}"] = st.session_state[k]


def _reset_filters(default_period: str, default_range: tuple) -> None:
    """Button callback (runs before the next script run, so it may set widget keys)."""
    st.session_state.pop("f_period", None)          # selectbox falls back to the default via its `index`
    st.session_state["f_date"] = default_range
    for k in _DIM_KEYS:
        st.session_state[k] = []
    for k in _STATE_KEYS:
        st.session_state.pop(f"_keep_{k}", None)
    st.session_state.pop("_last_range", None)


def static_page_note(text: str = "This page shows fixed Group 2 results over the full 2024-2025 history, "
                                 "so the order filters do not apply here. Your selections are kept for the other pages.") -> None:
    """Sidebar hint for pages 3-5, which have their own controls instead of the order filters."""
    st.sidebar.header("Filters")
    st.sidebar.info(text)


def sidebar_filters(orders: pd.DataFrame) -> Scope:
    """Period + 4 dimension filters. Empty multiselect = no restriction. Selections survive page changes."""
    sb = st.sidebar
    dmin, dmax = orders["order_date"].min().normalize(), orders["order_date"].max().normalize()
    options = core.period_options(dmin, dmax)
    default_period = core.PERIOD_ALL                              # always start on "All time" (also what Reset filters restores)
    d_start, d_end = core.resolve_period(default_period, dmin, dmax)
    default_range = (d_start.date(), d_end.date())

    # ---- state: restore, then make sure every value is valid for the current data ----
    _restore_filters()
    ss = st.session_state
    if "f_period" in ss and ss["f_period"] not in options:
        ss["f_period"] = default_period
    saved_period = ss.get("_keep_f_period", default_period)        # survives pages that do not draw the widget
    if saved_period not in options:
        saved_period = default_period
    rng_state = ss.get("f_date")
    if not (isinstance(rng_state, (tuple, list)) and len(rng_state) == 2
            and dmin.date() <= min(rng_state) and max(rng_state) <= dmax.date()):
        ss["f_date"] = default_range
    for key, col in _DIM_KEYS.items():
        valid = set(orders[col].unique())
        ss[key] = [v for v in ss.get(key, []) if v in valid]

    # ---- widgets ----
    sb.header("Filters")
    period = sb.selectbox("Period", options, index=options.index(saved_period), key="f_period",
                          help="Calendar years show a year-over-year comparison. 'Last 12 months' and "
                               "'Last 90 days' end on the latest date in the data.")
    custom = None
    if period == core.PERIOD_CUSTOM:
        rng = sb.date_input("Custom dates", min_value=dmin.date(), max_value=dmax.date(), key="f_date")
        if isinstance(rng, (tuple, list)) and len(rng) == 2:
            ss["_last_range"] = tuple(rng)
            custom = rng
        else:                                                      # user is mid-selection: keep showing the last full range
            custom = ss.get("_last_range", default_range)
            sb.caption("Pick an end date; showing the previous range meanwhile.")
    start, end = core.resolve_period(period, dmin, dmax, custom)

    in_period = core.filter_dates(orders, start, end)
    picks = {}
    for key, col in _DIM_KEYS.items():
        counts = in_period[col].value_counts()
        label = core.FILTER_COLUMNS[col]
        picks[col] = sb.multiselect(
            label, sorted(orders[col].unique()), key=key, placeholder=f"All ({label.lower()})",
            format_func=lambda v, c=counts: f"{v}  ({int(c.get(v, 0)):,})")
    sb.button("Reset filters", on_click=_reset_filters, args=(default_period, default_range), use_container_width=True)
    _remember_filters()

    # ---- apply ----
    base = core.apply_dimension_filters(orders, picks)                  # all dates
    cur = core.filter_dates(base, start, end)
    active = [f"{core.FILTER_COLUMNS[c]}: {', '.join(v)}" for c, v in picks.items() if v]
    period_label = period if period != core.PERIOD_CUSTOM else f"{start:%d %b %Y} - {end:%d %b %Y}"

    sb.divider()
    sb.caption(f"**{len(cur):,}** of {len(in_period):,} order lines in the selected period match")
    if cur.empty:
        hints = core.diagnose_empty(in_period, picks)
        tip = " ".join(f"Clearing '{n}' would give {k:,} lines." for n, k in hints[:2] if k > 0)
        st.warning("No order lines match the current filters. " + (tip or "Widen the period or clear a filter."))
        st.stop()

    prior = None
    win = core.prior_window(start, end, dmin)
    if win:
        prior = core.filter_dates(base, win[0], win[1])
        if prior.empty:
            prior = None

    sb.caption(f"Data source: {st.session_state.get('data_source', 'CSV files in data/')}")
    sb.caption("KPIs follow the agreed definitions: revenue = Delivered lines only; "
               "Return Rate excludes Cancelled.")
    label = "; ".join(active) if active else "no extra filters"
    return Scope(cur, prior, start, end, label, base, period_label)


# ---- KPI cards ---------------------------------------------------------------
def kpi_card(col, label: str, value: str, cur: float, prev: float | None, kind: str = "pct",
             good_is_up: bool = True, help_text: str | None = None) -> None:
    """kind='pct' -> relative % change; kind='pp' -> percentage-point change for rates."""
    delta, color = None, "normal" if good_is_up else "inverse"
    if prev is not None and pd.notna(prev) and pd.notna(cur):
        if kind == "pp":
            delta = f"{(cur - prev) * 100:+.1f} pp"
        else:
            ch = core.pct_change(cur, prev)
            delta = None if ch is None else f"{ch * 100:+.1f}%"
    col.metric(label, value, delta, delta_color=color, help=help_text)


# ---- KPI cards: card style (icon tile, title, subtitle, info dot, big value, delta, mini chart) ----
_KPI_ICONS = {
    "net_revenue": "M3 3h18v18H3z M7 15l3-3 3 2 4-5",
    "gross_sales": "M12 1v22 M17 5H9.5a3.5 3.5 0 000 7h5a3.5 3.5 0 010 7H6",
    "orders": "M6 3h12v18l-3-2-3 2-3-2-3 2z M9 8h6 M9 12h6",
    "units_sold": "M3 7l9-4 9 4v10l-9 4-9-4z M3 7l9 4 9-4 M12 11v10",
    "aov": "M3 12V4h8l10 10-8 8z M7.5 7.5h.01",
    "return_rate": "M4 12a8 8 0 1 0 2.3-5.6 M4 4v4h4",
    "returned_value": "M3 12a9 9 0 1 0 3-6.7 M3 4v5h5",
    "discount_rate": "M5 5l14 14 M7.5 6.5m-2 0a2 2 0 1 0 4 0 2 2 0 1 0-4 0 M16.5 17.5m-2 0a2 2 0 1 0 4 0 2 2 0 1 0-4 0",
    "discounted_share": "M3 12V4h8l10 10-8 8z M7.5 7.5h.01",
    "cancellation_rate": "M6 6l12 12 M18 6L6 18",
    "active_customers": "M16 21v-2a4 4 0 00-4-4H6a4 4 0 00-4 4v2 M9 11a4 4 0 100-8 4 4 0 000 8z M22 21v-2a4 4 0 00-3-3.87",
    "repeat_customer_rate": "M17 2l4 4-4 4 M3 11v-1a4 4 0 014-4h14 M7 22l-4-4 4-4 M21 13v1a4 4 0 01-4 4H3",
    "revenue_per_customer": "M12 1v22 M17 5H9.5a3.5 3.5 0 000 7h5a3.5 3.5 0 010 7H6",
    "avg_rating": "M12 2l3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1z",
}
# (gradient start, gradient end, chart colour, chart style)
_KPI_STYLE = {
    "net_revenue": ("#7C6BFF", "#A78BFA", INK, "area"),
    "gross_sales": ("#7C6BFF", "#A78BFA", INK, "area"),
    "orders": ("#F59E0B", "#EA580C", TEAL, "bars"),
    "units_sold": ("#F59E0B", "#EA580C", TEAL, "bars"),
    "aov": ("#FB923C", "#EF4444", ACCENT, "area"),
    "return_rate": ("#FB923C", "#EF4444", ACCENT, "area"),
    "returned_value": ("#FB923C", "#EF4444", ACCENT, "area"),
    "discount_rate": ("#F472B6", "#DB2777", PINK, "dots"),
    "discounted_share": ("#F472B6", "#DB2777", PINK, "dots"),
    "cancellation_rate": ("#F472B6", "#DB2777", PINK, "dots"),
    "active_customers": ("#22D3EE", "#3B82F6", BLUE, "area"),
    "repeat_customer_rate": ("#22D3EE", "#3B82F6", BLUE, "area"),
    "revenue_per_customer": ("#34D399", "#10B981", TEAL, "bars"),
    "avg_rating": ("#FBBF24", "#F59E0B", SAND, "dots"),
}


def _sparkline(vals: list[float], color: str, style: str, uid: str) -> str:
    """Small inline SVG: smooth-ish area line, bars or dots, drawn from a monthly series."""
    v = [float(x) for x in vals if pd.notna(x)]
    if len(v) < 2:
        return ""
    W, H = 120, 48
    lo, hi = min(v), max(v)
    span = (hi - lo) or 1.0
    n = len(v)
    ys = [H - 6 - ((x - lo) / span) * (H - 14) for x in v]
    if style == "bars":
        keep = v[-7:] if n >= 7 else v
        ky = ys[-len(keep):]
        step = W / len(keep)
        bw = step * 0.55
        rects = "".join(
            f'<rect x="{i * step + (step - bw) / 2:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{H - y:.1f}" '
            f'rx="3" fill="{color}" opacity="{0.35 + 0.65 * (i + 1) / len(keep):.2f}"/>'
            for i, y in enumerate(ky))
        return f'<svg viewBox="0 0 {W} {H}" width="100%" height="{H}" preserveAspectRatio="none">{rects}</svg>'
    xs = [i * (W / (n - 1)) for i in range(n)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    if style == "dots":
        dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="{color}"/>' for x, y in zip(xs, ys))
        return (f'<svg viewBox="0 0 {W} {H}" width="100%" height="{H}" preserveAspectRatio="none">'
                f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="1.6" stroke-linejoin="round"/>'
                f'{dots}</svg>')
    area = f"0,{H} {line} {W},{H}"
    return (f'<svg viewBox="0 0 {W} {H}" width="100%" height="{H}" preserveAspectRatio="none">'
            f'<defs><linearGradient id="g{uid}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="{color}" stop-opacity="0.35"/>'
            f'<stop offset="100%" stop-color="{color}" stop-opacity="0"/></linearGradient></defs>'
            f'<polygon points="{area}" fill="url(#g{uid})"/>'
            f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="1.8" stroke-linejoin="round"/>'
            f'</svg>')


def _delta_html(kind: str, cur: float, prev: float | None, good_is_up: bool) -> str:
    if prev is None or pd.isna(prev) or pd.isna(cur):
        return f'<span class="bi-kpi-muted">no prior year</span>'
    if kind == "pp":
        change = (cur - prev) * 100
        text = f"{abs(change):.1f} pp"
    else:
        ch = core.pct_change(cur, prev)
        if ch is None:
            return f'<span class="bi-kpi-muted">no prior year</span>'
        change = ch
        text = f"{abs(ch) * 100:.1f}%"
    up = change >= 0
    favourable = up == good_is_up
    color = TEAL if favourable else ACCENT
    arrow = "M2 10L10 2 M4 2h6v6" if up else "M2 2L10 10 M4 10h6V4"
    word = "up" if up else "down"
    return (f'<span class="bi-kpi-delta" style="color:{color}">{word} {text}'
            f'<svg width="11" height="11" viewBox="0 0 12 12" fill="none" stroke="currentColor" '
            f'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="{arrow}"/></svg></span>')


_KPI_CSS = """
<style>
  .bi-kpi-grid {display: grid; grid-template-columns: repeat(var(--cols, 4), minmax(0, 1fr)); gap: 12px; margin: 0.3rem 0 0.8rem;}
  @media (max-width: 900px) {.bi-kpi-grid {grid-template-columns: repeat(2, minmax(0, 1fr));}}
  @media (max-width: 520px) {.bi-kpi-grid {grid-template-columns: 1fr;}}
  .bi-kpi {container-type: inline-size; background: var(--card); border: 1px solid var(--line); border-radius: 16px;
      padding: 11px 13px 9px; box-shadow: 0 6px 20px rgba(5,8,22,0.40); display: flex; flex-direction: column;}
  .bi-kpi-head {display: flex; align-items: center; gap: 9px;}
  .bi-kpi-icon {width: 30px; height: 30px; border-radius: 10px; display: flex; align-items: center; justify-content: center;
      box-shadow: 0 4px 12px rgba(0,0,0,0.35); flex-shrink: 0;}
  .bi-kpi-icon svg {width: 16px; height: 16px; stroke: #FFFFFF; fill: none; stroke-width: 1.9; stroke-linecap: round; stroke-linejoin: round;}
  .bi-kpi-title {flex: 1; min-width: 0;}
  .bi-kpi-title .t {font-size: 0.8rem; font-weight: 600; color: #FFFFFF; line-height: 1.15;}
  .bi-kpi-title .s {font-size: 0.66rem; color: var(--muted); margin-top: 1px;}
  .bi-kpi-info {width: 15px; height: 15px; border-radius: 50%; border: 1.2px solid rgba(139,147,181,0.7); color: var(--muted);
      font-size: 0.6rem; font-weight: 700; display: flex; align-items: center; justify-content: center; cursor: help; flex-shrink: 0;}
  .bi-kpi-body {display: flex; align-items: flex-end; justify-content: space-between; gap: 8px; margin-top: auto; padding-top: 8px;}
  .bi-kpi-val {font-size: 1.4rem; font-weight: 700; color: #FFFFFF; letter-spacing: -0.02em; line-height: 1.1; white-space: nowrap;}
  .bi-kpi-val small {font-size: 0.8rem; font-weight: 600; margin-left: 2px;}
  .bi-kpi-delta {display: inline-flex; align-items: center; gap: 3px; font-size: 0.72rem; font-weight: 600; margin-top: 3px;}
  .bi-kpi-muted {font-size: 0.7rem; color: var(--muted);}
  .bi-kpi-chart {flex: 0 1 36%; min-width: 60px; max-width: 96px; opacity: 0.95;}
  .bi-kpi-chart svg {display: block; width: 100%; height: 30px;}
  @container (max-width: 190px) {.bi-kpi-chart {display: none;}}
</style>
"""


def _kpi_tile(key: str, label: str, value: str, sub: str, help_text: str,
              delta_html: str, series: list[float], uid: str) -> str:
    c1, c2, color, style = _KPI_STYLE.get(key, ("#7C6BFF", "#A78BFA", INK, "area"))
    icon = _KPI_ICONS.get(key, _KPI_ICONS["net_revenue"])
    spark = _sparkline(series, color, style, uid)
    return (
        '<div class="bi-kpi">'
        f'<div class="bi-kpi-head">'
        f'<div class="bi-kpi-icon" style="background:linear-gradient(135deg,{c1},{c2})">'
        f'<svg viewBox="0 0 24 24"><path d="{icon}"/></svg></div>'
        f'<div class="bi-kpi-title"><div class="t">{html.escape(label)}</div>'
        f'<div class="s">{html.escape(sub)}</div></div>'
        f'<span class="bi-kpi-info" title="{html.escape(help_text, quote=True)}">!</span>'
        '</div>'
        '<div class="bi-kpi-body">'
        f'<div><div class="bi-kpi-val">{value}</div>{delta_html}</div>'
        f'<div class="bi-kpi-chart">{spark}</div>'
        '</div>'
        '</div>'
    )


def kpi_row(scope: Scope, items: list[str]) -> dict:
    """Render a row of KPI cards in the card style. Items are keys of core.compute_kpis(). Returns the current KPIs."""
    k = core.compute_kpis(scope.cur)
    p = core.compute_kpis(scope.prior) if scope.prior is not None else {}
    # monthly values of every KPI for the mini charts (same filters, same date range)
    monthly = [core.compute_kpis(g) for _, g in scope.cur.groupby("order_month_start")]
    spec = {
        "net_revenue": ("Net Revenue", money(k["net_revenue"]), "pct", True, "Gross sales - discounts, Delivered lines only"),
        "gross_sales": ("Gross Sales", money(k["gross_sales"]), "pct", True, "Delivered lines only"),
        "orders": ("Orders", f"{k['orders']:,}", "pct", True, "Distinct order_id with Delivered lines"),
        "units_sold": ("Units Sold", f"{k['units_sold']:,}", "pct", True, "Sum of quantity, Delivered lines"),
        "aov": ("AOV", money(k["aov"], 2), "pct", True, "Net Revenue / Orders"),
        "return_rate": ("Return Rate", pct(k["return_rate"]), "pp", False, "Returned / (Delivered + Returned) lines; Cancelled excluded"),
        "returned_value": ("Returned Value", money(k["returned_value"]), "pct", False, "Net value of Returned lines"),
        "discount_rate": ("Discount Rate", pct(k["discount_rate"]), "pp", False, "Discount amount / Gross sales (Delivered)"),
        "discounted_share": ("Discounted Share", pct(k["discounted_share"]), "pp", True, "Lines with discount > 0 / all lines"),
        "cancellation_rate": ("Cancellation Rate", pct(k["cancellation_rate"]), "pp", False, "Cancelled lines / all lines"),
        "active_customers": ("Active Customers", f"{k['active_customers']:,}", "pct", True, "Distinct customers with Delivered lines"),
        "repeat_customer_rate": ("Repeat Customer Rate", pct(k["repeat_customer_rate"]), "pp", True, "Customers with 2+ orders / all customers (all statuses)"),
        "revenue_per_customer": ("Revenue / Customer", money(k["revenue_per_customer"], 2), "pct", True, "Net Revenue / Active Customers"),
        "avg_rating": ("Avg Rating", f"{k['avg_rating']:.2f}<small> / 5</small>", "pct", True, "Mean of non-null customer ratings"),
    }
    sub_text = scope.period_label or "Selected period"
    tiles = []
    for i, key in enumerate(items):
        label, value, kind, good_up, hlp = spec[key]
        series = [m[key] for m in monthly]
        sub = sub_text
        delta = _delta_html(kind, k[key], p.get(key), good_up)
        tiles.append(_kpi_tile(key, label, value, sub, hlp, delta, series, f"{key}{i}"))
    cols = len(items) if len(items) <= 6 else -(-len(items) // 2)   # 7 cards -> 4 + 3 instead of one cramped row
    st.markdown(_KPI_CSS + f'<div class="bi-kpi-grid" style="--cols:{cols}">' + "".join(tiles) + "</div>",
                unsafe_allow_html=True)

    return k
