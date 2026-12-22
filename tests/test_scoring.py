"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Unit Test Suite: Scoring Engine & Classifications (Tests 1-6)
"""

import unittest
from src.config import (
    SCORING_WEIGHTS,
    EPC_SCORES,
    INSULATION_SCORES,
    HEATING_SCORES,
    GLAZING_SCORES,
    RENEWABLE_SCORES,
    CONTROLS_SCORES
)
from src.scoring_engine import calculate_green_home_score, calculate_intensity_subscore
from src.classification import classify_score


class TestScoringEngine(unittest.TestCase):

    def test_01_fixed_scoring_weights_sum_to_100_percent(self):
        """Test 1: Verify that all 7 fixed scoring weights strictly sum to 1.0 (100%)."""
        self.assertEqual(len(SCORING_WEIGHTS), 7, "Must contain exactly 7 component weights.")
        total_weight = sum(SCORING_WEIGHTS.values())
        self.assertAlmostEqual(total_weight, 1.0, places=9, msg="Scoring weights must strictly sum to 1.0 (100%).")

    def test_02_score_calculation_applies_specified_weights(self):
        """Test 2: Verify exact w_k * s_k point allocation in score calculation."""
        dummy_prop = {
            "energy_rating": "A",          # 100
            "insulation": "Excellent",     # 100
            "heating": "Heat Pump",        # 100
            "glazing": "Triple glazing",   # 100
            "solar": "Solar PV + Battery", # 100
            "smart_controls": "Smart zoning + TRVs" # 100
        }
        res = calculate_green_home_score(dummy_prop, annualised_intensity_kwh_m2=40.0) # 100
        self.assertEqual(res["final_score"], 100)
        self.assertAlmostEqual(res["unrounded_score"], 100.0, places=2)

        # Check each contribution
        for k, w in SCORING_WEIGHTS.items():
            expected_contrib = w * 100.0
            self.assertAlmostEqual(res["contributions"][k], expected_contrib, places=1)

    def test_03_every_subscore_lies_in_0_to_100(self):
        """Test 3: Verify that sub-scores are strictly bounded within [0, 100] across boundary cases."""
        test_intensities = [-50.0, 0.0, 30.0, 50.0, 99.0, 140.0, 220.0, 380.0, 500.0, 1000.0]
        for val in test_intensities:
            score = calculate_intensity_subscore(val)
            self.assertTrue(0.0 <= score <= 100.0, f"Intensity subscore out of bounds: {score} for {val}")

        for cat, sc in EPC_SCORES.items():
            self.assertTrue(0.0 <= sc <= 100.0, f"EPC score out of bounds: {sc} for {cat}")
        for cat, sc in INSULATION_SCORES.items():
            self.assertTrue(0.0 <= sc <= 100.0, f"Insulation score out of bounds: {sc} for {cat}")
        for cat, sc in HEATING_SCORES.items():
            self.assertTrue(0.0 <= sc <= 100.0, f"Heating score out of bounds: {sc} for {cat}")
        for cat, sc in GLAZING_SCORES.items():
            self.assertTrue(0.0 <= sc <= 100.0, f"Glazing score out of bounds: {sc} for {cat}")
        for cat, sc in RENEWABLE_SCORES.items():
            self.assertTrue(0.0 <= sc <= 100.0, f"Renewable score out of bounds: {sc} for {cat}")
        for cat, sc in CONTROLS_SCORES.items():
            self.assertTrue(0.0 <= sc <= 100.0, f"Controls score out of bounds: {sc} for {cat}")

    def test_04_monotonic_energy_rating_subscores(self):
        """Test 4: Verify A > B > C > D > E > F > G strictly."""
        ratings = ["A", "B", "C", "D", "E", "F", "G"]
        for i in range(len(ratings) - 1):
            higher = ratings[i]
            lower = ratings[i + 1]
            self.assertGreater(
                EPC_SCORES[higher], EPC_SCORES[lower],
                f"Monotonicity violated: {higher} ({EPC_SCORES[higher]}) must be > {lower} ({EPC_SCORES[lower]})"
            )

    def test_05_monotonic_fabric_glazing_and_intensity(self):
        """Test 5: Verify an improved physical state never results in a lower sub-score."""
        # Insulation
        insul_ranks = ["Excellent", "Good", "Moderate", "Poor", "Very poor"]
        for i in range(len(insul_ranks) - 1):
            self.assertGreater(INSULATION_SCORES[insul_ranks[i]], INSULATION_SCORES[insul_ranks[i+1]])

        # Glazing
        glaze_ranks = ["Triple glazing", "Modern double glazing", "Older double glazing", "Secondary glazing", "Single glazing"]
        for i in range(len(glaze_ranks) - 1):
            self.assertGreater(GLAZING_SCORES[glaze_ranks[i]], GLAZING_SCORES[glaze_ranks[i+1]])

        # Intensity (lower kWh/m2 must give equal or higher score)
        s_low = calculate_intensity_subscore(80.0)
        s_high = calculate_intensity_subscore(200.0)
        self.assertGreater(s_low, s_high, "Lower energy intensity must yield higher score.")

    def test_06_exact_classification_boundaries(self):
        """Test 6: Verify exact classification boundaries (100, 80, 79, 65, 64, 50, 49, 30, 29, 0)."""
        boundary_tests = [
            (100, "Highly efficient"),
            (80, "Highly efficient"),
            (79, "Good"),
            (65, "Good"),
            (64, "Moderate"),
            (50, "Moderate"),
            (49, "Poor"),
            (30, "Poor"),
            (29, "Very poor"),
            (0, "Very poor")
        ]
        for score, expected_tier in boundary_tests:
            res = classify_score(score)
            self.assertEqual(
                res["tier"], expected_tier,
                f"Classification boundary failed at score {score}: expected {expected_tier}, got {res['tier']}"
            )


if __name__ == "__main__":
    unittest.main()
