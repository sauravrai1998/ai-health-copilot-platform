"""
Health Records Service — FastAPI microservice for vitals, medications, labs.
Demonstrates TimescaleDB integration, FHIR compatibility, and event publishing.
"""
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


# ============================================================
# App Setup
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Health Records Service...")
    yield
    logger.info("Shutting down Health Records Service...")


app = FastAPI(
    title="AI Health Copilot — Health Records Service",
    description="CRUD + analytics for patient health data (vitals, medications, labs).",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

router = APIRouter(prefix="/health", tags=["Health Records"])


# ============================================================
# Models
# ============================================================

class VitalCreate(BaseModel):
    vital_type: str = Field(..., description="heart_rate, blood_pressure, spo2, temperature, weight")
    value_numeric: Optional[float] = None
    value_systolic: Optional[float] = None
    value_diastolic: Optional[float] = None
    unit: str
    source: str = Field(..., description="manual, apple_watch, fitbit, withings")
    device_id: Optional[str] = None
    recorded_at: Optional[datetime] = None
    sync_id: str = Field(default_factory=lambda: str(uuid4()), description="Idempotency key")
    notes: Optional[str] = None


class VitalResponse(BaseModel):
    id: str
    patient_id: str
    vital_type: str
    value_numeric: Optional[float]
    value_systolic: Optional[float]
    value_diastolic: Optional[float]
    unit: str
    source: str
    recorded_at: datetime
    is_anomaly: bool = False


class VitalTrend(BaseModel):
    vital_type: str
    period: str
    data_points: list[dict]
    avg_value: float
    min_value: float
    max_value: float
    trend_direction: str  # increasing, decreasing, stable


class MedicationCreate(BaseModel):
    name: str
    generic_name: Optional[str] = None
    rxnorm_code: Optional[str] = None
    dosage: str
    frequency: str
    route: str = "oral"
    prescribed_by: Optional[str] = None
    prescribed_date: str
    start_date: str
    end_date: Optional[str] = None


class MedicationResponse(BaseModel):
    id: str
    name: str
    generic_name: Optional[str]
    dosage: str
    frequency: str
    status: str
    prescribed_date: str
    start_date: str


class LabResultResponse(BaseModel):
    id: str
    lab_name: str
    test_type: str
    status: str
    results: Optional[dict]
    is_critical: bool
    ai_summary: Optional[str]
    ai_confidence: Optional[float]
    resulted_at: Optional[datetime]


class TimelineEvent(BaseModel):
    id: str
    event_type: str  # vital, medication, lab, diagnosis
    title: str
    description: str
    timestamp: datetime
    severity: Optional[str] = None
    metadata: dict = {}


# ============================================================
# Vitals Endpoints
# ============================================================

@router.post("/{patient_id}/vitals", status_code=status.HTTP_201_CREATED, response_model=VitalResponse)
async def record_vital(patient_id: str, vital: VitalCreate):
    """
    Record a patient vital sign measurement.

    Architecture notes:
    - Idempotent via sync_id — safe for offline retry
    - Writes to TimescaleDB hypertable for time-series performance
    - Publishes health.vitals.recorded event to Kafka
    - Triggers anomaly detection in AI service (async)
    """
    vital_id = str(uuid4())
    recorded_at = vital.recorded_at or datetime.now(timezone.utc)

    # In production:
    # 1. Insert into TimescaleDB (ON CONFLICT sync_id DO NOTHING for idempotency)
    # 2. Check for anomaly (e.g., heart_rate > 150 or < 40)
    # 3. Publish Kafka event: health.vitals.recorded

    is_anomaly = _check_anomaly(vital.vital_type, vital.value_numeric)

    if is_anomaly:
        logger.warning(
            f"Anomaly detected: {vital.vital_type}={vital.value_numeric} "
            f"for patient ***{patient_id[-4:]}",
        )
        # Publish: alerts.risk.elevated

    return VitalResponse(
        id=vital_id,
        patient_id=patient_id,
        vital_type=vital.vital_type,
        value_numeric=vital.value_numeric,
        value_systolic=vital.value_systolic,
        value_diastolic=vital.value_diastolic,
        unit=vital.unit,
        source=vital.source,
        recorded_at=recorded_at,
        is_anomaly=is_anomaly,
    )


@router.get("/{patient_id}/vitals", response_model=list[VitalResponse])
async def get_vitals(
    patient_id: str,
    vital_type: Optional[str] = None,
    range: str = Query("30d", description="Time range: 1d, 7d, 30d, 90d, 1y"),
    limit: int = Query(100, le=1000),
):
    """
    Get patient vitals with time range filtering.

    Uses TimescaleDB continuous aggregates for dashboard queries.
    Raw data for detailed views, aggregated for trend charts.
    """
    # In production: query TimescaleDB hypertable with time_bucket
    return []


@router.get("/{patient_id}/vitals/trends", response_model=list[VitalTrend])
async def get_vital_trends(
    patient_id: str,
    vital_types: str = Query("heart_rate,blood_pressure", description="Comma-separated"),
    range: str = Query("30d"),
):
    """
    Get trend analysis for specified vital types.

    Uses TimescaleDB continuous aggregates (vitals_hourly materialized view).
    Returns pre-computed averages, min/max, and trend direction.
    """
    return [
        VitalTrend(
            vital_type="heart_rate",
            period="30d",
            data_points=[],
            avg_value=72.3,
            min_value=58.0,
            max_value=98.0,
            trend_direction="stable",
        )
    ]


# ============================================================
# Medications Endpoints
# ============================================================

@router.get("/{patient_id}/medications", response_model=list[MedicationResponse])
async def get_medications(
    patient_id: str,
    status_filter: str = Query("active", description="active, all, discontinued"),
):
    """Get patient medications filtered by status."""
    return []


@router.post("/{patient_id}/medications", status_code=status.HTTP_201_CREATED)
async def add_medication(patient_id: str, medication: MedicationCreate):
    """
    Add a new medication to patient's list.
    Triggers AI medication interaction check via Kafka event.
    """
    med_id = str(uuid4())
    # Publish: ai.medication.added (triggers interaction check)
    return {"id": med_id, "status": "active"}


# ============================================================
# Lab Results Endpoints
# ============================================================

@router.get("/{patient_id}/labs", response_model=list[LabResultResponse])
async def get_lab_results(patient_id: str, limit: int = Query(20, le=100)):
    """Get patient lab results, most recent first."""
    return []


@router.get("/{patient_id}/labs/{lab_id}", response_model=LabResultResponse)
async def get_lab_result(patient_id: str, lab_id: str):
    """Get a specific lab result with AI-generated interpretation."""
    raise HTTPException(status_code=404, detail="Lab result not found")


# ============================================================
# Timeline Endpoint
# ============================================================

@router.get("/{patient_id}/timeline", response_model=list[TimelineEvent])
async def get_patient_timeline(
    patient_id: str,
    range: str = Query("90d"),
    limit: int = Query(50, le=200),
):
    """
    Unified patient timeline combining vitals, medications, labs, and diagnoses.
    Powers the mobile health dashboard's timeline view.
    """
    return []


# ============================================================
# Sync Endpoint
# ============================================================

@router.get("/sync/changes")
async def get_sync_changes(
    since: str = Query(..., description="JSON map of entity_type→last_version"),
    entity_types: str = Query("vital,medication", description="Comma-separated"),
):
    """
    Delta sync endpoint for mobile offline-first architecture.

    Returns only changes since the client's last known server_version.
    Uses the sync_changelog table for efficient change tracking.
    """
    return {"changes": [], "server_version": {}}


@router.post("/sync/push")
async def push_sync_changes(changes: dict):
    """
    Receive offline changes from mobile client.
    Applies idempotent writes and returns conflict information.
    """
    return {"accepted": 0, "conflicts": []}


# ============================================================
# Health Check
# ============================================================

@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "health-records", "version": "1.0.0"}


# ============================================================
# Helpers
# ============================================================

def _check_anomaly(vital_type: str, value: Optional[float]) -> bool:
    """Simple threshold-based anomaly detection (real-time safety net)."""
    if value is None:
        return False
    thresholds = {
        "heart_rate": (40, 150),
        "spo2": (88, 100),
        "temperature": (35.0, 39.5),
        "respiratory_rate": (8, 30),
    }
    bounds = thresholds.get(vital_type)
    if bounds:
        return value < bounds[0] or value > bounds[1]
    return False


app.include_router(router)
