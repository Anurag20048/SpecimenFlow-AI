"""Optional local API for forecasting and scoring synthetic operating data."""
import os
from pathlib import Path

import joblib
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="SpecimenFlow Synthetic Operations Models")
path = Path(os.environ.get("SPECIMENFLOW_MODEL", "models.joblib"))
models = joblib.load(path) if path.is_file() else None


class Forecast(BaseModel):
    weekday: int = Field(ge=0, le=6)
    zone: int = Field(ge=0, le=2)


class Delay(BaseModel):
    distance: float = Field(ge=0, le=22, allow_inf_nan=False)
    active_bookings: int = Field(ge=1, le=11)
    hour: int = Field(ge=8, le=17)


class Reading(BaseModel):
    value: float = Field(ge=-100, le=150, allow_inf_nan=False)
    humidity: float = Field(ge=0, le=100, allow_inf_nan=False)


@app.get("/health")
def health():
    if not models:
        raise HTTPException(503, "Train the synthetic models before starting the service.")
    return {"status": "up", "version": "synthetic-logistics-v1"}


@app.post("/forecast")
def forecast(data: Forecast):
    health()
    return {"estimated_appointments": round(float(models["forecast"].predict([[data.weekday, data.zone]])[0]), 2)}


@app.post("/delay")
def delay(data: Delay):
    health()
    return {"estimated_delay_minutes": round(float(models["delay"].predict([[data.distance, data.active_bookings, data.hour]])[0]), 2)}


@app.post("/anomaly")
def anomaly(data: Reading):
    health()
    features = [[data.value, data.humidity]]
    return {"anomaly": bool(models["anomaly"].predict(features)[0] == -1),
            "score": float(-models["anomaly"].score_samples(features)[0])}
