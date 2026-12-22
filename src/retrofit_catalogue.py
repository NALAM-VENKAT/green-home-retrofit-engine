"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Retrofit Catalogue & Rich Feasibility Recommendation Module (Fusion Model)
Combines physical feasibility constraints, sequential interaction physics,
and comprehensive engineering guidance (maintenance, feasibility, assumptions).
"""

from typing import Dict, Any, List, Optional
from src.config import RETROFIT_CATALOGUE, EMISSION_FACTORS
from src.carbon_engine import calculate_carbon_impact


# Comprehensive indicative costs and engineering metadata
RETROFIT_METADATA: Dict[str, Dict[str, Any]] = {
    "roof_insulation": {
        "name": "Roof / Loft Insulation",
        "type": "roof_insulation",
        "category": "Fabric",
        "icon": "🏠",
        "cost_low": 800.0,
        "cost_high": 1800.0,
        "typical_cost": 1200.0,
        "typical_saving_pct": 0.15,
        "priority_order": 1,
        "feasibility_conditions": [
            "Accessible loft or roof void space required.",
            "Roof timbers and sarking felt must be free from rot and moisture.",
            "Adequate eaves ventilation (minimum 10mm continuous gap) must be preserved to prevent interstitial condensation.",
            "Electrical cables routed above insulation layer per BS 7671."
        ],
        "maintenance_notes": "Inspect loft insulation every 5-10 years for settling or moisture damage. Ensure ventilation grilles remain unobstructed. Generally maintenance-free.",
        "assumptions": [
            "Assumes 15% reduction in space-heating gas demand (typical range 12–18%).",
            "Assumes space and water heating constitutes approximately 95% of domestic natural gas usage.",
            "Insulation upgraded to current Part L building regulations standard (>=300mm mineral wool)."
        ]
    },
    "double_glazing": {
        "name": "Modern Double Glazing",
        "type": "double_glazing",
        "category": "Fabric",
        "icon": "🪟",
        "cost_low": 3500.0,
        "cost_high": 7000.0,
        "typical_cost": 4500.0,
        "typical_saving_pct": 0.10,
        "priority_order": 2,
        "feasibility_conditions": [
            "FENSA or CERTASS certified installation required for building regulations compliance.",
            "Listed buildings or designated conservation areas may require local planning authority consent.",
            "Window reveals and structural lintels must be sound.",
            "Trickle vents required to maintain background ventilation."
        ],
        "maintenance_notes": "Clean frames and lubricate friction stays annually. Check perimeter seals and desiccant spacers every 5 years; typical unit lifespan is 20–30 years.",
        "assumptions": [
            "Assumes 10% reduction in space-heating demand (typical range 8–12%).",
            "Replaces single, secondary, or pre-2002 uninsulated double glazing with low-E argon-filled units (U <= 1.4 W/m²K).",
            "Capital costs depend on property aperture count and frame material."
        ]
    },
    "smart_thermostat": {
        "name": "Smart Thermostat & Controls",
        "type": "smart_thermostat",
        "category": "Controls",
        "icon": "🌡️",
        "cost_low": 180.0,
        "cost_high": 350.0,
        "typical_cost": 250.0,
        "typical_saving_pct": 0.075,
        "priority_order": 3,
        "feasibility_conditions": [
            "Compatible central heating boiler or heat pump wiring interface (OpenTherm or 230V switched).",
            "Active domestic broadband / 2.4 GHz Wi-Fi network required for remote app control.",
            "Thermostatic Radiator Valves (TRVs) installed on radiators for optimal multi-room zoning."
        ],
        "maintenance_notes": "Firmware updates download automatically via Wi-Fi. Replace battery backup cells every 1–2 years if not hardwired. Review heating schedules seasonally.",
        "assumptions": [
            "Assumes 7.5% reduction in space-heating gas demand via automated setback, geofencing, and weather compensation (typical range 5–10%).",
            "Actual savings correlate with household occupancy routines."
        ]
    },
    "heat_pump": {
        "name": "Air Source Heat Pump (ASHP)",
        "type": "heat_pump",
        "category": "Heating",
        "icon": "♨️",
        "cost_low": 8000.0,
        "cost_high": 14000.0,
        "typical_cost": 10500.0,
        "typical_saving_pct": 0.20,
        "priority_order": 4,
        "feasibility_conditions": [
            "Sufficient external garden or wall space for outdoor compressor unit (minimum 1m clearance).",
            "Property thermal fabric should ideally have moderate or good insulation to achieve low-temperature flow.",
            "Radiators may require sizing check to operate effectively at 45–50°C flow temperatures.",
            "MCS-certified installation required to qualify for Boiler Upgrade Scheme (BUS) grant funding."
        ],
        "maintenance_notes": "Annual servicing recommended (~£150–200/yr). Clear leaf debris from evaporator coils monthly. Typical compressor lifespan is 15–20 years.",
        "assumptions": [
            "Displaces 95% of baseline natural gas consumption (space and water heating). Gas drops to 5% cooking base.",
            "Seasonal Coefficient of Performance (SCOP) modeled at 3.0 (3 kWh delivered heat per 1 kWh electricity).",
            "Electricity consumption increases to power the heat pump compressor (reflected as negative electricity saving).",
            "Boiler baseline seasonal efficiency assumed at 85%."
        ]
    },
    "solar_panels": {
        "name": "Solar PV Panels (3.8 kWp)",
        "type": "solar_panels",
        "category": "Renewables",
        "icon": "☀️",
        "cost_low": 5000.0,
        "cost_high": 8500.0,
        "typical_cost": 6200.0,
        "typical_saving_pct": 0.28,
        "priority_order": 5,
        "feasibility_conditions": [
            "Pitched roof oriented South, East, or West with minimal tree or building shading.",
            "Roof structural rafters must support static array load (~15–20 kg/m²).",
            "DNO (District Network Operator) G98 or G99 grid connection notification required.",
            "Flats with communal roofs require leaseholder agreement."
        ],
        "maintenance_notes": "Inverter lifespan is typically 10–12 years (replacement cost ~£800). Panels are self-cleaning with rainwater on pitches >15°; check array every 3–5 years.",
        "assumptions": [
            "Typical 3.8 kWp domestic array generating ~3,200 kWh/year in UK conditions.",
            "Displaces 28% of net imported grid electricity demand through on-site self-consumption (range 20–35%).",
            "Surplus generation can be monetised through the Smart Export Guarantee (SEG)."
        ]
    }
}


def evaluate_retrofit_suitability(
    property_data: Dict[str, Any],
    baseline_elec: Optional[float] = None,
    baseline_gas: Optional[float] = None
) -> List[Dict[str, Any]]:
    """
    Evaluates property characteristics and generates rich, transparent recommendations
    across all 5 core interventions.
    
    Returns structured recommendations ordered by suitability rank and dependency order:
    1. High Priority Feasible Retrofits
    2. Medium Priority Feasible Retrofits
    3. Low Priority Retrofits
    4. Already Installed / Not Applicable Retrofits (clearly labeled)
    """
    b_elec = float(baseline_elec or property_data.get("baseline_electricity_kwh") or property_data.get("electricity_kwh") or 3600.0)
    b_gas = float(baseline_gas or property_data.get("baseline_gas_kwh") or property_data.get("gas_kwh") or 11500.0)

    p_type = property_data.get("property_type", "semi-detached").lower()
    heating = property_data.get("heating") or property_data.get("heating_system") or "Standard Condensing"
    insul = property_data.get("insulation") or property_data.get("insulation_condition") or "Moderate"
    glz = property_data.get("glazing") or property_data.get("window_type") or "Older double glazing"
    solar = property_data.get("solar")
    has_solar = bool(property_data.get("has_solar_panels", False)) or (solar in ["Solar PV", "Solar PV + Battery"])
    controls = property_data.get("smart_controls")
    has_controls = bool(property_data.get("has_smart_controls", False)) or (controls in ["Smart thermostat", "Smart zoning + TRVs"])

    recommendations: List[Dict[str, Any]] = []

    # 1. Roof Insulation
    meta_roof = RETROFIT_METADATA["roof_insulation"]
    already_roof = str(insul).capitalize() in ["Excellent", "Good"]
    if already_roof:
        recommendations.append({
            **meta_roof,
            "suitability": "Not Applicable",
            "already_present": True,
            "not_applicable_reason": f"Property already has {insul} thermal roof insulation standard.",
            "relevance_reason": "Thermal envelope already achieves high insulation performance.",
            "estimated_electricity_saving_kwh": 0.0,
            "estimated_gas_saving_kwh": 0.0,
            "estimated_carbon_reduction_kg": 0.0,
            "indicative_cost_low_gbp": None,
            "indicative_cost_high_gbp": None,
            "typical_cost_gbp": meta_roof["typical_cost"]
        })
    else:
        # Space heating is ~95% of gas; 15% reduction
        gas_saved = round(b_gas * 0.95 * 0.15, 1)
        carbon_saved_kg = round(gas_saved * EMISSION_FACTORS["gas"]["factor_kg_per_kwh"], 1)
        suitability = "High" if str(insul).capitalize() in ["Poor", "Very poor", "None"] else "Medium"
        recommendations.append({
            **meta_roof,
            "suitability": suitability,
            "already_present": False,
            "not_applicable_reason": None,
            "relevance_reason": f"Current insulation standard is {insul}. Upgrading to >=300mm standard depth cuts space heating gas loss by ~15% before mechanical heating upgrades.",
            "estimated_electricity_saving_kwh": 0.0,
            "estimated_gas_saving_kwh": gas_saved,
            "estimated_carbon_reduction_kg": carbon_saved_kg,
            "indicative_cost_low_gbp": meta_roof["cost_low"],
            "indicative_cost_high_gbp": meta_roof["cost_high"],
            "typical_cost_gbp": meta_roof["typical_cost"]
        })

    # 2. Double Glazing
    meta_glz = RETROFIT_METADATA["double_glazing"]
    already_glz = str(glz).lower() in ["triple glazing", "triple", "modern double glazing", "modern double"]
    if already_glz:
        recommendations.append({
            **meta_glz,
            "suitability": "Not Applicable",
            "already_present": True,
            "not_applicable_reason": f"Property already has high-performance {glz}.",
            "relevance_reason": "Glazing specifications already comply with modern thermal regulations.",
            "estimated_electricity_saving_kwh": 0.0,
            "estimated_gas_saving_kwh": 0.0,
            "estimated_carbon_reduction_kg": 0.0,
            "indicative_cost_low_gbp": None,
            "indicative_cost_high_gbp": None,
            "typical_cost_gbp": meta_glz["typical_cost"]
        })
    else:
        gas_saved = round(b_gas * 0.95 * 0.10, 1)
        carbon_saved_kg = round(gas_saved * EMISSION_FACTORS["gas"]["factor_kg_per_kwh"], 1)
        suitability = "High" if str(glz).lower() in ["single glazing", "single"] else "Medium"
        recommendations.append({
            **meta_glz,
            "suitability": suitability,
            "already_present": False,
            "not_applicable_reason": None,
            "relevance_reason": f"Current window glazing is {glz}. Upgrading to modern low-E double glazing eliminates cold draughts and cuts window heat conduction by ~10%.",
            "estimated_electricity_saving_kwh": 0.0,
            "estimated_gas_saving_kwh": gas_saved,
            "estimated_carbon_reduction_kg": carbon_saved_kg,
            "indicative_cost_low_gbp": meta_glz["cost_low"],
            "indicative_cost_high_gbp": meta_glz["cost_high"],
            "typical_cost_gbp": meta_glz["typical_cost"]
        })

    # 3. Smart Thermostat
    meta_ctrl = RETROFIT_METADATA["smart_thermostat"]
    if has_controls:
        recommendations.append({
            **meta_ctrl,
            "suitability": "Not Applicable",
            "already_present": True,
            "not_applicable_reason": "Smart thermostatic heating controls are already present.",
            "relevance_reason": "Smart automated heating management is already installed.",
            "estimated_electricity_saving_kwh": 0.0,
            "estimated_gas_saving_kwh": 0.0,
            "estimated_carbon_reduction_kg": 0.0,
            "indicative_cost_low_gbp": None,
            "indicative_cost_high_gbp": None,
            "typical_cost_gbp": meta_ctrl["typical_cost"]
        })
    else:
        gas_saved = round(b_gas * 0.95 * 0.075, 1)
        carbon_saved_kg = round(gas_saved * EMISSION_FACTORS["gas"]["factor_kg_per_kwh"], 1)
        recommendations.append({
            **meta_ctrl,
            "suitability": "High",
            "already_present": False,
            "not_applicable_reason": None,
            "relevance_reason": "Lacks intelligent heating scheduling. Smart thermostat delivers automated setback and weather compensation, eliminating unnecessary boiler runtime.",
            "estimated_electricity_saving_kwh": 0.0,
            "estimated_gas_saving_kwh": gas_saved,
            "estimated_carbon_reduction_kg": carbon_saved_kg,
            "indicative_cost_low_gbp": meta_ctrl["cost_low"],
            "indicative_cost_high_gbp": meta_ctrl["cost_high"],
            "typical_cost_gbp": meta_ctrl["typical_cost"]
        })

    # 4. Heat Pump
    meta_hp = RETROFIT_METADATA["heat_pump"]
    already_hp = "heat pump" in str(heating).lower()
    if already_hp:
        recommendations.append({
            **meta_hp,
            "suitability": "Not Applicable",
            "already_present": True,
            "not_applicable_reason": "Air Source Heat Pump is already installed as primary heating.",
            "relevance_reason": "Heating electrification already implemented.",
            "estimated_electricity_saving_kwh": 0.0,
            "estimated_gas_saving_kwh": 0.0,
            "estimated_carbon_reduction_kg": 0.0,
            "indicative_cost_low_gbp": None,
            "indicative_cost_high_gbp": None,
            "typical_cost_gbp": meta_hp["typical_cost"]
        })
    else:
        # Displaces 95% of gas, increases electricity by (gas * 0.95 * 0.85 / 3.0)
        gas_saved = round(b_gas * 0.95, 1)
        elec_added = round((b_gas * 0.95 * 0.85) / 3.0, 1)
        elec_saving = -elec_added
        carbon_saved_kg = round(
            (elec_saving * EMISSION_FACTORS["electricity"]["factor_kg_per_kwh"]) +
            (gas_saved * EMISSION_FACTORS["gas"]["factor_kg_per_kwh"]),
            1
        )
        suitability = "High" if str(heating) in ["Old Inefficient Boiler", "Non-condensing Boiler", "Electric Resistance", "oil_boiler"] else "Medium"
        recommendations.append({
            **meta_hp,
            "suitability": suitability,
            "already_present": False,
            "not_applicable_reason": None,
            "relevance_reason": f"Replacing existing {heating} with an Air Source Heat Pump (SCOP >= 3.0) completely displaces heating gas combustion, delivering significant net carbon abatement.",
            "estimated_electricity_saving_kwh": elec_saving,
            "estimated_gas_saving_kwh": gas_saved,
            "estimated_carbon_reduction_kg": carbon_saved_kg,
            "indicative_cost_low_gbp": meta_hp["cost_low"],
            "indicative_cost_high_gbp": meta_hp["cost_high"],
            "typical_cost_gbp": meta_hp["typical_cost"]
        })

    # 5. Solar Panels
    meta_pv = RETROFIT_METADATA["solar_panels"]
    if has_solar:
        recommendations.append({
            **meta_pv,
            "suitability": "Not Applicable",
            "already_present": True,
            "not_applicable_reason": "On-site Solar Photovoltaic system is already installed.",
            "relevance_reason": "Rooftop renewable generation already operating.",
            "estimated_electricity_saving_kwh": 0.0,
            "estimated_gas_saving_kwh": 0.0,
            "estimated_carbon_reduction_kg": 0.0,
            "indicative_cost_low_gbp": None,
            "indicative_cost_high_gbp": None,
            "typical_cost_gbp": meta_pv["typical_cost"]
        })
    elif "flat" in p_type or "apartment" in p_type:
        recommendations.append({
            **meta_pv,
            "suitability": "Low",
            "already_present": False,
            "not_applicable_reason": "Flat / apartment properties typically lack demised rooftop ownership for individual PV arrays.",
            "relevance_reason": "Solar PV suitability is constrained for individual flat owners due to shared freehold roof ownership.",
            "estimated_electricity_saving_kwh": round(b_elec * 0.28, 1),
            "estimated_gas_saving_kwh": 0.0,
            "estimated_carbon_reduction_kg": round((b_elec * 0.28) * EMISSION_FACTORS["electricity"]["factor_kg_per_kwh"], 1),
            "indicative_cost_low_gbp": None,
            "indicative_cost_high_gbp": None,
            "typical_cost_gbp": meta_pv["typical_cost"]
        })
    else:
        elec_saved = round(b_elec * 0.28, 1)
        carbon_saved_kg = round(elec_saved * EMISSION_FACTORS["electricity"]["factor_kg_per_kwh"], 1)
        recommendations.append({
            **meta_pv,
            "suitability": "High",
            "already_present": False,
            "not_applicable_reason": None,
            "relevance_reason": "Property has dedicated roof space suitable for a 3.8 kWp solar PV system, offsetting up to 28% of metered grid electricity imports.",
            "estimated_electricity_saving_kwh": elec_saved,
            "estimated_gas_saving_kwh": 0.0,
            "estimated_carbon_reduction_kg": carbon_saved_kg,
            "indicative_cost_low_gbp": meta_pv["cost_low"],
            "indicative_cost_high_gbp": meta_pv["cost_high"],
            "typical_cost_gbp": meta_pv["typical_cost"]
        })

    # Sort order: High -> Medium -> Low -> Not Applicable
    suitability_rank = {"High": 0, "Medium": 1, "Low": 2, "Not Applicable": 3}
    recommendations.sort(key=lambda x: (suitability_rank.get(x["suitability"], 4), x["priority_order"]))

    return recommendations


def get_all_retrofits() -> List[Dict[str, Any]]:
    """Returns static catalogue of all 5 supported retrofits."""
    return sorted(list(RETROFIT_METADATA.values()), key=lambda x: x["priority_order"])
