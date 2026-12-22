"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Administrator Portfolio & Privacy Analytics Routes (Fusion Model)
Enforces strict zero-PII data leakage protection while providing rich portfolio aggregations.
"""

from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, Query
from backend.database import get_connection
from backend.auth import require_admin
from src.scoring_engine import calculate_green_home_score
from src.classification import classify_score, calculate_improvement_potential
from src.carbon_engine import calculate_carbon_impact
from src.energy_engine import simulate_energy_scenario
from src.retrofit_catalogue import evaluate_retrofit_suitability
from backend.routes.property_routes import enrich_property_payload


router = APIRouter(tags=["Admin Portfolio"])


def compute_portfolio_stats():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM properties;")
    rows = cursor.fetchall()
    conn.close()

    total_props = len(rows)
    if total_props == 0:
        return {"total_properties": 0, "assessed_properties": 0}

    scores = []
    tiers_count = {"Highly efficient": 0, "Good": 0, "Moderate": 0, "Poor": 0, "Very poor": 0}
    epc_count = {"A": 0, "B": 0, "C": 0, "D": 0, "E": 0, "F": 0, "G": 0}
    heating_counts: Dict[str, int] = {}
    insulation_counts: Dict[str, int] = {}
    region_counts: Dict[str, int] = {}
    priority_count = 0
    total_carbon_kg = 0.0
    total_potential_carbon_saving_tonnes = 0.0

    for r in rows:
        prop = dict(r)
        score_res = calculate_green_home_score(prop)
        score = score_res["final_score"]
        scores.append(score)

        tier_info = classify_score(score)
        t_name = tier_info["tier"]
        tiers_count[t_name] = tiers_count.get(t_name, 0) + 1
        if tier_info["is_priority_retrofit"]:
            priority_count += 1

        epc = prop.get("energy_rating", "D")
        epc_count[epc] = epc_count.get(epc, 0) + 1

        heat = prop.get("heating", "Standard Boiler")
        heating_counts[heat] = heating_counts.get(heat, 0) + 1

        insul = prop.get("insulation", "Moderate")
        insulation_counts[insul] = insulation_counts.get(insul, 0) + 1

        reg = prop.get("region", "Other")
        region_counts[reg] = region_counts.get(reg, 0) + 1

        elec = float(prop.get("baseline_electricity_kwh") or 3500.0)
        gas = float(prop.get("baseline_gas_kwh") or 11000.0)
        c_base = calculate_carbon_impact(elec, gas, 0.0, 0.0)
        total_carbon_kg += c_base["baseline_carbon_kg_co2e"]

        feasible = evaluate_retrofit_suitability(prop)
        f_ids = [f["type"] for f in feasible if not f.get("already_present") and f.get("suitability") != "Not Applicable"]
        e_sim = simulate_energy_scenario(elec, gas, f_ids)
        c_post = calculate_carbon_impact(elec, gas, e_sim["electricity_saving_kwh"], e_sim["gas_saving_kwh"])
        total_potential_carbon_saving_tonnes += c_post["carbon_saving_tonnes_co2e"]

    avg_score = round(sum(scores) / len(scores), 1)
    avg_carbon = round(total_carbon_kg / total_props, 1)

    return {
        "total_properties": total_props,
        "assessed_properties": total_props,
        "average_green_home_score": avg_score,
        "avg_green_home_score": avg_score,
        "distribution": tiers_count,
        "tier_distribution": tiers_count,
        "epc_distribution": epc_count,
        "priority_remediation_count": priority_count,
        "priority_remediation_pct": round((priority_count / total_props) * 100.0, 1),
        "avg_carbon_kg": avg_carbon,
        "total_carbon_kg": round(total_carbon_kg, 1),
        "total_baseline_carbon_tonnes_yr": round(total_carbon_kg / 1000.0, 1),
        "total_potential_carbon_saving_tonnes_yr": round(total_potential_carbon_saving_tonnes, 1),
        "heating_system_counts": heating_counts,
        "insulation_counts": insulation_counts,
        "region_counts": region_counts,
        "regional_breakdown": [{"region": k, "count": v} for k, v in sorted(region_counts.items())]
    }


@router.get("/api/admin/portfolio/summary")
def get_portfolio_summary(_: Dict[str, Any] = Depends(require_admin)):
    return compute_portfolio_stats()


@router.get("/api/admin/stats")
def get_admin_stats(_: Dict[str, Any] = Depends(require_admin)):
    return compute_portfolio_stats()


def get_deidentified_list(region: Optional[str], tier: Optional[str], priority_only: bool, limit: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM properties;")
    rows = cursor.fetchall()
    conn.close()

    results: List[Dict[str, Any]] = []
    for r in rows:
        prop = dict(r)

        if region and prop.get("region") != region:
            continue

        score_res = calculate_green_home_score(prop)
        score = score_res["final_score"]
        tier_info = classify_score(score)

        if tier and tier_info["tier"] != tier:
            continue

        if priority_only and not tier_info["is_priority_retrofit"]:
            continue

        elec = float(prop.get("baseline_electricity_kwh") or 3500.0)
        gas = float(prop.get("baseline_gas_kwh") or 11000.0)
        c_impact = calculate_carbon_impact(elec, gas, 0.0, 0.0)

        feasible = evaluate_retrofit_suitability(prop)
        f_ids = [f["type"] for f in feasible if not f.get("already_present") and f.get("suitability") != "Not Applicable"]
        e_sim = simulate_energy_scenario(elec, gas, f_ids)
        imp = calculate_improvement_potential(elec + gas, e_sim["post_purchased_kwh"])

        # Strictly de-identified item (NO personal data, NO customer_id, NO addresses)
        item = {
            "property_id": prop["property_id"],
            "anon_id": prop["property_id"],
            "property_type": prop["property_type"],
            "age": prop["age"],
            "construction_age": prop["age"],
            "floor_area": prop["floor_area"],
            "floor_area_sqm": prop["floor_area"],
            "bedrooms": prop["bedrooms"],
            "num_bedrooms": prop["bedrooms"],
            "energy_rating": prop["energy_rating"],
            "epc_rating": prop["energy_rating"],
            "heating": prop["heating"],
            "heating_system": prop["heating"],
            "insulation": prop["insulation"],
            "insulation_condition": prop["insulation"],
            "glazing": prop["glazing"],
            "window_type": prop["glazing"],
            "solar": prop["solar"],
            "smart_controls": prop["smart_controls"],
            "region": prop["region"],
            "energy_intensity_kwh_m2": prop["energy_intensity_kwh_m2"],
            "current_property_value": prop["current_property_value"],
            "green_home_score": score,
            "ghs_classification": tier_info["tier"],
            "classification": tier_info["tier"],
            "is_priority_retrofit": tier_info["is_priority_retrofit"],
            "annual_carbon_kg": c_impact["baseline_carbon_kg_co2e"],
            "annual_carbon_tonnes": c_impact["baseline_carbon_tonnes_co2e"],
            "improvement_potential_pct": imp["value_pct"],
            "feasible_interventions_count": len(f_ids)
        }
        results.append(item)
        if len(results) >= limit:
            break

    return results


@router.get("/api/admin/portfolio/properties")
def get_portfolio_properties(
    region: Optional[str] = Query(None),
    tier: Optional[str] = Query(None),
    priority_only: bool = Query(False),
    limit: int = Query(100),
    _: Dict[str, Any] = Depends(require_admin)
):
    props = get_deidentified_list(region, tier, priority_only, limit)
    return {"properties": props, "total_returned": len(props)}


@router.get("/api/admin/properties")
def get_admin_properties(
    region: Optional[str] = Query(None),
    tier: Optional[str] = Query(None),
    priority_only: bool = Query(False),
    limit: int = Query(100),
    _: Dict[str, Any] = Depends(require_admin)
):
    return get_deidentified_list(region, tier, priority_only, limit)


@router.get("/api/admin/portfolio/properties/{property_id}")
def get_portfolio_asset_detail(
    property_id: str,
    _: Dict[str, Any] = Depends(require_admin)
):
    """Returns a complete, read-only assessment for one de-identified portfolio asset."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM properties WHERE property_id = ?;", (property_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Portfolio asset not found.")

    asset = enrich_property_payload(dict(row))
    # Admin users can inspect performance, but never borrower identity or address data.
    asset.pop("customer_id", None)
    asset.pop("address", None)
    asset["nickname"] = f"Portfolio Asset {property_id}"
    return {"property": asset, "assessment": asset, "access": "read_only"}


@router.get("/api/admin/portfolio/retrofit-opportunities")
def get_portfolio_retrofit_opportunities(_: Dict[str, Any] = Depends(require_admin)):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM properties;")
    rows = cursor.fetchall()
    conn.close()

    opportunities: Dict[str, Dict[str, Any]] = {
        "roof_insulation": {"name": "Roof / Loft Insulation", "eligible_homes": 0, "total_cost_gbp": 0.0, "total_carbon_saving_tonnes": 0.0},
        "heat_pump": {"name": "Heat Pump (ASHP)", "eligible_homes": 0, "total_cost_gbp": 0.0, "total_carbon_saving_tonnes": 0.0},
        "solar_panels": {"name": "Solar Panels (3.8 kWp)", "eligible_homes": 0, "total_cost_gbp": 0.0, "total_carbon_saving_tonnes": 0.0},
        "double_glazing": {"name": "Modern Double Glazing", "eligible_homes": 0, "total_cost_gbp": 0.0, "total_carbon_saving_tonnes": 0.0},
        "smart_thermostat": {"name": "Smart Thermostat", "eligible_homes": 0, "total_cost_gbp": 0.0, "total_carbon_saving_tonnes": 0.0}
    }

    for r in rows:
        prop = dict(r)
        elec = float(prop.get("baseline_electricity_kwh") or 3500.0)
        gas = float(prop.get("baseline_gas_kwh") or 11000.0)
        feasible = evaluate_retrofit_suitability(prop)

        for item in feasible:
            ret_type = item["type"]
            if ret_type in opportunities and not item.get("already_present") and item.get("suitability") != "Not Applicable":
                opportunities[ret_type]["eligible_homes"] += 1
                opportunities[ret_type]["total_cost_gbp"] += item["typical_cost_gbp"]

                s_sim = simulate_energy_scenario(elec, gas, [ret_type])
                s_carb = calculate_carbon_impact(elec, gas, s_sim["electricity_saving_kwh"], s_sim["gas_saving_kwh"])
                opportunities[ret_type]["total_carbon_saving_tonnes"] += s_carb["carbon_saving_tonnes_co2e"]

    for k in opportunities:
        opportunities[k]["total_cost_gbp"] = round(opportunities[k]["total_cost_gbp"], 2)
        opportunities[k]["total_carbon_saving_tonnes"] = round(opportunities[k]["total_carbon_saving_tonnes"], 2)

    return {"opportunities": list(opportunities.values())}
