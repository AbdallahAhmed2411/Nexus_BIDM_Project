# NEXUS TEAM - ASOS Retail Analytics dashboard

Run the app (the Home page is the entry point):

    pip install -r requirements.txt
    streamlit run Home.py

Structure: `Home.py` (home page with the module cards and KPI strip), `pages/` (five analytics modules),
`bidm_core.py` (KPI and data logic), `bidm_ui.py` (shared look, filters, helpers), `data/` (CSV files),
`assets/` (logo), `tests/` (checks).

Tests:  `python tests/run_checks.py`  and  `python tests/smoke_pages_stubbed.py`
