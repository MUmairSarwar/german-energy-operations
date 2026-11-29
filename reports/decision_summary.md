# Forecast and constrained-operation review

Historical final-vintage evaluation; no live trading, profit or achieved savings claim.

## Forecast evidence

Hourly mean prices are evaluated 48 hours before the target interval. Monthly folds run May–December 2025 in UTC; the local-year extract ends at 23:00 UTC on 31 December, so the final UTC test month is one hour short.

| Model | Hours | MAE EUR/MWh | RMSE EUR/MWh | 90% interval coverage | Mean width EUR/MWh |
|---|---:|---:|---:|---:|---:|
| last_observed | 5879 | 34.08 | 51.53 | 89.4% | 164.99 |
| ridge | 5879 | 28.61 | 41.08 | 88.3% | 124.95 |
| weekly_seasonal | 5879 | 29.97 | 46.95 | 88.4% | 141.97 |

The lowest aggregate MAE in this evaluation is from **ridge**. This retrospective comparison is not an independently validated deployment-selection result. No hyperparameters were selected using test outcomes.

Bands are calibrated from prior residuals and assessed empirically. Serial dependence and market shifts mean nominal 90% coverage is not guaranteed. Coverage below 85% is a diagnostic flag, not a statistical drift test.

## Operating constraints and decisions

| MW | Change cost EUR/day | Starts | Weekdays only | Eligible days | Changed days | Net difference EUR |
|---:|---:|---|---|---:|---:|---:|
| 1 | 0 | 6:00–18:00 | False | 365 | 365 | 51,364.94 |
| 1 | 50 | 6:00–18:00 | False | 365 | 296 | 34,619.80 |
| 1 | 150 | 6:00–18:00 | False | 365 | 151 | 11,926.48 |
| 0.1 | 50 | 6:00–18:00 | False | 365 | 1 | 24.51 |
| 5 | 50 | 6:00–18:00 | False | 365 | 353 | 238,818.26 |
| 1 | 50 | 8:00–16:00 | False | 365 | 288 | 33,368.08 |
| 1 | 50 | 8:00–16:00 | True | 261 | 222 | 26,152.43 |

The optimizer includes the fixed 08:00 baseline as an option. It moves only when the assumed energy benefit exceeds the move cost; ties prefer no move. Narrow windows and weekday calendars are illustrative operating constraints, not verified factory requirements.

The forecasts above do not drive these schedules. Scheduling still uses the historical delivery-day price curve, preserving its separate retrospective interpretation. Before a pilot: establish price exposure, capture publication vintages, agree staffing/maintenance constraints, and measure total cost on matched operating days. Grid fees, taxes, ramping and inter-day process coupling remain excluded.

See docs/decision_methodology.md for temporal cutoffs, formulas and limitations.
