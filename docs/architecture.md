# ClimateIQ System Architecture & Database Design

## 1. Modular Monolith Architecture

```mermaid
flowchart TD
    User["User Browser (React + TanStack Start + Leaflet + Recharts)"]
    Proxy["Vite Dev / Reverse Proxy (/api/v1 -> :8000)"]
    API["FastAPI Backend (:8000)"]

    subgraph Services ["Backend Services & Intelligence Layer"]
        WeatherSvc["Weather Service (TTL Cache + Stale Fallback)"]
        ClimateSvc["Climate Service (ERA5 History + 1991-2020 Anomalies + CMIP6)"]
        MLSvc["ML Prediction Engine (Random Forest + XGBoost + Conformal 90% + SHAP)"]
        RiskSvc["Risk & Agriculture Engine (Ruleset v1.0 + IMD Adapter)"]
        BotSvc["ClimateBot Agent (Tool-Calling LLM + Grounded Router)"]
        ReportSvc["Report Service (ReportLab PDF + CSV)"]
        Scheduler["APScheduler Background Sync"]
    end

    DB[("PostgreSQL / SQLite (SQLAlchemy 2 + Alembic)")]
    OpenMeteo["Open-Meteo APIs (Forecast, Geocoding, Archive, Previous-Runs, Climate)"]
    IMD["IMD API (Optional Official Warnings)"]

    User --> Proxy --> API
    API --> WeatherSvc
    API --> ClimateSvc
    API --> MLSvc
    API --> RiskSvc
    API --> BotSvc
    API --> ReportSvc
    Scheduler --> WeatherSvc
    Scheduler --> RiskSvc

    WeatherSvc --> OpenMeteo
    ClimateSvc --> OpenMeteo
    RiskSvc --> IMD
    BotSvc --> WeatherSvc
    BotSvc --> ClimateSvc
    BotSvc --> MLSvc
    BotSvc --> RiskSvc

    WeatherSvc --> DB
    ClimateSvc --> DB
    MLSvc --> DB
    RiskSvc --> DB
    BotSvc --> DB
    ReportSvc --> DB
```

## 2. Database Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o| USER_PREFERENCES : has
    USERS ||--o{ USER_SAVED_LOCATIONS : saves
    USERS ||--o{ CHAT_CONVERSATIONS : owns
    USERS ||--o{ ALERT_SUBSCRIPTIONS : configures
    USERS ||--o{ GENERATED_REPORTS : requests

    LOCATIONS ||--o{ USER_SAVED_LOCATIONS : referenced_by
    LOCATIONS ||--o{ FORECAST_RUNS : receives
    LOCATIONS ||--o{ WEATHER_OBSERVATIONS : records
    LOCATIONS ||--o{ CLIMATE_RECORDS : aggregates
    LOCATIONS ||--o{ CLIMATE_ANOMALIES : tracks
    LOCATIONS ||--o{ ML_PREDICTIONS : forecasts
    LOCATIONS ||--o{ RISK_ASSESSMENTS : evaluates
    LOCATIONS ||--o{ ALERTS : triggers
    LOCATIONS ||--o{ ALERT_SUBSCRIPTIONS : monitors
    LOCATIONS ||--o{ GENERATED_REPORTS : reports_on

    FORECAST_RUNS ||--o{ FORECAST_VALUES : contains
    CHAT_CONVERSATIONS ||--o{ CHAT_MESSAGES : contains
    CHAT_MESSAGES ||--o{ CHAT_TOOL_CALLS : executes
```
