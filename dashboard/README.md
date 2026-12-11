# Airtel Telecom Analytics — Domain A: Retention

Streamlit + Plotly dashboard for the **Head of Retention** to prioritise retention efforts and understand churn patterns.

## Setup
```
pip install -r dashboard/requirements.txt
```
Place a validated Airtel database at `data/airtel.db` (not committed) or set `AIRTEL_DB=/path/to/db`.
When no valid database is available, the dashboard creates and clearly labels synthetic demo data.
To generate that demo database manually, run `python dashboard/make_demo_db.py`.

## Run
```
streamlit run dashboard/app.py
```

## Filters and selector
- **Connection type** and **Region** (All or one value), in the sidebar; apply to every applicable card and chart.
- **Select Circle** (Detail tab), narrowed by Region.
- The Prepaid vs postpaid charts ignore the Connection type filter, since they compare both types.

## Metric definitions
- **Churn rate** = leavers ÷ subscribers in the filtered scope, full dataset period.
- **Leaver** = `status = 'Churned'` (edit `LEAVER_SQL` to match the validated definition).
- **Tenure groups** = 0-6m, 6-12m, 1-2y, 2+y from `tenure_months`.
- **Open-ticket subscriber** = at least one open ticket (`OPEN_TICKET_SQL`).
- **National reference 23.75%** = supplied reference, not a target.
- Groups under 100 subscribers show counts only, no rate.

## Fixed cards and caveats
- Subscriber base and T4 result ignore filters and are labelled. Fill `T4_RESULT` in `app.py` from the validated analysis (shows "Not supplied" until then).
- Association is not causation; no claim that any offer reduced churn. Recency and roaming are not shown as churn drivers.

## Structure
`dashboard/app.py` (all SQL via `q()`), `dashboard/make_demo_db.py` (synthetic preview data),
and `dashboard/requirements.txt`.
