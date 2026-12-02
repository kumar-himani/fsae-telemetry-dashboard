"""FastAPI backend for the FSAE telemetry dashboard.

The frontend (React + TypeScript) calls these endpoints under /api.
Run from the backend folder:  uvicorn app.main:app --reload
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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
