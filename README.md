# ClimateIQ — AI-Powered Real-Time Weather Forecasting, Climate Intelligence & Risk Platform

ClimateIQ is a full-stack weather intelligence, climate analytics, machine-learning forecast calibration, and conversational AI platform.

## Key Capabilities

1. **Real-Time Weather Dashboard (`/`)** — Live weather metrics (temperature, feels-like, humidity, wind, precipitation, UV, pressure, visibility, sunrise/sunset), 24h & 7-day forecasts, stale-cache fallback labeling, ML 24h calibration preview, and 1991–2020 climate anomaly snapshot.
2. **Weather Forecast & Multi-City Comparison (`/forecast`)** — Interactive hourly & 7-day charts plus live multi-city side-by-side comparison.
3. **Climate Analytics (`/analytics`)** — Historical Open-Meteo ERA5 monthly reanalysis, `1991–2020` baseline temperature/rainfall anomaly detection (with `IsolationForest` outlier flagging), multi-year period comparison (`2010–2015` vs `2020–2025`), and `2025–2050` CMIP6 multi-model climate projections.
4. **Prediction Lab (`/predictions`)** — Honest, chronologically evaluated ML forecast residual correction (`Random Forest` / `XGBoost` / `Ridge`) trained on `144,720` matched Open-Meteo Previous-Runs vs ERA5 observations:
   - Reduces held-out temperature MAE from **0.894°C → 0.780°C (+12.74%)** across 24h/48h/72h horizons (`89.4%` empirical 90% conformal interval coverage).
   - Two-stage rainfall probability & conditional rainfall amount modeling (`+12.24%` conditional MAE improvement).
   - Live **SHAP TreeExplainer** feature attribution per forecast horizon.
5. **Risk Monitoring & Smart Agriculture (`/risks`)** — Transparent rule-based hazards (Heat stress, Heavy rainfall, Strong winds, Thunderstorm signal, UV exposure), forecast-grounded agricultural advisories (irrigation, heat stress, spraying windows), and explicit separation from official IMD warning feeds.
6. **Interactive Weather Maps (`/maps`)** — Multi-city Leaflet OpenStreetMap visualization with layer switching (Locations, Temperature, Rain Chance, Wind Speed, Risk Level) and click-anywhere point sampling.
7. **Alerts & Subscriptions (`/alerts`)** — Deduplicated hazard advisories, alert history, and persisted location/category subscriptions.
8. **Backend Reports (`/reports`)** — Reproducible **ReportLab PDF** & **CSV** climate dossiers with forecast tables, anomaly summary, ML accuracy metrics, and data provenance.
9. **ClimateBot (`/climatebot` + Floating Widget)** — Context-aware, tool-calling AI assistant supporting **English, हिन्दी (Hindi), and मराठी (Marathi)**, voice input (Web Speech API), persistent DB conversations, structured inline cards/tables, and live tool-call audit trails.
10. **Workspace Accounts & Settings (`/settings`)** — JWT + Argon2 authentication, dark/light theme toggle, `°C`/`°F` units, saved city bookmarks, and backend/ML health diagnostics.

## Repository Structure

```text
ClimateIO/
├── frontend/       # React 19 + TypeScript + TanStack Start + Vite + Tailwind v4 + Recharts + Leaflet
├── backend/        # FastAPI modular monolith + SQLAlchemy 2 + Alembic + APScheduler + ReportLab
├── ml/             # Open-Meteo Previous-Runs vs ERA5 training pipeline, artifacts & evaluation report
├── deployment/     # Dockerfiles & docker-compose (PostgreSQL + Redis + Backend + Frontend)
├── docs/           # Architecture & ER diagrams + ML Evaluation Report
└── scripts/        # Local Windows launcher script
```

## Quick Start (Local Development)

### 1. Backend (FastAPI + SQLite/PostgreSQL)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\alembic upgrade head
.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

- API Docs: `http://localhost:8000/docs`
- Health: `http://localhost:8000/health`

### 2. Frontend (React + Vite)

```powershell
cd frontend
npm install
npm run dev -- --port 3000
```

Or launch both together from the repository root:

```powershell
.\scripts\dev.ps1
```

### 3. Re-train ML Pipeline (Optional — pre-trained artifacts included under `ml/models/`)

```powershell
backend\.venv\Scripts\python.exe ml\training\train_models.py
```

### 4. Production Docker Stack (PostgreSQL + Redis + Backend + Frontend)

```bash
docker compose -f deployment/compose.yaml up --build
```

## Data Sources & Scientific Honesty

- **Open-Meteo** (Forecast, Geocoding, ERA5 Historical Archive, Previous-Runs, and CMIP6 Climate APIs — CC BY 4.0).
- **IMD (India Meteorological Department)** adapter cleanly distinguishes official warning feed availability (`not_configured` unless `IMD_API_BASE_URL` is configured) from internal ClimateIQ rule-based risk indicators.
- Rule-based rainfall hazards are not flood-prediction models; CMIP6 projections describe decadal model ensembles rather than daily weather; SHAP attributions explain model adjustments rather than physical causality.
