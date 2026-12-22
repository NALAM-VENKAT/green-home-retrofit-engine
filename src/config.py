"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Configuration & Immutable Standards Module
Grounded in SAP 10.2 and DESNZ/Defra 2023 greenhouse gas reporting standards.
"""

from typing import Dict, Any, List, Tuple

# -----------------------------------------------------------------------------
# 1. FIXED SCORING COMPONENT WEIGHTS (Must sum strictly to 1.0 / 100%)
# -----------------------------------------------------------------------------
SCORING_WEIGHTS: Dict[str, float] = {
    "energy_efficiency": 0.25,        # 25% Recorded EPC rating
    "energy_intensity": 0.20,         # 20% Annualised metered kWh/m2/yr
    "insulation": 0.15,               # 15% Building fabric thermal standard
    "heating": 0.15,                  # 15% Heating installation efficiency
    "glazing": 0.10,                  # 10% Window specification
    "renewables": 0.10,               # 10% On-site generation (Solar PV)
    "smart_controls": 0.05            # 5% Thermostatic management
}

# Invariant weight assertion
assert abs(sum(SCORING_WEIGHTS.values()) - 1.0) < 1e-9, "Scoring weights must strictly sum to 1.0"

# -----------------------------------------------------------------------------
# 2. GREEN HOME SCORE CLASSIFICATION TIERS (Integer Boundaries)
# -----------------------------------------------------------------------------
CLASSIFICATION_TIERS: List[Tuple[int, int, str, str]] = [
    (80, 100, "Highly efficient", "Passive house or deep-retrofit standard (minimal operational carbon)."),
    (65, 79, "Good", "Modern high-performance building regulations standard."),
    (50, 64, "Moderate", "Typical existing UK residential housing stock standard."),
    (30, 49, "Poor", "Substandard fabric, high heat loss; flagged for priority retrofit intervention."),
    (0, 29, "Very poor", "Severe energy deprivation, single glazing, uninsulated; urgent intervention required.")
]

# -----------------------------------------------------------------------------
# 3. OFFICIAL UK DESNZ / DEFRA 2023 GREENHOUSE GAS EMISSIONS FACTORS
# -----------------------------------------------------------------------------
# Units: kg CO2e per kWh
EMISSION_FACTORS: Dict[str, Dict[str, Any]] = {
    "electricity": {
        "factor_kg_per_kwh": 0.20707,
        "source": "DESNZ / Defra 2023 UK Government GHG Conversion Factors (Grid Electricity Generation & Transmission)",
        "year": 2023,
        "unit": "kg CO2e/kWh"
    },
    "gas": {
        "factor_kg_per_kwh": 0.18254,
        "source": "DESNZ / Defra 2023 UK Government GHG Conversion Factors (Natural Gas Gross Calorific Value)",
        "year": 2023,
        "unit": "kg CO2e/kWh"
    }
}

# -----------------------------------------------------------------------------
# 4. STRICTLY MONOTONIC SUB-SCORE MAPPINGS (0 to 100 points)
# -----------------------------------------------------------------------------
# Energy Efficiency (EPC Band)
EPC_SCORES: Dict[str, float] = {
    "A": 100.0,
    "B": 85.0,
    "C": 70.0,
    "D": 50.0,
    "E": 35.0,
    "F": 20.0,
    "G": 5.0
}

# Building Fabric Insulation
INSULATION_SCORES: Dict[str, float] = {
    "Excellent": 100.0,   # >=300mm loft + filled cavity/solid wall + insulated floor
    "Good": 80.0,        # >=270mm loft + cavity
    "Moderate": 55.0,    # 100-200mm loft
    "Poor": 25.0,        # <100mm loft
    "Very poor": 5.0     # Uninsulated solid walls / uninsulated loft
}

# Heating System Efficiency
HEATING_SCORES: Dict[str, float] = {
    "Heat Pump": 100.0,                  # SCOP >= 3.0
    "Modern Condensing Boiler": 75.0,     # >90% seasonal efficiency
    "Standard Condensing": 60.0,         # ~85% seasonal efficiency
    "Non-condensing Boiler": 40.0,       # ~70-78% efficiency
    "Electric Resistance": 25.0,         # 100% direct electric (high grid carbon)
    "Old Inefficient Boiler": 10.0       # <65% back-boiler / pre-2000
}

# Glazing Performance
GLAZING_SCORES: Dict[str, float] = {
    "Triple glazing": 100.0,             # U <= 0.8 W/m2K
    "Modern double glazing": 75.0,        # Post-2002 low-E (U <= 1.6)
    "Older double glazing": 50.0,         # Pre-2002 standard double glazing
    "Secondary glazing": 35.0,           # Draught-proofed secondary pane
    "Single glazing": 10.0               # Unimproved single glass (U ~ 4.8)
}

# Renewable Energy Generation
RENEWABLE_SCORES: Dict[str, float] = {
    "Solar PV + Battery": 100.0,         # On-site PV array + storage
    "Solar PV": 75.0,                    # Standard 3.8 kWp solar PV array
    "Solar Thermal": 40.0,               # Solar hot water heating only
    "None": 0.0                          # 100% grid reliance
}

# Smart Controls & Management
CONTROLS_SCORES: Dict[str, float] = {
    "Smart zoning + TRVs": 100.0,        # Multi-room digital thermostatic control
    "Smart thermostat": 70.0,            # Learning/optimised setback thermostat
    "Programmable with TRVs": 45.0,      # Weekly 7-day digital programmer + thermostatic valves
    "Basic programmer": 25.0,            # Mechanical timer switch only
    "None": 0.0                          # Manual on/off boiler dial only
}

# -----------------------------------------------------------------------------
# 5. MISSING DATA GOVERNANCE & MEDIAN BENCHMARKS
# -----------------------------------------------------------------------------
MISSING_DATA_BENCHMARKS: Dict[str, Any] = {
    "energy_rating": ("D", EPC_SCORES["D"]),
    "insulation": ("Moderate", INSULATION_SCORES["Moderate"]),
    "heating": ("Standard Condensing", HEATING_SCORES["Standard Condensing"]),
    "glazing": ("Older double glazing", GLAZING_SCORES["Older double glazing"]),
    "solar": ("None", RENEWABLE_SCORES["None"]),
    "smart_controls": ("Basic programmer", CONTROLS_SCORES["Basic programmer"]),
    "intensity_kwh_m2": 180.0  # UK median residential consumption intensity
}

MIN_MONTHS_REQUIRED_FOR_ENERGY: int = 4  # Minimum valid monthly readings for seasonal annualisation

# -----------------------------------------------------------------------------
# 6. RETROFIT CATALOGUE (5 Core Interventions)
# -----------------------------------------------------------------------------
RETROFIT_CATALOGUE: Dict[str, Dict[str, Any]] = {
    "roof_insulation": {
        "id": "roof_insulation",
        "name": "Roof / Loft Insulation",
        "category": "Fabric",
        "description": "Increase loft insulation to >=300mm to minimise convective and conductive roof heat loss.",
        "typical_cost_gbp": 1200.0,
        "cost_range_gbp": (800.0, 1800.0),
        "typical_saving_pct": 0.15,      # 15% reduction in space-heating gas demand
        "saving_range_pct": (0.12, 0.18),
        "fuel_affected": "gas",           # Affects space heating gas demand
        "feasibility_rule": lambda prop: prop.get("insulation") in ["Moderate", "Poor", "Very poor"],
        "post_state": {"insulation": "Good"},
        "priority_order": 1,
        "suitability": lambda prop: "High" if prop.get("insulation") in ["Poor", "Very poor"] else "Medium",
        "reason": "Reduces building envelope thermal leakage prior to sizing mechanical heating."
    },
    "double_glazing": {
        "id": "double_glazing",
        "name": "Modern Double Glazing",
        "category": "Fabric",
        "description": "Upgrade single or outdated pre-2002 double glazing to high-performance low-E double glazing.",
        "typical_cost_gbp": 4500.0,
        "cost_range_gbp": (3500.0, 7000.0),
        "typical_saving_pct": 0.10,      # 10% reduction in space-heating gas demand
        "saving_range_pct": (0.08, 0.12),
        "fuel_affected": "gas",
        "feasibility_rule": lambda prop: prop.get("glazing") in ["Single glazing", "Secondary glazing", "Older double glazing"],
        "post_state": {"glazing": "Modern double glazing"},
        "priority_order": 2,
        "suitability": lambda prop: "High" if prop.get("glazing") == "Single glazing" else "Medium",
        "reason": "Eliminates draughts and cuts radiative heat loss through windows."
    },
    "smart_thermostat": {
        "id": "smart_thermostat",
        "name": "Smart Thermostat",
        "category": "Controls",
        "description": "Install an intelligent internet-connected thermostat with automated setback and weather compensation.",
        "typical_cost_gbp": 250.0,
        "cost_range_gbp": (180.0, 350.0),
        "typical_saving_pct": 0.075,     # 7.5% reduction in space-heating gas demand
        "saving_range_pct": (0.05, 0.10),
        "fuel_affected": "gas",
        "feasibility_rule": lambda prop: prop.get("smart_controls") in ["None", "Basic programmer", "Programmable with TRVs"],
        "post_state": {"smart_controls": "Smart thermostat"},
        "priority_order": 3,
        "suitability": lambda prop: "High" if prop.get("smart_controls") in ["None", "Basic programmer"] else "Medium",
        "reason": "Optimises heating schedules, preventing over-heating and unoccupied energy waste."
    },
    "heat_pump": {
        "id": "heat_pump",
        "name": "Air Source Heat Pump (ASHP)",
        "category": "Heating",
        "description": "Replace gas/electric boiler with an efficient Air Source Heat Pump (SCOP >= 3.0).",
        "typical_cost_gbp": 10500.0,
        "cost_range_gbp": (8000.0, 14000.0),
        "typical_saving_pct": 0.20,      # Net purchased energy reduction
        "saving_range_pct": (0.15, 0.25),
        "fuel_affected": "dual",         # Displaces gas space/water heating, increases electricity
        "scop": 3.0,                     # Seasonal Coefficient of Performance
        "boiler_baseline_eff": 0.85,     # Baseline boiler efficiency
        "space_water_heat_share": 0.95,  # 95% of gas is space/water heating, 5% is cooking
        "feasibility_rule": lambda prop: prop.get("heating") != "Heat Pump",
        "post_state": {"heating": "Heat Pump"},
        "priority_order": 4,
        "suitability": lambda prop: "High" if prop.get("heating") in ["Old Inefficient Boiler", "Non-condensing Boiler", "Electric Resistance"] else "Medium",
        "reason": "Fully electrifies residential heating, providing 3x thermodynamic efficiency."
    },
    "solar_panels": {
        "id": "solar_panels",
        "name": "Solar PV Panels (3.8 kWp)",
        "category": "Renewables",
        "description": "Install on-site 3.8 kWp solar photovoltaic panels to generate clean electricity and displace grid imports.",
        "typical_cost_gbp": 6200.0,
        "cost_range_gbp": (5000.0, 8500.0),
        "typical_saving_pct": 0.28,      # Displaces 28% of net imported electricity
        "saving_range_pct": (0.20, 0.35),
        "fuel_affected": "electricity",
        "feasibility_rule": lambda prop: prop.get("solar") in ["None", "Solar Thermal"],
        "post_state": {"solar": "Solar PV"},
        "priority_order": 5,
        "suitability": lambda prop: "High" if prop.get("solar") == "None" else "Medium",
        "reason": "Generates on-site renewable power, directly lowering metered grid imports."
    }
}
