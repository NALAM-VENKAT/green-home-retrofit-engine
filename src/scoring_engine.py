"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Mathematical Scoring Engine Module
Deterministic calculation of the 0-100 Green Home Score using fixed SAP-aligned weights.
"""

from typing import Dict, Any, List, Optional
import math
from src.config import (
    SCORING_WEIGHTS,
    EPC_SCORES,
    INSULATION_SCORES,
    HEATING_SCORES,
    GLAZING_SCORES,
    RENEWABLE_SCORES,
    CONTROLS_SCORES,
    MISSING_DATA_BENCHMARKS
)


def calculate_intensity_subscore(intensity_kwh_m2: Optional[float]) -> float:
    """
    Computes strictly monotonic energy consumption intensity sub-score in [0, 100].
    I <= 50: 100.0 pts (Near net-zero standard)
    50 < I <= 100: Linear decrease from 100 to 80
    100 < I <= 150: Linear decrease from 80 to 60
    150 < I <= 250: Linear decrease from 60 to 40 (UK average ~180-220)
    250 < I <= 400: Linear decrease from 40 to 15 (uninsulated stock)
    I > 400: max(0.0, 15.0 - (I - 400) * 0.05)
    """
    if intensity_kwh_m2 is None or math.isnan(intensity_kwh_m2):
        return calculate_intensity_subscore(MISSING_DATA_BENCHMARKS["intensity_kwh_m2"])

    I = float(intensity_kwh_m2)
    if I < 0.0:
        I = 0.0
    if I <= 50.0:
        score = 100.0
    elif I <= 100.0:
        score = 100.0 - ((I - 50.0) / 50.0) * 20.0
    elif I <= 150.0:
        score = 80.0 - ((I - 100.0) / 50.0) * 20.0
    elif I <= 250.0:
        score = 60.0 - ((I - 150.0) / 100.0) * 20.0
    elif I <= 400.0:
        score = 40.0 - ((I - 250.0) / 150.0) * 25.0
    else:
        score = max(0.0, 15.0 - (I - 400.0) * 0.05)

    return max(0.0, min(100.0, score))


def calculate_green_home_score(
    property_data: Dict[str, Any],
    annualised_intensity_kwh_m2: Optional[float] = None
) -> Dict[str, Any]:
    """
    Calculates the 0-100 Green Home Score, component sub-scores, and weighted contributions.
    Returns:
        {
            "final_score": int (0-100),
            "unrounded_score": float,
            "subscores": Dict[str, float],
            "contributions": Dict[str, float],
            "weights": Dict[str, float],
            "is_provisional": bool,
            "completeness_pct": float,
            "imputed_fields": List[str]
        }
    """
    imputed_fields: List[str] = []
    subscores: Dict[str, float] = {}

    # 1. Energy Efficiency (EPC Band) - 25%
    epc_val = property_data.get("energy_rating") or property_data.get("epc_rating")
    if epc_val and str(epc_val).upper() in EPC_SCORES:
        subscores["energy_efficiency"] = EPC_SCORES[str(epc_val).upper()]
    else:
        benchmark_val, benchmark_score = MISSING_DATA_BENCHMARKS["energy_rating"]
        subscores["energy_efficiency"] = benchmark_score
        imputed_fields.append("energy_rating")

    # 2. Consumption Intensity - 20%
    intensity = annualised_intensity_kwh_m2
    if intensity is None:
        intensity = property_data.get("energy_intensity_kwh_m2")
    if intensity is None:
        # Check if electricity and gas are available along with floor area
        elec = property_data.get("electricity_kwh")
        gas = property_data.get("gas_kwh")
        area = property_data.get("floor_area")
        if elec is not None and gas is not None and area and area > 0:
            intensity = (float(elec) + float(gas)) / float(area)

    if intensity is not None and intensity >= 0:
        subscores["energy_intensity"] = calculate_intensity_subscore(intensity)
    else:
        subscores["energy_intensity"] = calculate_intensity_subscore(MISSING_DATA_BENCHMARKS["intensity_kwh_m2"])
        imputed_fields.append("energy_intensity")

    # 3. Insulation - 15%
    insul_val = property_data.get("insulation")
    if insul_val in INSULATION_SCORES:
        subscores["insulation"] = INSULATION_SCORES[insul_val]
    else:
        benchmark_val, benchmark_score = MISSING_DATA_BENCHMARKS["insulation"]
        subscores["insulation"] = benchmark_score
        imputed_fields.append("insulation")

    # 4. Heating System - 15%
    heat_val = property_data.get("heating")
    if heat_val in HEATING_SCORES:
        subscores["heating"] = HEATING_SCORES[heat_val]
    else:
        benchmark_val, benchmark_score = MISSING_DATA_BENCHMARKS["heating"]
        subscores["heating"] = benchmark_score
        imputed_fields.append("heating")

    # 5. Windows & Glazing - 10%
    glaze_val = property_data.get("glazing")
    if glaze_val in GLAZING_SCORES:
        subscores["glazing"] = GLAZING_SCORES[glaze_val]
    else:
        benchmark_val, benchmark_score = MISSING_DATA_BENCHMARKS["glazing"]
        subscores["glazing"] = benchmark_score
        imputed_fields.append("glazing")

    # 6. Renewable Energy - 10%
    solar_val = property_data.get("solar")
    if solar_val in RENEWABLE_SCORES:
        subscores["renewables"] = RENEWABLE_SCORES[solar_val]
    else:
        benchmark_val, benchmark_score = MISSING_DATA_BENCHMARKS["solar"]
        subscores["renewables"] = benchmark_score
        imputed_fields.append("solar")

    # 7. Smart Energy Controls - 5%
    controls_val = property_data.get("smart_controls")
    if controls_val in CONTROLS_SCORES:
        subscores["smart_controls"] = CONTROLS_SCORES[controls_val]
    else:
        benchmark_val, benchmark_score = MISSING_DATA_BENCHMARKS["smart_controls"]
        subscores["smart_controls"] = benchmark_score
        imputed_fields.append("smart_controls")

    # Ensure every sub-score is bounded in [0, 100]
    for k in subscores:
        subscores[k] = max(0.0, min(100.0, float(subscores[k])))

    # Compute weighted contributions
    contributions: Dict[str, float] = {}
    unrounded_score = 0.0
    for key, weight in SCORING_WEIGHTS.items():
        contrib = weight * subscores[key]
        contributions[key] = round(contrib, 2)
        unrounded_score += contrib

    final_score = int(round(unrounded_score))
    final_score = max(0, min(100, final_score))

    total_dimensions = len(SCORING_WEIGHTS)
    provided_dimensions = total_dimensions - len(imputed_fields)
    completeness_pct = round((provided_dimensions / total_dimensions) * 100.0, 1)
    is_provisional = len(imputed_fields) > 0

    return {
        "final_score": final_score,
        "unrounded_score": round(unrounded_score, 2),
        "subscores": subscores,
        "contributions": contributions,
        "weights": SCORING_WEIGHTS,
        "is_provisional": is_provisional,
        "completeness_pct": completeness_pct,
        "imputed_fields": imputed_fields
    }
