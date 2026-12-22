"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Script to generate and persist reproducible synthetic data to data/raw/
"""

import os
from src.data_generator import save_portfolio_to_csv

def main():
    target_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "raw")
    print(f"Generating synthetic portfolio to {target_dir}...")
    save_portfolio_to_csv(target_dir, seed=42)
    print("All 6 raw CSV files generated successfully.")

if __name__ == "__main__":
    main()
