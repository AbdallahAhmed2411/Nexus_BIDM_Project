"""RFM Segmentation (K-Means) results - answers BQ8 and BQ9 for Marcus Hale."""
import plotly.graph_objects as go
import streamlit as st

import bidm_core as core
import bidm_ui as ui

ui.setup_page("RFM Segmentation", "👥")

ui.static_page_note()
seg = ui.get_segments()
ss = core.segment_summary(seg)

# ---- colours and text styles for this page ----------------------------------------
TEXT_WHITE = "#FFFFFF"
TITLE_BLUE = "#3B82F6"
GRID_BLUE = "rgba(148,163,184,0.18)"
SEG_COLORS = {
    "Champions": "#2DD4BF",               # teal
    "Promising / Recent": "#3B82F6",      # blue
    "At-Risk Regulars": "#FB923C",        # orange
    "Lost / One-Time Buyers": "#F472B6",  # pink
    "No Delivered Orders": "#A78BFA",     # violet
}


def style(fig, title, xtitle="", ytitle=""):
    """Common look: blue title, white text, transparent background, light grid."""
    fig.update_layout(
        title=dict(text=title, x=0, xanchor="left", font=dict(color=TITLE_BLUE, size=20)),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=TEXT_WHITE),
        legend=dict(font=dict(color=TEXT_WHITE, size=13), bgcolor="rgba(0,0,0,0)"),
        margin=dict(l=10, r=10, t=60, b=10))
    fig.update_xaxes(title_text=xtitle, title_font=dict(color=TEXT_WHITE),
                     tickfont=dict(color=TEXT_WHITE, size=12), gridcolor=GRID_BLUE, zeroline=False)
    fig.update_yaxes(title_text=ytitle, title_font=dict(color=TEXT_WHITE),
                     tickfont=dict(color=TEXT_WHITE, size=12), gridcolor=GRID_BLUE, zeroline=False)
    return fig


st.title("RFM Segmentation: who are our customers?")
ui.bq("BQ8", "BQ9")
st.caption("K-Means on Recency / Frequency / Monetary (Group 2 output: customer_segments.csv). "
           "Snapshot date 2026-01-01; R = days since last Delivered order, F = Delivered orders, M = net revenue (£). "
           "Computed over the full 2024-2025 history, so the order filters do not apply on this page.")

# ---- headline cards ---------------------------------------------------------------
total_customers, total_rev = int(ss["customers"].sum()), ss["revenue"].sum()
champ = ss[ss["segment_name"] == "Champions"].iloc[0]
risk = ss[ss["segment_name"] == "At-Risk Regulars"].iloc[0]
k1, k2, k3, k4 = st.columns(4)
k1.metric("Customers segmented", f"{total_customers:,}")
k2.metric("Net revenue covered", ui.money(total_rev))
k3.metric("Champions' revenue share", ui.pct(champ["revenue_share"]), f"{champ['customer_share']:.0%} of customers", delta_color="off")
k4.metric("At-Risk Regulars' revenue share", ui.pct(risk["revenue_share"]), f"{risk['customer_share']:.0%} of customers", delta_color="off")

# ---- segment table -------------------------------------------------------------------
st.subheader("Segment profile")
prof = ss.copy()
prof["segment_name"] = prof["segment_name"].astype(str)
ui.table(ui.pct100(prof[["segment_name", "customers", "customer_share", "revenue", "revenue_share",
                         "avg_revenue", "avg_recency_days", "avg_orders"]], "customer_share", "revenue_share"),
         column_config={
             "segment_name": "Segment", "customers": "Customers",
             "customer_share": st.column_config.NumberColumn("Customer share (%)", format="%.1f"),
             "revenue": st.column_config.NumberColumn("Revenue (£)", format="£%.0f"),
             "revenue_share": st.column_config.ProgressColumn("Revenue share (%)", format="%.1f", min_value=0, max_value=100),
             "avg_revenue": st.column_config.NumberColumn("Avg revenue (£)", format="£%.0f"),
             "avg_recency_days": st.column_config.NumberColumn("Avg days since last order", format="%.0f"),
             "avg_orders": st.column_config.NumberColumn("Avg orders", format="%.1f")})

left, right = st.columns(2)

# ---- revenue by segment: bars, one colour per segment ----
fig = go.Figure(go.Bar(
    x=prof["segment_name"], y=prof["revenue"],
    marker=dict(color=[SEG_COLORS[s] for s in prof["segment_name"]], line=dict(width=0)),
    text=prof["revenue_share"].map(lambda v: f"{v:.0%}"), textposition="outside", cliponaxis=False,
    textfont=dict(color=TEXT_WHITE, size=13),
    hovertemplate="%{x}<br>£%{y:,.0f}<extra></extra>"))
style(fig, "Revenue by segment (label = share)", ytitle="Revenue (£)")
fig.update_yaxes(tickprefix="£", tickformat="~s", rangemode="tozero")
fig.update_layout(showlegend=False, bargap=0.35)
with left:
    st.plotly_chart(fig, use_container_width=True, key="rfm_rev")

# ---- customers by segment: donut, one colour per segment ----
fig = go.Figure(go.Pie(
    labels=prof["segment_name"], values=prof["customers"], hole=0.5, sort=False,
    marker=dict(colors=[SEG_COLORS[s] for s in prof["segment_name"]], line=dict(color="#0B2238", width=2)),
    textinfo="percent", textfont=dict(color=TEXT_WHITE, size=13),
    hovertemplate="%{label}<br>%{value:,} customers (%{percent})<extra></extra>"))
fig.update_layout(
    title=dict(text="Customers by segment", x=0, xanchor="left", font=dict(color=TITLE_BLUE, size=20)),
    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", font=dict(color=TEXT_WHITE),
    legend=dict(font=dict(color=TEXT_WHITE, size=13), bgcolor="rgba(0,0,0,0)"),
    margin=dict(l=10, r=10, t=60, b=10))
with right:
    st.plotly_chart(fig, use_container_width=True, key="rfm_pie")

# ---- explore customers ------------------------------------------------------------------
st.subheader("Explore customers")
pick = st.multiselect("Segments", list(prof["segment_name"]),
                      default=[s for s in prof["segment_name"] if s != "No Delivered Orders"], key="rfm_pick")
sub = seg[seg["segment_name"].isin(pick)]
if sub.empty:
    st.warning("Select at least one segment.")
    st.stop()

# ---- recency vs frequency: one trace per segment, bubble size = monetary value ----
max_m = float(sub["M"].max()) or 1.0
fig = go.Figure()
for s in [x for x in prof["segment_name"] if x in pick]:
    d = sub[sub["segment_name"] == s]
    fig.add_trace(go.Scatter(
        x=d["R"], y=d["F"], mode="markers", name=s,
        marker=dict(size=[5 + 30 * min(max(v, 0), max_m) / max_m for v in d["M"]],
                    color=SEG_COLORS[s], opacity=0.7, line=dict(color="#FFFFFF", width=0.5)),
        customdata=d[["customer_id", "M"]].values,
        hovertemplate="%{customdata[0]}<br>Recency %{x} days<br>Frequency %{y} orders"
                      "<br>Revenue £%{customdata[1]:,.2f}<extra></extra>"))
style(fig, "Recency vs frequency (bubble = monetary value)",
      xtitle="Recency (days since last order)", ytitle="Frequency (orders)")
st.plotly_chart(fig, use_container_width=True, key="rfm_scatter")

# ---- spread of revenue within each segment: box per segment ----
fig = go.Figure()
for s in [x for x in prof["segment_name"] if x in pick]:
    d = sub[(sub["segment_name"] == s) & (sub["M"] > 0)]
    fig.add_trace(go.Box(y=d["M"], name=s, marker=dict(color=SEG_COLORS[s]),
                         line=dict(color=SEG_COLORS[s]), boxmean=True))
style(fig, "Spread of customer revenue within each segment", ytitle="Customer revenue (£)")
fig.update_yaxes(tickprefix="£", tickformat="~s")
fig.update_layout(showlegend=False)
st.plotly_chart(fig, use_container_width=True, key="rfm_box")

# ---- actions ---------------------------------------------------------------------------------
st.subheader("Recommended action per segment")
actions = {
    "Champions": "Protect and reward: early access to sales, loyalty perks, referral incentives. Do not discount them by default.",
    "Promising / Recent": "Nurture: welcome journey and a second-purchase prompt within 30 days; recommend bundles from the Association Rules page.",
    "At-Risk Regulars": "Win back: reminder emails and a time-limited incentive. They bought several times but have been silent for ~8 months.",
    "Lost / One-Time Buyers": "Low-cost reactivation only: broad seasonal campaigns and a limited 'we miss you' offer; cap spend.",
    "No Delivered Orders": "Investigate: these customers only cancelled or returned. Check delivery/fit issues before marketing to them.",
}
for name in prof["segment_name"]:
    row = prof[prof["segment_name"] == name].iloc[0]
    st.markdown(f"**{name}** ({int(row['customers']):,} customers, {row['revenue_share']:.0%} of revenue): {actions[name]}")

ui.download_csv(sub, "Download selected customers (CSV)", "customer_segments_selected.csv", "dl_rfm")