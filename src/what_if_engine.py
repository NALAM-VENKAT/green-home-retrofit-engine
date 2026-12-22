"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Interactive What-If Simulation Engine Module
Orchestrates dynamic what-if simulations, updating energy, carbon, property value,
and post-retrofit Green Home Scores upon interactive toggle changes.
"""

from typing import Dict, Any, List, Set
from src.scoring_engine import calculate_green_home_score
from src.classification import classify_score, calculate_improvement_potential
from src.energy_engine import simulate_energy_scenario
from src.carbon_engine import calculate_carbon_impact
from src.property_value_model import HedonicRidgeValuationModel
from src.config import RETROFIT_CATALOGUE


def run_what_if_simulation(
    property_data: Dict[str, Any],
    selected_retrofits: List[str],
    valuation_model: HedonicRidgeValuationModel
) -> Dict[str, Any]:
    """
    Executes a complete, reactive what-if simulation for any combination of the 5 retrofits.
    Guarantees no stale caching: re-runs all physical, mathematical, and ML models from scratch.
    """
    selected_set: Set[str] = set(selected_retrofits) if selected_retrofits else set()

    # 1. Baseline Calculations
    base_elec = float(property_data.get("baseline_electricity_kwh") or property_data.get("electricity_kwh") or 3800.0)
    base_gas = float(property_data.get("baseline_gas_kwh") or property_data.get("gas_kwh") or 11500.0)
    floor_area = float(property_data.get("floor_area") or 95.0)

    base_intensity = (base_elec + base_gas) / floor_area if floor_area > 0 else 180.0
    base_score_result = calculate_green_home_score(property_data, annualised_intensity_kwh_m2=base_intensity)
    base_score = base_score_result["final_score"]
    base_classification = classify_score(base_score)

    # 2. Sequential Energy Simulation
    energy_sim = simulate_energy_scenario(
        baseline_electricity_kwh=base_elec,
        baseline_gas_kwh=base_gas,
        selected_retrofits=list(selected_set)
    )

    # 3. Carbon Impact Calculation
    carbon_sim = calculate_carbon_impact(
        baseline_electricity_kwh=base_elec,
        baseline_gas_kwh=base_gas,
        electricity_saving_kwh=energy_sim["electricity_saving_kwh"],
        gas_saving_kwh=energy_sim["gas_saving_kwh"]
    )

    # 4. Construct Post-Retrofit Property State for Scoring
    post_prop = dict(property_data)
    for ret_id in selected_set:
        if ret_id in RETROFIT_CATALOGUE:
            post_updates = RETROFIT_CATALOGUE[ret_id]["post_state"]
            post_prop.update(post_updates)

    # If heating became Heat Pump, or significant energy was saved, EPC band may improve
    # Estimate improved post EPC band if score jumps
    post_elec = energy_sim["post_electricity_kwh"]
    post_gas = energy_sim["post_gas_kwh"]
    post_intensity = (post_elec + post_gas) / floor_area if floor_area > 0 else 100.0

    post_score_result = calculate_green_home_score(post_prop, annualised_intensity_kwh_m2=post_intensity)
    post_score = post_score_result["final_score"]
    post_classification = classify_score(post_score)

    # 5. Improvement Potential Calculation
    improvement_pot = calculate_improvement_potential(
        baseline_purchased_kwh=energy_sim["baseline_purchased_kwh"],
        post_retrofit_purchased_kwh=energy_sim["post_purchased_kwh"]
    )

    # 6. Property Value Impact via ML Model
    val_sim = valuation_model.predict_scenario_range(
        baseline_prop=property_data,
        baseline_score=base_score,
        post_score=post_score
    )

    # 7. Total Estimated Installation Cost
    total_cost_typical = sum(RETROFIT_CATALOGUE[r]["typical_cost_gbp"] for r in selected_set if r in RETROFIT_CATALOGUE)
    total_cost_min = sum(RETROFIT_CATALOGUE[r]["cost_range_gbp"][0] for r in selected_set if r in RETROFIT_CATALOGUE)
    total_cost_max = sum(RETROFIT_CATALOGUE[r]["cost_range_gbp"][1] for r in selected_set if r in RETROFIT_CATALOGUE)

    # 8. Unified Response Payload
    return {
        "scenario_selected_retrofits": sorted(list(selected_set)),
        "baseline": {
            "score": base_score,
            "classification": base_classification["tier"],
            "electricity_kwh": base_elec,
            "gas_kwh": base_gas,
            "total_purchased_kwh": energy_sim["baseline_purchased_kwh"],
            "intensity_kwh_m2": round(base_intensity, 1),
            "carbon_tonnes_co2e": carbon_sim["baseline_carbon_tonnes_co2e"],
            "valuation_gbp": val_sim["baseline_valuation_gbp"],
            "subscores": base_score_result["subscores"],
            "contributions": base_score_result["contributions"]
        },
        "post_retrofit": {
            "score": post_score,
            "classification": post_classification["tier"],
            "electricity_kwh": post_elec,
            "gas_kwh": post_gas,
            "total_purchased_kwh": energy_sim["post_purchased_kwh"],
            "intensity_kwh_m2": round(post_intensity, 1),
            "carbon_tonnes_co2e": carbon_sim["post_carbon_tonnes_co2e"],
            "valuation_gbp": val_sim["scenario_valuation_gbp"],
            "subscores": post_score_result["subscores"],
            "contributions": post_score_result["contributions"]
        },
        "deltas": {
            "score_increase": post_score - base_score,
            "electricity_saving_kwh": energy_sim["electricity_saving_kwh"],
            "gas_saving_kwh": energy_sim["gas_saving_kwh"],
            "net_energy_saving_kwh": energy_sim["net_purchased_saving_kwh"],
            "carbon_reduction_tonnes": carbon_sim["carbon_saving_tonnes_co2e"],
            "carbon_reduction_pct": carbon_sim["carbon_reduction_pct"],
            "improvement_potential_pct": improvement_pot["value_pct"],
            "indicative_valuation_uplift_gbp": val_sim["indicative_uplift_gbp"],
            "indicative_valuation_uplift_pct": val_sim["indicative_uplift_pct"]
        },
        "capital_costs": {
            "total_typical_gbp": round(total_cost_typical, 2),
            "cost_range_gbp": (round(total_cost_min, 2), round(total_cost_max, 2))
        },
        "valuation_prediction_range": val_sim["prediction_range"],
        "disclaimer": val_sim["disclaimer"]
    }
