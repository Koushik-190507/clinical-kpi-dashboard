import os
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(
    page_title="Clinical Lab KPI & Quality Dashboard",
    page_icon="🧬",
    layout="wide"
)

# Clinical reference intervals for out-of-range flagging
REF_RANGES = {
    "GLU-FAST": (70.0, 125.0),
    "HBA1C": (4.5, 6.4),
    "CHOL-TOT": (130.0, 200.0),
    "TSH-01": (0.4, 4.5),
    "CBC-HGB": (12.0, 17.0),
}

@st.cache_data(ttl=600)
def load_clinical_data():
    """Loads validated lab results & patient demographics from MySQL (with offline fallback)."""
    try:
        conn = mysql.connector.connect(
            host=os.getenv("DB_HOST"),
            port=int(os.getenv("DB_PORT", 4000)),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database="labcorp_etl_db",
            ssl_disabled=False,
            connection_timeout=8
        )
        query = """
            SELECT 
                lr.result_id, lr.patient_id, lr.test_code, lr.test_value,
                lr.unit, lr.collection_date, lr.vendor_source, lr.reconciliation_status,
                p.age, p.gender
            FROM lab_results lr
            INNER JOIN patients p ON lr.patient_id = p.patient_id
        """
        df = pd.read_sql(query, conn)
        conn.close()
        source_label = "Live MySQL Cloud Database (`labcorp_etl_db`)"
    except Exception:
        # Standalone fallback for recruiters running without DB credentials
        np.random.seed(42)
        n = 15000
        catalog = {
            "GLU-FAST": ("mg/dL", 70.0, 140.0),
            "HBA1C": ("%", 4.5, 9.5),
            "CHOL-TOT": ("mg/dL", 130.0, 260.0),
            "TSH-01": ("mIU/L", 0.4, 5.5),
            "CBC-HGB": ("g/dL", 11.5, 17.5),
        }
        codes = np.random.choice(list(catalog.keys()), size=n)
        df = pd.DataFrame({
            "result_id": [f"RES-{100000+i}" for i in range(n)],
            "patient_id": [f"PAT-{10000+(i%4000)}" for i in range(n)],
            "test_code": codes,
            "test_value": [round(np.random.uniform(catalog[c][1], catalog[c][2]), 2) for c in codes],
            "unit": [catalog[c][0] for c in codes],
            "collection_date": pd.date_range("2026-01-01", "2026-11-30", periods=n),
            "vendor_source": np.random.choice(["Vendor_Alpha", "Vendor_Beta"], size=n),
            "reconciliation_status": np.random.choice(["VERIFIED_MATCH", "RECONCILED_FROM_REF"], size=n, p=[0.995, 0.005]),
            "age": np.random.randint(18, 85, size=n),
            "gender": np.random.choice(["M", "F", "O"], size=n, p=[0.48, 0.49, 0.03]),
        })
        source_label = "Standalone Synthetic Clinical Feed (Demo Mode)"

    df["collection_date"] = pd.to_datetime(df["collection_date"])
    df["month"] = df["collection_date"].dt.to_period("M").astype(str)

    # Compute clinical flag & simulated lab turnaround time (hours)
    lows = df["test_code"].map(lambda c: REF_RANGES[c][0])
    highs = df["test_code"].map(lambda c: REF_RANGES[c][1])
    df["clinical_flag"] = np.where(
        (df["test_value"] < lows) | (df["test_value"] > highs),
        "Out-of-Range",
        "Normal"
    )
    np.random.seed(7)
    base_tat = df["test_code"].map({"CBC-HGB": 4.2, "GLU-FAST": 5.0, "CHOL-TOT": 6.5, "TSH-01": 8.0, "HBA1C": 7.2})
    df["turnaround_hrs"] = np.round(base_tat + np.random.normal(0, 0.9, size=len(df)), 1).clip(1.5, 18.0)
    df["age_group"] = pd.cut(df["age"], bins=[17, 35, 50, 65, 90], labels=["18-35", "36-50", "51-65", "66+"])
    return df, source_label

df, data_source = load_clinical_data()

# --- SIDEBAR FILTERS ---
st.sidebar.header("Cohort & Assay Filters")
selected_tests = st.sidebar.multiselect("Diagnostic Assay", sorted(df["test_code"].unique()), default=sorted(df["test_code"].unique()))
selected_vendors = st.sidebar.multiselect("Vendor Feed", sorted(df["vendor_source"].unique()), default=sorted(df["vendor_source"].unique()))
selected_genders = st.sidebar.multiselect("Patient Gender", sorted(df["gender"].unique()), default=sorted(df["gender"].unique()))

filtered = df[
    (df["test_code"].isin(selected_tests)) &
    (df["vendor_source"].isin(selected_vendors)) &
    (df["gender"].isin(selected_genders))
]

# --- HEADER & KPI CARDS ---
st.title("Clinical Diagnostics & Laboratory KPI Dashboard")
st.caption(f"Data Source: {data_source} | Showing **{len(filtered):,}** validated assay records")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Validated Lab Results", f"{len(filtered):,}")
c2.metric("Unique Patients Served", f"{filtered['patient_id'].nunique():,}")
out_rate = (filtered["clinical_flag"] == "Out-of-Range").mean() * 100 if len(filtered) else 0
c3.metric("Out-of-Range Flag Rate", f"{out_rate:.1f}%")
avg_tat = filtered["turnaround_hrs"].mean() if len(filtered) else 0
c4.metric("Avg Lab Turnaround (TAT)", f"{avg_tat:.1f} hrs")

st.divider()

# --- ROW 1: MONTHLY VOLUME & CLINICAL FLAG RATES ---
col_left, col_right = st.columns(2)

with col_left:
    monthly_vol = filtered.groupby(["month", "test_code"]).size().reset_index(name="test_count")
    fig_vol = px.line(
        monthly_vol, x="month", y="test_count", color="test_code", markers=True,
        title="Monthly Diagnostic Testing Volume by Assay",
        labels={"month": "Collection Month", "test_count": "Completed Tests", "test_code": "Assay"}
    )
    st.plotly_chart(fig_vol, use_container_width=True)

with col_right:
    flag_summary = (
        filtered.groupby(["test_code", "clinical_flag"])
        .size().reset_index(name="count")
    )
    fig_flag = px.bar(
        flag_summary, x="test_code", y="count", color="clinical_flag", barmode="group",
        title="Normal vs. Out-of-Range Clinical Readings by Assay",
        color_discrete_map={"Normal": "#2E86AB", "Out-of-Range": "#E05A47"},
        labels={"test_code": "Assay", "count": "Patient Readings", "clinical_flag": "Clinical Status"}
    )
    st.plotly_chart(fig_flag, use_container_width=True)

# --- ROW 2: COHORT RISK HEATMAP & VENDOR SLA ---
col_b1, col_b2 = st.columns(2)

with col_b1:
    cohort_risk = (
        filtered.assign(is_flagged=(filtered["clinical_flag"] == "Out-of-Range").astype(int))
        .groupby(["age_group", "test_code"], observed=False)["is_flagged"]
        .mean().mul(100).round(1).reset_index(name="flagged_pct")
    )
    fig_cohort = px.bar(
        cohort_risk, x="age_group", y="flagged_pct", color="test_code", barmode="group",
        title="Out-of-Range Rate (%) Across Patient Age Cohorts",
        labels={"age_group": "Age Cohort", "flagged_pct": "Out-of-Range (%)", "test_code": "Assay"}
    )
    st.plotly_chart(fig_cohort, use_container_width=True)

with col_b2:
    vendor_sla = (
        filtered.groupby(["vendor_source", "reconciliation_status"])
        .size().reset_index(name="records")
    )
    fig_vendor = px.bar(
        vendor_sla, x="vendor_source", y="records", color="reconciliation_status",
        title="Vendor Feed Reconciliation Breakdown",
        color_discrete_map={"VERIFIED_MATCH": "#2A9D8F", "RECONCILED_FROM_REF": "#F4A261"},
        labels={"vendor_source": "Vendor Source", "records": "Record Count", "reconciliation_status": "ETL Status"}
    )
    st.plotly_chart(fig_vendor, use_container_width=True)

# --- DATA EXPORT ---
with st.expander("Inspect & Download Filtered Clinical Dataset"):
    st.dataframe(filtered.head(100), use_container_width=True)
    st.download_button(
        "Download Filtered Cohort CSV",
        data=filtered.to_csv(index=False).encode("utf-8"),
        file_name="filtered_clinical_kpi_cohort.csv",
        mime="text/csv"
    )