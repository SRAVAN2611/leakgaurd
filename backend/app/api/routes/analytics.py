import os
import json
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.services.analytics_service import get_analytics_data
from app.services.slm_service import predict_prompt_injection, get_slm_status
from app.schemas.analytics import AnalyticsOverviewResponse

router = APIRouter()

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
EVAL_SUMMARY_PATH = os.path.join(_BACKEND_DIR, "evaluation_summary.json")


class SLMPredictRequest(BaseModel):
    text: str
    sensitivity: Optional[int] = 75


@router.get("/analytics/overview", response_model=AnalyticsOverviewResponse)
def analytics_overview(db: Session = Depends(get_db)):
    return get_analytics_data(db)


@router.post("/analytics/slm-predict")
def slm_predict(req: SLMPredictRequest):
    return predict_prompt_injection(req.text, sensitivity=req.sensitivity or 75)


@router.get("/analytics/evaluation")
def get_experimental_evaluation():
    slm_status = get_slm_status()
    if os.path.exists(EVAL_SUMMARY_PATH):
        with open(EVAL_SUMMARY_PATH, "r", encoding="utf-8") as f:
            payload = json.load(f)
        payload["slmRuntime"] = slm_status
        return payload
    return {
        "status": "not_generated",
        "slmRuntime": slm_status,
    }
