"""Return Prediction (classification) results - answers BQ10 for both stakeholders."""
import numpy as np
import plotly.graph_objects as go
import streamlit as st

import bidm_core as core
import bidm_ui as ui

ui.setup_page("Return Prediction", "🎯")

# ---- colours and text styles for this page ----------------------------------------
TEXT_WHITE = "#FFFFFF"
TITLE_BLUE = "#3B82F6"
GRID_BLUE = "rgba(148,163,184,0.18)"
KEPT_COLOR = "#2DD4BF"       # teal
RETURNED_COLOR = "#F472B6"   # pink
MODEL_COLOR = "#FB923C"      # orange
RANDOM_COLOR = "#94A3B8"     # grey
PRED_COLOR = "#3B82F6"       # blue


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


ui.static_page_note()
orders = ui.get_orders()
pred_all = ui.get_predictions()

st.title("Return Prediction: which order lines will come back?")
ui.bq("BQ10")
st.caption("Group 2 output: return_predictions.csv. Each Delivered/Returned order line has a return probability. "
           "'test' = held-out lines; 'train_oof' = out-of-fold predictions for training lines (not leaked). "
           "Cancelled lines are not scored.")

split = st.radio("Lines to evaluate", ["Held-out test split (recommended)", "All scored lines"], horizontal=True, key="rp_split")
pred = pred_all[pred_all["data_split"] == "test"] if split.startswith("Held-out") else pred_all

# ---- decision threshold (interactive precision / recall trade-off) ---------------------------
file_thr = float(pred_all.loc[pred_all["predicted_label"] == 1, "return_probability"].min())
thr = st.slider("Decision threshold: flag a line as 'will be returned' when probability is at least",
                0.10, 0.60, float(round(file_thr, 2)), 0.01, key="rp_thr",
                help=f"The delivered file uses a threshold of about {file_thr:.2f}.")
scored = pred.assign(predicted_label=(pred["return_probability"] >= thr).astype(int))
m = core.classification_metrics(scored)

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("ROC-AUC", f"{m['auc']:.3f}", help="Ranking quality: 0.5 = random, 1.0 = perfect. Independent of the threshold.")
c2.metric("Precision", ui.pct(m["precision"]), help="Of lines flagged, the share that really were returned.")
c3.metric("Recall", ui.pct(m["recall"]), help="Of real returns, the share we flagged.")
c4.metric("Accuracy", ui.pct(m["accuracy"]))
c5.metric("Flagged / actual return rate", f"{m['flagged_share']:.0%} / {m['base_rate']:.0%}",
          help="Share of lines flagged vs the real return rate in this sample.")
if m["auc"] < 0.75:
    ui.insight(f"The model ranks risk usefully but not strongly (AUC {m['auc']:.2f}). Use it to prioritise attention "
               "(for example size guidance, quality checks, review of high-risk lines) rather than to block orders automatically.", "warn")

left, right = st.columns(2)

# ---- confusion matrix: heatmap with white numbers ----
cm = np.array([[m["tn"], m["fp"]], [m["fn"], m["tp"]]])
fig = go.Figure(go.Heatmap(
    z=cm, x=["Predicted: kept", "Predicted: returned"], y=["Actual: kept", "Actual: returned"],
    colorscale=[[0, "#1E3A8A"], [0.5, "#F472B6"], [1, "#FB923C"]], showscale=False,
    text=[[f"{int(v):,}" for v in row] for row in cm], texttemplate="%{text}",
    textfont=dict(color=TEXT_WHITE, size=16),
    hovertemplate="%{y} / %{x}<br>%{z:,} lines<extra></extra>"))
fig.update_yaxes(autorange="reversed")
fig.update_layout(
    title=dict(text="Confusion matrix at this threshold", x=0, xanchor="left", font=dict(color=TITLE_BLUE, size=20)),
    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", font=dict(color=TEXT_WHITE),
    xaxis=dict(tickfont=dict(color=TEXT_WHITE, size=12)), yaxis=dict(tickfont=dict(color=TEXT_WHITE, size=12)),
    margin=dict(l=10, r=10, t=60, b=10))
with left:
    st.plotly_chart(fig, use_container_width=True, key="rp_cm")

# ---- calibration: predicted vs actual by risk band ----
bands = core.risk_band_table(pred)
bands["risk_band"] = bands["risk_band"].astype(str)
order = ["Low", "Medium", "High"]
bsorted = bands.set_index("risk_band").reindex(order).reset_index()
fig = go.Figure()
fig.add_trace(go.Bar(x=bsorted["risk_band"], y=bsorted["avg_predicted"], name="Average predicted probability",
                     marker=dict(color=PRED_COLOR, line=dict(width=0)),
                     text=bsorted["avg_predicted"].map(lambda v: f"{v:.0%}"), textposition="outside",
                     cliponaxis=False, textfont=dict(color=TEXT_WHITE, size=13)))
fig.add_trace(go.Bar(x=bsorted["risk_band"], y=bsorted["actual_return_rate"], name="Actual return rate",
                     marker=dict(color=MODEL_COLOR, line=dict(width=0)),
                     text=bsorted["actual_return_rate"].map(lambda v: f"{v:.0%}"), textposition="outside",
                     cliponaxis=False, textfont=dict(color=TEXT_WHITE, size=13)))
style(fig, "Calibration: predicted vs actual by risk band", xtitle="Risk band", ytitle="Rate")
fig.update_yaxes(tickformat=".0%", rangemode="tozero")
fig.update_layout(barmode="group", bargap=0.35)
with right:
    st.plotly_chart(fig, use_container_width=True, key="rp_bands")

hi = bands[bands["risk_band"] == "High"].iloc[0]
lo = bands[bands["risk_band"] == "Low"].iloc[0]
ui.insight(f"High-risk lines return {ui.pct(hi['actual_return_rate'])} of the time versus {ui.pct(lo['actual_return_rate'])} "
           f"for Low-risk lines ({hi['actual_return_rate'] / lo['actual_return_rate']:.1f}x). "
           f"The High band holds {ui.money(hi['returned_value'])} of returned value in this sample.", "good")

# ---- gains + distribution -------------------------------------------------------------------------
g1, g2 = st.columns(2)
gains = core.gains_table(pred)

fig = go.Figure()
fig.add_trace(go.Scatter(x=[0] + list(gains["cum_lines_share"]), y=[0] + list(gains["cum_returns_share"]),
                         mode="lines+markers", name="Model",
                         line=dict(color=MODEL_COLOR, width=3),
                         marker=dict(size=8, color=MODEL_COLOR, line=dict(color="#FFFFFF", width=1.2))))
fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Random",
                         line=dict(color=RANDOM_COLOR, dash="dash")))
style(fig, "Cumulative gains", xtitle="Share of lines reviewed (highest risk first)",
      ytitle="Share of real returns caught")
fig.update_xaxes(tickformat=".0%")
fig.update_yaxes(tickformat=".0%")
with g1:
    st.plotly_chart(fig, use_container_width=True, key="rp_gains")

top30 = gains[gains["decile"] == 3].iloc[0]
hist = pred.assign(actual=pred["actual_is_returned"].map({0: "Kept", 1: "Returned"}))
fig = go.Figure()
for label, color in [("Kept", KEPT_COLOR), ("Returned", RETURNED_COLOR)]:
    d = hist[hist["actual"] == label]
    fig.add_trace(go.Histogram(x=d["return_probability"], name=label, nbinsx=40, opacity=0.7,
                               marker=dict(color=color, line=dict(width=0))))
style(fig, "Predicted probability by actual outcome",
      xtitle="Predicted return probability", ytitle="Lines")
fig.update_layout(barmode="overlay")
fig.add_vline(x=thr, line_dash="dash", line_color=PRED_COLOR,
              annotation_text="threshold", annotation_font_color=TEXT_WHITE)
with g2:
    st.plotly_chart(fig, use_container_width=True, key="rp_hist")

ui.insight(f"Reviewing the riskiest 30% of lines catches {top30['cum_returns_share']:.0%} of real returns "
           f"(lift {top30['lift']:.1f}x over random).")

# ---- observed drivers (from data, not model internals) ---------------------------------------------------
st.subheader("What goes with returns? (observed return rate on scored lines)")
st.caption("This is the observed pattern in the data. For the model's own feature importance see Group 2's "
           "Model_Evaluation_Report.")
joined = core.predictions_with_orders(pred, orders)
dim = st.selectbox("Break down by", ["category", "sub_category", "discount_band", "payment_method", "device",
                                      "customer_country", "age_group"], key="rp_dim")
drv = joined.groupby(dim, observed=True).agg(lines=("order_id", "size"), actual=("actual_is_returned", "mean"),
                                             predicted=("return_probability", "mean")).reset_index()
drv = drv[drv["lines"] >= 30].sort_values("actual")
drv[dim] = drv[dim].astype(str)
fig = go.Figure()
fig.add_trace(go.Bar(y=drv[dim], x=drv["actual"], orientation="h", name="Actual return rate",
                     marker=dict(color=MODEL_COLOR, line=dict(width=0)),
                     text=drv["actual"].map(lambda v: f"{v:.1%}"), textposition="outside", cliponaxis=False,
                     textfont=dict(color=TEXT_WHITE, size=12)))
fig.add_trace(go.Scatter(y=drv[dim], x=drv["predicted"], mode="markers", name="Model's average prediction",
                         marker=dict(color=PRED_COLOR, size=11, symbol="diamond",
                                     line=dict(color="#FFFFFF", width=1))))
style(fig, f"Actual vs predicted return rate by {dim.replace('_', ' ')}", xtitle="Return rate")
fig.update_xaxes(tickformat=".0%", rangemode="tozero")
st.plotly_chart(fig, use_container_width=True, key="rp_drv")

# ---- action list ----------------------------------------------------------------------------------------
st.subheader("Highest-risk lines")
f1, f2, f3 = st.columns(3)
cats = f1.multiselect("Category", sorted(joined["category"].unique()), key="rp_cat", placeholder="All categories")
bsel = f2.multiselect("Risk band", ["High", "Medium", "Low"], default=["High"], key="rp_band")
min_val = f3.number_input("Minimum line value (£)", 0.0, 500.0, 0.0, 5.0, key="rp_minval")
lst = joined[joined["risk_band"].isin(bsel) & (joined["net_amount"] >= min_val)]
if cats:
    lst = lst[lst["category"].isin(cats)]
if lst.empty:
    st.warning("No lines match these filters.")
else:
    lst = lst.sort_values("return_probability", ascending=False)
    expected = (lst["return_probability"] * lst["net_amount"]).sum()
    st.markdown(f"**{len(lst):,} lines** | expected returned value if all were shipped: **{ui.money(expected)}** "
                f"(sum of probability x line value)")
    show_cols = ["order_id", "order_date", "product_name", "category", "net_amount", "return_probability", "risk_band",
                 "actual_is_returned", "data_split"]
    ui.table(ui.pct100(lst[show_cols].head(300), "return_probability"), column_config={
        "order_id": "Order", "order_date": "Date", "product_name": "Product", "category": "Category",
        "net_amount": st.column_config.NumberColumn("Line value (£)", format="£%.2f"),
        "return_probability": st.column_config.ProgressColumn("Return probability (%)", format="%.0f", min_value=0, max_value=100),
        "risk_band": "Risk", "actual_is_returned": "Actually returned (1=yes)", "data_split": "Split"})
    st.caption("Showing the top 300 rows; the download contains all matching lines.")
    ui.download_csv(lst[show_cols], "Download matching lines (CSV)", "high_risk_lines.csv", "dl_risk")