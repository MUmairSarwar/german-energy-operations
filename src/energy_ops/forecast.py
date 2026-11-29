"""Historical hourly price forecasting with explicit 48-hour information cutoffs.

Final-vintage prices only: temporal splits do not establish point-in-time data availability.
No realized generation/load features and no forecast-driven trading claims.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

HORIZON = pd.Timedelta(48, unit='h')


def hourly_prices(quarter: pd.DataFrame) -> pd.Series:
    frame = quarter[['ts_utc', 'price_eur_mwh']].copy()
    frame['ts_utc'] = pd.to_datetime(frame.ts_utc, utc=True).dt.as_unit('ns')
    if frame.ts_utc.duplicated().any():
        raise ValueError('Duplicate price timestamp')
    frame = frame.sort_values('ts_utc').set_index('ts_utc')
    if len(frame) == 0 or not np.isfinite(frame.price_eur_mwh).all():
        raise ValueError('Prices must be nonempty and finite')
    expected = pd.date_range(frame.index.min(), frame.index.max(), freq='15min')
    if not frame.index.equals(expected) or ((frame.index.asi8 % (15*60*10**9)) != 0).any():
        raise ValueError('Continuous aligned quarter-hours required')
    grouped = frame.price_eur_mwh.resample('h')
    if not grouped.count().eq(4).all():
        raise ValueError('Each hour requires four quarters')
    return grouped.mean()


def features(prices: pd.Series) -> pd.DataFrame:
    """Use only values strictly before target minus 48 hours.

    lag_49 is the last complete hourly interval at issue time; lag_168 is
    the same UTC hour one week earlier. UTC lags do not adjust for DST.
    """
    x = pd.DataFrame(index=prices.index)
    x['lag_49'] = prices.shift(49)
    x['lag_168'] = prices.shift(168)
    x['past_day_mean'] = prices.shift(49).rolling(24).mean()
    local = prices.index.tz_convert('Europe/Berlin')
    x['hour_sin'] = np.sin(2*np.pi*local.hour/24)
    x['hour_cos'] = np.cos(2*np.pi*local.hour/24)
    x['weekday_sin'] = np.sin(2*np.pi*local.dayofweek/7)
    x['weekday_cos'] = np.cos(2*np.pi*local.dayofweek/7)
    return x


def fit_predict(x_train: np.ndarray, y_train: np.ndarray, x: np.ndarray, alpha: float = 10.) -> np.ndarray:
    """Fixed ridge penalty; fit scaling on training data only, unpenalized intercept."""
    mean, scale = x_train.mean(axis=0), x_train.std(axis=0)
    scale = np.where(scale > 0, scale, 1.)
    train = np.column_stack([np.ones(len(x_train)), (x_train-mean)/scale])
    test = np.column_stack([np.ones(len(x)), (x-mean)/scale])
    penalty = np.eye(train.shape[1])*alpha
    penalty[0,0] = 0
    return test @ np.linalg.solve(train.T @ train + penalty, train.T @ y_train)


def evaluate(prices: pd.Series, starts: list[pd.Timestamp] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Expanding training, 28-day prior calibration, monthly untouched evaluation.

    Leave 48h between training/calibration and calibration/test labels so those
    hourly outcomes have completed by the earliest subsequent issue time.
    """
    x = features(prices)
    available = x.notna().all(axis=1)
    x, y = x.loc[available], prices.loc[available]
    if starts is None:
        starts = list(pd.date_range('2025-05-01', '2025-12-01', freq='MS', tz='UTC'))
    outputs = []
    for start in starts:
        start = pd.Timestamp(start)
        if start.tzinfo is None:
            raise ValueError('Fold boundaries must be timezone-aware')
        cal_end = start-HORIZON
        cal_start = cal_end-pd.Timedelta(28, unit='D')
        train_end = cal_start-HORIZON
        train = x.index < train_end
        cal = (x.index >= cal_start) & (x.index < cal_end)
        test = (x.index >= start) & (x.index < start+pd.offsets.MonthBegin(1))
        if train.sum() < 24*30 or cal.sum() != 24*28 or not test.any():
            raise ValueError('Insufficient history for training/calibration/test split')
        for model in ['last_observed', 'weekly_seasonal', 'ridge']:
            if model == 'ridge':
                cal_pred = fit_predict(x.loc[train].values, y.loc[train].values, x.loc[cal].values)
                pred = fit_predict(x.loc[train].values, y.loc[train].values, x.loc[test].values)
            else:
                col = 'lag_49' if model == 'last_observed' else 'lag_168'
                cal_pred, pred = x.loc[cal,col].values, x.loc[test,col].values
            errors = np.abs(y.loc[cal].values-cal_pred)
            # Finite-sample quantile; time dependence means no iid coverage guarantee.
            level = min(1., np.ceil((len(errors)+1)*.9)/len(errors))
            radius = float(np.quantile(errors, level, method='higher'))
            result = pd.DataFrame({'target_utc': x.index[test], 'actual': y.loc[test].values,
                'prediction': pred, 'lower_90': pred-radius, 'upper_90': pred+radius,
                'model': model, 'fold': start.strftime('%Y-%m'),
                'train_last_target': x.index[train].max(),
                'calibration_last_target': x.index[cal].max()})
            result['issue_utc'] = result.target_utc-HORIZON
            outputs.append(result)
    if not outputs:
        raise ValueError('At least one fold required')
    predictions = pd.concat(outputs, ignore_index=True)
    predictions['absolute_error'] = (predictions.actual-predictions.prediction).abs()
    predictions['squared_error'] = (predictions.actual-predictions.prediction)**2
    predictions['covered'] = predictions.actual.between(predictions.lower_90, predictions.upper_90)
    predictions['interval_width'] = predictions.upper_90-predictions.lower_90
    scores = predictions.groupby(['fold','model']).agg(
        hours=('actual','size'), mae_eur_mwh=('absolute_error','mean'),
        mse=('squared_error','mean'), coverage_90=('covered','mean'),
        mean_width_eur_mwh=('interval_width','mean')).reset_index()
    scores['rmse_eur_mwh'] = np.sqrt(scores.pop('mse'))
    return predictions, scores
