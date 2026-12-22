"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Unit Test Suite: What-If Reactivity & LLM Grounding Audit (Tests 15 & 16)
"""

import unittest
from src.what_if_engine import run_what_if_simulation
from src.property_value_model import HedonicRidgeValuationModel
from src.llm_explainer import audit_explanation_text


class TestWhatIfAndLlmExplainer(unittest.TestCase):

    def setUp(self):
        self.model = HedonicRidgeValuationModel(alpha=0.1)
        self.prop = {
            "property_id": "PROP-0001",
            "property_type": "Semi-detached",
            "age": "1950-1975",
            "floor_area": 95.0,
            "bedrooms": 3,
            "energy_rating": "E",
            "heating": "Old Inefficient Boiler",
            "insulation": "Poor",
            "glazing": "Single glazing",
            "solar": "None",
            "smart_controls": "None",
            "region": "South East",
            "current_property_value": 320000.0,
            "baseline_electricity_kwh": 3800.0,
            "baseline_gas_kwh": 12500.0
        }

    def test_15_what_if_engine_recalculates_changed_scenarios(self):
        """Test 15: Verify dynamic what-if recalculation produces fresh results without stale caching."""
        # Baseline simulation (no retrofits)
        sim_none = run_what_if_simulation(self.prop, [], self.model)
        self.assertEqual(sim_none["deltas"]["score_increase"], 0)
        self.assertEqual(sim_none["deltas"]["net_energy_saving_kwh"], 0.0)

        # Single retrofit: Roof insulation
        sim_roof = run_what_if_simulation(self.prop, ["roof_insulation"], self.model)
        self.assertGreater(sim_roof["deltas"]["score_increase"], 0)
        self.assertGreater(sim_roof["deltas"]["gas_saving_kwh"], 0.0)

        # Package retrofit: Roof + Heat Pump + Solar
        sim_pkg = run_what_if_simulation(self.prop, ["roof_insulation", "heat_pump", "solar_panels"], self.model)
        self.assertGreater(sim_pkg["post_retrofit"]["score"], sim_roof["post_retrofit"]["score"])
        self.assertNotEqual(sim_pkg["post_retrofit"]["electricity_kwh"], sim_roof["post_retrofit"]["electricity_kwh"])

    def test_16_llm_cannot_alter_numerical_calculations(self):
        """Test 16: Verify that the automated audit flags text attempting to invent or alter scores/numbers."""
        sim = run_what_if_simulation(self.prop, ["roof_insulation"], self.model)
        true_base_score = sim["baseline"]["score"]
        true_post_score = sim["post_retrofit"]["score"]

        # Valid text matching computed outputs
        valid_text = f"Your home started with a score of {true_base_score}/100 and improved to {true_post_score}/100."
        is_grounded, violations = audit_explanation_text(valid_text, sim)
        self.assertTrue(is_grounded, f"Valid text was incorrectly rejected: {violations}")

        # Invalid text inventing ungrounded score 99/100
        hallucinated_text = "Your home received a fantastic Green Home Score of 99/100."
        is_grounded_bad, violations_bad = audit_explanation_text(hallucinated_text, sim)
        self.assertFalse(is_grounded_bad, "Audit must reject hallucinated score 99/100.")
        self.assertTrue(any("Ungrounded score value" in v for v in violations_bad))


if __name__ == "__main__":
    unittest.main()
