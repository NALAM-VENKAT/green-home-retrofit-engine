"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Unit Test Suite: Property Value ML Model & Data Splitting (Tests 14 & 18)
"""

import unittest
from src.property_value_model import HedonicRidgeValuationModel
from src.data_generator import generate_synthetic_portfolio
from src.data_pipeline import create_customer_isolated_splits


class TestPropertyValueAndSplits(unittest.TestCase):

    def test_14_property_value_output_is_a_range(self):
        """Test 14: Verify property value output returns an empirical range with Low <= Median <= High."""
        model = HedonicRidgeValuationModel(alpha=0.1)
        dummy_prop = {
            "floor_area": 95.0,
            "bedrooms": 3,
            "property_type": "Semi-detached",
            "age": "1950-1975",
            "region": "South East"
        }
        res = model.predict_scenario_range(dummy_prop, baseline_score=38.0, post_score=75.0)
        rng = res["prediction_range"]

        self.assertIn("low_valuation_gbp", rng)
        self.assertIn("median_valuation_gbp", rng)
        self.assertIn("high_valuation_gbp", rng)

        low = rng["low_valuation_gbp"]
        med = rng["median_valuation_gbp"]
        high = rng["high_valuation_gbp"]

        self.assertTrue(
            low <= med <= high,
            f"Prediction bounds ordering violated: Low ({low}) <= Median ({med}) <= High ({high})"
        )

    def test_18_train_test_splitting_avoids_property_leakage(self):
        """Test 18: Verify disjoint property and customer sets across train, val, and test splits."""
        dfs = generate_synthetic_portfolio(seed=42)
        df_prop = dfs[0]

        train_df, val_df, test_df = create_customer_isolated_splits(
            df_prop, train_ratio=0.70, val_ratio=0.15, test_ratio=0.15, seed=42
        )

        train_props = set(train_df["property_id"])
        val_props = set(val_df["property_id"])
        test_props = set(test_df["property_id"])

        train_custs = set(train_df["customer_id"])
        val_custs = set(val_df["customer_id"])
        test_custs = set(test_df["customer_id"])

        # Check property disjointness
        self.assertEqual(len(train_props.intersection(val_props)), 0, "Leakage between train and val properties!")
        self.assertEqual(len(train_props.intersection(test_props)), 0, "Leakage between train and test properties!")
        self.assertEqual(len(val_props.intersection(test_props)), 0, "Leakage between val and test properties!")

        # Check customer disjointness
        self.assertEqual(len(train_custs.intersection(val_custs)), 0, "Leakage between train and val customers!")
        self.assertEqual(len(train_custs.intersection(test_custs)), 0, "Leakage between train and test customers!")
        self.assertEqual(len(val_custs.intersection(test_custs)), 0, "Leakage between val and test customers!")


if __name__ == "__main__":
    unittest.main()
