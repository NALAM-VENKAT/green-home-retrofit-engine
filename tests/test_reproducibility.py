"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Unit Test Suite: Synthetic Data Reproducibility (Test 17)
"""

import unittest
import pandas as pd
from src.data_generator import generate_synthetic_portfolio


class TestReproducibility(unittest.TestCase):

    def test_17_synthetic_data_generation_is_reproducible(self):
        """Test 17: Verify bit-for-bit identical portfolio generation across identical seeds (seed=42)."""
        run1 = generate_synthetic_portfolio(seed=42)
        run2 = generate_synthetic_portfolio(seed=42)

        # Compare properties dataframe
        df_prop1 = run1[0]
        df_prop2 = run2[0]

        pd.testing.assert_frame_equal(
            df_prop1, df_prop2,
            check_exact=True,
            obj="df_properties across independent runs with seed=42"
        )

        # Compare energy usage dataframe
        df_energy1 = run1[1]
        df_energy2 = run2[1]

        pd.testing.assert_frame_equal(
            df_energy1, df_energy2,
            check_exact=True,
            obj="df_energy_usage across independent runs with seed=42"
        )


if __name__ == "__main__":
    unittest.main()
