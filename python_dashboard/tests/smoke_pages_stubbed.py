"""Stubbed smoke test: executes Overview.py and every page end-to-end with FAKE streamlit/plotly modules.

What it proves : every page's Python/pandas logic runs on the real data under many filter scenarios
                 (no NameError, KeyError, empty-slice crash, bad groupby, unpack errors), and that the sidebar
                 selections survive navigation through pages that do not draw the filters.
What it does NOT prove: that charts render correctly or that real Streamlit/Plotly accept every argument.
                 Do that with the manual checklist in the test report (streamlit run Overview.py).

Run:  python tests/smoke_pages_stubbed.py
"""
import runpy
import sys
import types
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CALLS = {"plotly_chart": 0, "metric": 0, "warning": 0, "dataframe": 0}
TOUCHED = set()          # widget keys drawn during the current run (mimics Streamlit's widget clean-up)
CAPTIONS = []
FIGS = []              # every fake figure created during the current run


class StopPage(Exception):
    pass


class Ctx:
    """Context manager + widget host (st.columns / st.tabs / st.sidebar objects)."""
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def __getattr__(self, name): return getattr(fake_st, name)


def _val(kw, default):
    """Widget value = session_state[key] when present (like Streamlit), else the default."""
    key = kw.get("key")
    if key is None:
        return default
    TOUCHED.add(key)
    if key not in fake_st.session_state:
        fake_st.session_state[key] = default
    return fake_st.session_state[key]


fake_st = types.ModuleType("streamlit")
fake_st.session_state = {}
fake_st.secrets = {}
fake_st.sidebar = Ctx()
fake_st.column_config = MagicMock()
fake_st.cache_data = lambda *a, **k: (a[0] if a and callable(a[0]) else (lambda f: f))
fake_st.cache_resource = fake_st.cache_data
for n in ["set_page_config", "markdown", "title", "subheader", "header", "divider", "write", "info", "error", "success", "page_link", "text", "logo"]:
    setattr(fake_st, n, lambda *a, **k: None)
fake_st.caption = lambda *a, **k: CAPTIONS.append(a[0] if a else "")


def _count(name):
    def f(*a, **k): CALLS[name] += 1
    return f


fake_st.plotly_chart, fake_st.metric, fake_st.dataframe = _count("plotly_chart"), _count("metric"), _count("dataframe")
fake_st.warning = lambda *a, **k: (_count("warning")(), CAPTIONS.append("WARNING: " + str(a[0])))
fake_st.download_button = lambda label, data, **k: (_ for _ in ()).throw(AssertionError("empty download")) if not len(data) else None
fake_st.button = lambda *a, **k: False
fake_st.stop = lambda: (_ for _ in ()).throw(StopPage())
fake_st.columns = lambda spec, **k: [Ctx() for _ in range(spec if isinstance(spec, int) else len(spec))]
fake_st.tabs = lambda labels: [Ctx() for _ in labels]
fake_st.expander = lambda *a, **k: Ctx()
fake_st.date_input = lambda label, value=None, **k: _val(k, value)
fake_st.multiselect = lambda label, options=(), default=None, **k: _val(k, list(default or []))
fake_st.selectbox = lambda label, options=(), index=0, **k: _val(k, options[index])
fake_st.radio = lambda label, options=(), **k: _val(k, options[0])
fake_st.slider = lambda label, min_value=None, max_value=None, value=None, step=None, **k: _val(k, value if value is not None else min_value)
fake_st.number_input = lambda label, min_value=None, max_value=None, value=None, step=None, **k: _val(k, value)

class _AnyAttrModule(types.ModuleType):
    """Any px.<chart> / go.<Trace> the pages use returns a MagicMock figure/trace (no hard-coded name list)."""
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        def make(*a, **k):
            fig = MagicMock()
            FIGS.append(fig)
            return fig
        return make


fake_px = _AnyAttrModule("plotly.express")
fake_go = _AnyAttrModule("plotly.graph_objects")
fake_sub = types.ModuleType("plotly.subplots")
fake_sub.make_subplots = lambda *a, **k: (FIGS.append(MagicMock()) or FIGS[-1])
fake_plotly = types.ModuleType("plotly")
sys.modules.update({"streamlit": fake_st, "plotly": fake_plotly, "plotly.express": fake_px,
                    "plotly.graph_objects": fake_go, "plotly.subplots": fake_sub})
fake_plotly.express, fake_plotly.graph_objects, fake_plotly.subplots = fake_px, fake_go, fake_sub

SCRIPTS = ["Home.py", "pages/1_Merchandising_and_Returns.py", "pages/2_Customer_and_Market.py",
           "pages/3_Association_Rules.py", "pages/4_RFM_Segmentation.py", "pages/5_Return_Prediction.py"]
FILTER_PAGES = SCRIPTS[1:3]      # only pages 1-2 draw the order filters (3-5 are static)


def bad_axis_ranges():
    """Axis ranges containing NaN/inf (what an empty or tiny slice produces) render as a blank or broken chart."""
    import math
    found = []
    for fig in FIGS:
        for name, _a, kw in fig.mock_calls:
            rng = kw.get("range")
            if isinstance(rng, (list, tuple)) and any(isinstance(v, float) and (math.isnan(v) or math.isinf(v)) for v in rng):
                found.append(f"{name}(range={list(rng)})")
    return found


def run(script, session=None, cleanup=False):
    """Run one script. session=None -> fresh session. cleanup=True mimics Streamlit dropping un-drawn widget keys."""
    for mod in [m for m in sys.modules if m in ("bidm_ui", "bidm_core")]:
        del sys.modules[mod]
    if session is not None:
        fake_st.session_state = session
    TOUCHED.clear(); CAPTIONS.clear(); FIGS.clear()
    try:
        runpy.run_path(str(ROOT / script), run_name="__main__")
        status = "ok"
    except StopPage:
        status = "stopped by st.stop() (handled)"
    except Exception as exc:  # noqa: BLE001
        status = f"ERROR {type(exc).__name__}: {exc}"
    if cleanup:
        for k in list(fake_st.session_state):
            if not k.startswith("_") and k not in TOUCHED and k not in ("data_source",):
                del fake_st.session_state[k]
    return status


SCENARIOS = {
    "default (latest year, YoY)": {},
    "All time (no prior year)": {"f_period": "All time"},
    "Year 2024 (no prior year)": {"f_period": "Year 2024"},
    "Last 12 months": {"f_period": "Last 12 months"},
    "Last 90 days": {"f_period": "Last 90 days"},
    "Custom range": {"f_period": "Custom range", "f_date": (date(2025, 3, 1), date(2025, 5, 31))},
    "Custom range, only start picked (mid-selection)": {"f_period": "Custom range", "f_date": (date(2025, 3, 1),)},
    "UK + Mobile App": {"f_country": ["United Kingdom"], "f_device": ["Mobile App"]},
    "tiny slice: Netherlands + Beauty, 2024": {"f_period": "Year 2024", "f_country": ["Netherlands"], "f_category": ["Beauty"]},
    "empty slice (must warn and stop)": {"f_period": "Custom range", "f_date": (date(2024, 1, 1), date(2024, 1, 2)),
                                          "f_country": ["Netherlands"], "f_category": ["Beauty"], "f_payment": ["Klarna"]},
    "stale saved values (unknown country, unknown period)": {"f_period": "Year 1999", "f_country": ["Atlantis", "Spain"]},
    "Klarna only, 2024": {"f_period": "Year 2024", "f_payment": ["Klarna"]},
    "rules incl. weak, all scored lines, age breakdown": {"ar_strength": ["Strong", "Moderate", "Weak / chance-level"],
                                                        "rp_split": "All scored lines", "rp_dim": "age_group", "rp_thr": 0.35},
}

failures = 0
for scen, ov in SCENARIOS.items():
    print(f"\n== Scenario: {scen}")
    for script in SCRIPTS:
        before = dict(CALLS)
        status = run(script, session=dict(ov))
        bad = status.startswith("ERROR")
        if scen.startswith("empty slice") and script in FILTER_PAGES and "stopped" not in status:
            status += "  <- expected a handled stop"; bad = True
        if scen.startswith("empty slice") and script in FILTER_PAGES and not any("Clearing" in c for c in CAPTIONS):
            status += "  <- expected a 'Clearing ...' hint"; bad = True
        nan_rng = bad_axis_ranges()
        if nan_rng:
            status += f"  <- NaN/inf axis range: {sorted(set(nan_rng))[:2]}"; bad = True
        failures += bad
        print(f"  {script:<42} {status}  charts+{CALLS['plotly_chart'] - before['plotly_chart']}")

# ---- navigation: selections must survive pages that do not draw the filters ----------------
print("\n== Navigation persistence (page 1 -> Association Rules -> RFM -> Return Prediction -> page 2)")
session = {"f_period": "Year 2024", "f_country": ["Germany", "France"], "f_payment": ["Klarna"]}
trail = [SCRIPTS[1], SCRIPTS[3], SCRIPTS[4], SCRIPTS[5], SCRIPTS[2]]
for script in trail:
    status = run(script, session=session, cleanup=True)
    print(f"  {script:<42} {status}")
    failures += status.startswith("ERROR")
ok = (session.get("f_period") == "Year 2024" and session.get("f_country") == ["Germany", "France"]
      and session.get("f_payment") == ["Klarna"])
print("  filters still applied on the last page:", "YES" if ok else "NO  <- BUG")
failures += (not ok)

# ---- navigation from a FRESH session: the period must stay on "All time" on every page --------
print("\n== Fresh session: Period must stay 'All time' while navigating")
session = {}
trail = [SCRIPTS[0], SCRIPTS[1], SCRIPTS[3], SCRIPTS[4], SCRIPTS[1], SCRIPTS[5], SCRIPTS[2], SCRIPTS[0], SCRIPTS[2]]
for script in trail:
    status = run(script, session=session, cleanup=True)
    p = session.get("f_period")
    bad = status.startswith("ERROR") or (script in SCRIPTS[1:3] and p != "All time")
    print(f"  {script:<42} {status}  f_period={p!r}{'  <- BUG' if bad else ''}")
    failures += bad

print(f"\nTotals: {CALLS}")
print("RESULT:", "ALL SCRIPTS RAN" if failures == 0 else f"{failures} FAILURE(S)")
sys.exit(1 if failures else 0)
