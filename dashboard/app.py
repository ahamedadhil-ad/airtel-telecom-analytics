"""Airtel Telecom Analytics - Domain A: Retention dashboard (Streamlit + Plotly).

Every displayed metric comes from a SQL query run through q().
No metrics are calculated in Pandas after the results return.

Expected table (edit the SQL constants below if your validated schema differs):
    subscribers(subscriber_id, region, circle, connection_type, tenure_months,
                status, churn_date, open_ticket_count)
"""
import os
import sqlite3
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from make_demo_db import create_demo_db

# ----------------------------------------------------------------- config
ROOT = Path(__file__).resolve().parent.parent
REQUIRED_COLUMNS = {
    "subscriber_id", "region", "circle", "connection_type", "tenure_months",
    "status", "churn_date", "open_ticket_count",
}
AIRTEL_DB_ENV = os.environ.get("AIRTEL_DB")
DB_PATH = Path(AIRTEL_DB_ENV).expanduser() if AIRTEL_DB_ENV else ROOT / "data" / "airtel.db"
USING_DEMO_DATA = False


def _has_subscribers_schema(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        connection = sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True)
        try:
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(subscribers)")
            }
            return REQUIRED_COLUMNS.issubset(columns)
        finally:
            connection.close()
    except sqlite3.Error:
        return False


if not AIRTEL_DB_ENV and not _has_subscribers_schema(DB_PATH):
    DB_PATH = ROOT / "data" / "demo_airtel.db"
    if not _has_subscribers_schema(DB_PATH):
        create_demo_db(DB_PATH)
    USING_DEMO_DATA = True

NATIONAL_REF = 23.75  # supplied national reference (%), not a target
MIN_GROUP = 100       # groups below this show counts only, no rate

# Validated T4 result: fill from your validated analysis. None = not supplied.
T4_RESULT = {"p_value": None, "direction": None, "interpretation": None}

# Validated definitions (edit to match the validated SQL)
LEAVER_SQL = "status = 'Churned'"
OPEN_TICKET_SQL = "open_ticket_count > 0"
TENURE_GROUP_SQL = """CASE WHEN tenure_months < 6 THEN '0-6m'
                           WHEN tenure_months < 12 THEN '6-12m'
                           WHEN tenure_months < 24 THEN '1-2y' ELSE '2+y' END"""

RED, DARK, GREY, LIGHT = "#E40000", "#2B2B2B", "#9A9A9A", "#F4F4F4"

st.set_page_config(page_title="Airtel Retention", layout="wide",
                   initial_sidebar_state="expanded")
st.markdown(f"""
<style>
header[data-testid="stHeader"], footer {{visibility:hidden; height:0;}}
.block-container {{padding:0.4rem 1.2rem 0 1.2rem; max-width:100%;}}
section[data-testid="stSidebar"] {{background:{LIGHT}; border-right:3px solid {RED};}}
section[data-testid="stSidebar"] > div {{padding-top:0.8rem;}}
.hdr {{background:{RED}; color:#fff; padding:6px 14px; border-radius:6px; margin-bottom:4px;}}
.hdr h1 {{font-size:1.25rem; margin:0; padding:0; color:#fff;}}
.hdr p {{font-size:0.8rem; margin:0; opacity:.95;}}
.card {{border:1px solid #ddd; border-left:5px solid {RED}; border-radius:6px;
        padding:6px 12px; height:96px; background:#fff; overflow:hidden;}}
.card .t {{font-size:0.72rem; color:{GREY}; text-transform:uppercase; font-weight:600;}}
.card .v {{font-size:1.45rem; font-weight:700; color:{DARK}; line-height:1.15;}}
.card .c {{font-size:0.68rem; color:#666; line-height:1.15;}}
.stTabs [data-baseweb="tab"] {{height:32px; padding:0 14px;}}
.stTabs [aria-selected="true"] {{color:{RED}; font-weight:700;}}
div[data-testid="stVerticalBlock"] {{gap:0.35rem;}}
.note {{font-size:0.75rem; color:#444; background:{LIGHT}; border-radius:6px; padding:5px 10px;}}
</style>""", unsafe_allow_html=True)

if USING_DEMO_DATA:
    st.warning(
        "Showing synthetic demo data because no valid data/airtel.db was found. "
        "These figures are not real Airtel results."
    )

# ------------------------------------------------------------------ data
@st.cache_resource
def _conn():
    if not DB_PATH.exists():
        st.error(f"Database not found at {DB_PATH.name}. Check the AIRTEL_DB setting.")
        st.stop()
    connection = sqlite3.connect(
        f"file:{DB_PATH.resolve()}?mode=ro", uri=True, check_same_thread=False
    )
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(subscribers)")
    }
    if not REQUIRED_COLUMNS.issubset(columns):
        connection.close()
        st.error(
            f"{DB_PATH.name} must contain a subscribers table with these columns: "
            f"{', '.join(sorted(REQUIRED_COLUMNS))}."
        )
        st.stop()
    return connection


@st.cache_data(show_spinner=False)
def q(sql: str, params: tuple = ()) -> pd.DataFrame:
    return pd.read_sql_query(sql, _conn(), params=params)


def scope(conn_type, region, extra=None, use_conn=True):
    """Build the WHERE clause and params from the sidebar filters."""
    parts, params = [], []
    if use_conn and conn_type != "All":
        parts.append("connection_type = ?"); params.append(conn_type)
    if region != "All":
        parts.append("region = ?"); params.append(region)
    if extra:
        parts.append(extra[0]); params.append(extra[1])
    return ("WHERE " + " AND ".join(parts)) if parts else "", tuple(params)


RATE = f"CASE WHEN COUNT(*) >= {MIN_GROUP} THEN ROUND(100.0*SUM(CASE WHEN {LEAVER_SQL} THEN 1 ELSE 0 END)/COUNT(*),2) END"
LEAVERS = f"SUM(CASE WHEN {LEAVER_SQL} THEN 1 ELSE 0 END)"


# --------------------------------------------------------------- helpers
def card(title, value, caption):
    st.markdown(f'<div class="card"><div class="t">{title}</div><div class="v">{value}</div>'
                f'<div class="c">{caption}</div></div>', unsafe_allow_html=True)


def bar(df, x, y, n, title, height, ref=None, horizontal=False, ref_label=None):
    """Bar chart; label shows rate and count (count only when group < MIN_GROUP)."""
    labels = [f"{r:.1f}%  (n={c:,})" if pd.notna(r) else f"n={c:,} (rate hidden)"
              for r, c in zip(df[y], df[n])]
    vals = df[y].fillna(0)
    fig = go.Figure()
    if horizontal:
        fig.add_bar(y=df[x], x=vals, orientation="h", text=labels, textposition="outside",
                    marker_color=RED, cliponaxis=False)
        fig.update_yaxes(autorange="reversed", title=None)
        fig.update_xaxes(title="Churn rate (%)", range=[0, max(30, vals.max() * 1.45)])
        if ref is not None:
            fig.add_vline(x=ref, line_dash="dash", line_color=DARK,
                          annotation_text=ref_label, annotation_font_size=10)
    else:
        fig.add_bar(x=df[x], y=vals, text=labels, textposition="outside",
                    marker_color=RED, cliponaxis=False)
        fig.update_yaxes(title="Churn rate (%)", range=[0, max(30, vals.max() * 1.35)])
        fig.update_xaxes(title=None)
        if ref is not None:
            fig.add_hline(y=ref, line_dash="dash", line_color=DARK,
                          annotation_text=ref_label, annotation_position="top left",
                          annotation_font_size=10)
    fig.update_traces(textfont_size=10)
    fig.update_layout(title=dict(text=title, font=dict(size=13, color=DARK), x=0),
                      height=height, margin=dict(l=8, r=8, t=34, b=8), showlegend=False,
                      plot_bgcolor="#fff", paper_bgcolor="#fff", font=dict(size=11))
    fig.update_yaxes(gridcolor="#eee") if not horizontal else fig.update_xaxes(gridcolor="#eee")
    return fig


def header(title, sentence):
    st.markdown(f'<div class="hdr"><h1>{title}</h1><p>{sentence}</p></div>', unsafe_allow_html=True)


def show(fig):
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


# --------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown(f"<h3 style='color:{RED};margin:0'>airtel</h3><b>Filters</b>", unsafe_allow_html=True)
    types = ["All"] + q("SELECT DISTINCT connection_type c FROM subscribers ORDER BY 1")["c"].tolist()
    regions = ["All"] + q("SELECT DISTINCT region c FROM subscribers ORDER BY 1")["c"].tolist()
    conn_type = st.selectbox("Connection type", types)
    region = st.selectbox("Region", regions)
    st.caption("Connection type: column connection_type\n\nRegion: column region")
    st.caption(f"Min. group size for a rate: {MIN_GROUP}. Churn = leavers ÷ subscribers in the filtered scope.")

flt_label = f"{conn_type} | {region}"
tab_over, tab_det = st.tabs(["Overview", "Detail"])

# --------------------------------------------------------------- OVERVIEW
with tab_over:
    header("Airtel Telecom Analytics — Retention Overview",
           "This dashboard helps the Head of Retention prioritise retention efforts and understand churn patterns.")
    where, params = scope(conn_type, region)
    base = q("SELECT COUNT(*) n FROM subscribers").iloc[0, 0]
    cur = q(f"SELECT COUNT(*) n, {LEAVERS} leavers, {RATE} rate FROM subscribers {where}", params).iloc[0]

    c1, c2, c3 = st.columns(3)
    with c1:
        card("Subscriber base (fixed)", f"{base:,}", "All subscribers. Fixed total: does not change with filters.")
    with c2:
        if T4_RESULT["p_value"] is None:
            card("T4 test result (fixed)", "Not supplied",
                 "Add validated one-tailed p-value, direction and interpretation in T4_RESULT. Ignores filters.")
        else:
            card("T4 test result (fixed)", f"p = {T4_RESULT['p_value']}",
                 f"One-tailed; {T4_RESULT['direction']}. {T4_RESULT['interpretation']} Ignores filters.")
    with c3:
        rate_txt = f"{cur['rate']:.2f}%" if pd.notna(cur["rate"]) else "n/a (<100)"
        card(f"Filtered churn · {flt_label}", f"{rate_txt} | {int(cur['leavers'] or 0):,} leavers",
             f"Leavers ÷ {int(cur['n']):,} subscribers in current filters (full dataset period).")

    ten = q(f"""SELECT {TENURE_GROUP_SQL} g, COUNT(*) n, {RATE} rate FROM subscribers {where}
                GROUP BY g ORDER BY MIN(tenure_months)""", params)
    w2, p2 = scope(conn_type, region, use_conn=False)
    typ = q(f"SELECT connection_type g, COUNT(*) n, {RATE} rate FROM subscribers {w2} GROUP BY g ORDER BY g", p2)
    cir = q(f"""SELECT circle g, COUNT(*) n, {RATE} rate FROM subscribers {where}
                GROUP BY g HAVING COUNT(*) >= {MIN_GROUP} ORDER BY rate DESC LIMIT 8""", params)
    top_t = q(f"""SELECT {TENURE_GROUP_SQL} g, {RATE} rate, COUNT(*) n FROM subscribers {where}
                  GROUP BY g HAVING COUNT(*) >= {MIN_GROUP} ORDER BY rate DESC LIMIT 1""", params)

    a, b, c = st.columns([2.2, 1.2, 1.6])
    with a:
        show(bar(ten, "g", "rate", "n", "Which tenure group is leaving most?", 300,
                 ref=NATIONAL_REF, ref_label=f"Reference {NATIONAL_REF}%"))
    with b:
        show(bar(typ, "g", "rate", "n", "Prepaid vs postpaid churn", 300,
                 ref=NATIONAL_REF, ref_label=f"Ref {NATIONAL_REF}%"))
    with c:
        show(bar(cir, "g", "rate", "n", f"Highest-churn circles ({flt_label})", 300,
                 ref=NATIONAL_REF, horizontal=True, ref_label=f"{NATIONAL_REF}%"))

    obs = []
    if not top_t.empty:
        obs.append(f"Highest churn tenure group in scope: <b>{top_t.g[0]}</b> ({top_t.rate[0]:.1f}%, n={top_t.n[0]:,}).")
    if not cir.empty:
        obs.append(f"Highest churn circle (groups ≥{MIN_GROUP}): <b>{cir.g[0]}</b> ({cir.rate[0]:.1f}%, n={cir.n[0]:,}).")
    obs.append("Reference line = supplied national reference, not a target. Association is not causation.")
    st.markdown('<div class="note"><b>Retention priorities / key observations:</b> ' + " &nbsp;•&nbsp; ".join(obs) + "</div>",
                unsafe_allow_html=True)

# ----------------------------------------------------------------- DETAIL
with tab_det:
    circles = q(f"SELECT DISTINCT circle c FROM subscribers {scope('All', region)[0]} ORDER BY 1",
                scope("All", region)[1])["c"].tolist()
    header("Airtel Telecom Analytics — Retention Detail", "Explore churn and retention patterns for one selected circle.")

    d0, d1, d2, d3 = st.columns([1.6, 1, 1, 1])
    with d0:
        circle = st.selectbox("Select Circle", circles, help="Lists circles; narrowed by Region filter")
    ws, ps = scope(conn_type, region, extra=("circle = ?", circle))
    s = q(f"SELECT COUNT(*) n, {LEAVERS} leavers, {RATE} rate FROM subscribers {ws}", ps).iloc[0]
    with d1:
        card(f"Subscribers · {circle}", f"{int(s['n']):,}", f"Filters: {flt_label}")
    with d2:
        card(f"Leavers · {circle}", f"{int(s['leavers'] or 0):,}", "Status = churned")
    with d3:
        card(f"Churn rate · {circle}", f"{s['rate']:.2f}%" if pd.notna(s["rate"]) else "n/a (<100)",
             "Leavers ÷ subscribers in circle")

    sel = pd.DataFrame({"g": [circle, "National reference"], "rate": [s["rate"], NATIONAL_REF],
                        "n": [int(s["n"]), 0]})
    labels = [f"{s['rate']:.1f}%  (n={int(s['n']):,}, leavers={int(s['leavers'] or 0):,})" if pd.notna(s["rate"])
              else f"n={int(s['n']):,} (rate hidden)", f"{NATIONAL_REF}% (reference)"]
    fig = go.Figure(go.Bar(x=sel.g, y=sel.rate.fillna(0), text=labels, textposition="outside",
                           marker_color=[RED, GREY], cliponaxis=False))
    fig.update_layout(title=dict(text=f"{circle} vs national reference (a reference, not a target)",
                                 font=dict(size=13), x=0), height=200, margin=dict(l=8, r=8, t=34, b=8),
                      plot_bgcolor="#fff", yaxis=dict(title="Churn rate (%)", range=[0, 40], gridcolor="#eee"),
                      showlegend=False, font=dict(size=11))
    fig.update_traces(textfont_size=10)

    ten_d = q(f"""SELECT {TENURE_GROUP_SQL} g, COUNT(*) n, {RATE} rate FROM subscribers {ws}
                  GROUP BY g ORDER BY MIN(tenure_months)""", ps)
    wt, pt = scope(conn_type, region, extra=("circle = ?", circle), use_conn=False)
    typ_d = q(f"SELECT connection_type g, COUNT(*) n, {RATE} rate FROM subscribers {wt} GROUP BY g ORDER BY g", pt)
    mon = q(f"""SELECT strftime('%Y-%m', churn_date) m, {LEAVERS} leavers FROM subscribers
                {ws + (' AND ' if ws else 'WHERE ')} {LEAVER_SQL} AND churn_date IS NOT NULL
                GROUP BY m ORDER BY m""", ps)
    tick = q(f"""SELECT SUM(CASE WHEN {OPEN_TICKET_SQL} THEN 1 ELSE 0 END) k,
                        ROUND(100.0*SUM(CASE WHEN {OPEN_TICKET_SQL} THEN 1 ELSE 0 END)/COUNT(*),1) share
                 FROM subscribers {ws}""", ps).iloc[0]

    r1a, r1b = st.columns(2)
    with r1a:
        show(fig)
    with r1b:
        show(bar(ten_d, "g", "rate", "n", f"Where in the tenure curve does {circle} lose subscribers?", 200,
                 ref=NATIONAL_REF, ref_label=f"Ref {NATIONAL_REF}%"))
    r2a, r2b = st.columns(2)
    with r2a:
        show(bar(typ_d, "g", "rate", "n", f"Prepaid vs postpaid in {circle} (ignores connection filter)", 200,
                 ref=NATIONAL_REF, ref_label=f"Ref {NATIONAL_REF}%"))
    with r2b:
        mf = go.Figure(go.Scatter(x=mon.m, y=mon.leavers, mode="lines+markers+text", text=mon.leavers,
                                  textposition="top center", line_color=RED))
        period = f"{mon.m.iloc[0]} to {mon.m.iloc[-1]}" if not mon.empty else "no data"
        mf.update_layout(title=dict(text=f"Monthly leavers in {circle} ({period})", font=dict(size=13), x=0),
                         height=200, margin=dict(l=8, r=8, t=34, b=8), plot_bgcolor="#fff",
                         yaxis=dict(title="Leavers (count)", gridcolor="#eee"), xaxis=dict(title=None),
                         showlegend=False, font=dict(size=11))
        show(mf)
    st.markdown(f'<div class="note"><b>Open-ticket subscribers:</b> {int(tick.k or 0):,} '
                f'({tick.share if pd.notna(tick.share) else 0}%) of {int(s["n"]):,} subscribers in {circle}. '
                f'Definition: subscribers with at least one open ticket.</div>', unsafe_allow_html=True)
