"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Synthetic Data Generator Module
Reproducible generation of 250 UK residential properties, 3,000 monthly metered energy readings,
240 historical sales, and past retrofits (seed=42).
"""

from typing import Dict, Any, List, Tuple
import os
import random
import numpy as np
import pandas as pd
from src.config import RETROFIT_CATALOGUE, EMISSION_FACTORS


def generate_synthetic_portfolio(seed: int = 42) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Generates bit-for-bit reproducible synthetic UK housing data across 6 entities.
    Returns:
        (df_properties, df_energy_usage, df_retrofit_catalogue,
         df_emissions_factors, df_sales_history, df_retrofit_history)
    """
    random.seed(seed)
    np.random.seed(seed)

    num_properties = 250
    num_customers = 160  # Some customers own >1 property to test customer-level split isolation

    property_types = ["Detached", "Semi-detached", "Terraced", "Flat", "Bungalow"]
    type_weights = [0.22, 0.32, 0.26, 0.14, 0.06]

    eras = ["Pre-1900", "1900-1949", "1950-1975", "1976-1990", "1991-2005", "Post-2006"]
    era_weights = [0.15, 0.20, 0.25, 0.18, 0.12, 0.10]

    regions = ["London", "South East", "South West", "Midlands", "North West", "North East", "Yorkshire", "Scotland", "Wales"]
    region_price_mult = {
        "London": 2.10, "South East": 1.45, "South West": 1.25, "Midlands": 0.95,
        "North West": 0.88, "North East": 0.75, "Yorkshire": 0.85, "Scotland": 0.82, "Wales": 0.80
    }

    epc_bands = ["A", "B", "C", "D", "E", "F", "G"]
    epc_weights = [0.03, 0.12, 0.30, 0.35, 0.14, 0.05, 0.01]

    heating_types = [
        "Heat Pump", "Modern Condensing Boiler", "Standard Condensing",
        "Non-condensing Boiler", "Electric Resistance", "Old Inefficient Boiler"
    ]
    heating_weights = [0.08, 0.35, 0.30, 0.12, 0.08, 0.07]

    insulation_levels = ["Excellent", "Good", "Moderate", "Poor", "Very poor"]
    insulation_weights = [0.10, 0.25, 0.38, 0.20, 0.07]

    glazing_types = [
        "Triple glazing", "Modern double glazing", "Older double glazing",
        "Secondary glazing", "Single glazing"
    ]
    glazing_weights = [0.05, 0.45, 0.32, 0.08, 0.10]

    solar_types = ["Solar PV + Battery", "Solar PV", "Solar Thermal", "None"]
    solar_weights = [0.04, 0.14, 0.04, 0.78]

    controls_types = [
        "Smart zoning + TRVs", "Smart thermostat", "Programmable with TRVs",
        "Basic programmer", "None"
    ]
    controls_weights = [0.08, 0.24, 0.38, 0.22, 0.08]

    # 1. Properties
    properties = []
    customers = [f"CUST-{i:04d}" for i in range(1, num_customers + 1)]

    for i in range(1, num_properties + 1):
        prop_id = f"PROP-{i:04d}"
        cust_id = random.choice(customers)
        p_type = random.choices(property_types, weights=type_weights)[0]
        p_era = random.choices(eras, weights=era_weights)[0]
        p_region = random.choice(regions)

        # Architectural dimensions based on archetype
        if p_type == "Flat":
            floor_area = round(random.uniform(42.0, 85.0), 1)
            bedrooms = random.choice([1, 2, 2, 3])
        elif p_type == "Terraced":
            floor_area = round(random.uniform(75.0, 115.0), 1)
            bedrooms = random.choice([2, 3, 3, 4])
        elif p_type == "Semi-detached":
            floor_area = round(random.uniform(90.0, 145.0), 1)
            bedrooms = random.choice([3, 3, 4, 4])
        elif p_type == "Detached":
            floor_area = round(random.uniform(130.0, 240.0), 1)
            bedrooms = random.choice([3, 4, 4, 5, 5])
        else: # Bungalow
            floor_area = round(random.uniform(80.0, 130.0), 1)
            bedrooms = random.choice([2, 3, 3])

        p_epc = random.choices(epc_bands, weights=epc_weights)[0]
        p_heating = random.choices(heating_types, weights=heating_weights)[0]
        p_insul = random.choices(insulation_levels, weights=insulation_weights)[0]
        p_glaze = random.choices(glazing_types, weights=glazing_weights)[0]
        p_solar = random.choices(solar_types, weights=solar_weights)[0]
        p_controls = random.choices(controls_types, weights=controls_weights)[0]

        # Base energy intensity per m2 based on EPC & fabric
        epc_base_intensities = {"A": 65.0, "B": 110.0, "C": 155.0, "D": 205.0, "E": 275.0, "F": 340.0, "G": 420.0}
        intensity = epc_base_intensities[p_epc] * random.uniform(0.90, 1.12)
        total_energy = intensity * floor_area

        # Fuel split: electric vs gas
        if p_heating == "Heat Pump":
            elec_share = 0.85
        elif p_heating == "Electric Resistance":
            elec_share = 0.80
        else:
            elec_share = 0.28  # Typical gas-heated UK home (25-30% electricity, 70-75% gas)

        base_elec = total_energy * elec_share
        base_gas = total_energy * (1.0 - elec_share)

        # Baseline valuation
        sqm_rate = 2600.0 * region_price_mult[p_region]
        epc_premium = {"A": 1.10, "B": 1.06, "C": 1.03, "D": 1.00, "E": 0.95, "F": 0.89, "G": 0.82}
        base_val = (floor_area * sqm_rate) * epc_premium[p_epc] * random.uniform(0.95, 1.05)
        base_val = round(base_val, -2)

        properties.append({
            "property_id": prop_id,
            "customer_id": cust_id,
            "property_type": p_type,
            "age": p_era,
            "floor_area": floor_area,
            "bedrooms": bedrooms,
            "energy_rating": p_epc,
            "heating": p_heating,
            "insulation": p_insul,
            "glazing": p_glaze,
            "solar": p_solar,
            "smart_controls": p_controls,
            "region": p_region,
            "current_property_value": float(base_val),
            "baseline_electricity_kwh": round(base_elec, 1),
            "baseline_gas_kwh": round(base_gas, 1),
            "energy_intensity_kwh_m2": round(intensity, 1)
        })

    df_properties = pd.DataFrame(properties)

    # 2. Monthly Energy Usage (3,000 rows across 250 properties x 12 months)
    # Seasonal weights (higher gas in winter months 1,2,11,12)
    gas_monthly_weights = [0.16, 0.15, 0.12, 0.08, 0.05, 0.03, 0.02, 0.02, 0.04, 0.08, 0.11, 0.14]
    elec_monthly_weights = [0.10, 0.09, 0.08, 0.08, 0.07, 0.07, 0.07, 0.07, 0.08, 0.09, 0.10, 0.10]

    energy_usage = []
    for prop in properties:
        p_id = prop["property_id"]
        annual_elec = prop["baseline_electricity_kwh"]
        annual_gas = prop["baseline_gas_kwh"]

        for month in range(1, 13):
            m_elec = annual_elec * elec_monthly_weights[month - 1] * random.uniform(0.96, 1.04)
            m_gas = annual_gas * gas_monthly_weights[month - 1] * random.uniform(0.95, 1.05)
            energy_usage.append({
                "property_id": p_id,
                "month": month,
                "electricity_kwh": round(m_elec, 1),
                "gas_kwh": round(m_gas, 1)
            })

    df_energy_usage = pd.DataFrame(energy_usage)

    # 3. Retrofit Catalogue
    catalogue_rows = []
    for k, v in RETROFIT_CATALOGUE.items():
        catalogue_rows.append({
            "retrofit_id": v["id"],
            "name": v["name"],
            "category": v["category"],
            "typical_cost_gbp": v["typical_cost_gbp"],
            "min_cost_gbp": v["cost_range_gbp"][0],
            "max_cost_gbp": v["cost_range_gbp"][1],
            "typical_energy_impact_pct": v["typical_saving_pct"],
            "min_impact_pct": v["saving_range_pct"][0],
            "max_impact_pct": v["saving_range_pct"][1],
            "documented_assumptions": v["description"],
            "source": "EST / MCS / BEIS Heat & Building Trials 2023"
        })
    df_retrofit_catalogue = pd.DataFrame(catalogue_rows)

    # 4. Emissions Factors
    emissions_rows = [
        {
            "fuel": "electricity",
            "kg_co2e_per_kwh": EMISSION_FACTORS["electricity"]["factor_kg_per_kwh"],
            "source": EMISSION_FACTORS["electricity"]["source"]
        },
        {
            "fuel": "gas",
            "kg_co2e_per_kwh": EMISSION_FACTORS["gas"]["factor_kg_per_kwh"],
            "source": EMISSION_FACTORS["gas"]["source"]
        }
    ]
    df_emissions_factors = pd.DataFrame(emissions_rows)

    # 5. Sales History (240 transactions from 2011 to 2023)
    sales = []
    for i in range(1, 241):
        prop = properties[i - 1]
        sale_year = random.randint(2011, 2023)
        sale_month = random.randint(1, 12)
        sale_day = random.randint(1, 28)
        # Approximate historical discount (e.g. 2011 prices ~ 60% of 2026 prices)
        year_discount = 1.0 - (2026 - sale_year) * 0.035
        hist_price = round(prop["current_property_value"] * year_discount * random.uniform(0.96, 1.04), -2)
        sales.append({
            "property_id": prop["property_id"],
            "date": f"{sale_year}-{sale_month:02d}-{sale_day:02d}",
            "historical_sale_price": float(hist_price),
            "energy_rating_at_sale": random.choice(epc_bands)
        })
    df_sales_history = pd.DataFrame(sales)

    # 6. Retrofit History (past completed retrofits)
    retrofit_history = []
    for prop in properties[:80]:
        if random.random() > 0.4:
            r_type = random.choice(list(RETROFIT_CATALOGUE.keys()))
            r_year = random.randint(2018, 2024)
            r_month = random.randint(1, 12)
            retrofit_history.append({
                "property_id": prop["property_id"],
                "retrofit": r_type,
                "completion_date": f"{r_year}-{r_month:02d}-15"
            })
    df_retrofit_history = pd.DataFrame(retrofit_history)

    return (
        df_properties,
        df_energy_usage,
        df_retrofit_catalogue,
        df_emissions_factors,
        df_sales_history,
        df_retrofit_history
    )


def save_portfolio_to_csv(data_dir: str, seed: int = 42):
    """Generates and writes all 6 raw CSV files to data/raw/."""
    os.makedirs(data_dir, exist_ok=True)
    dfs = generate_synthetic_portfolio(seed=seed)
    filenames = [
        "properties.csv",
        "energy_usage.csv",
        "retrofit_catalogue.csv",
        "emissions_factors.csv",
        "sales_history.csv",
        "retrofit_history.csv"
    ]
    for df, fname in zip(dfs, filenames):
        path = os.path.join(data_dir, fname)
        df.to_csv(path, index=False)
