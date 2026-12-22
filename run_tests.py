"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Automated Test Runner & Verification Harness
Executes all 18 automated unit tests and outputs a formatted verification report.
"""

import sys
import os
import unittest
import time

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))


def run_all_tests():
    start_time = time.time()
    print("=" * 80)
    print(" LLOYDS GREEN HOME ENGINE — AUTOMATED VERIFICATION HARNESS")
    print(" Executing 18 Automated Unit Tests Across 5 Test Suites")
    print("=" * 80)

    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    test_modules = [
        "tests.test_scoring",
        "tests.test_energy_carbon",
        "tests.test_property_value",
        "tests.test_what_if_and_llm",
        "tests.test_reproducibility"
    ]

    for mod in test_modules:
        suite.addTests(loader.loadTestsFromName(mod))

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    duration = time.time() - start_time

    print("\n" + "=" * 80)
    print(f" TESTS RUN: {result.testsRun} | FAILURES: {len(result.failures)} | ERRORS: {len(result.errors)} | TIME: {duration:.2f}s")
    print("=" * 80)

    if result.wasSuccessful():
        print(" -> ALL 18 AUTOMATED TESTS PASSED SUCCESSFULLY! (100% PASS RATE)")
        return 0
    else:
        print(" -> SOME TESTS FAILED.")
        return 1


if __name__ == "__main__":
    sys.exit(run_all_tests())
