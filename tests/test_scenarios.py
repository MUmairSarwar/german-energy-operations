import numpy as np
import pandas as pd
import pytest
from energy_ops.scenarios import Scenario,optimize


def curve(day='2025-01-02'):
    start=pd.Timestamp(day,tz='Europe/Berlin')
    end=(pd.Timestamp(day)+pd.Timedelta(1, unit='D')).tz_localize('Europe/Berlin')
    idx=pd.date_range(start,end,inclusive='left',freq='15min').tz_convert('UTC')
    hours=idx.tz_convert('Europe/Berlin').hour
    return pd.DataFrame({'ts_utc':idx,'price_eur_mwh':np.where((hours>=12)&(hours<16),-20.,100.)})


def test_net_objective_and_fallback():
    r=optimize(curve(),Scenario(1,50)).iloc[0]
    assert r.selected_hour==12 and r.net_difference_eur==430
    r=optimize(curve(),Scenario(1,500)).iloc[0]
    assert r.selected_hour==8 and r.net_difference_eur==0


def test_tie_prefers_baseline_and_power_scales():
    assert optimize(curve(),Scenario(1,480)).iloc[0].selected_hour==8
    one=optimize(curve(),Scenario()).iloc[0]
    two=optimize(curve(),Scenario(2)).iloc[0]
    assert two.net_difference_eur==2*one.net_difference_eur


def test_weekdays_and_window_constraints():
    assert optimize(curve('2025-01-04'),Scenario(weekdays_only=True)).empty
    assert optimize(curve(),Scenario(earliest=8,latest=8)).iloc[0].selected_hour==8


@pytest.mark.parametrize('day',['2025-03-30','2025-10-26'])
def test_dst_days_use_physical_four_hour_blocks(day):
    r=optimize(curve(day),Scenario()).iloc[0]
    assert r.energy_cost_eur==-80 and r.selected_hour==12


def test_missing_price_excludes_day():
    q=curve();q.loc[q.index[40],'price_eur_mwh']=np.nan
    assert optimize(q,Scenario()).empty


@pytest.mark.parametrize('kwargs',[{'power_mw':0},{'power_mw':float('inf')},{'shift_cost_eur':-1},{'earliest':9},{'latest':21}])
def test_bad_configuration_rejected(kwargs):
    with pytest.raises(ValueError): Scenario(**kwargs)
