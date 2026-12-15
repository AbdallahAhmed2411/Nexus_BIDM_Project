"""NEXUS TEAM - ASOS Retail Analytics: Home page (entry point). Run:  streamlit run Home.py"""
import base64
from pathlib import Path

import streamlit as st

import bidm_core as core
import bidm_ui as ui

ui.setup_page("Home", "🏠")

HERO_IMG = Path(__file__).parent / "assets" / "Home_ASOS.jpeg"
MODULE_IMG_DIR = Path(__file__).parent / "assets" / "modules"


@st.cache_resource(show_spinner=False)
def module_image_uri(name: str) -> str:
    """Module banner (800x533 jpg) as a data URI, cached; empty string if the file is missing."""
    f = MODULE_IMG_DIR / name
    return "data:image/jpeg;base64," + base64.b64encode(f.read_bytes()).decode() if f.exists() else ""


@st.cache_resource(show_spinner=False)
def hero_image_b64() -> str:
    """Hero banner as base64 (Streamlit cannot serve local files to CSS). Cached so it is read once, not on every rerun."""
    return base64.b64encode(HERO_IMG.read_bytes()).decode() if HERO_IMG.exists() else ""

# ---- page-only styling (dark hero, glowing module cards, KPI strip) --------------------
st.markdown("""
<style>
  .block-container {padding-top: 1.2rem; max-width: 1200px;}
  .nx-top {display:flex; align-items:center; justify-content:space-between; padding:14px 22px; border-radius:16px;
           background:linear-gradient(90deg,#0B1330,#0E1A3D); border:1px solid rgba(59,130,246,0.25); margin-bottom:18px;}
  .nx-brand {font-size:1.25rem; font-weight:700; color:#FFFFFF;}
  .nx-brand span {color:#3B82F6;}
  .nx-pill {padding:6px 16px; border-radius:999px; background:#1D4ED8; color:#FFFFFF; font-weight:600; font-size:0.9rem;}
  .nx-status {color:#94A3B8; font-size:0.85rem;}
  .nx-dot {color:#22C55E;}
  .nx-hero {position:relative; overflow:hidden; border-radius:24px; padding:0; text-align:center;
            width:100%; aspect-ratio:21/9; min-height:200px;
            background: radial-gradient(circle at 20% 20%, rgba(59,130,246,0.35), transparent 45%),
                        radial-gradient(circle at 80% 70%, rgba(168,85,247,0.35), transparent 45%),
                        linear-gradient(135deg,#070B1A,#0B1A3A 60%,#1B1046);
            border:1px solid rgba(59,130,246,0.3); box-shadow:0 20px 60px rgba(0,0,0,0.5);}
  .nx-hero h1 {color:#FFFFFF; -webkit-text-fill-color:#FFFFFF; background:none; font-size:3rem; font-weight:800; margin:0; padding:0;}
  .nx-hero p {color:#CBD5E1; font-size:1.2rem; margin:10px 0 22px;}
  .nx-live {display:inline-block; padding:10px 22px; border-radius:999px;
            background:linear-gradient(90deg,#3B82F6,#8B5CF6); color:#FFFFFF; font-weight:600;}
  .nx-title {text-align:center; margin:34px 0 6px; color:#FFFFFF; font-size:2rem; font-weight:800;}
  .nx-title span {color:#3B82F6;}
  .nx-sub {text-align:center; color:#94A3B8; margin-bottom:22px;}
  .nx-card {border-radius:22px; padding:0; overflow:hidden; margin-bottom:6px;
            background:linear-gradient(160deg,#0E1A3D,#0B1330); border:1px solid rgba(59,130,246,0.35);
            box-shadow:0 0 28px rgba(59,130,246,0.18);}
  .nx-banner {position:relative; width:100%; aspect-ratio:16/10; overflow:hidden; display:flex; align-items:center;
              justify-content:center; font-size:3.4rem; background:linear-gradient(135deg,#1D4ED8,#7C3AED);}
  .nx-banner img {width:100%; height:100%; object-fit:cover; object-position:center 40%; display:block; margin:0; border-radius:0;}
  .nx-banner::after {content:""; position:absolute; left:0; right:0; bottom:0; height:38%; pointer-events:none;
                     background:linear-gradient(180deg, rgba(11,19,48,0), #0B1330 96%);}
  .nx-body {padding:2px 22px 18px;}
  .nx-card h3 {color:#FFFFFF; font-size:1.2rem; margin:0 0 6px; padding:0;}
  .nx-card p {color:#94A3B8; font-size:0.95rem; margin:0; min-height:2.9em;}
  .stButton > button {width:100%; border-radius:14px; border:1px solid rgba(59,130,246,0.5);
                      background:rgba(29,78,216,0.15); color:#FFFFFF; font-weight:600;}
  .stButton > button:hover {border-color:#3B82F6; background:rgba(29,78,216,0.35); color:#FFFFFF;}
  .nx-kpis {display:flex; justify-content:space-around; flex-wrap:wrap; gap:12px; margin-top:34px; padding:18px 22px;
           border-radius:18px; background:#0B1330; border:1px solid rgba(59,130,246,0.25);}
  .nx-kpi {color:#94A3B8; font-size:0.95rem;}
  .nx-kpi {text-align:center;}
  .nx-kpi b {display:block; color:#FFFFFF; font-size:1.15rem; margin:2px 0 0;}
</style>
""", unsafe_allow_html=True)

# ---- hero ---------------------------------------------------------------------------
_hero_b64 = hero_image_b64()
if _hero_b64:   # banner image (1344x756 source, shown 21:9 with object-fit: cover); gradient above is the fallback
    st.markdown(
        "<style>.nx-hero{background-image:url(data:image/jpeg;base64," + _hero_b64 + ");"
        "background-size:cover; background-position:center; background-repeat:no-repeat; background-color:#070B1A;}</style>",
        unsafe_allow_html=True)
st.markdown(
    '<div class="nx-hero" role="img" aria-label="ASOS Online Retail - E-Commerce Analytics and Store Intelligence">'
    '</div>', unsafe_allow_html=True)

# ---- module cards -------------------------------------------------------------------
st.markdown('<div class="nx-title">Explore <span>Analytics</span> Modules</div>', unsafe_allow_html=True)
st.markdown('<div class="nx-sub">Select a module to open its interactive dashboard and detailed reports</div>',
            unsafe_allow_html=True)

MODULES = [
    {"icon": "🧥", "img": "merch.jpg", "title": "Merchandising & Returns", "desc": "Product performance, sales volume & return rates",
     "page": "pages/1_Merchandising_and_Returns.py"},
    {"icon": "🌍", "img": "customer.jpg", "title": "Customer & Market", "desc": "Demographics, regional trends & market basket analysis",
     "page": "pages/2_Customer_and_Market.py"},
    {"icon": "🔗", "img": "assoc.jpg", "title": "Association Rules", "desc": "Product bundling, co-purchases & recommendation insights",
     "page": "pages/3_Association_Rules.py"},
    {"icon": "👥", "img": "rfm.jpg", "title": "RFM Segmentation", "desc": "Customer value, loyalty tiers & behaviour segmentation",
     "page": "pages/4_RFM_Segmentation.py"},
    {"icon": "🎯", "img": "return.jpg", "title": "Return Prediction", "desc": "Machine learning forecasting & return risk prevention",
     "page": "pages/5_Return_Prediction.py"},
]


def banner_html(m: dict) -> str:
    uri = module_image_uri(m["img"]) if m.get("img") else ""
    return f'<img src="{uri}" alt="{m["title"]}">' if uri else m["icon"]    # emoji fallback if the file is missing


def module_card(i: int, m: dict) -> None:
    st.markdown(
        '<div class="nx-card">'
        f'<div class="nx-banner">{banner_html(m)}</div>'
        '<div class="nx-body">'
        f'<h3>{m["title"]}</h3>'
        f'<p>{m["desc"]}</p>'
        '</div></div>', unsafe_allow_html=True)
    if st.button("Open module  →", key=f"open_module_{i}", use_container_width=True):
        st.switch_page(m["page"])


row1 = st.columns(3, gap="medium")
for i, m in enumerate(MODULES[:3]):
    with row1[i]:
        module_card(i, m)

st.write("")
row2 = st.columns([1, 3, 3, 1], gap="medium")
for i, m in enumerate(MODULES[3:], start=3):
    with row2[i - 2]:
        module_card(i, m)

# ---- KPI strip (all-time, from the bundled data) --------------------------------------
orders = ui.get_orders()
k = core.compute_kpis(orders)
st.markdown(
    '<div class="nx-kpis">'
    f'<div class="nx-kpi">All-Time Net Revenue<b>{ui.money(k["net_revenue"])}</b></div>'
    f'<div class="nx-kpi">Orders<b>{k["orders"]:,}</b></div>'
    f'<div class="nx-kpi">AOV<b>{ui.money(k["aov"], 2)}</b></div>'
    f'<div class="nx-kpi">Return Rate<b>{ui.pct(k["return_rate"])}</b></div>'
    '</div>', unsafe_allow_html=True)
