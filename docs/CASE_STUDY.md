# Sanjeevni Pulse 2.0 — Executive case study

**Business objective:** support historical demand analysis and evaluate forecast-informed check-in workload allocation under a fixed, hypothetical resource budget.

### What the data shows
- 514,048 recorded ED visits across 1,505 observed days and 4,515 shift aggregates. One hospital, no individual records. Source gaps and inconsistent early records excluded.
- Demand intensity differs by shift, so normalize visits by actual shift hours rather than treating every shift as equally long.
- The stronger four-week seasonal benchmark matters: selected LightGBM reduces pre-period MAE from 13.64 to 10.44 against previous week, but only from 11.30 to 10.44 against four-week average. Near tie with HGB on development. Model complexity must justify incremental performance.
- Central 90%-target interval empirical coverage declined from 91.8% to 89.0% in 2022. Retrospective monitoring flags overlap and can reflect seasonality; do not automatically retrain based on one flag.
- The constrained workflow simulation reduces backlog snapshots about 56% in pre-period, but increases closing backlog. Changing the objective changes the policy. It is a demonstration, not measured hospital savings.

### Recommendation for a hypothetical operational analytics team
1. Start from simple last-week and weekday-average baselines; validate against future periods.
2. Inspect drift when error or calibration breaches agreed thresholds; use actual operational feedback before retraining.
3. Decide how operational managers value shift-end vs closing work, then collect verified processing-time and staffing data before using any optimization output.
4. Pilot in a non-clinical workflow with approved, contemporary data, assess actual service completion and quality, and test against an independent facility.

### Project evidence
- Immutable source digest checks and explicit exclusions
- Six-model expanding-window benchmark and frozen model artifact
- Quantile bounds with separate calibration and historical stress test
- SQLite star schema, Power BI project, Streamlit dashboard
- Forecast-only integer optimization followed by retrospective replay
- Automated checks for grain, leakage, conservation, source hashes, warehouse integrity, inference equality and BI bindings

Native Power BI Desktop rendering was confirmed on Windows for all four pages; the [hosted GitHub Actions reproducibility workflow](https://github.com/kaniskvajpai/Sanjeevni-Pulse/actions/runs/52482634076) succeeded. All local tests passed. The [public Streamlit dashboard](https://kanishk-sanjeevni-pulse.streamlit.app/) was verified on all four tabs. No claim of patient diagnosis, actual staffing recommendation, clinical impact, real cost savings or production hospital deployment.
