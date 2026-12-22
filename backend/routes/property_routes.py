"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Property API Routes for Homeowners (Fusion Model)
Enforces strict owner isolation, comprehensive field choices, Model 1 energy prediction,
rich recommendation generation, and full CRUD operations.
"""

from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel, Field
from backend.database import get_connection
from backend.auth import require_homeowner
from src.scoring_engine import calculate_green_home_score
from src.classification import classify_score, diagnose_inefficiencies, calculate_improvement_potential
from src.retrofit_catalogue import evaluate_retrofit_suitability
from src.energy_engine import simulate_energy_scenario, predict_annual_energy_consumption
from src.carbon_engine import calculate_carbon_impact
from src.property_value_model import HedonicRidgeValuationModel
import os


router = APIRouter(prefix="/api/properties", tags=["Properties"])

_valuation_model: Optional[HedonicRidgeValuationModel] = None

def get_valuation_model() -> HedonicRidgeValuationModel:
    global _valuation_model
    if _valuation_model is None:
        _valuation_model = HedonicRidgeValuationModel(alpha=0.1)
        weights_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "models", "valuation_ridge_model.json")
        if os.path.exists(weights_path):
            _valuation_model.load_weights(weights_path)
    return _valuation_model


class PropertyCreateRequest(BaseModel):
    nickname: Optional[str] = Field(None, example="My Family Home")
    property_type: str = Field(..., example="Semi-detached")
    age: Optional[str] = Field(None, example="1981-2000")
    construction_age: Optional[str] = Field(None, example="1981-2000")
    floor_area: Optional[float] = Field(None, example=90.0)
    floor_area_sqm: Optional[float] = Field(None, example=90.0)
    bedrooms: Optional[int] = Field(None, example=3)
    num_bedrooms: Optional[int] = Field(None, example=3)
    energy_rating: Optional[str] = Field(None, example="D")
    epc_rating: Optional[str] = Field(None, example="D")
    heating: Optional[str] = Field(None, example="Gas Boiler (Central Heating)")
    heating_system: Optional[str] = Field(None, example="Gas Boiler (Central Heating)")
    insulation: Optional[str] = Field(None, example="Good (Standard insulation)")
    insulation_condition: Optional[str] = Field(None, example="good")
    glazing: Optional[str] = Field(None, example="Double Glazing")
    window_type: Optional[str] = Field(None, example="double")
    solar: Optional[str] = Field(None, example="None")
    has_solar_panels: Optional[bool] = Field(False)
    smart_controls: Optional[str] = Field(None, example="Basic programmer")
    has_smart_controls: Optional[bool] = Field(False)
    region: str = Field(..., example="North West England")
    current_property_value: Optional[float] = Field(None, example=320000.0)
    baseline_electricity_kwh: Optional[float] = Field(None, example=3800.0)
    baseline_gas_kwh: Optional[float] = Field(None, example=14000.0)
    annual_electricity_kwh: Optional[float] = Field(None, example=3800.0)
    annual_gas_kwh: Optional[float] = Field(None, example=14000.0)
    address: Optional[str] = Field(None, example="12 Meadow View, Manchester")


def normalize_property_dict(p: Dict[str, Any]) -> Dict[str, Any]:
    """Standardizes property field aliases between project variants."""
    res = dict(p)
    # Area
    area = res.get("floor_area") or res.get("floor_area_sqm") or 90.0
    res["floor_area"] = float(area)
    res["floor_area_sqm"] = float(area)

    # Beds
    beds = res.get("bedrooms") or res.get("num_bedrooms") or 3
    res["bedrooms"] = int(beds)
    res["num_bedrooms"] = int(beds)

    # Age
    age = res.get("construction_age") or res.get("age") or "1981-2000"
    res["age"] = age
    res["construction_age"] = age

    # EPC
    epc = res.get("energy_rating") or res.get("epc_rating")
    if not epc or epc == "Unknown" or epc == "":
        epc = "D"
    res["energy_rating"] = str(epc).upper()
    res["epc_rating"] = str(epc).upper()

    # Heating
    heat = res.get("heating") or res.get("heating_system") or "Standard Condensing"
    res["heating"] = heat
    res["heating_system"] = heat

    # Insulation
    insul = res.get("insulation") or res.get("insulation_condition") or "Moderate"
    res["insulation"] = insul
    res["insulation_condition"] = insul

    # Glazing
    glz = res.get("glazing") or res.get("window_type") or "Double Glazing"
    res["glazing"] = glz
    res["window_type"] = glz

    # Solar
    has_solar = bool(res.get("has_solar_panels", False)) or (str(res.get("solar", "")).lower() in ["solar pv", "solar pv + battery"])
    res["has_solar_panels"] = has_solar
    res["solar"] = "Solar PV" if has_solar else (res.get("solar") or "None")

    # Controls
    has_ctrl = bool(res.get("has_smart_controls", False)) or (str(res.get("smart_controls", "")).lower() in ["smart thermostat", "smart zoning + trvs"])
    res["has_smart_controls"] = has_ctrl
    res["smart_controls"] = "Smart thermostat" if has_ctrl else (res.get("smart_controls") or "Basic programmer")

    # Nickname and Address
    nick = res.get("nickname") or res.get("address")
    res["nickname"] = nick
    res["address"] = nick

    # Annual / Baseline Energy
    if "annual_electricity_kwh" not in res and "baseline_electricity_kwh" in res:
        res["annual_electricity_kwh"] = res.get("baseline_electricity_kwh")
    if "annual_gas_kwh" not in res and "baseline_gas_kwh" in res:
        res["annual_gas_kwh"] = res.get("baseline_gas_kwh")

    return res


def enrich_property_payload(raw_prop: Dict[str, Any], explicit_provisional: Optional[bool] = None) -> Dict[str, Any]:
    """Computes scores, diagnostics, recommendations, and valuation ranges."""
    prop = normalize_property_dict(raw_prop)

    user_elec = prop.get("annual_electricity_kwh")
    user_gas = prop.get("annual_gas_kwh")

    pred_elec, pred_gas = predict_annual_energy_consumption(prop)

    is_energy_provisional = False
    if explicit_provisional is not None:
        is_energy_provisional = explicit_provisional
    elif user_elec is None and user_gas is None:
        # If both are None or if baseline_electricity_kwh was estimated
        if prop.get("is_estimated_energy"):
            is_energy_provisional = True
        else:
            is_energy_provisional = True

    elec = float(user_elec if user_elec is not None and user_elec > 0 else (prop.get("baseline_electricity_kwh") or pred_elec))
    gas = float(user_gas if user_gas is not None and user_gas >= 0 else (prop.get("baseline_gas_kwh") or pred_gas))

    area = prop["floor_area"]
    intensity = (elec + gas) / area if area > 0 else 180.0

    score_res = calculate_green_home_score(prop, annualised_intensity_kwh_m2=intensity)
    score = score_res["final_score"]
    classification = classify_score(score)
    inefficiencies = diagnose_inefficiencies(prop, annualised_intensity_kwh_m2=intensity)

    # Rich recommendations
    recommendations = evaluate_retrofit_suitability(prop, baseline_elec=elec, baseline_gas=gas)

    # Carbon impact
    carbon_impact = calculate_carbon_impact(elec, gas, 0.0, 0.0)

    # Maximum achievable improvement potential
    feasible_ids = [r["type"] for r in recommendations if not r.get("already_present") and r.get("suitability") != "Not Applicable"]
    max_sim = simulate_energy_scenario(elec, gas, feasible_ids)
    improvement = calculate_improvement_potential(
        baseline_purchased_kwh=elec + gas,
        post_retrofit_purchased_kwh=max_sim["post_purchased_kwh"]
    )

    # Valuation Model 3
    val_model = get_valuation_model()
    val_res = val_model.predict_scenario_range(prop, baseline_score=score, post_score=score)

    return {
        **prop,
        "green_home_score": score,
        "unrounded_score": score_res["unrounded_score"],
        "classification": classification["tier"],
        "classification_desc": classification["description"],
        "is_priority_retrofit": classification["is_priority_retrofit"],
        "is_provisional": score_res["is_provisional"] or is_energy_provisional,
        "is_energy_provisional": is_energy_provisional,
        "completeness_pct": score_res["completeness_pct"],
        "imputed_fields": score_res["imputed_fields"],
        "subscores": score_res["subscores"],
        "contributions": score_res["contributions"],
        "weights": score_res["weights"],
        "baseline_electricity_kwh": elec,
        "baseline_gas_kwh": gas,
        "pred_annual_electricity_kwh": pred_elec,
        "pred_annual_gas_kwh": pred_gas,
        "energy_intensity_kwh_m2": round(intensity, 1),
        "baseline_carbon_tonnes": carbon_impact["baseline_carbon_tonnes_co2e"],
        "annual_carbon_kg": carbon_impact["baseline_carbon_kg_co2e"],
        "inefficiencies": inefficiencies,
        "recommended_retrofits": recommendations,
        "recommendations": recommendations,
        "max_improvement_potential_pct": improvement["value_pct"],
        "valuation": {
            "estimated_value_low": val_res["prediction_range"]["low_valuation_gbp"],
            "estimated_value_mid": val_res["prediction_range"]["median_valuation_gbp"],
            "estimated_value_high": val_res["prediction_range"]["high_valuation_gbp"],
            "disclaimer": val_res["disclaimer"]
        }
    }


@router.get("")
def list_my_properties(current_user: Dict[str, Any] = Depends(require_homeowner)):
    """Returns only the signed-in homeowner's properties."""
    cust_id = current_user.get("customer_id")
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM properties WHERE customer_id = ?;", (cust_id,))
    rows = cursor.fetchall()
    conn.close()

    result = [enrich_property_payload(dict(r)) for r in rows]
    return {"properties": result}


@router.get("/{property_id}")
def get_property_detail(property_id: str, current_user: Dict[str, Any] = Depends(require_homeowner)):
    """Retrieves full property profile, checking ownership for homeowners."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM properties WHERE property_id = ?;", (property_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Property not found.")

    prop = dict(row)
    if current_user.get("role") == "homeowner" and prop["customer_id"] != current_user.get("customer_id"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have permission to view properties belonging to other borrowers."
        )

    enriched = enrich_property_payload(prop)
    return {"property": enriched, "assessment": enriched}


@router.post("")
def create_property(req: PropertyCreateRequest, current_user: Dict[str, Any] = Depends(require_homeowner)):
    """Creates a new property record with full choice options."""
    cust_id = current_user.get("customer_id")
    if not cust_id:
        raise HTTPException(status_code=400, detail="User is not associated with a customer account.")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT count(*) as count FROM properties;")
    p_num = cursor.fetchone()["count"] + 1
    new_prop_id = f"PROP-{p_num:04d}"

    area = req.floor_area or req.floor_area_sqm or 90.0
    beds = req.bedrooms or req.num_bedrooms or 3
    age = req.construction_age or req.age or "1981-2000"
    epc = req.epc_rating or req.energy_rating or "D"
    heat = req.heating_system or req.heating or "Gas Boiler (Central Heating)"
    insul = req.insulation_condition or req.insulation or "Good (Standard insulation)"
    glz = req.window_type or req.glazing or "Double Glazing"
    has_solar = bool(req.has_solar_panels) or (req.solar in ["Solar PV", "Solar PV + Battery"])
    has_ctrl = bool(req.has_smart_controls) or (req.smart_controls in ["Smart thermostat", "Smart zoning + TRVs"])

    user_elec = req.annual_electricity_kwh or req.baseline_electricity_kwh
    user_gas = req.annual_gas_kwh or req.baseline_gas_kwh

    pred_elec, pred_gas = predict_annual_energy_consumption({
        "floor_area": area, "bedrooms": beds, "property_type": req.property_type,
        "heating": heat, "insulation": insul, "glazing": glz, "energy_rating": epc,
        "has_solar_panels": has_solar, "has_smart_controls": has_ctrl
    })

    is_provisional = (user_elec is None or user_gas is None)
    elec = user_elec if user_elec is not None and user_elec > 0 else pred_elec
    gas = user_gas if user_gas is not None and user_gas >= 0 else pred_gas
    intensity = (elec + gas) / area if area > 0 else 180.0
    val = req.current_property_value or (area * 2800.0)
    address = req.nickname or req.address or f"{p_num} Meadow View Lane, {req.region}"

    cursor.execute("""
    INSERT INTO properties (
        property_id, customer_id, address, property_type, age, floor_area, bedrooms,
        energy_rating, heating, insulation, glazing, solar, smart_controls, region,
        current_property_value, baseline_electricity_kwh, baseline_gas_kwh, energy_intensity_kwh_m2
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
    """, (
        new_prop_id, cust_id, address, req.property_type, age, area, beds,
        epc, heat, insul, glz, "Solar PV" if has_solar else "None",
        "Smart thermostat" if has_ctrl else "Basic programmer",
        req.region, val, elec, gas, intensity
    ))
    conn.commit()

    cursor.execute("SELECT * FROM properties WHERE property_id = ?;", (new_prop_id,))
    created_row = cursor.fetchone()
    conn.close()

    enriched = enrich_property_payload(dict(created_row), explicit_provisional=is_provisional)
    return {"property": enriched, "assessment": enriched}


@router.put("/{property_id}")
def update_property(property_id: str, req: PropertyCreateRequest, current_user: Dict[str, Any] = Depends(require_homeowner)):
    """Updates an existing property record."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM properties WHERE property_id = ?;", (property_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Property not found.")

    prop = dict(row)
    if current_user.get("role") == "homeowner" and prop["customer_id"] != current_user.get("customer_id"):
        conn.close()
        raise HTTPException(status_code=403, detail="Forbidden.")

    address = req.nickname or req.address or prop.get("address")
    area = req.floor_area or req.floor_area_sqm or prop["floor_area"]
    beds = req.bedrooms or req.num_bedrooms or prop["bedrooms"]
    age = req.construction_age or req.age or prop["age"]
    epc = req.epc_rating or req.energy_rating or prop["energy_rating"]
    heat = req.heating_system or req.heating or prop["heating"]
    insul = req.insulation_condition or req.insulation or prop["insulation"]
    glz = req.window_type or req.glazing or prop["glazing"]
    has_solar = bool(req.has_solar_panels) or (req.solar in ["Solar PV", "Solar PV + Battery"])
    has_ctrl = bool(req.has_smart_controls) or (req.smart_controls in ["Smart thermostat", "Smart zoning + TRVs"])
    val = req.current_property_value or (area * 2800.0)

    user_elec = req.annual_electricity_kwh if req.annual_electricity_kwh is not None else req.baseline_electricity_kwh
    user_gas = req.annual_gas_kwh if req.annual_gas_kwh is not None else req.baseline_gas_kwh

    pred_elec, pred_gas = predict_annual_energy_consumption({
        "floor_area": area, "bedrooms": beds, "property_type": req.property_type,
        "heating": heat, "insulation": insul, "glazing": glz, "energy_rating": epc,
        "has_solar_panels": has_solar, "has_smart_controls": has_ctrl
    })

    is_provisional = (user_elec is None or user_gas is None)
    elec = user_elec if user_elec is not None and user_elec > 0 else pred_elec
    gas = user_gas if user_gas is not None and user_gas >= 0 else pred_gas
    intensity = (elec + gas) / area if area > 0 else 180.0

    cursor.execute("""
    UPDATE properties SET
        address = ?, property_type = ?, age = ?, floor_area = ?, bedrooms = ?,
        energy_rating = ?, heating = ?, insulation = ?, glazing = ?,
        solar = ?, smart_controls = ?, region = ?, current_property_value = ?,
        baseline_electricity_kwh = ?, baseline_gas_kwh = ?, energy_intensity_kwh_m2 = ?
    WHERE property_id = ?;
    """, (
        address, req.property_type, age, area, beds, epc, heat, insul, glz,
        "Solar PV" if has_solar else "None", "Smart thermostat" if has_ctrl else "Basic programmer",
        req.region, val, elec, gas, intensity, property_id
    ))
    conn.commit()

    cursor.execute("SELECT * FROM properties WHERE property_id = ?;", (property_id,))
    updated_row = cursor.fetchone()
    conn.close()

    enriched = enrich_property_payload(dict(updated_row), explicit_provisional=is_provisional)
    return {"property": enriched, "assessment": enriched}


@router.delete("/{property_id}")
def delete_property(property_id: str, current_user: Dict[str, Any] = Depends(require_homeowner)):
    """Deletes property record."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM properties WHERE property_id = ?;", (property_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Property not found.")

    prop = dict(row)
    if current_user.get("role") == "homeowner" and prop["customer_id"] != current_user.get("customer_id"):
        conn.close()
        raise HTTPException(status_code=403, detail="Forbidden.")

    cursor.execute("DELETE FROM properties WHERE property_id = ?;", (property_id,))
    conn.commit()
    conn.close()
    return {"message": "Property deleted successfully."}
