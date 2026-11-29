# Upgrade plan — 29 November 2026

The existing snapshot, UTC normalization, DuckDB/dbt models, scheduling benchmark and dashboard are retained. This is an independent historical case study, not commercial savings or a live trading system.

| Inspection finding | Justified improvement | Employer connection |
|---|---|---|
| No forecasting evaluation | Fixed-horizon hourly price baselines and a regularized linear model; expanding monthly splits and prior calibration | Forecast benchmarking, statistical improvements, model monitoring |
| Shift cost is subtracted after choosing a gross-optimal schedule | Add a separate net-cost optimizer that may keep the baseline; operating-day and start-window constraints | Translate operational constraints into mathematical decisions |
| No empirical uncertainty assessment | Prior-residual intervals with measured coverage and width by fold | Explain forecast reliability, including negative findings |
| Existing robust offline pipeline | Preserve it; add repeatable scenario outputs and CI coverage | Reliable analytical workflows and data quality |

## Current employer evidence

Official pages inspected 29 November 2026. Publication dates were not confirmed: these are relevant open-page leads, not a verified last-ten-days shortlist.

- [Statkraft — Commercial Analyst, Renewables Forecasting](https://jobs.smartrecruiters.com/Statkraft1/744000162502094-commercial-analyst-renewables-forecasting-f-m-d-): full-time; quantitative degree, Python, forecast benchmarking and monitoring, English. Strong academic fit; this price-only exercise does not demonstrate numerical weather prediction or portfolio production forecasting. Eligibility/security-clearance requirements need individual assessment.
- [Re-Twin — Energy Modeler, Power Markets](https://www.re-twin.energy/careers/energy-modeler-power-markets): Frankfurt hybrid, full-time, English C1; optimization, time series, market simulations, 2–3 years' relevant professional experience. Useful local stretch opportunity; this single-process enumeration is not a BESS bidding model or evidence of PyPSA/Pyomo experience.
- [suena — (Senior) Data Scientist, Forecasting](https://suena-energy.jobs.personio.com/job/2533530?language=en): full-time, Hamburg/remote, Python/SQL and forecasting reliability. Four-plus years and energy-market expertise make it a stretch; use as a skills benchmark.

No new cloud platform, Airflow, Docker or dbt migration is needed. Incremental live ingestion and scheduled API refresh are deferred: the source snapshot and interval contract deliberately cover fixed 2025 data, and publication/revision timestamps are absent. Automatically overwriting that evidence would weaken reproducibility. Existing CI runs the pipeline on pushes/PRs; it is not a live scheduled forecast service.
