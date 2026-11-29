# Forecast evaluation and constrained scheduling

## Two separate decisions

The existing SQL benchmark selects a four-hour block using the delivery day's historical day-ahead price curve. The new forecast experiment estimates hourly prices 48 hours ahead. **Forecasts do not drive the scheduling results.** Combining these would require a separate dispatch backtest with explicit decision times and information vintages.

## Forecast contract

The input is the same checksum-verified public 2025 snapshot. Four complete quarters are averaged to an hourly mean, giving equal time weighting before and after the October price-resolution transition. Missing or duplicate quarters fail aggregation. UTC is the time key; calendar features use Europe/Berlin. After October this predicts the hourly mean, not each native quarter-hour price.

For target hour starting at t, issue time is t−48 hours. The most recent complete observable hourly price is at t−49 (its interval ends at issue time). Features are that price, the price at t−168, a 24-hour trailing mean ending at t−49, and sine/cosine encodings of target local hour and weekday. No actual future generation, load or weather is used. UTC weekly lags do not correct the local-hour offset across DST.

Three fixed models are compared:

1. **last_observed:** the complete price interval at t−49.
2. **weekly_seasonal:** the price at t−168.
3. **ridge:** linear regression on the seven features, with training-only centering/scaling, unpenalized intercept and fixed penalty alpha=10. No test-based hyperparameter search.

For each monthly test start S (May through December 2025, UTC):

| Block | Target timestamps |
|---|---|
| Training | Available history strictly before S − 32 days |
| First 48h gap | S − 32 days through S − 30 days, exclusive upper endpoint |
| Calibration | S − 30 days through S − 2 days, exclusive upper endpoint |
| Second 48h gap | S − 2 days through S, exclusive upper endpoint |
| Test | S through next month start, exclusive upper endpoint and limited to source coverage |

Training expands between folds. A model is fixed through its calibration and test block; lagged predictors update at each forecast origin as historical observations become available. The first gap makes all training labels available at the first calibration issue time. The second makes all calibration outcomes available at the first test issue time. These gaps are intentionally conservative. The retained local-year snapshot ends 2025-12-31 23:00 UTC, so December's UTC test fold contains 743 hours.

The interval radius is a conservative empirical 90% quantile of absolute errors on the prior 28-day calibration block. The same radius is added/subtracted from each model's point prediction for that fold. Time dependence and nonstationarity prevent an iid conformal coverage guarantee. Report observed coverage and average interval width; do not describe nominal coverage as achieved accuracy. Negative bounds are allowed because wholesale prices can be negative.

MAE = mean absolute prediction error; RMSE = square root of mean squared error. Full-period scores pool all test hours, not an unweighted mean of months. Percentage error is deliberately omitted because zero and negative prices make it misleading. Monthly errors and coverage identify degradation descriptively; an 85% coverage flag is a heuristic, not a formal drift detector or an external alert.

The historical API does not preserve publication timestamps or revisions. Even with correct temporal splits, this is a **final-vintage historical evaluation**, not verified point-in-time availability or a live forecast system. It has one year, eight folds, no external weather predictors and no later untouched confirmation period for selecting a production model.

## Constrained scheduling formulation

For day d and allowed whole-hour start h, let p_(d,h,j) be the price at quarter j of the 16-quarter block, P the constant MW demand and c the assumed EUR cost of changing from 08:00:

`energy_cost(d,h) = 0.25 × P × sum(j=0..15, p_(d,h,j))`

`total_cost(d,h) = energy_cost(d,h) + c × 1[h != 8]`

Choose exactly one start minimizing total cost. The allowed set includes 08:00, so net benefit against the baseline cannot be negative. Equal-cost choices prefer 08:00, then the earliest alternative. This differs deliberately from the old zero-cost SQL tie rule (always earliest); minimum cost still agrees.

Enumeration is exact because the candidate set is small and days are independent. A MILP solver would add complexity without changing this problem's solution. Cross-day inventory, multiple coupled machines, ramping or minimum downtime would require a different model.

Scenarios vary power (0.1, 1 and 5 MW), move cost (0, 50 and 150 EUR), permitted start windows (06–18 or 08–16) and weekday-only operation. Each requires four continuous physical hours and complete prices in every candidate. Weekdays mean Monday–Friday, not a German public-holiday calendar. Missing candidates exclude the day; exported eligible counts must be reviewed. Ambiguous/nonexistent local start times are not silently shifted.

The original dashboard's after-shift-cost metric remains a post-hoc adjustment to the gross-optimal schedule. The new tab explicitly presents separate re-optimized fixed scenarios and ignores sidebar filters; this prevents suggesting that changing a sidebar value rebuilt those scenarios.

## Data dictionary and publication

| File | Grain / units |
|---|---|
| forecast_predictions.csv | One model × UTC target hour; actual/prediction/bounds/errors in EUR/MWh, issue time, fold, training/calibration last target |
| forecast_scores.csv | Model × monthly fold; hours, MAE/RMSE, coverage fraction, mean width |
| forecast_overall.csv | Model across all tested hours; pooled metrics |
| forecast_diagnostics.csv | Fold/model scores plus heuristic coverage flag and prior-fold MAE change |
| scenarios.csv | One explicit scenario; power MW, costs/differences EUR, starts in local whole hours, eligible and changed days |
| constrained_schedule.csv | Selected 1 MW, EUR50/move, weekday 08–16 scenario; one eligible local date per row |
| decision_validation.json | Evaluation scope/counts and legacy cost reconciliation; not a claim of external CI success |

All reports are reproducible through `python -m energy_ops.pipeline`. Existing CI builds and tests on push and pull request. No live scheduled forecast, automatic external alert or incremental ingestion is enabled. The fixed-year source contract must be generalized and publication versions captured before such deployment. Outputs are not published transactionally as a group; rerun successfully before trusting a partial output directory.
