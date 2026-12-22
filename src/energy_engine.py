"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Energy Physics & Sequential Package Interaction Engine
Deterministic simulation of separate electricity and gas changes following SAP 10.2 physics,
and Model 1 annual energy consumption regression estimation.
"""

from typing import Dict, Any, List, Set, Optional, Tuple


def predict_annual_energy_consumption(property_data: Dict[str, Any]) -> Tuple[float, float]:
    """
    Model 1 Regression: Estimates annual electricity (kWh) and gas (kWh)
    based on property architectural and thermal characteristics.
    """
    area = float(property_data.get("floor_area") or property_data.get("floor_area_sqm") or 90.0)
    beds = float(property_data.get("bedrooms") or property_data.get("num_bedrooms") or 3)
    p_type = str(property_data.get("property_type", "semi-detached")).lower()
    heating = str(property_data.get("heating") or property_data.get("heating_system") or "gas_boiler").lower()
    insul = str(property_data.get("insulation") or property_data.get("insulation_condition") or "moderate").lower()
    glz = str(property_data.get("glazing") or property_data.get("window_type") or "double").lower()
    epc = str(property_data.get("energy_rating") or property_data.get("epc_rating") or "D").upper()
    has_solar = bool(property_data.get("has_solar_panels", False)) or ("solar pv" in str(property_data.get("solar", "")).lower())
    has_ctrl = bool(property_data.get("has_smart_controls", False)) or ("smart" in str(property_data.get("smart_controls", "")).lower())

    # Base heating intensity per m2 (kWh/m2/yr)
    epc_intensity_map = {
        "A": 65.0, "B": 105.0, "C": 145.0, "D": 195.0, "E": 260.0, "F": 330.0, "G": 410.0
    }
    base_intensity = epc_intensity_map.get(epc, 195.0)

    # Architectural perimeter factor
    type_mult = 1.15 if "detached" in p_type and "semi" not in p_type else (
        0.80 if "flat" in p_type or "apartment" in p_type else (
            1.05 if "semi" in p_type else (0.95 if "terraced" in p_type else 1.0)
        )
    )

    # Insulation performance factor
    insul_mult = 0.85 if "excellent" in insul else (
        0.92 if "good" in insul else (
            1.00 if "moderate" in insul or "partial" in insul else (
                1.15 if "poor" in insul else 1.25
            )
        )
    )

    total_thermal_demand = area * base_intensity * type_mult * insul_mult

    # Baseline electricity use (appliances, lighting, plug loads)
    base_elec = 1800.0 + (beds * 600.0) + (area * 8.0)
    if has_solar:
        base_elec *= 0.72  # Solar PV offsets ~28%

    # Heating fuel allocation
    if "heat pump" in heating or "heat_pump" in heating:
        heat_electricity = (total_thermal_demand * 0.85) / 3.0
        pred_elec = base_elec + heat_electricity
        pred_gas = 0.0
    elif "electric" in heating:
        pred_elec = base_elec + (total_thermal_demand * 0.85)
        pred_gas = 0.0
    else:
        ctrl_mult = 0.925 if has_ctrl else 1.0
        glz_mult = 0.90 if "triple" in glz or "modern double" in glz else (1.0 if "double" in glz else 1.10)
        pred_elec = base_elec
        pred_gas = total_thermal_demand * ctrl_mult * glz_mult

    return round(max(500.0, pred_elec), 0), round(max(0.0, pred_gas), 0)


def simulate_energy_scenario(
    baseline_electricity_kwh: float,
    baseline_gas_kwh: float,
    selected_retrofits: List[str]
) -> Dict[str, Any]:
    """
    Computes post-retrofit electricity and gas consumption according to the
    sequential package interaction mechanics:

    1. Fabric First:
       Roof insulation (15%) and Double glazing (10%) compound multiplicatively
       on baseline space/water heating gas demand (95% of baseline gas):
       Q_space,post = Q_space,base * (0.85 if roof else 1.0) * (0.90 if glazing else 1.0)

    2. Smart Controls:
       Smart thermostat reduces remaining space-heating gas demand by 7.5%:
       Q_space,post = Q_space,post * (0.925 if thermostat else 1.0)

    3. Heating Electrification:
       If Heat Pump is selected:
         Displaces remaining gas space & water heating:
         Q_delivered = Q_space,post * 0.85 (baseline boiler efficiency = 85%)
         E_elec,HP = Q_delivered / 3.0 (SCOP = 3.0)
         Post gas falls to cooking base (5% of baseline gas).
         Net electricity demand = baseline_electricity + E_elec,HP
       If Heat Pump is NOT selected:
         Post gas = Q_space,post + (0.05 * baseline_gas)
         Net electricity demand = baseline_electricity

    4. Renewables Displacement:
       If Solar PV is selected:
         Displaces 28% of net imported electricity demand:
         Final electricity = Net electricity * (1.0 - 0.28)
       If Solar PV is NOT selected:
         Final electricity = Net electricity

    5. Independent Fuel Savings:
       delta_elec = baseline_elec - final_elec (negative indicates increased consumption)
       delta_gas = baseline_gas - final_gas
    """
    base_elec = float(baseline_electricity_kwh) if baseline_electricity_kwh is not None else 0.0
    base_gas = float(baseline_gas_kwh) if baseline_gas_kwh is not None else 0.0

    selected: Set[str] = set(selected_retrofits) if selected_retrofits else set()

    q_space_base = base_gas * 0.95
    cooking_gas_base = base_gas * 0.05

    # 1. Fabric First
    fabric_factor = 1.0
    if "roof_insulation" in selected:
        fabric_factor *= (1.0 - 0.15)
    if "double_glazing" in selected:
        fabric_factor *= (1.0 - 0.10)

    q_space_post_fabric = q_space_base * fabric_factor

    # 2. Smart Controls
    controls_factor = 1.0
    if "smart_thermostat" in selected:
        controls_factor *= (1.0 - 0.075)

    q_space_post_controls = q_space_post_fabric * controls_factor

    # 3. Heating Electrification (Heat Pump)
    hp_elec_added = 0.0
    if "heat_pump" in selected:
        q_delivered = q_space_post_controls * 0.85
        hp_elec_added = q_delivered / 3.0
        final_gas = cooking_gas_base
        net_elec_before_solar = base_elec + hp_elec_added
    else:
        final_gas = q_space_post_controls + cooking_gas_base
        net_elec_before_solar = base_elec

    # 4. Renewables Displacement (Solar PV)
    if "solar_panels" in selected:
        solar_displacement_kwh = net_elec_before_solar * 0.28
        final_elec = net_elec_before_solar - solar_displacement_kwh
    else:
        solar_displacement_kwh = 0.0
        final_elec = net_elec_before_solar

    final_elec = max(0.0, round(final_elec, 1))
    final_gas = max(0.0, round(final_gas, 1))

    elec_saving = round(base_elec - final_elec, 1)
    gas_saving = round(base_gas - final_gas, 1)

    baseline_purchased = base_elec + base_gas
    final_purchased = final_elec + final_gas
    net_purchased_saving = round(baseline_purchased - final_purchased, 1)

    return {
        "baseline_electricity_kwh": round(base_elec, 1),
        "baseline_gas_kwh": round(base_gas, 1),
        "baseline_purchased_kwh": round(baseline_purchased, 1),
        "post_electricity_kwh": final_elec,
        "post_gas_kwh": final_gas,
        "post_purchased_kwh": round(final_purchased, 1),
        "electricity_saving_kwh": elec_saving,
        "gas_saving_kwh": gas_saving,
        "net_purchased_saving_kwh": net_purchased_saving,
        "selected_retrofits": sorted(list(selected)),
        "heat_pump_electricity_added_kwh": round(hp_elec_added, 1),
        "solar_electricity_displaced_kwh": round(solar_displacement_kwh, 1)
    }
