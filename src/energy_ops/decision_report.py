"""Generate reproducible forecast evaluation and constrained scheduling outputs."""
from __future__ import annotations
import json
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from .forecast import hourly_prices, evaluate
from .scenarios import Scenario, optimize


def export_decision_reports(db: Path, out: Path) -> None:
    with duckdb.connect(str(db), read_only=True) as con:
        quarter = con.sql('select ts_utc, price_eur_mwh from fct_market_quarter order by ts_utc').df()
        old = con.sql('select sum(flexible_cost_eur_per_mw) from mart_schedule').fetchone()[0]
    predictions, scores = evaluate(hourly_prices(quarter))
    predictions.to_csv(out/'forecast_predictions.csv', index=False, float_format='%.8f')
    scores.to_csv(out/'forecast_scores.csv', index=False, float_format='%.8f')
    overall = predictions.groupby('model').agg(hours=('actual','size'), mae=('absolute_error','mean'),
        mse=('squared_error','mean'), coverage=('covered','mean'), width=('interval_width','mean')).reset_index()
    overall['rmse'] = np.sqrt(overall.pop('mse'))
    overall.to_csv(out/'forecast_overall.csv', index=False, float_format='%.8f')
    scenarios = []
    for power, shift, early, late, weekdays in [
        (1,0,6,18,False),(1,50,6,18,False),(1,150,6,18,False),
        (.1,50,6,18,False),(5,50,6,18,False),(1,50,8,16,False),(1,50,8,16,True)]:
        config = Scenario(power,shift,early,late,weekdays)
        result = optimize(quarter,config)
        if result.empty or result.net_difference_eur.min() < -1e-8:
            raise ValueError('Invalid or empty scenario')
        if shift == 0 and power == 1 and early == 6:
            if not np.isclose(result.energy_cost_eur.sum(),old,rtol=0,atol=.01):
                raise ValueError('Scenario does not reconcile with legacy dbt benchmark')
        scenarios.append({**config.__dict__, 'eligible_days':len(result),
            'changed_days':int(result.selected_hour.ne(8).sum()),
            'baseline_cost_eur':result.baseline_cost_eur.sum(),
            'total_cost_eur':result.total_cost_eur.sum(),
            'net_difference_eur':result.net_difference_eur.sum()})
        if config == Scenario(1,50,8,16,True):
            result.to_csv(out/'constrained_schedule.csv',index=False,float_format='%.8f')
    scenario_table = pd.DataFrame(scenarios)
    scenario_table.to_csv(out/'scenarios.csv',index=False,float_format='%.8f')
    # Diagnostic flags are evaluation observations, not production alerts.
    diagnostics = scores.copy()
    diagnostics['coverage_below_85pct'] = diagnostics.coverage_90 < .85
    diagnostics['mae_change_vs_previous_fold'] = diagnostics.groupby('model').mae_eur_mwh.pct_change()
    diagnostics.to_csv(out/'forecast_diagnostics.csv',index=False,float_format='%.8f')
    fig,axes=plt.subplots(1,2,figsize=(12,4),constrained_layout=True)
    for model,group in scores.groupby('model'):
        axes[0].plot(group.fold,group.mae_eur_mwh,marker='o',label=model)
        axes[1].plot(group.fold,group.coverage_90,marker='o',label=model)
    axes[0].set(title='48-hour price forecast evaluation',ylabel='MAE (EUR/MWh)')
    axes[1].set(title='Prior-residual interval coverage',ylabel='Observed coverage',ylim=(0,1))
    axes[1].axhline(.9,color='grey',linestyle='--',label='90% nominal')
    for ax in axes:
        ax.tick_params(axis='x',rotation=45)
        ax.legend(fontsize=8)
    plt.rcParams['svg.hashsalt']='energy-forecast'
    fig.savefig(out/'forecast_evaluation.svg',metadata={'Date':None})
    plt.close(fig)
    svg=out/'forecast_evaluation.svg'
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text().splitlines())+'\n')
    best=overall.sort_values('mae').iloc[0]
    lines=['# Forecast and constrained-operation review','',
        'Historical final-vintage evaluation; no live trading, profit or achieved savings claim.','',
        '## Forecast evidence','',
        'Hourly mean prices are evaluated 48 hours before the target interval. Monthly folds run May–December 2025 in UTC; the local-year extract ends at 23:00 UTC on 31 December, so the final UTC test month is one hour short.', '',
        '| Model | Hours | MAE EUR/MWh | RMSE EUR/MWh | 90% interval coverage | Mean width EUR/MWh |',
        '|---|---:|---:|---:|---:|---:|']
    for r in overall.itertuples():
        lines.append(f'| {r.model} | {r.hours} | {r.mae:.2f} | {r.rmse:.2f} | {r.coverage:.1%} | {r.width:.2f} |')
    lines += ['',f'The lowest aggregate MAE in this evaluation is from **{best.model}**. This retrospective comparison is not an independently validated deployment-selection result. No hyperparameters were selected using test outcomes.',
        '', 'Bands are calibrated from prior residuals and assessed empirically. Serial dependence and market shifts mean nominal 90% coverage is not guaranteed. Coverage below 85% is a diagnostic flag, not a statistical drift test.',
        '', '## Operating constraints and decisions','',
        '| MW | Change cost EUR/day | Starts | Weekdays only | Eligible days | Changed days | Net difference EUR |',
        '|---:|---:|---|---|---:|---:|---:|']
    for r in scenario_table.itertuples():
        lines.append(f'| {r.power_mw:g} | {r.shift_cost_eur:g} | {r.earliest}:00–{r.latest}:00 | {r.weekdays_only} | {r.eligible_days} | {r.changed_days} | {r.net_difference_eur:,.2f} |')
    lines += ['', 'The optimizer includes the fixed 08:00 baseline as an option. It moves only when the assumed energy benefit exceeds the move cost; ties prefer no move. Narrow windows and weekday calendars are illustrative operating constraints, not verified factory requirements.',
        '', 'The forecasts above do not drive these schedules. Scheduling still uses the historical delivery-day price curve, preserving its separate retrospective interpretation. Before a pilot: establish price exposure, capture publication vintages, agree staffing/maintenance constraints, and measure total cost on matched operating days. Grid fees, taxes, ramping and inter-day process coupling remain excluded.',
        '', 'See docs/decision_methodology.md for temporal cutoffs, formulas and limitations.']
    (out/'decision_summary.md').write_text('\n'.join(lines)+'\n')
    manifest={'scope':'historical 2025 snapshot; 48h hourly forecasts and independent constrained scheduling',
        'forecast_rows':len(predictions),'folds':scores.fold.nunique(),'models':sorted(scores.model.unique()),
        'scenario_count':len(scenario_table),'legacy_cost_reconciliation':'passed',
        'point_in_time_vintages_available':False,'live_scheduling_enabled':False}
    (out/'decision_validation.json').write_text(json.dumps(manifest,indent=2)+'\n')
