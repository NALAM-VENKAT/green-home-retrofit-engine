"""
Lloyds Green Home Score & Retrofit Recommendation Engine
LLM Explanation API Routes
Grounded conversational interpretation of simulation results with verification audit.
"""

from typing import Dict, Any
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from backend.auth import get_current_user
from src.llm_explainer import explain_simulation


router = APIRouter(prefix="/api/explain", tags=["Explanation"])


class ExplanationRequest(BaseModel):
    simulation_result: Dict[str, Any]
    property_data: Dict[str, Any]


@router.post("")
def generate_explanation(
    req: ExplanationRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Generates grounded, natural-language explanation of calculated simulation outputs.
    Enforces that numerical values originate strictly from deterministic models.
    """
    res = explain_simulation(req.simulation_result, req.property_data)
    return res
