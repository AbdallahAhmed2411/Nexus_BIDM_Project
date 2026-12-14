"""Dashboard 1 - Sophie Bennett, Head of Merchandising & Trading (BQ1-BQ5, BQ10 summary)."""
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import bidm_core as core
import bidm_ui as ui

ui.setup_page("Merchandising & Returns", "🧥")

orders = ui.get_orders()
scope = ui.sidebar_filters(orders)
cur = scope.cur

st.title("Merchandising & Returns")
st.caption("For Sophie Bennett, Head of Merchandising & Trading  |  "
           f"{scope.start:%d %b %Y} to {scope.end:%d %b %Y}  |  {scope.filtered_label}")

k = ui.kpi_row(scope, ["net_revenue", "units_sold", "return_rate", "returned_value",
                       "discount_rate", "discounted_share", "avg_rating"])

tab_rev, tab_cat, tab_ret, tab_disc, tab_bundle = st.tabs(
    ["Revenue & seasonality", "Categories & products", "Returns", "Discounts", "Bundles"])

# ============================ BQ1 ==============================================
with tab_rev:
    ui.bq("BQ1")
    st.markdown("**How do revenue and units move by month, quarter and year? Is there seasonality?**")
    m = core.summarize(cur, "order_month_start").sort_values("order_month_start")

    # ---- 1) Monthly net revenue and units (first, full width) ----
    BAR_COLOR = "#3B82F6"      # blue bars (net revenue, left axis)
    LINE_COLOR = "#EF4444"     # red line (units, right axis)
    GLOW_COLOR = "rgba(239,68,68,0.25)"
    TITLE_COLOR = "#EF4444"
    TEXT = "#E2E8F0"
    GRID = "rgba(148,163,184,0.18)"

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=m["order_month_start"], y=m["net_revenue"], name="Net revenue (£)",
                         marker=dict(color=BAR_COLOR, opacity=0.95, line=dict(width=0)),
                         hovertemplate="£%{y:,.0f}<extra></extra>"), secondary_y=False)
    fig.add_trace(go.Scatter(x=m["order_month_start"], y=m["units"], showlegend=False, hoverinfo="skip",
                             mode="lines", line=dict(color=GLOW_COLOR, width=12, shape="spline", smoothing=1.3)),
                  secondary_y=True)
    fig.add_trace(go.Scatter(x=m["order_month_start"], y=m["units"], name="Units sold",
                             mode="lines+markers",
                             line=dict(color=LINE_COLOR, width=3, shape="spline", smoothing=1.3),
                             marker=dict(size=8, color=LINE_COLOR, line=dict(color="#FFFFFF", width=1.2)),
                             hovertemplate="%{y:,} units<extra></extra>"), secondary_y=True)
    fig.update_yaxes(title_text="Net revenue (£)", secondary_y=False, tickprefix="£", tickformat="~s",
                     rangemode="tozero", gridcolor=GRID, griddash="dash", zeroline=False,
                     tickfont=dict(color=BAR_COLOR, size=14), title_font=dict(color=BAR_COLOR))
    fig.update_yaxes(title_text="Units", secondary_y=True, rangemode="tozero", showgrid=False,
                     zeroline=False, tickfont=dict(color=LINE_COLOR, size=14),
                     title_font=dict(color=LINE_COLOR))
    fig.update_xaxes(tickformat="%b %Y", showgrid=False, tickfont=dict(color=TEXT, size=14), linecolor=GRID)
    fig.update_layout(
        title=dict(text="Monthly net revenue and units", x=0, xanchor="left",
                   y=0.98, yanchor="top", yref="container", font=dict(color=TITLE_COLOR, size=20)),
        legend=dict(orientation="h", x=0.4, xanchor="left", y=0.98, yanchor="top", yref="container",
                    bgcolor="rgba(0,0,0,0)", font=dict(color=TEXT, size=14)),
        hovermode="x unified", bargap=0.45,
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=60, b=10),
    )
    st.plotly_chart(fig, use_container_width=True, key="s_trend")

    # ---- 2) Seasonality (full width, second) ----
    seasonal = core.summarize(scope.base, ["order_year", "order_month"]).sort_values(["order_year", "order_month"])
    years = sorted(seasonal["order_year"].unique())
    LINE_COLS = ["#2B7A9B", "#4DA3FF", "#7DD3FC"]
    LABEL_COLS = ["#A5F3FC", "#4DA3FF", "#7DD3FC"]
    FILL_COL = "rgba(43,122,155,0.30)"
    CARD_BG, PLOT_BG, TEXT_LIGHT = "#0B2238", "#0B2238", "#E6F1FB"
    GRID_BLUE = "rgba(77,163,255,0.15)"
    SEAS_TITLE = "#4DA3FF"
    MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

    last = seasonal[seasonal["order_year"] == years[-1]]
    peak_month = int(last.loc[last["net_revenue"].idxmax(), "order_month"])
    y_max = float(seasonal["net_revenue"].max())

    vals = {}
    for y in years:
        d = seasonal[seasonal["order_year"] == y]
        vals[y] = {int(r["order_month"]): float(r["net_revenue"]) for _, r in d.iterrows()}

    def month_layers(hi):
        ann = []
        n = len(years)
        for i, y in enumerate(years):
            if hi in vals[y]:
                v = vals[y][hi]
                xs = (i - (n - 1) / 2) * 46
                ann.append(dict(x=hi, y=v, xref="x", yref="y", text=f"£{v / 1000:,.0f}k", showarrow=False,
                                xshift=xs, yshift=16, font=dict(color=LABEL_COLS[i % len(LABEL_COLS)], size=13),
                                bgcolor=CARD_BG, bordercolor=LINE_COLS[i % len(LINE_COLS)], borderwidth=1,
                                borderpad=3))
        shapes = [dict(type="line", xref="x", yref="paper", x0=hi, x1=hi, y0=0, y1=1,
                       line=dict(color="rgba(56,189,248,0.6)", width=1))]
        return ann, shapes

    month_menus = []
    for mi, name in enumerate(MONTHS, start=1):
        ann, shp = month_layers(mi)
        month_menus.append(dict(
            type="buttons", direction="right", showactive=False,
            x=(mi - 0.5) / 12, xanchor="center", y=-0.14, yanchor="top", pad=dict(r=0, t=2, b=2),
            bgcolor="rgba(47,111,176,0.15)", bordercolor="#2F6FB0", borderwidth=1,
            font=dict(color=TEXT_LIGHT, size=10),
            buttons=[dict(label=name, method="update", args=[{}, {"annotations": ann, "shapes": shp}])]))

    init_ann, init_shapes = month_layers(peak_month)

    fig = go.Figure()
    for i, y in enumerate(years):
        d = seasonal[seasonal["order_year"] == y]
        c = LINE_COLS[i % len(LINE_COLS)]
        fig.add_trace(go.Scatter(
            x=d["order_month"], y=d["net_revenue"], name=str(y), mode="lines+markers",
            line=dict(color=c, width=2.5, shape="spline", smoothing=1.0),
            marker=dict(size=8, color=c, line=dict(color="#FFFFFF", width=1.2)),
            fill="tozeroy" if i == 0 else None, fillcolor=FILL_COL if i == 0 else None,
            hovertemplate="£%{y:,.0f}<extra>" + str(y) + "</extra>"))

    fig.update_xaxes(range=[0.5, 12.5], showgrid=False, zeroline=False, showticklabels=False,
                     linecolor=GRID_BLUE)
    fig.update_yaxes(tickprefix="£", tickformat="~s", gridcolor=GRID_BLUE, zeroline=False,
                     range=[0, y_max * 1.15], tickfont=dict(color=TEXT_LIGHT, size=12))
    fig.update_layout(
        height=460,
        title=dict(text="Seasonality: same month, different years", x=0, xanchor="left",
                   y=0.99, yanchor="top", yref="container", font=dict(color=SEAS_TITLE, size=18)),
        legend=dict(orientation="h", x=0, xanchor="left", y=0.92, yanchor="top", yref="container",
                    bgcolor="rgba(0,0,0,0)", font=dict(color=TEXT_LIGHT, size=13)),
        annotations=init_ann,
        shapes=init_shapes,
        updatemenus=month_menus,
        hovermode="x unified",
        plot_bgcolor=PLOT_BG, paper_bgcolor=CARD_BG,
        margin=dict(l=60, r=20, t=90, b=70),
    )
    st.plotly_chart(fig, use_container_width=True, key="s_season")

    # ---- 3) Net revenue by quarter (full width, third) ----
    q = core.summarize(cur, ["order_year", "order_quarter"])
    q["period"] = q["order_year"].astype(str) + " Q" + q["order_quarter"].astype(str)
    QBLUE = "#3B82F6"
    TEXT_LIGHT = "#E6F1FB"
    GRID_BLUE = "rgba(148,163,184,0.18)"
    fig = go.Figure(go.Bar(
        x=q["period"], y=q["net_revenue"],
        marker=dict(color=QBLUE, line=dict(width=0)),
        text=q["net_revenue"].map(lambda v: f"£{v / 1000:,.1f}k"),
        textposition="outside", cliponaxis=False,
        textfont=dict(color=TEXT_LIGHT, size=14),
        hovertemplate="£%{y:,.0f}<extra></extra>"))
    fig.update_yaxes(range=[0, float(q["net_revenue"].max()) * 1.15], tickprefix="£", tickformat="~s",
                     gridcolor=GRID_BLUE, zeroline=False, title_text="Net revenue (£)",
                     title_font=dict(color=TEXT_LIGHT), tickfont=dict(color=TEXT_LIGHT, size=12))
    fig.update_xaxes(showgrid=False, linecolor=GRID_BLUE, tickfont=dict(color=TEXT_LIGHT, size=14), title_text="")
    fig.update_layout(
        title=dict(text="Net revenue by quarter", x=0, xanchor="left", font=dict(color=QBLUE, size=20)),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", bargap=0.45,
        margin=dict(l=10, r=10, t=60, b=10))
    st.plotly_chart(fig, use_container_width=True, key="s_quarter")
# ============================ BQ2 ==============================================
with tab_cat:
    ui.bq("BQ2")
    st.markdown("**Which categories, sub-categories and products earn the most net revenue?**")
    TEXT_LIGHT = "#E6F1FB"
    GRID_BLUE = "rgba(148,163,184,0.18)"
    TITLE_BLUE = "#3B82F6"
    PALETTE = ["#3B82F6", "#22D3EE", "#F472B6", "#2DD4BF", "#A78BFA", "#FBBF24", "#FB923C", "#60A5FA"]
    cats = sorted(cur["category"].unique())
    CAT_COLORS = {c: PALETTE[i % len(PALETTE)] for i, c in enumerate(cats)}

    # ---- treemap: one colour per category ----
    tree = core.summarize(cur, ["category", "sub_category"])
    tree = tree[tree["net_revenue"] > 0]
    fig = px.treemap(tree, path=[px.Constant("All"), "category", "sub_category"], values="net_revenue",
                     color="category", color_discrete_map=CAT_COLORS,
                     title="Net revenue by category > sub-category")
    fig.update_traces(textfont=dict(color="#FFFFFF", size=14), marker=dict(line=dict(width=1, color="#0B2238")))
    fig.update_layout(title=dict(font=dict(color=TITLE_BLUE, size=20), x=0, xanchor="left"),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=10, r=10, t=60, b=10), font=dict(color=TEXT_LIGHT, size=14))
    st.plotly_chart(fig, use_container_width=True, key="s_tree")

    # ---- top products: bars coloured by their category ----
    prod = core.summarize(cur, ["product_id", "product_name", "category"])
    n_top = st.slider("Products to show", 5, 25, 10, key="s_ntop")
    topn = prod.nlargest(n_top, "net_revenue").sort_values("net_revenue")
    topn["label"] = topn["product_name"] + " (" + topn["product_id"] + ")"
    fig = go.Figure(go.Bar(
        x=topn["net_revenue"], y=topn["label"], orientation="h",
        marker=dict(color=topn["category"].map(CAT_COLORS).tolist(), line=dict(width=0)),
        text=topn["net_revenue"].map(lambda v: f"£{v / 1000:,.1f}k"),
        textposition="outside", cliponaxis=False,
        textfont=dict(color=TEXT_LIGHT, size=12),
        customdata=topn["category"],
        hovertemplate="%{customdata}<br>£%{x:,.0f}<extra></extra>"))
    fig.update_xaxes(range=[0, float(topn["net_revenue"].max()) * 1.2], tickprefix="£", tickformat="~s",
                     gridcolor=GRID_BLUE, zeroline=False, title_text="Net revenue (£)",
                     title_font=dict(color=TEXT_LIGHT), tickfont=dict(color=TEXT_LIGHT, size=12))
    fig.update_yaxes(tickfont=dict(color=TEXT_LIGHT, size=12), title_text="")
    fig.update_layout(
        title=dict(text=f"Top {n_top} products by net revenue", x=0, xanchor="left",
                   font=dict(color=TITLE_BLUE, size=20)),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", bargap=0.35,
        margin=dict(l=10, r=10, t=60, b=10))
    st.plotly_chart(fig, use_container_width=True, key="s_prod")

    # ---- category scorecard (unchanged) ----
    st.markdown("**Category scorecard**")
    sc = core.summarize(cur, "category").sort_values("net_revenue", ascending=False)
    sc = ui.pct100(sc[["category", "net_revenue", "units", "orders", "aov", "return_rate", "discount_rate", "avg_rating"]],
                   "return_rate", "discount_rate")
    ui.table(sc, column_config={
        "category": "Category",
        "net_revenue": st.column_config.ProgressColumn("Net revenue (£)", format="£%.0f", min_value=0,
                                                        max_value=float(sc["net_revenue"].max())),
        "units": "Units", "orders": "Orders",
        "aov": st.column_config.NumberColumn("AOV (£)", format="£%.2f"),
        "return_rate": st.column_config.NumberColumn("Return rate (%)", format="%.1f"),
        "discount_rate": st.column_config.NumberColumn("Discount rate (%)", format="%.1f"),
        "avg_rating": st.column_config.NumberColumn("Rating", format="⭐ %.2f"),
    })
# ============================ BQ3 ==============================================
with tab_ret:
    ui.bq("BQ3")
    st.markdown("**Which categories and products return most, and how much revenue is lost?**")
    TEXT_LIGHT = "#E6F1FB"
    GRID_BLUE = "rgba(148,163,184,0.18)"
    TITLE_BLUE = "#3B82F6"
    PALETTE = ["#3B82F6", "#22D3EE", "#F472B6", "#2DD4BF", "#A78BFA", "#FBBF24", "#FB923C", "#60A5FA"]
    cat_list = sorted(cur["category"].unique())
    CAT_COLORS = {c: PALETTE[i % len(PALETTE)] for i, c in enumerate(cat_list)}

    level = st.radio("Level", ["Category", "Sub-category"], horizontal=True, key="s_level")
    col = "category" if level == "Category" else "sub_category"
    r = core.summarize(cur, col)
    r = r[r["lines"] >= 30].sort_values("return_rate")
    if r.empty:
        st.caption("Not enough order lines at this level for the current filters (at least 30 per group). "
                   "Widen the period or clear a filter.")
    keys = sorted(r[col].unique())
    BAR_COLORS = {k: PALETTE[i % len(PALETTE)] for i, k in enumerate(keys)}

    fig = go.Figure(go.Bar(
        x=r["return_rate"], y=r[col], orientation="h",
        marker=dict(color=[BAR_COLORS[k] for k in r[col]], line=dict(width=0)),
        text=r["return_rate"].map(lambda v: f"{v:.0%}"),
        textposition="outside", cliponaxis=False,
        textfont=dict(color=TEXT_LIGHT, size=12),
        customdata=r["returned_value"],
        hovertemplate="%{y}<br>Return rate %{x:.1%}<br>Returned £%{customdata:,.0f}<extra></extra>"))
    fig.update_xaxes(tickformat=".0%", range=[0, float(r["return_rate"].max()) * 1.2 if len(r) else 1],
                     gridcolor=GRID_BLUE, zeroline=False, title_text="Return rate",
                     title_font=dict(color=TEXT_LIGHT), tickfont=dict(color=TEXT_LIGHT, size=12))
    fig.update_yaxes(tickfont=dict(color=TEXT_LIGHT, size=12), title_text="")
    fig.update_layout(
        title=dict(text=f"Return rate by {level.lower()}", x=0, xanchor="left",
                   font=dict(color=TITLE_BLUE, size=20)),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", bargap=0.35,
        margin=dict(l=10, r=10, t=60, b=10))
    st.plotly_chart(fig, use_container_width=True, key="s_retrate")

    left, right = st.columns(2)
    p = core.summarize(cur, ["product_id", "product_name", "category"])
    p = p[p["lines"] >= 20]
    fig = go.Figure()
    for c in cat_list:
        d = p[p["category"] == c]
        fig.add_trace(go.Scatter(
            x=d["net_revenue"], y=d["return_rate"], mode="markers", name=c,
            marker=dict(size=(d["returned_value"] / max(p["returned_value"].max(), 1) * 40 + 8).tolist(),
                        color=CAT_COLORS[c], opacity=0.85, line=dict(color="#FFFFFF", width=0.8)),
            customdata=d["product_name"],
            hovertemplate="%{customdata}<br>Revenue £%{x:,.0f}<br>Return rate %{y:.1%}<extra></extra>"))
    fig.update_xaxes(title_text="Net revenue (£)", tickprefix="£", tickformat="~s", gridcolor=GRID_BLUE,
                     title_font=dict(color=TEXT_LIGHT), tickfont=dict(color=TEXT_LIGHT, size=12))
    fig.update_yaxes(title_text="Return rate", tickformat=".0%", gridcolor=GRID_BLUE,
                     title_font=dict(color=TEXT_LIGHT), tickfont=dict(color=TEXT_LIGHT, size=12))
    fig.update_layout(
        title=dict(text="Products: revenue vs return rate (bubble = returned £)", x=0, xanchor="left",
                   font=dict(color=TITLE_BLUE, size=18)),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        legend=dict(font=dict(color=TEXT_LIGHT), bgcolor="rgba(0,0,0,0)"),
        margin=dict(l=10, r=10, t=60, b=10))
    with left:
        st.plotly_chart(fig, use_container_width=True, key="s_prodret")

    worst = ui.pct100(p.nlargest(10, "returned_value")[["product_name", "category", "return_rate", "returned_value", "net_revenue"]], "return_rate")
    with right:
        st.markdown("**Top 10 products by returned value**")
        ui.table(worst, column_config={
            "product_name": "Product", "category": "Category",
            "return_rate": st.column_config.NumberColumn("Return rate (%)", format="%.1f"),
            "returned_value": st.column_config.NumberColumn("Returned (£)", format="£%.0f"),
            "net_revenue": st.column_config.NumberColumn("Kept revenue (£)", format="£%.0f")})

    cat_r = core.summarize(cur, "category").sort_values("returned_value", ascending=False).iloc[0]
    ui.insight(f"{cat_r['category']} has the largest returned value ({ui.money(cat_r['returned_value'])}). "
               f"Returned value in total: {ui.money(k['returned_value'])} versus {ui.money(k['net_revenue'])} kept as net revenue.", "warn")
# ============================ BQ4 ==============================================
with tab_disc:
    ui.bq("BQ4")
    st.markdown("**How much do discounts contribute, does a deeper discount mean more returns, and what does Black Friday do?**")
    TEXT_LIGHT = "#E6F1FB"
    GRID_BLUE = "rgba(148,163,184,0.18)"
    TITLE_BLUE = "#3B82F6"
    PALETTE = ["#3B82F6", "#22D3EE", "#F472B6", "#2DD4BF", "#A78BFA", "#FBBF24", "#FB923C", "#60A5FA"]

    band = core.summarize(cur, "discount_band")
    band_labels = [str(b) for b in band["discount_band"]]
    BAND_COLORS = [PALETTE[i % len(PALETTE)] for i in range(len(band_labels))]

    d1, d2 = st.columns(2)

    # ---- net revenue by discount band: bars, one colour per band ----
    fig = go.Figure(go.Bar(
        x=band_labels, y=band["net_revenue"], marker=dict(color=BAND_COLORS, line=dict(width=0)),
        text=band["net_revenue"].map(lambda v: f"£{v / 1000:,.1f}k"), textposition="outside", cliponaxis=False,
        textfont=dict(color=TEXT_LIGHT, size=13),
        hovertemplate="%{x}<br>£%{y:,.0f}<extra></extra>"))
    fig.update_yaxes(tickprefix="£", tickformat="~s", rangemode="tozero", gridcolor=GRID_BLUE, zeroline=False,
                     title_text="Net revenue (£)", title_font=dict(color=TEXT_LIGHT),
                     tickfont=dict(color=TEXT_LIGHT, size=12))
    fig.update_xaxes(title_text="Discount band", title_font=dict(color=TEXT_LIGHT),
                     tickfont=dict(color=TEXT_LIGHT, size=13))
    fig.update_layout(
        title=dict(text="Net revenue by discount band", x=0, xanchor="left", font=dict(color=TITLE_BLUE, size=20)),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", bargap=0.4,
        margin=dict(l=10, r=10, t=60, b=10))
    with d1:
        st.plotly_chart(fig, use_container_width=True, key="s_band_rev")

    # ---- return rate by discount band: donut ----
    fig = go.Figure(go.Pie(
        labels=band_labels, values=band["return_rate"], hole=0.55, sort=False,
        marker=dict(colors=BAND_COLORS, line=dict(color="#0B2238", width=2)),
        texttemplate="%{label}<br>%{value:.1%}", textposition="outside",
        textfont=dict(color=TEXT_LIGHT, size=13),
        hovertemplate="%{label}<br>Return rate %{value:.1%}<extra></extra>"))
    fig.update_layout(
        title=dict(text="Return rate by discount band", x=0, xanchor="left", font=dict(color=TITLE_BLUE, size=20)),
        showlegend=False, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=60, b=10))
    with d2:
        st.plotly_chart(fig, use_container_width=True, key="s_band_ret")
    # ---- return rate by exact discount % ----
    pct_tbl = core.summarize(cur, "discount_pct").sort_values("discount_pct")
    pct_tbl = pct_tbl[pct_tbl["lines"] >= 30]
    fig = go.Figure(go.Scatter(
        x=pct_tbl["discount_pct"], y=pct_tbl["return_rate"], mode="lines+markers",
        line=dict(color="#2DD4BF", width=3, shape="spline", smoothing=0.8),
        marker=dict(size=9, color="#F472B6", line=dict(color="#FFFFFF", width=1.2)),
        hovertemplate="%{x}% discount<br>Return rate %{y:.1%}<extra></extra>"))
    fig.update_xaxes(title_text="Discount %", title_font=dict(color=TEXT_LIGHT),
                     tickfont=dict(color=TEXT_LIGHT, size=12), gridcolor=GRID_BLUE)
    fig.update_yaxes(title_text="Return rate", tickformat=".0%", rangemode="tozero", gridcolor=GRID_BLUE,
                     title_font=dict(color=TEXT_LIGHT), tickfont=dict(color=TEXT_LIGHT, size=12))
    fig.update_layout(
        title=dict(text="Return rate by exact discount % (bands with 30+ lines)", x=0, xanchor="left",
                   font=dict(color=TITLE_BLUE, size=20)),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=60, b=10))
    st.plotly_chart(fig, use_container_width=True, key="s_pct_ret")

    # ---- seasonal discount depth and revenue by month ----
    st.markdown("**Seasonal sales: discount depth and revenue by month**")
    mm = core.summarize(cur, "order_month_start").sort_values("order_month_start")
    share = cur.groupby("order_month_start")["discount_pct"].apply(lambda s: (s > 0).mean()).rename("discounted_share").reset_index()
    mm = mm.merge(share, on="order_month_start")
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=mm["order_month_start"], y=mm["net_revenue"], name="Net revenue (£)",
                         marker=dict(color="#3B82F6", line=dict(width=0)), opacity=0.9), secondary_y=False)
    fig.add_trace(go.Scatter(x=mm["order_month_start"], y=mm["discounted_share"], name="Discounted share of lines",
                             mode="lines+markers", line=dict(color="#FB923C", width=3, shape="spline", smoothing=1.0),
                             marker=dict(size=8, color="#FBBF24", line=dict(color="#FFFFFF", width=1.2))),
                  secondary_y=True)
    fig.update_yaxes(title_text="Net revenue (£)", secondary_y=False, tickprefix="£", tickformat="~s",
                     gridcolor=GRID_BLUE, zeroline=False, tickfont=dict(color=TEXT_LIGHT, size=12),
                     title_font=dict(color=TEXT_LIGHT))
    fig.update_yaxes(title_text="Discounted lines", tickformat=".0%", secondary_y=True, rangemode="tozero",
                     showgrid=False, tickfont=dict(color=TEXT_LIGHT, size=12), title_font=dict(color=TEXT_LIGHT))
    fig.update_xaxes(tickformat="%b %Y", showgrid=False, tickfont=dict(color=TEXT_LIGHT, size=13))
    fig.update_layout(
        title=dict(text="Net revenue vs share of discounted lines", x=0, xanchor="left",
                   font=dict(color=TITLE_BLUE, size=20)),
        hovermode="x unified", legend=dict(font=dict(color=TEXT_LIGHT), bgcolor="rgba(0,0,0,0)"),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", bargap=0.45,
        margin=dict(l=10, r=10, t=60, b=10))
    st.plotly_chart(fig, use_container_width=True, key="s_season_disc")

    nov = cur[cur["order_month"] == 11]
    other = cur[cur["order_month"] != 11]
    if len(nov) and len(other):
        kn, ko = core.compute_kpis(nov), core.compute_kpis(other)
        months_nov = nov["order_month_start"].nunique()
        months_oth = other["order_month_start"].nunique()
        ui.insight(
            f"November (Black Friday) averages {ui.money(kn['net_revenue'] / months_nov)} net revenue per month vs "
            f"{ui.money(ko['net_revenue'] / months_oth)} for the other months in this view; "
            f"its return rate is {ui.pct(kn['return_rate'])} vs {ui.pct(ko['return_rate'])}.", "info")
    else:
        st.caption("Include November in the date range to see the Black Friday comparison.")
# ============================ BQ5 / BQ10 summaries ==============================
with tab_bundle:
    ui.bq("BQ5", "BQ10")
    rules = ui.get_rules()
    st.markdown("**Which products are bought together? (Apriori on sub-categories, from Group 2)**")
    strong = rules[(rules["strength"] == "Strong")].sort_values("lift", ascending=False).head(8)
    ui.table(ui.pct100(strong[["rule", "support_count", "confidence", "lift"]], "confidence"), column_config={
        "rule": "Rule (if bought → also bought)", "support_count": "Baskets",
        "confidence": st.column_config.NumberColumn("Confidence (%)", format="%.1f"),
        "lift": st.column_config.NumberColumn("Lift", format="%.2f")})
    st.page_link("pages/3_Association_Rules.py", label="Open the full Association Rules page", icon="🔗")
    st.divider()
    pred = ui.get_predictions()
    test = pred[pred["data_split"] == "test"]
    hi = test[test["risk_band"] == "High"]
    st.markdown("**Return risk (Return Classification, held-out test split)**")
    a, b, c = st.columns(3)
    a.metric("High-risk lines", f"{len(hi):,}", f"{len(hi) / len(test):.0%} of test lines", delta_color="off")
    b.metric("Actual return rate in High band", ui.pct(hi["actual_is_returned"].mean()))
    c.metric("Actual return rate in Low band", ui.pct(test.loc[test["risk_band"] == "Low", "actual_is_returned"].mean()))
    st.page_link("pages/5_Return_Prediction.py", label="Open the full Return Prediction page", icon="🎯")

st.divider()
ui.download_csv(core.summarize(cur, ["category", "sub_category"]), "Download category/sub-category KPIs (CSV)",
                "category_kpis.csv", "dl_sophie")
