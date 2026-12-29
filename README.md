# Sanjeevni Pulse 2.0

**[Live Streamlit dashboard](https://kanishk-sanjeevni-pulse.streamlit.app/)** · [Verified GitHub Actions run](https://github.com/kaniskvajpai/Sanjeevni-Pulse/actions/runs/52482634076) · [Executive case study](docs/CASE_STUDY.md)
### Hospital Operations Intelligence | Forecasting • SQL • Business Intelligence • Optimization • Model Monitoring

An end-to-end portfolio case study for ED visit-volume analytics and hypothetical administrative check-in workload planning. This is a historical, educational system, not a clinical diagnosis, triage tool, staffing recommendation, or current hospital forecast.

## Start here

- **Streamlit:** operations, forecast intervals, optimization and monitoring. Precomputed results mean that the live dashboard does not need to train a model.
- **Power BI:** `bi/SanjeevniPulse/SanjeevniPulse.pbip` (4 pages, 6 star-schema tables, 28 DAX measures). It embeds the warehouse CSVs, so no machine-specific file paths are needed. Native report definition and data bindings passed static checks; all four Power BI report pages rendered on Windows and the displayed metrics were verified.
- **SQL:** `warehouse/sanjeevni.sqlite`, schema with primary/foreign keys and analytics views, CSV extracts.
- **Reproducibility:** source hashes, versioned model, CI workflow, 15 unit tests and dashboard interaction tests.

## Verified dashboard screenshots

Original screenshots from a Windows run of the same version. Power BI displays rounded K-format cards and combined-period metrics; Streamlit selections show individual test periods. Some monthly totals cover partial observed months; interpret with recorded-day coverage, not as equal full-month volumes.

| Streamlit: demand overview | Streamlit: forecast reliability |
|---|---|
| ![Demand overview](docs/screenshots/streamlit-overview.png) | ![Forecast](docs/screenshots/streamlit-forecast.png) |
| **Capacity optimization** | **Monitoring** |
| ![Optimization](docs/screenshots/streamlit-optimization.png) | ![Monitoring](docs/screenshots/streamlit-monitoring.png) |
| **Power BI: demand** | **Power BI: forecast** |
| ![Power BI demand](docs/screenshots/powerbi-demand.png) | ![Power BI forecast](docs/screenshots/powerbi-forecast.png) |
| **Power BI: monitoring** | **Power BI: scenario analysis** |
| ![Power BI monitoring](docs/screenshots/powerbi-monitoring.png) | ![Power BI scenario](docs/screenshots/powerbi-optimization.png) |

## Business problem

Operational planners need to understand historical volume variation, forecast next-day incoming visits per shift, monitor forecast reliability after a distribution change, and compare alternative check-in workload allocation policies under fixed resource constraints. An analyst must report both improvement and trade-offs, not only favorable KPIs.

## Data lineage and quality

[Crisafulli et al., PLOS One 2026](https://doi.org/10.1371/journal.pone.0343713), [published aggregate files](https://github.com/complexParide/son_espases), [Zenodo DOI](https://doi.org/10.5281/zenodo.18245781). Data source is the Son Espases University Hospital ED, Palma, Mallorca. The four Y files contain historical aggregates, not individual patients. See DATA_LICENSE.md for attribution and date-index caveats.

Source: 1,867 published days. 256 early dates had inconsistent reported shift/subgroup totals or zero shift counts. The entire 362-day early prefix up to the last inconsistent row is excluded; not cherry-picking errors at evaluation time. Remaining **1,505 observed days, 4,515 day-shift records, 514,048 recorded visits**. Visits are encounters, not unique people. The study excluded pandemic periods; no fabricated gap values. Date reconstructed from published Y day index; article pre-period boundaries differ by one day and post-period X indices are offset, so do not join X variables. Source split memberships are retained.

## Architecture and contracts

```
Pinned aggregate Y CSVs + SHA256
    -> validated day/shift data (unique grain, reconciled totals)
    -> exact prior-day lags and rolling features
    -> expanding development CV (6 models, 3 folds)
    -> frozen chosen LightGBM + 5th/95th quantile models
    -> separate calibration residual expansion
    -> historical evaluation + 2022 stress test + versioned artifact
    -> rolling monitoring + forecast-driven integer workload optimization
    -> SQLite dimensional warehouse + Power BI & Streamlit
    -> repeatable pipeline, unit tests & GitHub Actions
```

The source data is not large enough to justify distributed processing. No Spark-scale claim. The SQLite store is portable, reproducible and intentionally sized to the data.

## Model and evaluation

Features: exact prior-day lags 1/7/14/21/28; previous-only 7/28-day means; four matching weekday mean; cyclic weekday/year and shift indicators. Do not use same-day targets or realized future features. Require 28 contiguous lag days, including fresh warm-up after source gaps.

Six candidates: previous week, four-week same-weekday mean, ridge, histogram gradient boosting, random forest, LightGBM. Three expanding development folds within first 245 validation days (82/82/81 days), original training history as initial block; winner by row-weighted selection MAE. LightGBM 9.7464 and HGB 9.7471 were effectively tied. No scientific superiority claim; the declared deterministic winner rule selects LightGBM. Final point and quantile models fit on training + selection. Calibrate on subsequent independent 120-day block, no fit on latter block. Then freeze for both historical evaluations. V1 already inspected these historical holdouts; V2 evaluates them again, not newly blind evidence.

| Period | Model MAE | Last-week MAE | Four-week mean MAE | WAPE | Central interval coverage | Interval width |
|---|---:|---:|---:|---:|---:|---:|
| Pre-pandemic (1,095 shifts) | 10.44 | 13.64 | 11.30 | 8.98% | 91.78% | 52.49 |
| 2022 stress test (1,011 shifts) | 11.35 | 14.33 | 11.67 | 9.38% | 89.02% | 53.60 |

23.45% reduction in MAE vs last-week naive on pre-period, about 7.6% vs stronger four-week mean. Post-period degrades, particularly on afternoon and night relative to their earlier errors. WAPE is weighted abs error, not accuracy percentage. Historical one-day-ahead predictions use observed previous-day visits available at that date, not fixed-origin predictions for the entire year.

**Quantile and calibration:** two HGB regressors (0.05, 0.95 quantile loss), order bounds and include central prediction to prevent crossing. For each shift, compute max(lower−actual, actual−upper, 0) on calibration rows; expand bounds by finite-sample 90th order statistic. This is an empirical temporal calibration procedure, not a distribution-free guarantee under serial dependence and shifts.

**Monitoring:** rolling 28-day MAE, central coverage and lag-7 feature population stability index (PSI). Reference bins from calibration quintiles (tail bins, 0.5 pseudocount). Illustrative flags: MAE >125% of calibration MAE, central coverage <80%, or PSI >0.25. Windows overlap. Seasonal changes can trigger flags. 66.6% of pre-period and 83.1% of post-period windows flagged at least one rule; investigate before retraining, not evidence of an emergency or diagnosis.

## Capacity optimization: genuine counterfactual simulation, no hospital impact claim

Assumed check-in task minutes, productive time, budget in station-hours. Enumerate all integer shift allocations (1–12 stations, 7/6/11 hours), constrained by budget. Choose the minimum sum of shift-end backlog snapshots, tie-break by closing backlog then used hours. Uniform baseline uses four stations per shift at 96-hour default. Forecast values determine allocations; historical actual arrivals only determine retrospective outcomes. Each replay day starts with empty backlog; cumulative outcomes are sums of independent one-day simulations.

| Historical replay | Uniform snapshots | Optimized snapshots | Reduction | Uniform closing | Optimized closing |
|---|---:|---:|---:|---:|---:|
| Pre-pandemic | 96,482 | 42,612 | 55.83% | 22,508 | 24,921 |
| 2022 | 99,904 | 48,516 | 51.44% | 25,581 | 27,273 |

96 station-hours/day cap, assumed 16 minutes/task and 80% productive time. Optimization reduced snapshots but increased closing backlog: **an explicit trade-off**. Snapshot totals can count a task multiple times; no measured wait times, clinical workload, patient outcomes, financial savings or actual improvements. A different objective might change the policy; this is not a staffing prescription.

## SQL and BI

Six star-schema tables: date and shift dimensions, plus arrival, forecast, monitoring and optimization facts. Facts join to conformed dimensions, never directly to each other. Date dimension contains observed dates only (not daily time-intelligence calendar); no phantom pandemic dates. Four views show shift workload, forecast errors, alerts, and scenario metrics. Distinct counts and weighted error measures respect the fact grain. Power BI has 4 report pages: historical demand, forecast reliability, model monitoring, hypothetical scenarios. See docs/POWERBI.md.

## Run locally

Extract alongside (not over) earlier project. Existing ServingIQ Python 3.12 environment can run the dashboard; LightGBM is only needed for full repro/inference. Anaconda Prompt:
```bat
conda activate D:\Projects\servingiq-env
cd /d D:\Projects\sanjeevni-pulse-2
python -m streamlit run app.py --server.port 8502
```

Fresh environment or full reproducibility (CPU):
```bat
python -m pip install --no-cache-dir -r requirements.txt
python -m src.pipeline
python -m unittest discover -s tests -v
python -m src.replay --day 1162
python -m src.verify_app
```

Offline bundled source files checked by SHA256. If missing, `python -m src.pipeline --download-source` downloads the exact pinned source commit. Data and model contracts are recorded in report.json/model_v2.joblib. Only load the trusted artifact built by this pipeline; joblib deserialization is not safe for arbitrary uploads. Replay masks current target and rejects days without complete lag history. No clinical APIs or current production deployment.

## References and engineering choices

- [Primary hospital dataset paper](https://doi.org/10.1371/journal.pone.0343713)
- [scikit-learn time-based lag forecasting and quantile example](https://scikit-learn.org/stable/auto_examples/applications/plot_time_series_lagged_features.html)
- [scikit-learn quantile regression intervals](https://scikit-learn.org/1.7/auto_examples/ensemble/plot_gradient_boosting_quantile.html)
- [NIST AI RMF Measure guidance](https://airc.nist.gov/airmf-resources/playbook/measure/)
- [Microsoft Power BI star schema](https://learn.microsoft.com/power-bi/guidance/star-schema)

## Next production steps

Acquire authorized, current, comparable aggregate feeds; document source semantics, allow clinician/operations domain reviewers to validate true workflows; adopt prospectively designed temporal holdout, test on independent hospital, run prospective monitoring, real staffing and service-time data with governance, access control and service reliability checks. No deployment or outcome claims without those steps.
