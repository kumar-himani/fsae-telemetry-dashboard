from fastapi.testclient import TestClient

from app.analysis import find_alerts, summarize, temperature_series
from app.filtering import filter_run
from app.main import SAMPLE_RUN, app
from app.telemetry import load_telemetry
from tests.test_filtering import make_run, warming

client = TestClient(app)


def analyze(run):
    filtered = filter_run(run)
    return summarize(run, filtered), find_alerts(run, filtered)


# ---------- Sample run ----------

def test_sample_summary():
    summary, _ = analyze(load_telemetry(SAMPLE_RUN))
    assert summary.peak_temp_c == 57.2
    assert summary.peak_sensor == "seg3_t2"
    assert summary.peak_segment == 3
    assert summary.margin_to_limit_c == 2.8
    assert max(summary.segment_peaks_c, key=summary.segment_peaks_c.get) == 3
    assert (summary.healthy_sensors, summary.noisy_sensors, summary.faulty_sensors) == (21, 1, 2)
    assert summary.soc_start_pct > summary.soc_end_pct


def test_peak_ignores_broken_readings():
    # seg2_t3 has noise spikes above 120 C, but the peak should come from real data
    summary, _ = analyze(load_telemetry(SAMPLE_RUN))
    assert summary.peak_temp_c < 60


def test_sample_alerts():
    _, alerts = analyze(load_telemetry(SAMPLE_RUN))
    levels = [a.level for a in alerts]
    assert "critical" not in levels
    assert {a.sensor for a in alerts if a.level == "warning"} >= {"seg3_t2", "seg3_t4"}
    assert {a.sensor for a in alerts if a.level == "sensor"} == {"seg2_t3", "seg4_t2", "seg6_t1"}
    # Warnings come before sensor alerts
    assert levels == sorted(levels, key=["critical", "warning", "sensor"].index)


# ---------- Alert rules ----------

def test_over_the_limit_is_critical():
    run = make_run({"seg1_t1": warming(50, 120, rate=0.1)})  # climbs from 50 to 61.9 C
    _, alerts = analyze(run)
    assert len(alerts) == 1
    assert alerts[0].level == "critical"
    assert alerts[0].peak_c == 61.9
    assert alerts[0].start_s == 50.0  # first reading at 55 C


def test_hovering_at_the_threshold_is_one_alert():
    values = [55.2 if i % 2 else 54.8 for i in range(60)]  # bouncing around 55 C
    _, alerts = analyze(make_run({"seg1_t1": values}))
    assert len(alerts) == 1
    assert (alerts[0].start_s, alerts[0].end_s) == (1.0, 59.0)


def test_separate_hot_stretches_far_apart_stay_separate():
    values = [56.0] * 10 + [40.0] * 60 + [56.0] * 10
    _, alerts = analyze(make_run({"seg1_t1": values}))
    assert [(a.start_s, a.end_s) for a in alerts] == [(0.0, 9.0), (70.0, 79.0)]


def test_cool_run_has_no_alerts():
    _, alerts = analyze(make_run({"seg1_t1": warming(25, 60), "seg1_t2": warming(26, 60)}))
    assert alerts == []


# ---------- Chart data ----------

def test_temperature_series_downsamples_and_uses_null_for_removed_readings():
    run = load_telemetry(SAMPLE_RUN)
    series = temperature_series(run, filter_run(run), every=10)
    assert len(series["time_s"]) == 151
    assert series["time_s"][:3] == [0.0, 10.0, 20.0]
    assert len(series["sensors"]) == 24
    assert all(v is None for v in series["sensors"]["seg6_t1"][60:])  # stuck from 520 s on
    assert series["limit_c"] == 60.0


# ---------- API ----------

def test_summary_endpoint():
    body = client.get("/api/runs/sample/summary").json()
    assert body["peak_temp_c"] == 57.2
    assert body["segment_peaks_c"]["3"] == 57.2


def test_alerts_endpoint():
    body = client.get("/api/runs/sample/alerts").json()
    assert body[0]["level"] == "warning"
    assert body[-1]["level"] == "sensor"


def test_temperatures_endpoint_validates_every():
    assert len(client.get("/api/runs/sample/temperatures?every=5").json()["time_s"]) == 301
    assert client.get("/api/runs/sample/temperatures?every=0").status_code == 422
