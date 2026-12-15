"""Dashboard 2 - Marcus Hale, Head of Customer & Marketing (BQ6-BQ9, BQ10 summary)."""
import plotly.express as px
import streamlit as st
import plotly.graph_objects as go
import bidm_core as core
import bidm_ui as ui
import pandas as pd
ui.setup_page("Customer & Market", "🌍")

orders = ui.get_orders()
scope = ui.sidebar_filters(orders)
cur = scope.cur

st.title("Customer & Market")
st.caption("For Marcus Hale, Head of Customer & Marketing  |  "
           f"{scope.start:%d %b %Y} to {scope.end:%d %b %Y}  |  {scope.filtered_label}")

k = ui.kpi_row(scope, ["net_revenue", "orders", "aov", "active_customers", "repeat_customer_rate",
                       "revenue_per_customer", "cancellation_rate"])

tab_geo, tab_chan, tab_seg, tab_ret = st.tabs(
    ["Countries", "Devices & payments", "Customer segments", "Repeat purchase"])

# ============================ BQ6 ==============================================
with tab_geo:
    ui.bq("BQ6")
    st.markdown("**Which countries bring the most revenue, and does order value differ between them?**")
    TEXT_LIGHT = "#E6F1FB"
    GRID_BLUE = "rgba(148,163,184,0.18)"
    TITLE_BLUE = "#3B82F6"
    PALETTE = ["#3B82F6", "#22D3EE", "#F472B6", "#2DD4BF", "#A78BFA", "#FBBF24", "#FB923C", "#60A5FA"]

    c = core.summarize(cur, "customer_country").sort_values("net_revenue", ascending=False)
    c["share"] = c["net_revenue"] / c["net_revenue"].sum()
    countries = sorted(c["customer_country"].unique())
    COUNTRY_COLORS = {n: PALETTE[i % len(PALETTE)] for i, n in enumerate(countries)}
    left, right = st.columns(2)

    # ---- net revenue by country ----
    rev = c.sort_values("net_revenue")
    fig = go.Figure(go.Bar(
        x=rev["net_revenue"], y=rev["customer_country"], orientation="h",
        marker=dict(color=[COUNTRY_COLORS[n] for n in rev["customer_country"]], line=dict(width=0)),
        text=rev["share"].map(lambda v: f"{v:.0%}"), textposition="outside", cliponaxis=False,
        textfont=dict(color=TEXT_LIGHT, size=13),
        hovertemplate="%{y}<br>£%{x:,.0f}<extra></extra>"))
    fig.update_xaxes(range=[0, float(rev["net_revenue"].max()) * 1.2], tickprefix="£", tickformat="~s",
                     gridcolor=GRID_BLUE, zeroline=False, title_text="Net revenue (£)",
                     title_font=dict(color=TEXT_LIGHT), tickfont=dict(color=TEXT_LIGHT, size=12))
    fig.update_yaxes(tickfont=dict(color=TEXT_LIGHT, size=13), title_text="")
    fig.update_layout(
        title=dict(text="Net revenue by country (label = share)", x=0, xanchor="left",
                   font=dict(color=TITLE_BLUE, size=20)),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", bargap=0.35,
        margin=dict(l=130, r=10, t=60, b=10))
    with left:
        st.plotly_chart(fig, use_container_width=True, key="m_country_rev")

    # ---- average order value by country ----
    avg_aov = k["aov"]
    ao = c.sort_values("aov")
    fig = go.Figure(go.Bar(
        x=ao["aov"], y=ao["customer_country"], orientation="h",
        marker=dict(color=[COUNTRY_COLORS[n] for n in ao["customer_country"]], line=dict(width=0)),
        text=ao["aov"].map(lambda v: f"£{v:,.2f}"), textposition="outside", cliponaxis=False,
        textfont=dict(color=TEXT_LIGHT, size=13),
        hovertemplate="%{y}<br>AOV £%{x:,.2f}<extra></extra>"))
    fig.add_vline(x=avg_aov, line_dash="dash", line_color="#FB923C",
                  annotation_text="overall AOV", annotation_font_color=TEXT_LIGHT)
    fig.update_xaxes(range=[0, max(float(ao["aov"].max()), float(avg_aov)) * 1.25], tickprefix="£",
                     tickformat=",.0f", gridcolor=GRID_BLUE, zeroline=False, title_text="AOV (£)",
                     title_font=dict(color=TEXT_LIGHT), tickfont=dict(color=TEXT_LIGHT, size=12))
    fig.update_yaxes(tickfont=dict(color=TEXT_LIGHT, size=13), title_text="")
    fig.update_layout(
        title=dict(text="Average order value by country", x=0, xanchor="left",
                   font=dict(color=TITLE_BLUE, size=20)),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", bargap=0.35,
        margin=dict(l=10, r=10, t=60, b=10))
    with right:
        st.plotly_chart(fig, use_container_width=True, key="m_country_aov")

    tbl = ui.pct100(c[["customer_country", "net_revenue", "share", "orders", "aov", "return_rate", "active_customers"]],
                    "share", "return_rate")
    ui.table(tbl, column_config={
        "customer_country": "Country",
        "net_revenue": st.column_config.ProgressColumn("Net revenue (£)", format="£%.0f", min_value=0,
                                                        max_value=float(c["net_revenue"].max())),
        "share": st.column_config.NumberColumn("Share (%)", format="%.1f"),
        "orders": "Orders", "aov": st.column_config.NumberColumn("AOV (£)", format="£%.2f"),
        "return_rate": st.column_config.NumberColumn("Return rate (%)", format="%.1f"),
        "active_customers": "Active customers"})
    hi, lo = c.loc[c["aov"].idxmax()], c.loc[c["aov"].idxmin()]
    ui.insight(f"{c.iloc[0]['customer_country']} is the largest market ({c.iloc[0]['share']:.0%} of net revenue). "
               f"AOV ranges from {ui.money(lo['aov'], 2)} ({lo['customer_country']}) to {ui.money(hi['aov'], 2)} ({hi['customer_country']}).")

    with st.expander("Age group and gender"):
        a1, a2 = st.columns(2)
        ag = core.summarize(cur, "age_group")
        ag["age_group"] = ag["age_group"].astype(str)
        ag = ag.set_index("age_group").reindex(core.AGE_GROUP_ORDER).dropna(subset=["net_revenue"]).reset_index()
        with a1:
            ui.show(px.bar(ag, x="age_group", y="net_revenue", text_auto=".3s", color_discrete_sequence=[ui.INK],
                           labels={"age_group": "Age group", "net_revenue": "Net revenue (£)"},
                           title="Net revenue by age group"), key="m_age")
        gd = core.summarize(cur, "customer_gender")
        with a2:
            ui.show(px.bar(gd, x="customer_gender", y="return_rate", text=gd["return_rate"].map(lambda v: f"{v:.1%}"),
                           color_discrete_sequence=[ui.ACCENT], labels={"customer_gender": "Gender", "return_rate": "Return rate"},
                           title="Return rate by gender"), key="m_gender")
# ============================ BQ7 ==============================================
with tab_chan:
    ui.bq("BQ7")
    st.markdown("**Which device and payment method perform best? Do Klarna or the device change returns?**")
    TEXT_LIGHT = "#E6F1FB"
    GRID_BLUE = "rgba(148,163,184,0.18)"
    TITLE_BLUE = "#3B82F6"
    PALETTE = ["#3B82F6", "#22D3EE", "#F472B6", "#2DD4BF", "#A78BFA", "#FBBF24", "#FB923C", "#60A5FA"]
    OVERALL = "#FB923C"

    dev = core.summarize(cur, "device").sort_values("net_revenue", ascending=False)
    pay = core.summarize(cur, "payment_method").sort_values("net_revenue", ascending=False)
    dev_colors = {n: PALETTE[i % len(PALETTE)] for i, n in enumerate(sorted(dev["device"].unique()))}
    pay_colors = {n: PALETTE[i % len(PALETTE)] for i, n in enumerate(sorted(pay["payment_method"].unique()))}

    def styled_bar(x, y, colors, text, title, ytitle, yfmt=None, overall=None, xtitle=""):
        """Bar chart with one colour per bar, white labels, blue title, optional dashed overall line."""
        fig = go.Figure(go.Bar(
            x=x, y=y, marker=dict(color=colors, line=dict(width=0)),
            text=text, textposition="outside", cliponaxis=False,
            textfont=dict(color=TEXT_LIGHT, size=13),
            hovertemplate="%{x}<br>%{y:.2%}<extra></extra>" if yfmt else "%{x}<br>£%{y:,.0f}<extra></extra>"))
        if overall is not None:
            fig.add_hline(y=overall, line_dash="dash", line_color=OVERALL,
                          annotation_text="overall", annotation_position="top left",
                          annotation_font_color=TEXT_LIGHT)
        fig.update_yaxes(title_text=ytitle, title_font=dict(color=TEXT_LIGHT),
                         tickfont=dict(color=TEXT_LIGHT, size=12), gridcolor=GRID_BLUE, zeroline=False,
                         rangemode="tozero", tickformat=yfmt or "~s", tickprefix="" if yfmt else "£")
        fig.update_xaxes(title_text=xtitle, tickfont=dict(color=TEXT_LIGHT, size=13), linecolor=GRID_BLUE)
        fig.update_layout(
            title=dict(text=title, x=0, xanchor="left", font=dict(color=TITLE_BLUE, size=20)),
            plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", bargap=0.4,
            margin=dict(l=10, r=10, t=60, b=10))
        return fig

    d1, d2 = st.columns(2)
    with d1:
        st.plotly_chart(styled_bar(dev["device"], dev["return_rate"],
                                   [dev_colors[n] for n in dev["device"]],
                                   dev["return_rate"].map(lambda v: f"{v:.1%}"),
                                   "Return rate by device", "Return rate", yfmt=".0%",
                                   overall=k["return_rate"]),
                        use_container_width=True, key="m_dev_ret")
    with d2:
        st.plotly_chart(styled_bar(pay["payment_method"], pay["return_rate"],
                                   [pay_colors[n] for n in pay["payment_method"]],
                                   pay["return_rate"].map(lambda v: f"{v:.1%}"),
                                   "Return rate by payment method", "Return rate", yfmt=".0%",
                                   overall=k["return_rate"]),
                        use_container_width=True, key="m_pay_ret")

    e1, e2 = st.columns(2)
    with e1:
        st.plotly_chart(styled_bar(dev["device"], dev["net_revenue"],
                                   [dev_colors[n] for n in dev["device"]],
                                   dev["net_revenue"].map(lambda v: f"£{v / 1000:,.1f}k"),
                                   "Net revenue by device", "Net revenue (£)"),
                        use_container_width=True, key="m_dev_rev")
    with e2:
        st.plotly_chart(styled_bar(pay["payment_method"], pay["net_revenue"],
                                   [pay_colors[n] for n in pay["payment_method"]],
                                   pay["net_revenue"].map(lambda v: f"£{v / 1000:,.1f}k"),
                                   "Net revenue by payment method", "Net revenue (£)"),
                        use_container_width=True, key="m_pay_rev")

    cross = core.summarize(cur, ["device", "payment_method"])
    cross = cross[cross["payment_method"] != "Unknown"]
    heat = cross.pivot(index="device", columns="payment_method", values="return_rate")
    fig = go.Figure(go.Heatmap(
        z=heat.values, x=list(heat.columns), y=list(heat.index),
        colorscale=[[0, "#1E3A8A"], [0.5, "#F472B6"], [1, "#FB923C"]],
        text=[[f"{v:.1%}" if pd.notna(v) else "" for v in row] for row in heat.values],
        texttemplate="%{text}", textfont=dict(color="#FFFFFF", size=14),
        colorbar=dict(title="Return rate", tickformat=".0%", tickfont=dict(color=TEXT_LIGHT),
                      title_font=dict(color=TEXT_LIGHT)),
        hovertemplate="%{y} · %{x}<br>Return rate %{z:.1%}<extra></extra>"))
    fig.update_layout(
        title=dict(text="Return rate: device x payment method", x=0, xanchor="left",
                   font=dict(color=TITLE_BLUE, size=20)),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(tickfont=dict(color=TEXT_LIGHT, size=13)),
        yaxis=dict(tickfont=dict(color=TEXT_LIGHT, size=13)),
        margin=dict(l=10, r=10, t=60, b=10))
    st.plotly_chart(fig, use_container_width=True, key="m_heat")

    kl = cur[cur["payment_method"] == "Klarna"]
    rest = cur[~cur["payment_method"].isin(["Klarna", "Unknown"])]
    if len(kl) and len(rest):
        rk, ro = core.compute_kpis(kl)["return_rate"], core.compute_kpis(rest)["return_rate"]
        ck, co = core.compute_kpis(kl)["cancellation_rate"], core.compute_kpis(rest)["cancellation_rate"]
        ui.insight(f"Klarna orders return {ui.pct(rk)} of resolved lines vs {ui.pct(ro)} for other payment methods "
                   f"({(rk - ro) * 100:+.1f} pp), and cancel {ui.pct(ck)} vs {ui.pct(co)}. "
                   "'Unknown' payment lines are excluded from the comparison.", "warn" if rk > ro else "info")
    else:
        st.caption("Klarna comparison needs both Klarna and non-Klarna lines in the current filters.")
# ============================ BQ8 ==============================================
with tab_seg:
    ui.bq("BQ8")
    st.markdown("**Which customer segments exist and how much revenue does each bring? (K-Means on RFM, from Group 2)**")
    st.caption("Segments are computed once over the full 2024-2025 history (snapshot 2026-01-01), so the date and "
               "dimension filters in the sidebar do not apply to this tab.")
    TEXT_LIGHT = "#E6F1FB"
    GRID_BLUE = "rgba(148,163,184,0.18)"
    TITLE_BLUE = "#3B82F6"
    MEASURE_COLORS = {"Share of customers": "#3B82F6", "Share of revenue": "#FB923C"}

    seg = ui.get_segments()
    ss = core.segment_summary(seg)
    long = ss.melt(id_vars="segment_name", value_vars=["customer_share", "revenue_share"],
                   var_name="measure", value_name="share")
    long["measure"] = long["measure"].map({"customer_share": "Share of customers", "revenue_share": "Share of revenue"})
    long["segment_name"] = long["segment_name"].astype(str)

    fig = go.Figure()
    for name, colr in MEASURE_COLORS.items():
        d = long[long["measure"] == name]
        fig.add_trace(go.Bar(
            x=d["segment_name"], y=d["share"], name=name,
            marker=dict(color=colr, line=dict(width=0)),
            text=d["share"].map(lambda v: f"{v:.0%}"), textposition="outside", cliponaxis=False,
            textfont=dict(color=TEXT_LIGHT, size=13),
            hovertemplate="%{x}<br>" + name + " %{y:.1%}<extra></extra>"))
    fig.update_yaxes(tickformat=".0%", rangemode="tozero", gridcolor=GRID_BLUE, zeroline=False,
                     title_text="Share", title_font=dict(color=TEXT_LIGHT),
                     tickfont=dict(color=TEXT_LIGHT, size=12))
    fig.update_xaxes(title_text="", tickfont=dict(color=TEXT_LIGHT, size=13), linecolor=GRID_BLUE)
    fig.update_layout(
        barmode="group", bargap=0.35,
        title=dict(text="Customer share vs revenue share by segment", x=0, xanchor="left",
                   font=dict(color=TITLE_BLUE, size=20)),
        legend=dict(orientation="h", x=0, xanchor="left", y=-0.2, yanchor="top",
                    bgcolor="rgba(0,0,0,0)", font=dict(color=TEXT_LIGHT, size=13)),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=60, b=60))
    st.plotly_chart(fig, use_container_width=True, key="m_seg")

    champ = ss[ss["segment_name"] == "Champions"].iloc[0]
    ui.insight(f"Champions are {champ['customer_share']:.0%} of customers but {champ['revenue_share']:.0%} of net revenue "
               f"({ui.money(champ['avg_revenue'])} per customer on average). Protecting this group is the highest-value retention task.", "good")
    st.page_link("pages/4_RFM_Segmentation.py", label="Open the full RFM Segmentation page", icon="👥")
# ============================ BQ9 ==============================================
with tab_ret:
    ui.bq("BQ9")
    st.markdown("**What share of customers buy again, and how do we keep the strongest ones?**")
    TEXT_LIGHT = "#E6F1FB"
    GRID_BLUE = "rgba(148,163,184,0.18)"
    TITLE_BLUE = "#3B82F6"
    PALETTE = ["#3B82F6", "#22D3EE", "#F472B6", "#2DD4BF", "#A78BFA", "#FBBF24", "#FB923C", "#60A5FA"]

    per_cust = cur.groupby("customer_id")["order_id"].nunique().rename("orders").reset_index()
    dist = per_cust["orders"].clip(upper=8).value_counts().sort_index().reset_index()
    dist.columns = ["orders", "customers"]
    dist["bucket"] = dist["orders"].astype(int).astype(str).where(dist["orders"] < 8, "8+")
    bucket_colors = [PALETTE[i % len(PALETTE)] for i in range(len(dist))]

    r1, r2 = st.columns(2)

    # ---- how many orders customers place: bars, one colour per bucket ----
    fig = go.Figure(go.Bar(
        x=dist["bucket"], y=dist["customers"], marker=dict(color=bucket_colors, line=dict(width=0)),
        text=dist["customers"].map(lambda v: f"{v:,}"), textposition="outside", cliponaxis=False,
        textfont=dict(color=TEXT_LIGHT, size=13),
        hovertemplate="%{x} orders<br>%{y:,} customers<extra></extra>"))
    fig.update_xaxes(title_text="Distinct orders per customer", title_font=dict(color=TEXT_LIGHT),
                     tickfont=dict(color=TEXT_LIGHT, size=13), linecolor=GRID_BLUE)
    fig.update_yaxes(title_text="Customers", title_font=dict(color=TEXT_LIGHT), tickformat="~s",
                     rangemode="tozero", gridcolor=GRID_BLUE, zeroline=False,
                     tickfont=dict(color=TEXT_LIGHT, size=12))
    fig.update_layout(
        title=dict(text="How many orders do customers place?", x=0, xanchor="left",
                   font=dict(color=TITLE_BLUE, size=20)),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", bargap=0.35,
        margin=dict(l=10, r=10, t=60, b=10))
    with r1:
        st.plotly_chart(fig, use_container_width=True, key="m_orders_dist")

    # ---- repeat customer rate by country: bars, one colour per country ----
    by_c = (cur.groupby(["customer_country", "customer_id"])["order_id"].nunique() >= 2).groupby("customer_country").mean() \
        .rename("repeat_rate").reset_index().sort_values("repeat_rate")
    countries = sorted(by_c["customer_country"].unique())
    country_colors = {n: PALETTE[i % len(PALETTE)] for i, n in enumerate(countries)}
    fig = go.Figure(go.Bar(
        x=by_c["repeat_rate"], y=by_c["customer_country"], orientation="h",
        marker=dict(color=[country_colors[n] for n in by_c["customer_country"]], line=dict(width=0)),
        text=by_c["repeat_rate"].map(lambda v: f"{v:.0%}"), textposition="outside", cliponaxis=False,
        textfont=dict(color=TEXT_LIGHT, size=13),
        hovertemplate="%{y}<br>Repeat rate %{x:.1%}<extra></extra>"))
    fig.update_xaxes(tickformat=".0%", range=[0, float(by_c["repeat_rate"].max()) * 1.25], rangemode="tozero",
                     gridcolor=GRID_BLUE, zeroline=False, title_text="Repeat customer rate",
                     title_font=dict(color=TEXT_LIGHT), tickfont=dict(color=TEXT_LIGHT, size=12))
    fig.update_yaxes(tickfont=dict(color=TEXT_LIGHT, size=13), title_text="")
    fig.update_layout(
        title=dict(text="Repeat customer rate by country", x=0, xanchor="left",
                   font=dict(color=TITLE_BLUE, size=20)),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", bargap=0.35,
        margin=dict(l=130, r=40, t=60, b=10))
    with r2:
        st.plotly_chart(fig, use_container_width=True, key="m_repeat_country")

    seg = ui.get_segments()
    at_risk = seg[seg["segment_name"] == "At-Risk Regulars"]
    ui.insight(f"{ui.pct(k['repeat_customer_rate'])} of customers in this view placed 2+ orders. "
               f"{len(at_risk):,} 'At-Risk Regulars' (avg {at_risk['R'].mean():.0f} days since last delivered order) are the "
               "best win-back target: they have bought several times before.", "info")
    ui.download_csv(per_cust, "Download orders per customer (CSV)", "orders_per_customer.csv", "dl_marcus")