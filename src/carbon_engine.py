"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Deterministic Carbon Reduction Engine
Evaluates GHG emissions reductions using official UK DESNZ/Defra 2023 factors.
"""

from typing import Dict, Any
from src.config import EMISSION_FACTORS


def calculate_carbon_impact(
    baseline_electricity_kwh: float,
    baseline_gas_kwh: float,
    electricity_saving_kwh: float,
    gas_saving_kwh: float
) -> Dict[str, Any]:
    """
    Converts per-fuel energy savings into verified carbon reductions using
    official UK Government DESNZ/Defra 2023 greenhouse gas conversion factors:

    EF_elec = 0.20707 kg CO2e / kWh
    EF_gas  = 0.18254 kg CO2e / kWh

    delta_C = (delta_E_elec * EF_elec) + (delta_E_gas * EF_gas)

    Reports emissions separately by fuel and in total, providing both
    kg CO2e/year and tonnes CO2e/year.
    """
    ef_elec = EMISSION_FACTORS["electricity"]["factor_kg_per_kwh"]
    ef_gas = EMISSION_FACTORS["gas"]["factor_kg_per_kwh"]

    # Baseline emissions
    base_elec_kg = (baseline_electricity_kwh or 0.0) * ef_elec
    base_gas_kg = (baseline_gas_kwh or 0.0) * ef_gas
    baseline_total_kg = base_elec_kg + base_gas_kg

    # Savings (positive = reduction, negative = increase in emissions)
    elec_saving_kg = (electricity_saving_kwh or 0.0) * ef_elec
    gas_saving_kg = (gas_saving_kwh or 0.0) * ef_gas
    total_saving_kg = elec_saving_kg + gas_saving_kg

    # Post-retrofit emissions
    post_elec_kg = max(0.0, base_elec_kg - elec_saving_kg)
    post_gas_kg = max(0.0, base_gas_kg - gas_saving_kg)
    post_total_kg = post_elec_kg + post_gas_kg

    # Tonnes conversion (1 tonne = 1000 kg)
    baseline_total_tonnes = baseline_total_kg / 1000.0
    post_total_tonnes = post_total_kg / 1000.0
    total_saving_tonnes = total_saving_kg / 1000.0

    # Percentage reduction
    if baseline_total_kg > 0:
        carbon_reduction_pct = round((total_saving_kg / baseline_total_kg) * 100.0, 2)
    else:
        carbon_reduction_pct = 0.0

    return {
        "baseline_carbon_kg_co2e": round(baseline_total_kg, 2),
        "baseline_carbon_tonnes_co2e": round(baseline_total_tonnes, 3),
        "post_carbon_kg_co2e": round(post_total_kg, 2),
        "post_carbon_tonnes_co2e": round(post_total_tonnes, 3),
        "carbon_saving_kg_co2e": round(total_saving_kg, 2),
        "carbon_saving_tonnes_co2e": round(total_saving_tonnes, 3),
        "electricity_carbon_saving_kg": round(elec_saving_kg, 2),
        "gas_carbon_saving_kg": round(gas_saving_kg, 2),
        "carbon_reduction_pct": carbon_reduction_pct,
        "emission_factors_used": {
            "electricity": EMISSION_FACTORS["electricity"],
            "gas": EMISSION_FACTORS["gas"]
        }
    }
