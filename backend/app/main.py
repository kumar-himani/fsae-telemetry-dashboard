"""FastAPI backend for the FSAE telemetry dashboard.

The frontend (React + TypeScript) calls these endpoints under /api.
Run from the backend folder:  uvicorn app.main:app --reload
"""

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.analysis import find_alerts, summarize, temperature_series
from app.filtering import FilteredRun, filter_run
from app.telemetry import TelemetryError, TelemetryRun, load_telemetry

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SAMPLE_RUN = DATA_DIR / "endurance-run.csv"

app = FastAPI(title="FSAE Telemetry API")

# Lets the Vite dev server (and the deployed frontend) call the API from the browser
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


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
