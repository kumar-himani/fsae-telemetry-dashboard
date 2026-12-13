"""FastAPI backend for the FSAE telemetry dashboard.

The frontend (React + TypeScript) calls these endpoints under /api.
Run from the backend folder:  uvicorn app.main:app --reload
"""

import math
import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.analysis import find_alerts, summarize, temperature_series
from app.filtering import FilteredRun, filter_run
from app.telemetry import TelemetryError, TelemetryRun, load_telemetry

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SAMPLE_RUN = DATA_DIR / "endurance-run.csv"

DEV_ORIGIN = "http://localhost:5173"


def allowed_origins(env_value: str | None) -> list[str]:
    """Websites allowed to call the API from a browser.

    Always includes the Vite dev server. In production, FRONTEND_ORIGINS holds the
    deployed frontend's address, e.g. "https://fsae-telemetry-dashboard.vercel.app".
    Several can be separated with commas.
    """
    origins = [DEV_ORIGIN]
    for origin in (env_value or "").split(","):
        origin = origin.strip().rstrip("/")
        if origin and origin not in origins:
            origins.append(origin)
    return origins


app = FastAPI(title="FSAE Telemetry API")

# Lets the Vite dev server and the deployed frontend call the API from the browser
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(os.environ.get("FRONTEND_ORIGINS")),
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/", include_in_schema=False)
def root():
    """Send vistors to the bare backend address to the interactive API docs."""
    return RedirectResponse("/docs")


@app.get("/api/health")
def health():
    """Simple check the frontend uses to show whether the backend is running."""
    return {"status": "ok", "sample_data_available": SAMPLE_RUN.exists()}


class SegmentInfo(BaseModel):
    segment: int
    sensors: list[str]


class RunInfo(BaseModel):
    """Overview of a telemetry run: how long it is and which sensors it has."""
    name: str
    sample_count: int
    duration_s: float
    sample_interval_s: float
    segments: list[SegmentInfo]
    warnings: list[str]


def describe_run(name: str, run: TelemetryRun) -> RunInfo:
    return RunInfo(
        name=name,
        sample_count=run.sample_count,
        duration_s=run.duration_s,
        sample_interval_s=run.sample_interval_s,
        segments=[SegmentInfo(segment=seg, sensors=names) for seg, names in run.segments().items()],
        warnings=run.warnings,
    )


@lru_cache(maxsize=1)
def sample_run() -> TelemetryRun:
    """The bundled sample run, loaded once and reused."""
    return load_telemetry(SAMPLE_RUN)


@app.get("/api/runs/sample", response_model=RunInfo)
def get_sample_run():
    """Overview of the bundled sample endurance run."""
    try:
        return describe_run("Sample endurance run", sample_run())
    except (FileNotFoundError, TelemetryError) as e:
        raise HTTPException(status_code=500, detail=f"Sample data couldn't be loaded: {e}")


class SensorHealth(BaseModel):
    name: str
    segment: int
    status: str
    out_of_range: int
    spikes: int
    stuck: int
    valid_fraction: float


@lru_cache(maxsize=1)
def filtered_sample_run() -> FilteredRun:
    return filter_run(sample_run())


def load_sample() -> tuple[TelemetryRun, FilteredRun]:
    try:
        return sample_run(), filtered_sample_run()
    except (FileNotFoundError, TelemetryError) as e:
        raise HTTPException(status_code=500, detail=f"Sample data couldn't be loaded: {e}")


@app.get("/api/runs/sample/sensors", response_model=list[SensorHealth])
def get_sample_sensor_health():
    """Which sensors in the sample run are healthy, noisy, or faulty, and why."""
    _, filtered = load_sample()
    return [SensorHealth(**vars(report)) for report in filtered.reports]


class Summary(BaseModel):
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


class AlertOut(BaseModel):
    level: str
    sensor: str
    segment: int
    start_s: float
    end_s: float
    peak_c: float | None
    message: str


class Temperatures(BaseModel):
    time_s: list[float | None]
    current_a: list[float | None]
    soc_pct: list[float | None]
    pack_max_c: list[float | None]
    pack_avg_c: list[float | None]
    pack_min_c: list[float | None]
    sensors: dict[str, list[float | None]]
    limit_c: float
    warning_c: float


@app.get("/api/runs/sample/summary", response_model=Summary)
def get_sample_summary():
    """Headline numbers for the run: peak temperature, margin to the 60 C limit, and more."""
    run, filtered = load_sample()
    return Summary(**vars(summarize(run, filtered)))


@app.get("/api/runs/sample/alerts", response_model=list[AlertOut])
def get_sample_alerts():
    """Hot stretches (warning at 55 C, critical at 60 C) and noisy or faulty sensors."""
    run, filtered = load_sample()
    return [AlertOut(**vars(alert)) for alert in find_alerts(run, filtered)]


@app.get("/api/runs/sample/temperatures", response_model=Temperatures)
def get_sample_temperatures(every: int = Query(1, ge=1, le=60, description="Keep every Nth sample")):
    """Cleaned temperatures over time for the charts. Removed readings come back as null."""
    run, filtered = load_sample()
    return temperature_series(run, filtered, every)



# ---------- Full analysis: one request with everything the dashboard needs ----------

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
CHART_POINTS = 400                   # downsample charts to about this many points


class Analysis(BaseModel):
    run: RunInfo
    summary: Summary
    alerts: list[AlertOut]
    sensors: list[SensorHealth]
    temperatures: Temperatures


def analyze(name: str, run: TelemetryRun, filtered: FilteredRun | None = None) -> Analysis:
    filtered = filtered or filter_run(run)
    every = max(1, math.ceil(run.sample_count / CHART_POINTS))
    return Analysis(
        run=describe_run(name, run),
        summary=Summary(**vars(summarize(run, filtered))),
        alerts=[AlertOut(**vars(a)) for a in find_alerts(run, filtered)],
        sensors=[SensorHealth(**vars(r)) for r in filtered.reports],
        temperatures=Temperatures(**temperature_series(run, filtered, every)),
    )


@app.get("/api/runs/sample/analysis", response_model=Analysis)
def get_sample_analysis():
    """Everything for the sample run in one response."""
    run, filtered = load_sample()
    return analyze("Sample endurance run", run, filtered)


@app.get("/api/runs/sample/csv")
def download_sample_csv():
    """The sample CSV, so people can see the expected format."""
    return FileResponse(SAMPLE_RUN, media_type="text/csv", filename="sample-endurance-run.csv")


@app.post("/api/runs/analyze", response_model=Analysis)
async def analyze_upload(file: UploadFile = File(..., description="A telemetry CSV")):
    """Analyze an uploaded CSV. The file is processed in memory and never saved."""
    contents = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(contents) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="That file is over 10 MB. Try a shorter run.")

    try:
        run = load_telemetry(contents)
        return analyze(file.filename or "Uploaded run", run)
    except TelemetryError as e:
        # 422 = the file arrived fine but its contents can't be used
        raise HTTPException(status_code=422, detail={"message": "That file couldn't be analyzed.", "problems": e.problems})
