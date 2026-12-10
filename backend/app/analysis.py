"""Summaries, alerts, and chart data for a filtered telemetry run.

Formula SAE rules require the accumulator to keep every cell at or below 60 C. This module
works out how close the run came to that limit, raises alerts for sensors that got hot or
misbehaved, and packages the cleaned temperatures for the dashboard's charts.

Everything here uses the *filtered* data, so a broken sensor reading -40 C or 150 C never
shows up as a real temperature.
"""

from dataclasses import dataclass

import pandas as pd

from app.filtering import FilteredRun, SensorReport
from app.telemetry import TelemetryError, TelemetryRun

LIMIT_C = 60.0    # Formula SAE maximum cell temperature
WARNING_C = 55.0  # early warning so the team can react before the limit
HYSTERESIS_C = 1.0  # once hot, a sensor must cool this far below the threshold before the stretch ends
MAX_GAP_S = 30.0    # stretches closer together than this are merged into one alert


@dataclass
class Alert:
    level: str          # "critical", "warning", or "sensor"
    sensor: str
    segment: int
    start_s: float
    end_s: float
    peak_c: float | None
    message: str


@dataclass
class RunSummary:
    duration_s: float
    peak_temp_c: float
    peak_sensor: str
    peak_segment: int
    peak_time_s: float
    margin_to_limit_c: float
    time_above_warning_s: float
    segment_peaks_c: dict[int, float]
    max_current_a: float
    min_pack_voltage_v: float
    soc_start_pct: float
    soc_end_pct: float
    healthy_sensors: int
    noisy_sensors: int
    faulty_sensors: int


def sensor_columns(run: TelemetryRun) -> list[str]:
    return [s.name for s in run.sensors]


def summarize(run: TelemetryRun, filtered: FilteredRun) -> RunSummary:
    temps = filtered.data[sensor_columns(run)]
    time = filtered.data["time_s"]
    if not temps.notna().any().any():
        raise TelemetryError(["No usable temperature readings were left after removing bad data."])

    peak_by_sensor = temps.max()
    peak_sensor = str(peak_by_sensor.idxmax())
    peak_row = temps[peak_sensor].idxmax()
    segment_of = {s.name: s.segment for s in run.sensors}

    segment_peaks = {
        segment: round(float(temps[names].max().max()), 1)
        for segment, names in run.segments().items()
        if temps[names].notna().any().any()
    }

    hottest_each_sample = temps.max(axis=1)
    interval = run.sample_interval_s
    time_above_warning = float((hottest_each_sample >= WARNING_C).sum() * interval)

    statuses = [r.status for r in filtered.reports]

    return RunSummary(
        duration_s=run.duration_s,
        peak_temp_c=round(float(peak_by_sensor.max()), 1),
        peak_sensor=peak_sensor,
        peak_segment=segment_of[peak_sensor],
        peak_time_s=float(time[peak_row]),
        margin_to_limit_c=round(LIMIT_C - float(peak_by_sensor.max()), 1),
        time_above_warning_s=time_above_warning,
        segment_peaks_c=segment_peaks,
        max_current_a=round(float(filtered.data["current_a"].max()), 1),
        min_pack_voltage_v=round(float(filtered.data["pack_voltage_v"].min()), 1),
        soc_start_pct=round(float(filtered.data["soc_pct"].iloc[0]), 1),
        soc_end_pct=round(float(filtered.data["soc_pct"].iloc[-1]), 1),
        healthy_sensors=statuses.count("ok"),
        noisy_sensors=statuses.count("noisy"),
        faulty_sensors=statuses.count("faulty"),
    )


def find_alerts(run: TelemetryRun, filtered: FilteredRun) -> list[Alert]:
    """Temperature alerts for hot stretches, plus sensor alerts for noisy or faulty sensors."""
    alerts: list[Alert] = []
    time = filtered.data["time_s"]

    for sensor in run.sensors:
        values = filtered.data[sensor.name]
        for start, end, peak in _hot_stretches(time, values, WARNING_C):
            critical = peak >= LIMIT_C
            alerts.append(Alert(
                level="critical" if critical else "warning",
                sensor=sensor.name,
                segment=sensor.segment,
                start_s=start,
                end_s=end,
                peak_c=round(peak, 1),
                message=(
                    f"{sensor.name} reached {peak:.1f} °C, "
                    + ("over the 60 °C limit." if critical else f"{LIMIT_C - peak:.1f} °C below the 60 °C limit.")
                ),
            ))

    reports = {r.name: r for r in filtered.reports}
    for sensor in run.sensors:
        report = reports[sensor.name]
        if report.status == "ok":
            continue
        removed = run.data[sensor.name].notna() & filtered.data[sensor.name].isna()
        removed_times = time[removed]
        alerts.append(Alert(
            level="sensor",
            sensor=sensor.name,
            segment=sensor.segment,
            start_s=float(removed_times.iloc[0]),
            end_s=float(removed_times.iloc[-1]),
            peak_c=None,
            message=_sensor_message(report),
        ))

    order = {"critical": 0, "warning": 1, "sensor": 2}
    return sorted(alerts, key=lambda a: (order[a.level], a.start_s, a.sensor))


def temperature_series(run: TelemetryRun, filtered: FilteredRun, every: int = 1) -> dict:
    """Cleaned data for the charts, keeping every `every`-th sample to shrink the response."""
    every = max(1, every)
    data = filtered.data.iloc[::every]
    temps = data[sensor_columns(run)]

    def as_list(series: pd.Series) -> list[float | None]:
        return [None if pd.isna(v) else round(float(v), 2) for v in series]

    return {
        "time_s": as_list(data["time_s"]),
        "current_a": as_list(data["current_a"]),
        "soc_pct": as_list(data["soc_pct"]),
        "pack_max_c": as_list(temps.max(axis=1)),
        "pack_avg_c": as_list(temps.mean(axis=1)),
        "pack_min_c": as_list(temps.min(axis=1)),
        "sensors": {name: as_list(temps[name]) for name in temps.columns},
        "limit_c": LIMIT_C,
        "warning_c": WARNING_C,
    }


def _hot_stretches(time: pd.Series, values: pd.Series, threshold: float):
    """Yield (start_s, end_s, peak) for each stretch where a sensor runs hot.

    A stretch starts when the value reaches `threshold` and only ends once it cools
    HYSTERESIS_C below it, so a temperature hovering right at the threshold doesn't
    create dozens of tiny alerts. Stretches less than MAX_GAP_S apart are merged.
    """
    stretches = []
    start = end = None
    peak = float("-inf")
    for t, value in zip(time, values):
        if pd.isna(value):
            continue
        still_hot = value >= threshold - HYSTERESIS_C if start is not None else value >= threshold
        if still_hot:
            if start is None:
                start, peak = t, value
            end, peak = t, max(peak, value)
        elif start is not None:
            stretches.append([float(start), float(end), float(peak)])
            start = None
    if start is not None:
        stretches.append([float(start), float(end), float(peak)])

    merged = []
    for stretch in stretches:
        if merged and stretch[0] - merged[-1][1] <= MAX_GAP_S:
            merged[-1][1] = stretch[1]
            merged[-1][2] = max(merged[-1][2], stretch[2])
        else:
            merged.append(stretch)
    return [tuple(m) for m in merged]


def _sensor_message(report: SensorReport) -> str:
    problems = []
    if report.stuck:
        problems.append(f"stopped updating for {report.stuck} readings")
    if report.out_of_range:
        problems.append(f"{report.out_of_range} impossible readings")
    if report.spikes:
        problems.append(f"{report.spikes} sudden spikes")
    kept = f"{report.valid_fraction:.0%} of readings kept"
    label = "is faulty" if report.status == "faulty" else "is noisy"
    return f"{report.name} {label}: {', '.join(problems)} ({kept})."
