import numpy as np
import pandas as pd
import pytest
from energy_ops.forecast import hourly_prices, features, evaluate


def history():
    idx=pd.date_range('2025-01-01', '2025-06-01', inclusive='left',freq='h',tz='UTC')
    return pd.Series(50+20*np.sin(np.arange(len(idx))*2*np.pi/24),index=idx)


def test_hourly_mean_and_missing_quarter():
    idx=pd.date_range('2025-01-01',periods=8,freq='15min',tz='UTC')
    q=pd.DataFrame({'ts_utc':idx,'price_eur_mwh':[-10.,0.,10.,20.,30.,40.,50.,60.]})
    assert hourly_prices(q).tolist()==[5,45]
    with pytest.raises(ValueError): hourly_prices(q.drop(index=2))
    with pytest.raises(ValueError): hourly_prices(pd.concat([q,q.iloc[:1]]))
    q.loc[2,'price_eur_mwh']=np.inf
    with pytest.raises(ValueError): hourly_prices(q)


def test_features_exclude_unavailable_prices():
    y=history(); target=pd.Timestamp('2025-05-01',tz='UTC')
    original=features(y).loc[target]
    y.loc[target-pd.Timedelta(48, unit='h'):]=99999
    pd.testing.assert_series_equal(original,features(y).loc[target])


def test_training_calibration_and_predictions_do_not_see_future():
    y=history();start=pd.Timestamp('2025-05-01',tz='UTC')
    original,scores=evaluate(y,[start])
    y.loc[start-pd.Timedelta(48, unit='h'):]=99999
    changed,_=evaluate(y,[start])
    cols=['prediction','lower_90','upper_90']
    pd.testing.assert_frame_equal(original.loc[original.target_utc.eq(start),cols],changed.loc[changed.target_utc.eq(start),cols])
    assert (original.calibration_last_target+pd.Timedelta(1, unit='h')<=original.issue_utc).all()
    assert scores.hours.eq(31*24).all()
    assert scores.coverage_90.between(0,1).all()
    assert (original.lower_90<=original.upper_90).all()


def test_weekly_baseline_on_repeating_signal_is_exact():
    _,s=evaluate(history(),[pd.Timestamp('2025-05-01',tz='UTC')])
    assert s.loc[s.model.eq('weekly_seasonal'),'mae_eur_mwh'].iloc[0]<1e-10


def test_short_history_rejected():
    with pytest.raises(ValueError,match='Insufficient'):
        evaluate(history().iloc[-24:],[pd.Timestamp('2025-05-01',tz='UTC')])


def test_duckdb_microsecond_timestamp_resolution():
    idx=pd.date_range('2025-01-01',periods=8,freq='15min',tz='UTC').as_unit('us')
    q=pd.DataFrame({'ts_utc':idx,'price_eur_mwh':[10.]*8})
    assert hourly_prices(q).tolist()==[10.,10.]
