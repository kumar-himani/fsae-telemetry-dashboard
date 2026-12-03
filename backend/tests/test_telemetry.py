import pytest
from fastapi.testclient import TestClient

from app.main import SAMPLE_RUN, app
from app.telemetry import TelemetryError, load_telemetry

HEADER = "time_s,current_a,pack_voltage_v,soc_pct,seg1_t1,seg1_t2,seg2_t1"


def csv(*rows, header=HEADER):
    return "\n".join([header, *rows]) + "\n"


def problems_for(text):
    with pytest.raises(TelemetryError) as error:
        load_telemetry(text)
    return error.value.problems


# ---------- Valid files ----------

def test_sample_run_loads():
    run = load_telemetry(SAMPLE_RUN)
    assert run.sample_count == 1501
    assert run.duration_s == 1500
    assert run.sample_interval_s == 1
    assert len(run.sensors) == 24
    assert list(run.segments()) == [1, 2, 3, 4, 5, 6]
    assert run.segments()[3] == ["seg3_t1", "seg3_t2", "seg3_t3", "seg3_t4"]
    assert run.warnings == []


def test_small_valid_file():
    run = load_telemetry(csv("0,10,400,100,25,25.5,26", "1,12,399.5,99.9,25.2,25.6,26.1"))
    assert run.sample_count == 2
    assert run.data["seg1_t2"].tolist() == [25.5, 25.6]


def test_blank_sensor_reading_is_allowed():
    run = load_telemetry(csv("0,10,400,100,25,,26", "1,12,399,99.9,25.2,25.6,26.1"))
    assert run.data["seg1_t2"].isna().tolist() == [True, False]


def test_unknown_columns_are_ignored_with_a_warning():
    run = load_telemetry(csv("0,10,400,100,25,25,26,hello",
                             header=HEADER + ",driver_notes"))
    assert "driver_notes" not in run.data.columns
    assert "driver_notes" in run.warnings[0]


def test_sensor_with_no_readings_gets_a_warning():
    run = load_telemetry(csv("0,10,400,100,25,,26", "1,12,399,99.9,25.2,,26.1"))
    assert "seg1_t2" in run.warnings[0]


def test_segments_sort_numerically():
    header = "time_s,current_a,pack_voltage_v,soc_pct,seg10_t1,seg2_t2,seg2_t1"
    run = load_telemetry(csv("0,1,400,100,25,25,25", header=header))
    assert run.segments() == {2: ["seg2_t1", "seg2_t2"], 10: ["seg10_t1"]}


def test_accepts_bytes_with_excel_bom():
    run = load_telemetry(("﻿" + csv("0,10,400,100,25,25,26")).encode("utf-8"))
    assert run.sample_count == 1


# ---------- Invalid files ----------

def test_missing_required_column():
    problems = problems_for(csv("0,400,100,25,25,26", header="time_s,pack_voltage_v,soc_pct,seg1_t1,seg1_t2,seg2_t1"))
    assert problems == ["Missing required column(s): current_a."]


def test_no_sensor_columns():
    problems = problems_for(csv("0,10,400,100", header="time_s,current_a,pack_voltage_v,soc_pct"))
    assert "No temperature sensor columns" in problems[0]


def test_text_in_a_number_column_reports_row_and_column():
    problems = problems_for(csv("0,10,400,100,25,25,26", "1,abc,399,99.9,25,25,26"))
    assert problems == ["Row 3, column current_a: 'abc' is not a number."]


def test_blank_required_value():
    problems = problems_for(csv("0,10,,100,25,25,26"))
    assert problems == ["Row 2, column pack_voltage_v: blank is not a number."]


def test_time_must_increase():
    problems = problems_for(csv("0,1,400,100,25,25,25", "5,1,400,100,25,25,25", "3,1,400,100,25,25,25"))
    assert problems == ["Row 4: time_s must keep increasing, but it goes from 5 to 3."]


def test_error_list_is_capped():
    rows = [f"{i},oops,400,100,25,25,25" for i in range(30)]
    problems = problems_for(csv(*rows))
    assert len(problems) == 11
    assert problems[-1].startswith("Stopped after 10 problems")


def test_header_only_and_empty_files():
    assert problems_for(HEADER + "\n") == ["The file has a header but no data rows."]
    assert problems_for(b"") == ["The file is empty."]


# ---------- API ----------

def test_sample_run_endpoint():
    response = TestClient(app).get("/api/runs/sample")
    assert response.status_code == 200
    body = response.json()
    assert body["sample_count"] == 1501
    assert body["duration_s"] == 1500
    assert body["segments"][0] == {"segment": 1, "sensors": ["seg1_t1", "seg1_t2", "seg1_t3", "seg1_t4"]}
    assert len(body["segments"]) == 6
