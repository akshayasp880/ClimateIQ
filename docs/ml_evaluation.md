# ClimateIQ ML Prediction & Evaluation Report

## 1. Problem Formulation: Forecast Error (Residual) Correction

Rather than discarding professional Numerical Weather Prediction (NWP) physics, ClimateIQ models the systematic forecast residual:

$$
\text{Corrected Forecast} = \text{Open-Meteo API Forecast} + \hat{\epsilon}_{\text{ML}}(x_t, h)
$$

where $h \in \{24\text{h}, 48\text{h}, 72\text{h}\}$ is the forecast lead time and $x_t$ uses **only** features available at forecast issue time (no future observation leakage).

## 2. Dataset & Provenance

- **Forecast Archive:** Open-Meteo Previous-Runs API (`temperature_2m_previous_day1/2/3`, humidity, pressure, cloud cover, wind, precipitation)
- **Target Observations:** Open-Meteo ERA5 Reanalysis hourly archive (`temperature_2m`, `precipitation`)
- **Cities:** Pune, Mumbai, New Delhi, Bengaluru, London
- **Regime Window:** `2025-10-15` to `2026-11-20` (`144,720` matched hourly rows across 3 lead times)
- **Chronological Split (strictly time-ordered):**
  - **Train:** `2025-10-15` to `2026-07-23` (`101,310` rows)
  - **Validation / Conformal Calibration:** `2026-07-23` to `2026-09-21` (`21,705` rows)
  - **Held-Out Test:** `2026-09-21` to `2026-11-20` (`21,705` rows)

*(Note: Diagnostic inspection of earlier `2024-07`–`2025-09` runs revealed an upstream NWP model-alignment regime shift in Oct 2025 where baseline 24h MAE dropped from ~1.1–1.4°C to ~0.5–0.8°C; training was scoped to the current operational regime.)*

## 3. Held-Out Test Results (`2026-09-21` to `2026-11-20`)

### Temperature Residual Correction ($n = 21,705$)

| Model | Baseline MAE | ML MAE | Improvement | Baseline RMSE | ML RMSE | 90% Conformal Coverage |
|---|---:|---:|---:|---:|---:|---:|
| Ridge Regression (Baseline) | 0.894°C | 0.838°C | +6.28% | 1.242°C | 1.160°C | — |
| **Random Forest Regressor (Selected on Val)** | **0.894°C** | **0.780°C** | **+12.74%** | **1.242°C** | **1.078°C** | **89.4% (±1.62°C)** |
| XGBoost Regressor | 0.894°C | 0.765°C | +14.45% | 1.242°C | 1.075°C | — |

### Lead-Time Breakdown (Selected Random Forest Regressor)

| Horizon | API Baseline MAE | ML-Corrected MAE | MAE Improvement | 90% Coverage |
|---|---:|---:|---:|---:|
| +24h | 0.797°C | 0.679°C | +14.77% | 90.1% (±1.44°C) |
| +48h | 0.893°C | 0.784°C | +12.17% | 90.1% (±1.67°C) |
| +72h | 0.993°C | 0.877°C | +11.63% | 88.0% (±1.74°C) |

### Two-Stage Rainfall Models

- **Stage 1 (Rain Occurrence, $\ge 0.2\text{ mm/h}$):** XGBoost Classifier selected on validation Brier score (`0.0588`, Precision `0.673`, Recall `0.189`, F1 `0.296`; Random Forest Recall `0.605`, F1 `0.440`).
- **Stage 2 (Conditional Rainfall Amount, $> 0.1\text{ mm/h}$, $n = 1,752$):** XGBoost Regressor reduced MAE from `0.830 mm` (raw API) to `0.729 mm` (**+12.24%**).

## 4. Explainability & Limitations

- Live predictions compute feature contributions via `shap.TreeExplainer` over the active temperature corrector.
- **Scientific Caveat:** SHAP quantifies how input features shifted the statistical model adjustment, not physical atmospheric causation. ERA5 reanalysis represents ~11–25 km gridded reconstructions rather than local rain-gauge stations.
