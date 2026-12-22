"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Unit Test Suite: Energy & Carbon Engines (Tests 7-13)
"""

import unittest
from src.data_pipeline import annualise_monthly_energy
from src.classification import calculate_improvement_potential
from src.energy_engine import simulate_energy_scenario
from src.carbon_engine import calculate_carbon_impact
from src.config import EMISSION_FACTORS


class TestEnergyAndCarbonEngines(unittest.TestCase):

    def test_07_missing_energy_data_not_converted_to_zero(self):
        """Test 7: Verify partial (<4 months) and missing readings are flagged rather than silently zeroed."""
        # Only 2 months provided
        two_months = [
            {"month": 1, "electricity_kwh": 350.0, "gas_kwh": 1400.0},
            {"month": 2, "electricity_kwh": 320.0, "gas_kwh": 1300.0}
        ]
        res = annualise_monthly_energy(two_months)
        self.assertEqual(res["status"], "insufficient_readings")
        self.assertIsNone(res["annualised_electricity_kwh"])
        self.assertIsNone(res["annualised_gas_kwh"])

    def test_08_zero_baseline_avoids_division_by_zero(self):
        """Test 8: Verify non-positive or zero baselines safely return 'unavailable' without zero division."""
        res_zero = calculate_improvement_potential(baseline_purchased_kwh=0.0, post_retrofit_purchased_kwh=100.0)
        self.assertEqual(res_zero["status"], "unavailable")
        self.assertIsNone(res_zero["value_pct"])

        res_none = calculate_improvement_potential(baseline_purchased_kwh=None, post_retrofit_purchased_kwh=100.0)
        self.assertEqual(res_none["status"], "unavailable")

    def test_09_improvement_potential_formula_accuracy(self):
        """Test 9: Verify 100 * (E_base - E_after) / E_base mathematical accuracy."""
        res = calculate_improvement_potential(baseline_purchased_kwh=10000.0, post_retrofit_purchased_kwh=7500.0)
        self.assertEqual(res["status"], "available")
        self.assertEqual(res["value_pct"], 25.0)

    def test_10_independent_electricity_and_gas_accounting(self):
        """Test 10: Verify solar affects electricity only; roof insulation affects gas only."""
        base_elec = 4000.0
        base_gas = 12000.0

        # Solar Panels only
        res_solar = simulate_energy_scenario(base_elec, base_gas, ["solar_panels"])
        self.assertGreater(res_solar["electricity_saving_kwh"], 0.0)
        self.assertEqual(res_solar["gas_saving_kwh"], 0.0, "Solar PV must not affect gas consumption.")

        # Roof Insulation only
        res_roof = simulate_energy_scenario(base_elec, base_gas, ["roof_insulation"])
        self.assertEqual(res_roof["electricity_saving_kwh"], 0.0, "Roof insulation must not affect electricity.")
        self.assertGreater(res_roof["gas_saving_kwh"], 0.0, "Roof insulation must reduce gas consumption.")

    def test_11_heat_pump_electricity_increase_as_negative_saving(self):
        """Test 11: Verify heat pump electricity increase is recorded as a negative electricity saving."""
        base_elec = 3500.0
        base_gas = 12000.0
        res = simulate_energy_scenario(base_elec, base_gas, ["heat_pump"])

        # Heat pump displaces gas space/water heating, but increases electricity demand
        self.assertGreater(res["gas_saving_kwh"], 0.0)
        self.assertLess(
            res["electricity_saving_kwh"], 0.0,
            f"Heat pump electricity saving must be negative (got {res['electricity_saving_kwh']})."
        )
        self.assertGreater(res["post_electricity_kwh"], base_elec)

    def test_12_sequential_package_interaction_accounting(self):
        """Test 12: Verify package saving is compounded sequentially, NOT a naive sum."""
        base_elec = 4000.0
        base_gas = 12000.0

        # Individual savings
        res_roof = simulate_energy_scenario(base_elec, base_gas, ["roof_insulation"])
        res_glz = simulate_energy_scenario(base_elec, base_gas, ["double_glazing"])
        naive_gas_saving = res_roof["gas_saving_kwh"] + res_glz["gas_saving_kwh"]

        # Combined package savings
        res_pkg = simulate_energy_scenario(base_elec, base_gas, ["roof_insulation", "double_glazing"])
        actual_gas_saving = res_pkg["gas_saving_kwh"]

        # Because savings compound multiplicatively (1 - 0.85 * 0.90 = 23.5% vs 15% + 10% = 25%),
        # the true compounded saving is strictly less than the naive sum!
        self.assertLess(
            actual_gas_saving, naive_gas_saving,
            "Compounded package saving must be less than naive additive sum due to diminishing returns."
        )

    def test_13_carbon_factors_and_unit_consistency(self):
        """Test 13: Verify kg and tonnes carbon calculations with official DESNZ factors."""
        elec_kwh = 1000.0
        gas_kwh = 1000.0
        ef_e = EMISSION_FACTORS["electricity"]["factor_kg_per_kwh"] # 0.20707
        ef_g = EMISSION_FACTORS["gas"]["factor_kg_per_kwh"]         # 0.18254

        res = calculate_carbon_impact(elec_kwh, gas_kwh, 500.0, 500.0)
        expected_kg = (500.0 * ef_e) + (500.0 * ef_g)
        expected_tonnes = expected_kg / 1000.0

        self.assertAlmostEqual(res["carbon_saving_kg_co2e"], round(expected_kg, 2), places=2)
        self.assertAlmostEqual(res["carbon_saving_tonnes_co2e"], round(expected_tonnes, 3), places=3)


if __name__ == "__main__":
    unittest.main()
