"""Finding and removing unreliable temperature readings.

Real accumulator sensors fail in a few common ways. This module checks every reading for:

1. Out of range: a value no cell could actually reach during a run. A disconnected
   thermistor often reads a fixed extreme like -40 C, and electrical noise can produce
   readings above 100 C.
2. Spike: a single reading that jumps far away from its neighbors. Battery cells have a lot
   of thermal mass, so their temperature can't change by several degrees in one second.
3. Stuck: a sensor that keeps reporting the exact same value for a long time while the
   other sensors in its segment are clearly heating up or cooling down.

filter_run() returns a cleaned copy of the data (bad readings replaced with NaN) and a
report for each sensor saying what was found.
"""

import math
from dataclasses import dataclass

import pandas as pd

from app.telemetry import TelemetryRun

# A reading outside this range can't be a real cell temperature during a run.
VALID_RANGE_C = (-20.0, 100.0)

# A reading this far from the median of its neighbors is treated as a spike.
SPIKE_THRESHOLD_C = 5.0
SPIKE_WINDOW = 5  # samples, centered on the reading being checked

# A sensor is stuck if it reports the same value for this long while its segment
# neighbors change by at least STUCK_PEER_CHANGE_C over the same stretch.
STUCK_MIN_DURATION_S = 30.0
STUCK_PEER_CHANGE_C = 1.0

# A sensor with a few bad readings is "noisy". It's "faulty" if it got stuck or if
# more than this share of its readings were removed.
FAULTY_FRACTION = 0.05


@dataclass
class SensorReport:
    name: str
    segment: int
    status: str                # "ok", "noisy" (a few bad readings removed), or "faulty"
    out_of_range: int
    spikes: int
    stuck: int
    valid_fraction: float      # share of readings kept after filtering


@dataclass
class FilteredRun:
    data: pd.DataFrame         # same columns as the input; removed readings are NaN
    reports: list[SensorReport]

    def sensors_with_status(self, status: str) -> list[str]:
        return [r.name for r in self.reports if r.status == status]


def filter_run(run: TelemetryRun) -> FilteredRun:
    data = run.data.copy()
    segments = run.segments()
    stuck_window = _samples_for(STUCK_MIN_DURATION_S, run.sample_interval_s)

    # Pass 1: out-of-range readings. Remove these first so they don't distort the
    # neighbor medians used to find spikes.
    out_of_range = {}
    for sensor in run.sensors:
        values = data[sensor.name]
        mask = values.notna() & ((values < VALID_RANGE_C[0]) | (values > VALID_RANGE_C[1]))
        out_of_range[sensor.name] = mask
        data.loc[mask, sensor.name] = math.nan

    # Pass 2: spikes, checked against the median of nearby readings.
    spikes = {}
    for sensor in run.sensors:
        values = data[sensor.name]
        neighbors = values.rolling(SPIKE_WINDOW, center=True, min_periods=3).median()
        mask = (values - neighbors).abs() > SPIKE_THRESHOLD_C
        spikes[sensor.name] = mask
        data.loc[mask, sensor.name] = math.nan

    # Pass 3: stuck sensors, compared with the other sensors in the same segment.
    stuck = {}
    for sensor in run.sensors:
        peers = [name for name in segments[sensor.segment] if name != sensor.name]
        stuck[sensor.name] = _stuck_mask(data, sensor.name, peers, stuck_window)
    for name, mask in stuck.items():
        data.loc[mask, name] = math.nan

    reports = []
    for sensor in run.sensors:
        total = int(run.data[sensor.name].notna().sum())
        kept = int(data[sensor.name].notna().sum())
        valid_fraction = kept / total if total else 0.0
        counts = {
            "out_of_range": int(out_of_range[sensor.name].sum()),
            "spikes": int(spikes[sensor.name].sum()),
            "stuck": int(stuck[sensor.name].sum()),
        }
        if counts["stuck"] > 0 or (1 - valid_fraction) > FAULTY_FRACTION:
            status = "faulty"
        elif kept < total:
            status = "noisy"
        else:
            status = "ok"
        reports.append(SensorReport(
            name=sensor.name,
            segment=sensor.segment,
            status=status,
            valid_fraction=round(valid_fraction, 4),
            **counts,
        ))

    return FilteredRun(data=data, reports=reports)


def _samples_for(duration_s: float, interval_s: float) -> int:
    if interval_s <= 0:
        return 2
    return max(2, math.ceil(duration_s / interval_s))


def _stuck_mask(data: pd.DataFrame, name: str, peers: list[str], window: int) -> pd.Series:
    """Mark stretches where `name` repeats one value for `window`+ samples while its peers move."""
    values = data[name]
    mask = pd.Series(False, index=data.index)
    if not peers:
        return mask  # nothing to compare against, so we can't tell stuck from steady

    # Label each run of identical consecutive values
    run_id = (values != values.shift()).cumsum()
    peer_average = data[peers].mean(axis=1)

    for _, group in values.groupby(run_id):
        if len(group) < window or group.isna().all():
            continue
        peer_span = peer_average.loc[group.index]
        if peer_span.max() - peer_span.min() >= STUCK_PEER_CHANGE_C:
            mask.loc[group.index] = True
    return mask
