"""Exact enumeration for one independent four-hour daily process."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Scenario:
    power_mw: float = 1.
    shift_cost_eur: float = 0.
    earliest: int = 6
    latest: int = 18
    weekdays_only: bool = False

    def __post_init__(self):
        if not np.isfinite(self.power_mw) or self.power_mw <= 0:
            raise ValueError('Positive finite power required')
        if not np.isfinite(self.shift_cost_eur) or self.shift_cost_eur < 0:
            raise ValueError('Nonnegative finite shift cost required')
        if not isinstance(self.earliest, int) or not isinstance(self.latest, int) or not 0 <= self.earliest <= 8 <= self.latest <= 20:
            raise ValueError('Whole-hour window must include baseline 08:00 and finish by midnight')


def optimize(quarter: pd.DataFrame, scenario: Scenario) -> pd.DataFrame:
    frame = quarter[['ts_utc','price_eur_mwh']].copy()
    frame['ts_utc'] = pd.to_datetime(frame.ts_utc, utc=True)
    if frame.ts_utc.duplicated().any():
        raise ValueError('Duplicate timestamps')
    frame = frame.sort_values('ts_utc').set_index('ts_utc')
    local = frame.index.tz_convert('Europe/Berlin')
    rows = []
    for day in sorted(set(local.date)):
        if scenario.weekdays_only and pd.Timestamp(day).dayofweek >= 5:
            continue
        candidates = []
        for hour in range(scenario.earliest, scenario.latest+1):
            # Ambiguous/nonexistent local starts are ineligible, never silently shifted.
            start = (pd.Timestamp(day)+pd.Timedelta(hour, unit='h')).tz_localize('Europe/Berlin', ambiguous='NaT', nonexistent='NaT')
            if pd.isna(start):
                continue
            idx = pd.date_range(start.tz_convert('UTC'), periods=16, freq='15min')
            if (idx[-1]+pd.Timedelta(15, unit='min')).tz_convert('Europe/Berlin').date() > day and hour < 20:
                continue
            values = frame.price_eur_mwh.reindex(idx).to_numpy(dtype=float)
            if not np.isfinite(values).all():
                continue
            energy = float(values.sum()*.25*scenario.power_mw)
            candidates.append((hour, energy, energy+(scenario.shift_cost_eur if hour != 8 else 0)))
        if len(candidates) != scenario.latest-scenario.earliest+1:
            continue
        baseline = next(c[1] for c in candidates if c[0] == 8)
        # Prefer unchanged operation on equal total cost, then earliest alternative.
        hour, energy, total = min(candidates, key=lambda c:(c[2], c[0] != 8, c[0]))
        rows.append({'local_date': str(day), 'selected_hour': hour, 'baseline_cost_eur': baseline,
                     'energy_cost_eur': energy, 'shift_cost_eur': total-energy,
                     'total_cost_eur': total, 'net_difference_eur': baseline-total})
    return pd.DataFrame(rows, columns=['local_date','selected_hour','baseline_cost_eur','energy_cost_eur','shift_cost_eur','total_cost_eur','net_difference_eur'])
