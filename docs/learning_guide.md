# Learning guide — energy analytics and operational decisions

## Reproduce

Use Python 3.12 and run from the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m pip install --no-deps -e .
python -m energy_ops.pipeline
python -m pytest -q
python -m streamlit run app.py
```

Windows PowerShell activation is `.venv\Scripts\Activate.ps1`. The committed snapshot allows an offline analytical rebuild after installation. Read `reports/decision_summary.md`, then compare `forecast_overall.csv` and `scenarios.csv`. Never interpret an old report as proof a failed run passed.

## Business explanation

A hypothetical manufacturer must run one process for four consecutive hours. Cheaper wholesale hours can reduce the simulated energy bill, but moving staff and production can cost money. The scheduling question is whether the energy difference exceeds that assumed operational cost. Separately, forecasting asks how accurately a simple historical-price model predicts future hourly prices. Neither demonstrates real customer savings.

## Complete technical walkthrough

1. `ingest.py` contains explicit public endpoints and snapshot provenance. Refresh is manual because it can introduce revised values. It is not required for reproduction.
2. `normalize.py` checks timestamps, price units, source lengths, physical quantities and the 2025 interval-resolution contract. UTC keys avoid ambiguous autumn hours; local labels support operational decisions.
3. `pipeline.py` checks the snapshot hash and loads raw DuckDB tables. dbt creates the expected time spine, joins observations without filling missing values and builds the existing fact/daily/scheduling/quality marts.
4. dbt tests check coverage, keys, DST days, unit conversion and schedule reconciliation. These existing contracts remain intact.
5. `forecast.hourly_prices` verifies complete quarter-hour observations and averages four per hour. It normalizes timestamp precision so microsecond DuckDB output is comparable with a nanosecond pandas calendar.
6. `forecast.features` creates lagged prices and known calendar features. The t−49 lag is intentional: at issue t−48, that hourly interval has completed. The 24-hour mean uses only similarly available intervals.
7. `forecast.evaluate` creates expanding monthly training blocks, separate past calibration and subsequent test blocks. Training-only scaling prevents future information entering the fitted coefficients. It exports individual forecasts so metrics can be audited.
8. The ridge equation is `(X'X + lambda D) beta = X'y`, where the first diagonal entry of D is zero to avoid penalizing the intercept. Solve the linear system instead of explicitly inverting a matrix. All scaled feature columns use training means and standard deviations; constant columns use scale one.
9. Calibration uses historical absolute residuals to construct symmetric intervals. Coverage is measured on later test data. The project makes no distribution-free coverage promise for this dependent market series.
10. `scenarios.optimize` evaluates every allowed start using 16 consecutive quarters. Add the move cost only when the start differs from 08:00. Complete candidate sets and the retained baseline make the cost comparison defensible.
11. `decision_report.py` exports metrics, diagnostics, a forecast figure and seven fixed scenarios. It reconciles the zero-cost unrestricted case against the legacy dbt schedule.
12. `app.py` preserves original controls and adds a separate forecast/scenario tab. Its fixed tables are explicitly independent of sidebar inputs. CI executes the same pipeline and test suite.

## Important decisions

Keep DuckDB/dbt rather than replacing working code. Use NumPy's linear solver to avoid adding a machine-learning dependency for one fixed ridge baseline. Aggregate prices to hourly means to compare across the October resolution change; explain the loss of quarter-hour detail. Use exact enumeration instead of claiming a sophisticated optimizer when the feasible set is only a few starts per day. Preserve negative results rather than promising that ridge must outperform a seasonal baseline.

## Practice exercises

SQL:

1. Recalculate annual negative-price hours from `fct_market_quarter` using interval_hours. Match `reports/metrics.json`.
2. Compare an unweighted average of source price rows with a quarter-hour time-weighted average. Explain why October's resolution change matters.
3. Rebuild one day's 16-quarter candidate costs with a SQL window. Explain why a row-count check alone is insufficient when timestamps have gaps.
4. Write a query that flags local days with 23 or 25 hours. Confirm the DST dates.
5. Import `forecast_predictions.csv` into DuckDB with `read_csv_auto`, then reproduce MAE and RMSE per model. Explain why monthly RMSE cannot simply be averaged.

Python:

1. Change all prices at and after a forecast issue time. Verify the prediction at that issue time is unchanged; distinguish changing actual outcomes from changing available inputs.
2. Set one quarter to NaN. Confirm hourly aggregation rejects it and scheduling excludes affected days instead of creating a false free interval.
3. Raise move cost until the optimal choice stays at 08:00. Compare the break-even point with the gross benefit on that day.
4. Change process power while holding the EUR move cost fixed. Explain why net savings and chosen days do not scale linearly even though energy costs do.
5. Fit an alternative ridge penalty using a separate past-only validation block. Do not choose it from the published test scores and then call those scores unbiased.
6. Plot interval coverage before/after the October transition. Treat this as descriptive, not proof that the market change caused an error shift.

Independent tasks: reproduce the outputs, explain one forecast row's complete information timeline, inspect a high-error day, then write a one-page shadow-pilot proposal listing the meter data, contract exposure, staffing constraints and outcomes you would need. These tasks are not claimed completed for you.

## Interview questions and answers

1. **Why UTC?** It gives unique instants across clock changes. Local time still determines operating calendars and human-readable labels.
2. **How do MW and MWh differ?** MW is power; multiplying by interval hours yields MWh. Price EUR/MWh times MWh gives EUR.
3. **Why is a negative price not a data-quality error?** Wholesale prices can legitimately fall below zero. Preserve them; distinguish them from missing or infinite values.
4. **What is the forecast horizon?** Each hourly target is predicted at a simulated issue time 48 hours earlier, using completed earlier hourly observations and calendar features.
5. **Why lag 49 instead of 48?** At the issue instant, the hour starting then has not completed. The hour starting one hour earlier is the latest complete interval.
6. **How do you prevent leakage?** Past-only predictors, chronological splits, training-only scaling and separate calibration labels that finish before test issue times. A future-price perturbation test checks this property.
7. **Is the backtest point-in-time verified?** No. Final historical prices lack publication/revision history; temporal correctness alone cannot recover that evidence.
8. **Why compare simple baselines?** They establish whether added model complexity produces useful error reduction. A sophisticated model can perform worse.
9. **Why not MAPE?** Zero and negative prices make percentage errors unstable or misleading. MAE and RMSE retain interpretable EUR/MWh units.
10. **What does 90% coverage mean?** The nominal band targets that rate, but achieved coverage is the fraction of held-out outcomes inside the band. Dependence and drift can cause undercoverage.
11. **Why not a MILP solver?** This problem has independent days and a small finite set of feasible blocks; exhaustive enumeration is exact and easier to audit. Coupled resources would change that choice.
12. **Why can re-optimized benefit not be negative?** The unchanged baseline remains feasible with zero move cost, so minimizing over the set cannot produce a higher objective than that baseline.
13. **Does forecasting improve the scheduling result?** That claim is not tested here. Forecast evaluation and retrospective known-price scheduling are separate experiments.
14. **What is missing for commercial deployment?** Original data vintages, contract-specific costs, verified operating constraints, publication controls, monitoring/ownership and shadow-pilot measurements.
15. **What does the diagnostics flag establish?** It identifies an empirical coverage shortfall for review. It is not a causal explanation or formal drift hypothesis test.

## Two-minute presentation

“My project studies German electricity prices and a simple industrial scheduling decision using public 2025 data. I built on a reproducible Python, DuckDB and dbt pipeline that checks timestamps, missing values, units and daylight-saving transitions.

The original scenario asks what a hypothetical one-megawatt process would have paid if its four-hour operating block could move away from an eight o'clock start. Its historical energy-only difference is about 42 percent, but I explicitly label this as a retrospective simulation rather than achieved savings.

I extended the decision model to account for a cost of changing the start, narrower permitted windows and weekday-only operation. The optimizer can now keep the baseline whenever moving is not worthwhile. I used exact enumeration because there are only a few candidate starts per independent day, and I checked the zero-cost case against the existing SQL result.

Separately, I added a 48-hour hourly price forecasting experiment. It compares two simple baselines with a regularized linear model across expanding monthly splits. Features use only earlier prices and known calendar information. Calibration data precedes evaluation, and I measure interval coverage rather than assuming the nominal level was achieved.

The main lesson is that analytical reliability depends on information timing, consistent units and explicit operating assumptions. This project supports a discussion about a shadow pilot; it does not prove trading profit. Before deployment, I would need publication-time data, actual contract exposure and site constraints, then evaluate total cost on matched operating days.”

Use first-person descriptions only after reproducing and understanding the work well enough to explain and modify it yourself. Add the exact forecast metrics from the generated summary when presenting; do not invent model improvements.
