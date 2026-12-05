import math

import pandas as pd
from fastapi.testclient import TestClient

from app.filtering import filter_run
from app.main import SAMPLE_RUN, app
from app.telemetry import Sensor, TelemetryRun, load_telemetry


def make_run(columns: dict[str, list[float]]) -> TelemetryRun:
    """Build a small run at 1 sample per second from sensor columns like {"seg1_t1": [...]}."""
    length = len(next(iter(columns.values())))
    data = pd.DataFrame({
        "time_s": [float(t) for t in range(length)],
        "current_a": [50.0] * length,
        "pack_voltage_v": [380.0] * length,
        "soc_pct": [80.0] * length,
        **columns,
    })
    sensors = []
    for name in columns:
        segment, index = name.removeprefix("seg").split("_t")
        sensors.append(Sensor(name, int(segment), int(index)))
    return TelemetryRun(data=data, sensors=sensors)


def warming(start, length, rate=0.1):
    """Temperatures rising steadily, like a cell under load."""
    return [round(start + rate * i, 2) for i in range(length)]


def report(filtered, name):
    return next(r for r in filtered.reports if r.name == name)


# ---------- Sample run: finds exactly the three faulty sensors ----------

def test_sample_run_flags_the_injected_faults():
    filtered = filter_run(load_telemetry(SAMPLE_RUN))

    assert filtered.sensors_with_status("faulty") == ["seg4_t2", "seg6_t1"]
    assert filtered.sensors_with_status("noisy") == ["seg2_t3"]
    assert len(filtered.sensors_with_status("ok")) == 21

    assert report(filtered, "seg4_t2").out_of_range == 180   # dropouts reading -40
    assert report(filtered, "seg2_t3").out_of_range == 21    # 120+ C noise spikes
    assert report(filtered, "seg6_t1").stuck == 981          # frozen from t=520 to the end

    cleaned = filtered.data
    assert cleaned["seg4_t2"].min() > -20
    assert cleaned["seg2_t3"].max() < 100
    assert cleaned["seg6_t1"].iloc[600:].isna().all()


# ---------- Each failure type ----------

def test_out_of_range_readings_are_removed():
    values = warming(30, 20)
    values[5], values[12] = -40.0, 150.0
    filtered = filter_run(make_run({"seg1_t1": values}))

    r = report(filtered, "seg1_t1")
    assert r.out_of_range == 2
    assert math.isnan(filtered.data["seg1_t1"][5]) and math.isnan(filtered.data["seg1_t1"][12])


def test_spike_within_valid_range_is_removed():
    values = warming(30, 20)
    values[10] = values[10] + 12  # 12 C jump in one second, then back
    filtered = filter_run(make_run({"seg1_t1": values}))

    assert report(filtered, "seg1_t1").spikes == 1
    assert math.isnan(filtered.data["seg1_t1"][10])


def test_normal_heating_is_not_a_spike():
    filtered = filter_run(make_run({"seg1_t1": warming(30, 60, rate=0.5)}))
    assert report(filtered, "seg1_t1").status == "ok"


def test_stuck_sensor_is_caught_when_its_neighbors_keep_changing():
    length = 60
    stuck = warming(30, 10) + [31.0] * (length - 10)  # freezes after 10 s
    filtered = filter_run(make_run({
        "seg1_t1": stuck,
        "seg1_t2": warming(30, length),
        "seg1_t3": warming(30.5, length),
    }))

    r = report(filtered, "seg1_t1")
    assert r.status == "faulty"
    assert r.stuck == 50
    assert filtered.data["seg1_t1"].iloc[10:].isna().all()
    assert report(filtered, "seg1_t2").status == "ok"


def test_steady_segment_is_not_stuck():
    # Everything holding at the same temperature (for example, a car sitting in the pits)
    filtered = filter_run(make_run({
        "seg1_t1": [30.0] * 60,
        "seg1_t2": [30.2] * 60,
    }))
    assert filtered.sensors_with_status("ok") == ["seg1_t1", "seg1_t2"]


def test_lone_sensor_is_never_called_stuck():
    filtered = filter_run(make_run({"seg1_t1": [30.0] * 60}))
    assert report(filtered, "seg1_t1").stuck == 0


def test_missing_readings_are_not_counted_as_removed():
    values = warming(30, 20)
    values[3] = math.nan  # sensor simply didn't report
    filtered = filter_run(make_run({"seg1_t1": values}))
    r = report(filtered, "seg1_t1")
    assert r.status == "ok"
    assert r.valid_fraction == 1.0


def test_original_data_is_not_modified():
    values = warming(30, 20)
    values[5] = -40.0
    run = make_run({"seg1_t1": values})
    filter_run(run)
    assert run.data["seg1_t1"][5] == -40.0


# ---------- API ----------

def test_sensor_health_endpoint():
    response = TestClient(app).get("/api/runs/sample/sensors")
    assert response.status_code == 200
    by_name = {s["name"]: s for s in response.json()}
    assert len(by_name) == 24
    assert by_name["seg6_t1"]["status"] == "faulty"
    assert by_name["seg2_t3"]["status"] == "noisy"
    assert by_name["seg1_t1"] == {
        "name": "seg1_t1", "segment": 1, "status": "ok",
        "out_of_range": 0, "spikes": 0, "stuck": 0, "valid_fraction": 1.0,
    }
