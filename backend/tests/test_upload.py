from fastapi.testclient import TestClient

from app.main import MAX_UPLOAD_BYTES, SAMPLE_RUN, app

client = TestClient(app)


def upload(contents: bytes, name="run.csv"):
    return client.post("/api/runs/analyze", files={"file": (name, contents, "text/csv")})


def test_sample_analysis_has_everything():
    body = client.get("/api/runs/sample/analysis").json()
    assert set(body) == {"run", "summary", "alerts", "sensors", "temperatures"}
    assert body["summary"]["peak_temp_c"] == 57.2
    assert len(body["sensors"]) == 24
    # Charts are downsampled to about 400 points: 1,501 samples, every 4th one
    assert len(body["temperatures"]["time_s"]) == 376


def test_uploading_the_sample_gives_the_same_results():
    body = upload(SAMPLE_RUN.read_bytes(), name="my-run.csv")
    assert body.status_code == 200
    data = body.json()
    assert data["run"]["name"] == "my-run.csv"
    assert data["summary"]["peak_temp_c"] == 57.2
    assert {a["sensor"] for a in data["alerts"] if a["level"] == "sensor"} == {"seg2_t3", "seg4_t2", "seg6_t1"}


def test_small_upload():
    csv = b"time_s,current_a,pack_voltage_v,soc_pct,seg1_t1,seg1_t2\n0,10,400,100,30,31\n1,20,399,99.9,30.5,31.2\n"
    response = upload(csv)
    assert response.status_code == 200
    assert response.json()["summary"]["peak_temp_c"] == 31.2


def test_bad_file_lists_every_problem():
    csv = b"time_s,current_a,seg1_t1\n0,abc,30\n"
    response = upload(csv)
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["message"] == "That file couldn't be analyzed."
    assert detail["problems"] == ["Missing required column(s): pack_voltage_v, soc_pct."]


def test_file_with_only_broken_readings():
    csv = b"time_s,current_a,pack_voltage_v,soc_pct,seg1_t1\n0,10,400,100,-40\n1,10,400,100,-40\n"
    response = upload(csv)
    assert response.status_code == 422
    assert "No usable temperature readings" in response.json()["detail"]["problems"][0]


def test_empty_and_oversized_files():
    assert upload(b"").status_code == 422
    assert upload(b"x" * (MAX_UPLOAD_BYTES + 1)).status_code == 413


def test_sample_csv_download():
    response = client.get("/api/runs/sample/csv")
    assert response.status_code == 200
    assert response.text.startswith("time_s,current_a,pack_voltage_v,soc_pct,seg1_t1")
    assert "sample-endurance-run.csv" in response.headers["content-disposition"]
