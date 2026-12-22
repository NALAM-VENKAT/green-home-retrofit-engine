"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Simulation & What-If API Routes (Fusion Model)
Supports /api/simulate and /api/scenario for unified multi-retrofit interaction modeling.
"""

import os
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from backend.database import get_connection
from backend.auth import get_current_user
from src.what_if_engine import run_what_if_simulation
from src.property_value_model import HedonicRidgeValuationModel

router = APIRouter(tags=["Simulation"])

_valuation_model: Optional[HedonicRidgeValuationModel] = None

def get_valuation_model() -> HedonicRidgeValuationModel:
    global _valuation_model
    if _valuation_model is None:
        _valuation_model = HedonicRidgeValuationModel(alpha=0.1)
        weights_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "models", "valuation_ridge_model.json")
        if os.path.exists(weights_path):
            _valuation_model.load_weights(weights_path)
    return _valuation_model


class SimulationRequest(BaseModel):
    property_id: Optional[str] = None
    property_data: Optional[Dict[str, Any]] = None
    selected_retrofits: List[str] = Field(default_factory=list, example=["roof_insulation", "heat_pump"])


def execute_scenario_logic(req: SimulationRequest, current_user: Dict[str, Any]) -> Dict[str, Any]:
    model = get_valuation_model()
    prop_dict = None

    if req.property_id:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM properties WHERE property_id = ?;", (str(req.property_id),))
        row = cursor.fetchone()
        conn.close()
        if not row:
            raise HTTPException(status_code=404, detail="Property not found.")
        prop = dict(row)
        if current_user.get("role") == "homeowner" and prop["customer_id"] != current_user.get("customer_id"):
            raise HTTPException(status_code=403, detail="Forbidden: Property belongs to another user.")
        prop_dict = prop
    elif req.property_data:
        prop_dict = req.property_data
    else:
        raise HTTPException(status_code=400, detail="Either property_id or property_data must be provided.")

    sim_result = run_what_if_simulation(
        property_data=prop_dict,
        selected_retrofits=req.selected_retrofits,
        valuation_model=model
    )

    # Provide alias keys for cross-compatibility with ScenarioResult
    base = sim_result["baseline"]
    post = sim_result["post_retrofit"]
    deltas = sim_result["deltas"]

    compat_result = {
        **sim_result,
        "selected_retrofits": sim_result["scenario_selected_retrofits"],
        "baseline_electricity_kwh": base["electricity_kwh"],
        "baseline_gas_kwh": base["gas_kwh"],
        "baseline_total_kwh": base["total_purchased_kwh"],
        "baseline_carbon_kg": round(base["carbon_tonnes_co2e"] * 1000.0, 1),
        "baseline_ghs": base["score"],
        "baseline_ghs_class": base["classification"],
        "baseline_value_mid": base["valuation_gbp"],
        "retrofit_electricity_kwh": post["electricity_kwh"],
        "retrofit_gas_kwh": post["gas_kwh"],
        "retrofit_total_kwh": post["total_purchased_kwh"],
        "retrofit_carbon_kg": round(post["carbon_tonnes_co2e"] * 1000.0, 1),
        "retrofit_ghs": post["score"],
        "retrofit_ghs_class": post["classification"],
        "retrofit_value_low": sim_result["valuation_prediction_range"]["low_valuation_gbp"],
        "retrofit_value_mid": post["valuation_gbp"],
        "retrofit_value_high": sim_result["valuation_prediction_range"]["high_valuation_gbp"],
        "electricity_saving_kwh": deltas["electricity_saving_kwh"],
        "gas_saving_kwh": deltas["gas_saving_kwh"],
        "total_energy_saving_kwh": deltas["net_energy_saving_kwh"],
        "carbon_reduction_kg": round(deltas["carbon_reduction_tonnes"] * 1000.0, 1),
        "ghs_improvement": deltas["score_increase"],
        "value_uplift_mid": deltas["indicative_valuation_uplift_gbp"],
        "improvement_potential_pct": deltas["improvement_potential_pct"]
    }
    return compat_result


@router.post("/api/simulate")
def simulate_scenario(req: SimulationRequest, current_user: Dict[str, Any] = Depends(get_current_user)):
    return execute_scenario_logic(req, current_user)


@router.post("/api/scenario")
def scenario_endpoint(req: SimulationRequest, current_user: Dict[str, Any] = Depends(get_current_user)):
    return execute_scenario_logic(req, current_user)
