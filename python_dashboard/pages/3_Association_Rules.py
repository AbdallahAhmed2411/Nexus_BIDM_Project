"""Association Rules (Apriori) results - answers BQ5 for Sophie Bennett."""
import math

import plotly.graph_objects as go
import streamlit as st

import bidm_core as core
import bidm_ui as ui

ui.setup_page("Association Rules", "🔗")

ui.static_page_note()
rules = ui.get_rules()

st.title("Association Rules: what is bought together?")
ui.bq("BQ5")

# ---- in-page controls ------------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
min_lift = c1.slider("Minimum lift", 1.0, math.ceil(rules["lift"].max() * 10) / 10, 1.0, 0.1, key="ar_lift")
min_conf = c2.slider("Minimum confidence", 0.0, math.ceil(rules["confidence"].max() * 100) / 100, 0.0, 0.01, key="ar_conf")
strengths = c3.multiselect("Strength", ["Strong", "Moderate", "Weak / chance-level"],
                           default=["Strong", "Moderate"], key="ar_strength")
sizes = c4.multiselect("Items in 'if' side", sorted(rules["n_antecedents"].unique()),
                       default=sorted(rules["n_antecedents"].unique()), key="ar_size")

view = rules[(rules["lift"] >= min_lift) & (rules["confidence"] >= min_conf)
             & rules["strength"].isin(strengths) & rules["n_antecedents"].isin(sizes)]
if view.empty:
    st.warning("No rules match these thresholds. Lower the minimum lift/confidence or add a strength level.")
    st.stop()

a, b, c, d = st.columns(4)
a.metric("Rules shown", f"{len(view)} of {len(rules)}")
b.metric("Best lift", f"{view['lift'].max():.2f}")
c.metric("Highest confidence", ui.pct(view["confidence"].max()))
d.metric("Largest support (baskets)", f"{int(view['support_count'].max()):,}")

with st.expander("How to read these metrics"):
    st.markdown("""
- **Support** - share of all baskets that contain both sides of the rule. Low support means a niche pattern.
- **Confidence** - of the baskets with the 'if' items, the share that also contain the 'then' item.
- **Lift** - confidence divided by how common the 'then' item is anyway. Lift 1 = no relationship; lift 2.5 = 2.5x more likely together than by chance.
- **Strength** - Group 2's label combining lift and statistical significance (p-value). *Weak / chance-level* rules should not be used for decisions.
""")

# ---- charts ----------------------------------------------------------------------
TEXT_WHITE = "#FFFFFF"
GRID_BLUE = "rgba(148,163,184,0.18)"
TITLE_BLUE = "#3B82F6"
STRENGTH_COLORS = {"Strong": "#3B82F6", "Moderate": "#FB923C", "Weak / chance-level": "#F472B6"}
left, right = st.columns(2)

#---- support vs confidence: top 6 bundle candidates, names in a spaced column on the right with thin lines ----
bundle = (view.groupby("pair_key").agg(directions=("rule", "count"), lift=("lift", "max"),
                                         baskets=("support_count", "max")).reset_index())
bundle = bundle[bundle["directions"] >= 2].sort_values("lift", ascending=False).head(6).reset_index(drop=True)

# the point of each bundle = its rule with the highest lift
point_of = {}
for _, b in bundle.iterrows():
    point_of[b["pair_key"]] = view[view["pair_key"] == b["pair_key"]].nlargest(1, "lift").iloc[0]

max_x = float(view["support"].max())
min_x = float(view["support"].min())
LABEL_X = max_x * 1.25            # the column of name boxes, to the right of the bubbles
TOP_Y, STEP = 0.74, 0.1           # vertical spacing between boxes, so they never touch

fig = go.Figure()
for s in [x for x in ["Strong", "Moderate", "Weak / chance-level"] if x in set(view["strength"])]:
    d = view[view["strength"] == s]
    fig.add_trace(go.Scatter(
        x=d["support"], y=d["confidence"], name=s, mode="markers",
        marker=dict(size=[min(max(v * 8, 8), 40) for v in d["lift"]], color=STRENGTH_COLORS[s],
                    opacity=0.9, line=dict(color="#FFFFFF", width=0.8)),
        customdata=d[["rule", "support_count", "lift"]].values,
        hovertemplate="%{customdata[0]}<br>Baskets %{customdata[1]:,}<br>Lift %{customdata[2]:.2f}"
                      "<br>Support %{x:.2%}<br>Confidence %{y:.1%}<extra></extra>"))

for k, b in bundle.iterrows():
    p = point_of[b["pair_key"]]
    y_box = TOP_Y - k * STEP
    # thin line from the bubble to the box
    fig.add_shape(type="line", x0=p["support"], y0=p["confidence"], x1=LABEL_X, y1=y_box,
                  line=dict(color="rgba(255,255,255,0.55)", width=1))
    # name box
    fig.add_annotation(
        x=LABEL_X, y=y_box, xanchor="left", yanchor="middle", showarrow=False,
        text=f"{b['pair_key']}<br><b>Lift {b['lift']:.2f}</b>",
        font=dict(color="#FFFFFF", size=12), bgcolor="rgba(11,34,56,0.9)",
        bordercolor="#60A5FA", borderwidth=1, borderpad=4, align="left")

fig.update_xaxes(title_text="Support", tickmode="linear", tick0=0, dtick=0.02, tickformat=".0%",
                 gridcolor=GRID_BLUE, zeroline=False, range=[0, 0.16],
                 title_font=dict(color=TEXT_WHITE), tickfont=dict(color=TEXT_WHITE, size=12))
fig.update_yaxes(title_text="Confidence", tickformat=".0%", gridcolor=GRID_BLUE, zeroline=False,
                 range=[0, 0.8], title_font=dict(color=TEXT_WHITE), tickfont=dict(color=TEXT_WHITE, size=12))
fig.update_layout(
    title=dict(text="Support vs confidence (bubble = lift)", x=0, xanchor="left",
               font=dict(color=TITLE_BLUE, size=20)),
    legend=dict(orientation="h", x=0, xanchor="left", y=-0.2, yanchor="top",
                bgcolor="rgba(0,0,0,0)", font=dict(color=TEXT_WHITE, size=13)),
    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    height=520, margin=dict(l=10, r=10, t=60, b=60))
with left:
    st.plotly_chart(fig, use_container_width=True, key="ar_scatter")
# ---- top rules by lift: bars coloured by strength ----
top = view.nlargest(12, "lift").sort_values("lift")
fig = go.Figure(go.Bar(
    x=top["lift"], y=top["rule"], orientation="h",
    marker=dict(color=[STRENGTH_COLORS.get(s, "#A78BFA") for s in top["strength"]], line=dict(width=0)),
    text=top["lift"].map(lambda v: f"{v:.2f}"), textposition="outside", cliponaxis=False,
    textfont=dict(color=TEXT_WHITE, size=12),
    customdata=top["strength"],
    hovertemplate="%{y}<br>Lift %{x:.2f}<br>%{customdata}<extra></extra>"))
fig.update_xaxes(title_text="Lift", range=[0, float(top["lift"].max()) * 1.2], gridcolor=GRID_BLUE,
                 zeroline=False, title_font=dict(color=TEXT_WHITE), tickfont=dict(color=TEXT_WHITE, size=12))
fig.update_yaxes(title_text="", tickfont=dict(color=TEXT_WHITE, size=11))
fig.update_layout(
    title=dict(text="Top rules by lift", x=0, xanchor="left", font=dict(color=TITLE_BLUE, size=20)),
    showlegend=False, plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", bargap=0.35,
    margin=dict(l=220, r=40, t=60, b=10))
with right:
    st.plotly_chart(fig, use_container_width=True, key="ar_top")

# ---- bundle candidates: pairs that hold in both directions --------------------------
st.subheader("Bundle candidates")
st.markdown("A pair that appears in **both directions** is a symmetric bundle candidate; "
            "one-directional rules suit a 'customers also bought' prompt on the product page.")
two_way = (view.groupby("pair_key").agg(directions=("rule", "count"), lift=("lift", "max"),
                                          baskets=("support_count", "max"),
                                          best_confidence=("confidence", "max")).reset_index())
two_way = two_way[two_way["directions"] >= 2].sort_values("lift", ascending=False)
if two_way.empty:
    st.caption("No two-way pairs under the current thresholds.")
else:
    ui.table(ui.pct100(two_way.rename(columns={"pair_key": "pair"}), "best_confidence"), column_config={
        "pair": "Pair", "directions": "Directions", "lift": st.column_config.NumberColumn("Lift", format="%.2f"),
        "baskets": "Baskets", "best_confidence": st.column_config.NumberColumn("Best confidence (%)", format="%.1f")})
    best = two_way.iloc[0]
    ui.insight(f"Strongest two-way bundle: {best['pair_key']} - bought together {best['lift']:.1f}x more often than chance "
               f"({int(best['baskets'])} baskets). Test it as a bundle offer or a 'complete the look' module.", "good")

# ---- full table ----------------------------------------------------------------------
st.subheader("All rules")
tbl = ui.pct100(view[["rule", "n_antecedents", "support_count", "support", "confidence", "lift", "p_value", "strength"]],
                "support", "confidence").sort_values("lift", ascending=False)
ui.table(tbl, column_config={
    "rule": "Rule (if → then)", "n_antecedents": "Items in 'if'", "support_count": "Baskets",
    "support": st.column_config.NumberColumn("Support (%)", format="%.2f"),
    "confidence": st.column_config.NumberColumn("Confidence (%)", format="%.1f"),
    "lift": st.column_config.NumberColumn("Lift", format="%.2f"),
    "p_value": st.column_config.NumberColumn("p-value", format="%.3f"), "strength": "Strength"})
ui.download_csv(view.drop(columns=["pair_key"]), "Download filtered rules (CSV)", "association_rules_filtered.csv", "dl_rules")

ui.insight("Caution: support is small (the most frequent pair appears in about 5% of baskets, most rules in 1-3%). "
           "The rules show relative co-purchase strength, not large absolute volumes - size any bundle "
           "offer against the basket counts above.", "warn")
