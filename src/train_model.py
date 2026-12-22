"""
Lloyds Green Home Score & Retrofit Recommendation Engine
ML Model Training & Benchmark Evaluation Pipeline
Fits the Hedonic Ridge Valuation Model, benchmarks against regional/type mean baseline,
and serialises trained parameters to disk.
"""

import os
import json
import numpy as np
import pandas as pd
from typing import Dict, Any, Tuple
from src.data_generator import generate_synthetic_portfolio
from src.data_pipeline import create_customer_isolated_splits
from src.property_value_model import HedonicRidgeValuationModel
from src.config import EPC_SCORES


def evaluate_predictions(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    """Computes MAE, RMSE, and R2 score."""
    errors = y_true - y_pred
    mae = float(np.mean(np.abs(errors)))
    rmse = float(np.sqrt(np.mean(errors ** 2)))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    ss_res = float(np.sum(errors ** 2))
    r2 = float(1.0 - (ss_res / ss_tot)) if ss_tot > 0 else 0.0
    return {
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "r2": round(r2, 4)
    }


def train_and_evaluate_valuation_model(
    output_dir: str = "models",
    seed: int = 42
) -> Dict[str, Any]:
    """
    Executes end-to-end training and held-out evaluation:
    1. Generates 250 synthetic properties.
    2. Performs customer-level disjoint train (70%) / val (15%) / test (15%) splits.
    3. Fits Ridge Regression (alpha=0.1) on train set.
    4. Evaluates on held-out test split (N=38 properties).
    5. Benchmarks against a simple group-mean baseline (Region x Property Type).
    6. Serialises weights and evaluation report to disk.
    """
    dfs = generate_synthetic_portfolio(seed=seed)
    df_properties = dfs[0]

    train_df, val_df, test_df = create_customer_isolated_splits(
        df_properties, train_ratio=0.70, val_ratio=0.15, test_ratio=0.15, seed=seed
    )

    model = HedonicRidgeValuationModel(alpha=0.1)

    # Encode train features
    X_train_list = []
    y_train_list = []
    for _, row in train_df.iterrows():
        p_dict = row.to_dict()
        epc = p_dict.get("energy_rating", "D")
        score = EPC_SCORES.get(epc, 50.0)
        X_train_list.append(model._encode_property(p_dict, score))
        y_train_list.append(float(row["current_property_value"]))

    X_train = np.array(X_train_list)
    y_train = np.array(y_train_list)

    # Fit model
    model.fit(X_train, y_train)

    # Encode test features
    y_test = np.array([float(r["current_property_value"]) for _, r in test_df.iterrows()])
    y_pred_model = []
    for _, row in test_df.iterrows():
        p_dict = row.to_dict()
        epc = p_dict.get("energy_rating", "D")
        score = EPC_SCORES.get(epc, 50.0)
        pred = model.predict_single(p_dict, score)
        y_pred_model.append(pred)
    y_pred_model = np.array(y_pred_model)

    # Simple Baseline: Group Mean by (region, property_type)
    group_means = train_df.groupby(["region", "property_type"])["current_property_value"].mean().to_dict()
    overall_mean = train_df["current_property_value"].mean()

    y_pred_baseline = []
    for _, row in test_df.iterrows():
        key = (row["region"], row["property_type"])
        b_pred = group_means.get(key, overall_mean)
        y_pred_baseline.append(b_pred)
    y_pred_baseline = np.array(y_pred_baseline)

    # Metrics on held-out test split
    metrics_model = evaluate_predictions(y_test, y_pred_model)
    metrics_baseline = evaluate_predictions(y_test, y_pred_baseline)

    mae_diff = round(metrics_baseline["mae"] - metrics_model["mae"], 2)
    mae_pct = round((mae_diff / metrics_baseline["mae"]) * 100.0, 1)
    rmse_diff = round(metrics_baseline["rmse"] - metrics_model["rmse"], 2)
    rmse_pct = round((rmse_diff / metrics_baseline["rmse"]) * 100.0, 1)
    r2_diff = round(metrics_model["r2"] - metrics_baseline["r2"], 4)

    benchmark_report = {
        "held_out_test_n": len(test_df),
        "trained_ridge_model": {
            "alpha": 0.1,
            "mae_gbp": metrics_model["mae"],
            "rmse_gbp": metrics_model["rmse"],
            "r2_score": metrics_model["r2"]
        },
        "simple_baseline": {
            "name": "Regional / Property Type Mean",
            "mae_gbp": metrics_baseline["mae"],
            "rmse_gbp": metrics_baseline["rmse"],
            "r2_score": metrics_baseline["r2"]
        },
        "outperformance_margin": {
            "mae_improvement_gbp": mae_diff,
            "mae_improvement_pct": mae_pct,
            "rmse_improvement_gbp": rmse_diff,
            "rmse_improvement_pct": rmse_pct,
            "r2_explained_variance_gain": r2_diff
        }
    }

    model.metrics = benchmark_report

    # Save to disk
    os.makedirs(output_dir, exist_ok=True)
    weights_path = os.path.join(output_dir, "valuation_ridge_model.json")
    meta_path = os.path.join(output_dir, "valuation_metadata.json")

    model.save_weights(weights_path)
    with open(meta_path, "w") as f:
        json.dump(benchmark_report, f, indent=2)

    return benchmark_report


if __name__ == "__main__":
    rep = train_and_evaluate_valuation_model()
    print("Training complete!")
    print(json.dumps(rep, indent=2))
