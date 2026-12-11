# FSAE Accumulator Telemetry Dashboard

[![CI](https://github.com/kumar-himani/fsae-telemetry-dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/kumar-himani/fsae-telemetry-dashboard/actions/workflows/ci.yml)

A dashboard for checking battery temperatures after a Formula SAE Electric endurance run. It cleans up bad sensor readings, flags cells that got close to the temperature limit, and lets you replay the run segment by segment.

**Live demo: [fsae-telemetry-dashboard.vercel.app](https://fsae-telemetry-dashboard.vercel.app)**
(The backend is on a free server that sleeps when idle, so the first load can take up to a minute.)

![Dashboard showing summary cards and the pack temperature chart](docs/dashboard.png)

## Why I built it

I'm the High Voltage lead on Yale Bulldog Racing, our Formula SAE Electric team. After a run, the question is always the same: how hot did the accumulator get, which cells, and can we trust the sensors that said so? Scrolling through a spreadsheet with 24 temperature columns doesn't answer that quickly, so I built a tool that does.

The sample run is **simulated**. Real team data can't be public, so `backend/scripts/generate_telemetry.py` generates a realistic 25-minute endurance run (6 segments with 4 sensors each, a driver change, and three planted sensor faults) from a fixed seed.

## Features

- **Bad readings are filtered out before anything is calculated.** Each sensor is checked for impossible values, sudden spikes compared to its own recent readings, and getting stuck while the other sensors in its segment keep changing. Every sensor is marked ok, noisy, or faulty.
- **Alerts at 55 °C (warning) and 60 °C (limit)**, with hysteresis so a reading hovering around the line doesn't create dozens of tiny alerts.
- **A heatmap of the pack** at any moment, with a slider, play button, and "jump to peak." Clicking "View in heatmap" on an alert takes you to that moment.
- **Upload your own CSV.** It's validated, filtered, and analyzed in memory and never saved. A bad file gets a list of every problem at once.

![Segment heatmap at the hottest point of the run](docs/heatmap.png)

![Alerts list with temperature and sensor alerts](docs/alerts.png)

![Error message listing a missing column in an uploaded file](docs/upload-error.png)

## How it's built

| Part | Tech | What it does |
| --- | --- | --- |
| `backend/` | Python, FastAPI, pandas, pytest | Loads and validates CSVs, filters sensor faults, finds alerts, serves the JSON API |
| `frontend/` | TypeScript, React, Vite, Recharts, Vitest | Typed API client, chart, heatmap, alerts, and file upload |
| CI | GitHub Actions | Runs backend tests, then frontend lint, tests, and build on every push and PR |
| Hosting | Render (backend), Vercel (frontend) | Deploys automatically from `main` |

The backend does all the data work and the frontend only displays it. `GET /api/runs/sample/analysis` and `POST /api/runs/analyze` return the same response shape, so the sample run and an uploaded run go through exactly the same code.

### API

| Endpoint | Returns |
| --- | --- |
| `GET /api/health` | Whether the server is up |
| `GET /api/runs/sample/analysis` | Everything the dashboard needs for the sample run |
| `GET /api/runs/sample/csv` | The sample CSV, to show the expected format |
| `POST /api/runs/analyze` | The same analysis for an uploaded CSV (10 MB max) |

Interactive API docs are at `/docs` on the backend.

### CSV format

One row per sample with `time_s`, `current_a`, `pack_voltage_v`, `soc_pct`, and one column per temperature sensor named `seg<N>_t<M>` (for example `seg3_t2`). Download the sample from the dashboard to see a full example.

## Running it locally

You need Python 3.11+ and Node 20+. Run the backend and frontend in two terminal windows.

**Backend**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload   # http://localhost:8000
pytest                          # 49 tests
```

**Frontend**

```bash
cd frontend
npm install
npm run dev                     # http://localhost:5173
npm test                        # 18 tests
```

While developing, Vite forwards `/api` requests to the backend on port 8000, so no setup is needed. In production, the frontend reads the backend's address from `VITE_API_URL`, and the backend reads the allowed frontend address from `FRONTEND_ORIGINS`.

## Project history

Built in eight issues, each merged through its own pull request: sample data, CSV loading and validation, sensor filtering, alerts, the frontend dashboard, the heatmap and alerts panel, CSV upload, and CI with deployment. See the [closed pull requests](https://github.com/kumar-himani/fsae-telemetry-dashboard/pulls?q=is%3Apr+is%3Aclosed).
