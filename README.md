# Clinical Diagnostics & Laboratory KPI Dashboard

**[Launch Live Interactive Dashboard](https://clinical-kpi-dashboard-lbksdymswohrqr4ikhqzsb.streamlit.app/)**

An interactive **Streamlit + Plotly** healthcare analytics dashboard that connects directly to a normalized MySQL clinical repository (`labcorp_etl_db`)—with an automatic standalone demo fallback—to monitor diagnostic assay throughput, out-of-range clinical flag rates, laboratory turnaround times (TAT), and vendor data quality SLAs across **51,550+ validated lab records**.

![Dashboard Preview](assets/dashboard_preview.png)

## Key Features & KPIs
- **Live MySQL Integration + Zero-Config Fallback:** Queries normalized `lab_results` and `patients` tables via parameterized SQL joins, automatically falling back to a synthetic clinical dataset when run offline without database credentials.
- **Executive KPI Summary Cards:** Tracks total validated lab results (`51,550`), unique patients served (`11,844`), clinical out-of-range flag rate (`33.0%`), and average assay turnaround time (`6.2 hrs`).
- **Interactive Cohort Filtering:** Slice metrics in real time across 5 clinical diagnostic assays (`CBC-HGB`, `CHOL-TOT`, `GLU-FAST`, `HBA1C`, `TSH-01`), vendor feeds (`Vendor_Alpha`, `Vendor_Beta`), and patient demographics (`M`, `F`, `O`).
- **Interactive Visualizations & CSV Export:** Built with Plotly Express for monthly throughput trends, normal vs. out-of-range distributions, age-cohort risk stratification, vendor reconciliation breakdowns, and one-click filtered CSV downloads.

## Quickstart
```bash
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py