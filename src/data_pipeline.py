"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Data Preparation & Pipeline Module
Handles seasonal UK energy annualisation and customer/property-level leakage-free splitting.
"""

from typing import Dict, Any, List, Tuple, Optional
import numpy as np
import pandas as pd
from src.config import MIN_MONTHS_REQUIRED_FOR_ENERGY

# Standard UK seasonal heating & electricity weights across 12 calendar months
UK_GAS_SEASONAL_WEIGHTS: Dict[int, float] = {
    1: 0.16, 2: 0.15, 3: 0.12, 4: 0.08, 5: 0.05, 6: 0.03,
    7: 0.02, 8: 0.02, 9: 0.04, 10: 0.08, 11: 0.11, 12: 0.14
}

UK_ELEC_SEASONAL_WEIGHTS: Dict[int, float] = {
    1: 0.10, 2: 0.09, 3: 0.08, 4: 0.08, 5: 0.07, 6: 0.07,
    7: 0.07, 8: 0.07, 9: 0.08, 10: 0.09, 11: 0.10, 12: 0.10
}


def annualise_monthly_energy(monthly_readings: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Annualises monthly metered electricity and gas readings using UK seasonal weights.
    Rules:
    - Minimum 4 valid calendar months required.
    - If <4 months are provided, does NOT silently assume zero.
      Instead, flags as 'insufficient_readings' and reports available count.
    - Annualises using seasonal weight normalization:
      Annualised = sum(observed_kwh) / sum(seasonal_weights_for_observed_months)
    """
    if not monthly_readings or len(monthly_readings) < MIN_MONTHS_REQUIRED_FOR_ENERGY:
        return {
            "status": "insufficient_readings",
            "months_provided": len(monthly_readings) if monthly_readings else 0,
            "min_required": MIN_MONTHS_REQUIRED_FOR_ENERGY,
            "annualised_electricity_kwh": None,
            "annualised_gas_kwh": None,
            "annualised_total_kwh": None,
            "message": f"Only {len(monthly_readings) if monthly_readings else 0} monthly reading(s) provided. Minimum {MIN_MONTHS_REQUIRED_FOR_ENERGY} required for seasonal annualisation."
        }

    valid_elec = 0.0
    valid_gas = 0.0
    weight_sum_elec = 0.0
    weight_sum_gas = 0.0
    valid_months = set()

    for r in monthly_readings:
        m = int(r.get("month", 0))
        if 1 <= m <= 12 and m not in valid_months:
            valid_months.add(m)
            e = float(r.get("electricity_kwh", 0.0))
            g = float(r.get("gas_kwh", 0.0))
            valid_elec += e
            valid_gas += g
            weight_sum_elec += UK_ELEC_SEASONAL_WEIGHTS[m]
            weight_sum_gas += UK_GAS_SEASONAL_WEIGHTS[m]

    if len(valid_months) < MIN_MONTHS_REQUIRED_FOR_ENERGY:
        return {
            "status": "insufficient_readings",
            "months_provided": len(valid_months),
            "min_required": MIN_MONTHS_REQUIRED_FOR_ENERGY,
            "annualised_electricity_kwh": None,
            "annualised_gas_kwh": None,
            "annualised_total_kwh": None,
            "message": f"Only {len(valid_months)} unique valid months provided. Minimum {MIN_MONTHS_REQUIRED_FOR_ENERGY} required."
        }

    annual_elec = round(valid_elec / weight_sum_elec, 1) if weight_sum_elec > 0 else 0.0
    annual_gas = round(valid_gas / weight_sum_gas, 1) if weight_sum_gas > 0 else 0.0
    annual_total = round(annual_elec + annual_gas, 1)

    return {
        "status": "success",
        "months_provided": len(valid_months),
        "annualised_electricity_kwh": annual_elec,
        "annualised_gas_kwh": annual_gas,
        "annualised_total_kwh": annual_total,
        "observed_months": sorted(list(valid_months))
    }


def create_customer_isolated_splits(
    df_properties: pd.DataFrame,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Creates customer-level disjoint train/val/test partitions.
    Guarantees that all properties belonging to the same customer
    remain strictly within the same partition, preventing borrower/property leakage.
    """
    assert abs(train_ratio + val_ratio + test_ratio - 1.0) < 1e-6, "Ratios must sum to 1.0"
    np.random.seed(seed)

    unique_customers = df_properties["customer_id"].unique()
    np.random.shuffle(unique_customers)

    n_cust = len(unique_customers)
    n_train = int(n_cust * train_ratio)
    n_val = int(n_cust * val_ratio)

    train_custs = set(unique_customers[:n_train])
    val_custs = set(unique_customers[n_train:n_train + n_val])
    test_custs = set(unique_customers[n_train + n_val:])

    train_df = df_properties[df_properties["customer_id"].isin(train_custs)].copy()
    val_df = df_properties[df_properties["customer_id"].isin(val_custs)].copy()
    test_df = df_properties[df_properties["customer_id"].isin(test_custs)].copy()

    # Verify disjointness
    train_props = set(train_df["property_id"])
    val_props = set(val_df["property_id"])
    test_props = set(test_df["property_id"])

    assert len(train_props.intersection(val_props)) == 0, "Property leakage between train and val!"
    assert len(train_props.intersection(test_props)) == 0, "Property leakage between train and test!"
    assert len(val_props.intersection(test_props)) == 0, "Property leakage between val and test!"

    assert len(train_custs.intersection(val_custs)) == 0, "Customer leakage between train and val!"
    assert len(train_custs.intersection(test_custs)) == 0, "Customer leakage between train and test!"
    assert len(val_custs.intersection(test_custs)) == 0, "Customer leakage between val and test!"

    return train_df, val_df, test_df
