"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Classification & Inefficiency Diagnostics Module
Validates exact classification boundaries and flags structural inefficiencies.
"""

from typing import Dict, Any, List, Optional
from src.config import CLASSIFICATION_TIERS


def classify_score(score: int) -> Dict[str, Any]:
    """
    Classifies integer Green Home Score (0-100) across 5 exact official tiers:
    80-100: Highly efficient
    65-79:  Good
    50-64:  Moderate
    30-49:  Poor
    0-29:   Very poor
    """
    s = int(round(score))
    s = max(0, min(100, s))

    for min_val, max_val, tier_name, tier_desc in CLASSIFICATION_TIERS:
        if min_val <= s <= max_val:
            is_priority = tier_name in ["Poor", "Very poor"]
            return {
                "score": s,
                "tier": tier_name,
                "description": tier_desc,
                "is_priority_retrofit": is_priority,
                "tier_bounds": (min_val, max_val)
            }

    # Fallback safety
    return {
        "score": s,
        "tier": "Very poor",
        "description": "Severe energy deprivation; urgent intervention required.",
        "is_priority_retrofit": True,
        "tier_bounds": (0, 29)
    }


def diagnose_inefficiencies(
    property_data: Dict[str, Any],
    annualised_intensity_kwh_m2: Optional[float] = None
) -> List[Dict[str, str]]:
    """
    Diagnoses specific physical inefficiency causes for the property.
    Rules:
    - High Intensity per m2: intensity > 220 kWh/m2/yr (>300 indicates severe energy loss)
    - Substandard Fabric: insulation in ['Poor', 'Very poor']
    - Inefficient Heating: heating in ['Old Inefficient Boiler', 'Non-condensing Boiler', 'Electric Resistance']
    - Window Conduction: glazing in ['Single glazing', 'Secondary glazing']
    - Zero Renewables & Controls: solar == 'None' and smart_controls in ['None', 'Basic programmer']
    """
    issues: List[Dict[str, str]] = []

    # Check intensity
    intensity = annualised_intensity_kwh_m2
    if intensity is None:
        intensity = property_data.get("energy_intensity_kwh_m2")
    if intensity is None:
        elec = property_data.get("electricity_kwh")
        gas = property_data.get("gas_kwh")
        area = property_data.get("floor_area")
        if elec is not None and gas is not None and area and area > 0:
            intensity = (float(elec) + float(gas)) / float(area)

    if intensity is not None:
        if intensity > 300.0:
            issues.append({
                "code": "SEVERE_HIGH_INTENSITY",
                "severity": "Critical",
                "issue": f"Severe energy intensity of {intensity:.1f} kWh/m²/yr (UK residential average is ~180-220).",
                "remedy": "Urgent whole-house fabric and heating overhaul required."
            })
        elif intensity > 220.0:
            issues.append({
                "code": "ELEVATED_INTENSITY",
                "severity": "High",
                "issue": f"Elevated energy intensity of {intensity:.1f} kWh/m²/yr exceeds UK average benchmark.",
                "remedy": "Prioritise fabric insulation and smart thermostatic setback."
            })

    # Substandard Fabric
    insulation = property_data.get("insulation")
    if insulation in ["Poor", "Very poor"]:
        issues.append({
            "code": "SUBSTANDARD_FABRIC",
            "severity": "High",
            "issue": f"Substandard roof/loft insulation ({insulation}) causing continuous convective heat loss.",
            "remedy": "Top up loft insulation to >=300mm standard depth."
        })

    # Inefficient Heating
    heating = property_data.get("heating")
    if heating in ["Old Inefficient Boiler", "Non-condensing Boiler", "Electric Resistance"]:
        issues.append({
            "code": "INEFFICIENT_HEATING",
            "severity": "High",
            "issue": f"Primary heating installation ({heating}) operates at substandard seasonal thermal efficiency.",
            "remedy": "Replace with a high-efficiency Air Source Heat Pump (ASHP) or modern condensing boiler."
        })

    # Window Conduction
    glazing = property_data.get("glazing")
    if glazing in ["Single glazing", "Secondary glazing"]:
        issues.append({
            "code": "WINDOW_CONDUCTION",
            "severity": "Medium",
            "issue": f"Glazing specification ({glazing}) allows significant conductive and draught losses.",
            "remedy": "Upgrade to modern low-E double or triple glazing."
        })

    # Renewables & Controls
    solar = property_data.get("solar", "None")
    controls = property_data.get("smart_controls", "None")
    if solar == "None" and controls in ["None", "Basic programmer"]:
        issues.append({
            "code": "ZERO_RENEWABLES_CONTROLS",
            "severity": "Medium",
            "issue": "100% grid electricity reliance combined with lack of intelligent heating scheduling.",
            "remedy": "Install on-site Solar PV generation and a smart thermostat with weather compensation."
        })

    return issues


def calculate_improvement_potential(
    baseline_purchased_kwh: Optional[float],
    post_retrofit_purchased_kwh: Optional[float]
) -> Dict[str, Any]:
    """
    Computes improvement potential:
    100 * (E_baseline - E_after) / E_baseline
    Where purchased energy = imported electricity + gas consumed.
    If baseline energy is <= 0 or missing, safely returns status 'unavailable'
    with explanatory reason to strictly avoid division-by-zero errors.
    """
    if baseline_purchased_kwh is None or baseline_purchased_kwh <= 0:
        return {
            "status": "unavailable",
            "value_pct": None,
            "reason": "Baseline purchased energy is zero or missing; improvement potential cannot be calculated without dividing by zero."
        }

    if post_retrofit_purchased_kwh is None:
        return {
            "status": "unavailable",
            "value_pct": None,
            "reason": "Post-retrofit energy projection is unavailable."
        }

    reduction = baseline_purchased_kwh - post_retrofit_purchased_kwh
    improvement_pct = (reduction / baseline_purchased_kwh) * 100.0
    improvement_pct = max(0.0, round(improvement_pct, 2))

    return {
        "status": "available",
        "value_pct": improvement_pct,
        "baseline_purchased_kwh": round(baseline_purchased_kwh, 1),
        "post_retrofit_purchased_kwh": round(post_retrofit_purchased_kwh, 1),
        "saved_purchased_kwh": round(reduction, 1)
    }
