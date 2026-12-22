> **Hackathon project.** Built by Team 236 at Megathon 2026 (Lloyds Banking Group problem statement). The submission was made through the hackathon organiser's repository ([IIIT-ECell/megathon26-hack](https://github.com/IIIT-ECell/megathon26-hack)); this is my copy of the project. Milestone reports and the final report are in [`docs/`](docs). The data in `data/raw` is synthetic.

# Lloyds Green Home Score & Retrofit Recommendation Engine

**Lloyds Banking Group • Problem Statement 2 Deliverable**  
**Team Number:** 236  
**Standards Compliance:** UK SAP 10.2 (Standard Assessment Procedure) & DESNZ / Defra 2023 GHG Reporting  
**Version:** 1.0.0 (Production Release)

---

## 1. Executive Summary & Overview

The **Lloyds Green Home Score and Retrofit Recommendation Engine** is an end-to-end analytics platform designed to evaluate domestic energy efficiency across UK residential mortgages, prescribe tailored and feasible retrofit interventions, quantify fuel-separated electricity and gas changes, compute verified carbon reductions, and estimate potential property valuation impacts without conflating correlation with causation.

Unlike black-box platforms or static mockups, the entire system is grounded in deterministic building physics and environmental economics. All calculations originate from transparent Python engines, while an integrated Large Language Model (LLM) explanation layer operates strictly as an audited, conversational explainer prohibited from inventing or altering numerical outputs.

---

## 2. Technical Stack & Architecture

- **Backend Web Framework:** Python 3.11+ & FastAPI (ASGI)
- **Machine Learning & Analytics:** NumPy, pandas, SciPy, Regularised Ridge Regression ($\alpha = 0.1$)
- **Data Persistence:** Relational SQLite with strict foreign keys & customer-isolated indices
- **Authentication & RBAC:** PBKDF2-HMAC-SHA256 password hashing & signed Bearer tokens
- **Frontend User Interface:**
  - Embedded Responsive Dashboard: HTML5, Tailwind CSS, Chart.js, Lucide/FontAwesome
  - Full Source Modular Frontend: React 18, Vite, TypeScript, Tailwind CSS (located in `frontend/`)
- **Grounded GenAI:** Google Gemini API (`gemini-1.5-flash`) with an audited, deterministic offline template fallback

---

## 3. Quickstart & Installation Instructions

The application is engineered to run seamlessly on a standard Windows, macOS, or Linux laptop without requiring paid third-party services.

### Prerequisites
- Python 3.10 or higher
- Optional: Node.js 18+ and npm (only needed if running the standalone Vite dev server)

### 3.1 Setup (Windows PowerShell / Command Prompt)

```powershell
# 1. Clone or extract the archive
cd lloyds-green-home-engine-team236

# 2. (Optional) Create and activate a virtual environment
python -m venv venv
.\venv\Scripts\activate

# 3. Install Python dependencies
pip install fastapi uvicorn pandas numpy scipy pydantic

# 4. Copy environment configuration
copy .env.example .env
```

### 3.2 Single-Command Application Startup

Launch the local server with one command:
```powershell
python run_app.py
```

The system automatically performs startup lifecycles:
1. Initialises SQLite schema in `data/database.sqlite`.
2. Seeds default demo users (`homeowner_demo` and `admin_demo`).
3. Generates 250 synthetic UK residential properties and 3,000 monthly metered energy readings in `data/raw/`.
4. Fits and evaluates the Hedonic Ridge property valuation model, serialising weights to `models/valuation_ridge_model.json`.
5. Starts the ASGI web server on **`http://localhost:8000`**.

Open your browser to:
- **Interactive Web App:** `http://localhost:8000/`
- **Interactive OpenAPI Docs:** `http://localhost:8000/docs`

### 3.3 Running the Automated Test Suite

Run the automated verification harness executing all 18 unit tests:
```powershell
python run_tests.py
```

---

## 4. Demonstration Login Credentials

| User Role | Username | Password | Purpose & Scope |
| :--- | :--- | :--- | :--- |
| **Homeowner** | `homeowner_demo` | `Password123!` | Accesses personal property (`PROP-0001`), views score breakdown, runs what-if simulations. |
| **Administrator** | `admin_demo` | `AdminPassword123!` | Explores de-identified mortgage portfolio, views aggregate stats, identifies high-priority assets. |

*You can also click the "Homeowner Demo" and "Admin Demo" quick-login buttons in the navigation header to switch instantly.*

---

## 5. Green Home Score Mathematical Formulation

The Green Home Score evaluates domestic energy efficiency across 7 fundamental dimensions using invariant SAP-aligned weights strictly summing to 1.0 (100%):

$$S = \sum_{k=1}^7 w_k \times s_k$$

Where $w_k$ is the fixed weight and $s_k \in [0, 100]$ is the monotonic sub-score:

| Component | Fixed Weight ($w_k$) | Underlying Metric & Scoring Logic |
| :--- | :---: | :--- |
| **1. Energy Efficiency** | **25%** | Monotonic EPC mapping: $A=100.0, B=85.0, C=70.0, D=50.0, E=35.0, F=20.0, G=5.0$. |
| **2. Consumption Intensity** | **20%** | Annual purchased energy per floor area ($I$ in $\text{kWh/m}^2/\text{yr}$):<br>• $I \le 50$: $100$ pts (near net-zero)<br>• $50 < I \le 100$: Linear $100 \to 80$<br>• $100 < I \le 150$: Linear $80 \to 60$<br>• $150 < I \le 250$: Linear $60 \to 40$ (UK avg ~180-220)<br>• $250 < I \le 400$: Linear $40 \to 15$<br>• $I > 400$: $\max(0, 15 - (I-400) \times 0.05)$ |
| **3. Building Fabric Insulation** | **15%** | Fabric thermal standard: $\text{Excellent} = 100, \text{Good} = 80, \text{Moderate} = 55, \text{Poor} = 25, \text{Very poor} = 5$. |
| **4. Heating System** | **15%** | Installation seasonal efficiency: $\text{Heat Pump} (\text{SCOP} \ge 3.0) = 100, \text{Modern Condensing} = 75, \text{Standard Condensing} = 60, \text{Non-condensing} = 40, \text{Electric Resistance} = 25, \text{Old Inefficient Boiler} = 10$. |
| **5. Windows & Glazing** | **10%** | Window performance: $\text{Triple} = 100, \text{Modern Double (low-E)} = 75, \text{Older Double} = 50, \text{Secondary} = 35, \text{Single} = 10$. |
| **6. Renewable Energy** | **10%** | On-site generation: $\text{Solar PV + Battery} = 100, \text{Solar PV (3.8 kWp)} = 75, \text{Solar Thermal} = 40, \text{None} = 0$. |
| **7. Smart Energy Controls** | **5%** | Thermostatic control: $\text{Smart zoning + TRVs} = 100, \text{Smart thermostat} = 70, \text{Programmable + TRVs} = 45, \text{Basic programmer} = 25, \text{None} = 0$. |

### Classification Tiers (Integer Score)
- **80–100:** Highly efficient (Passive house / deep retrofit standard)
- **65–79:** Good (Modern building regulations standard)
- **50–64:** Moderate (Average UK housing stock)
- **30–49:** Poor (High heat loss; flagged as priority retrofit target)
- **0–29:** Very poor (Severe energy deprivation; urgent intervention required)

### Missing Data Governance
When attributes are unrecorded, the engine never silently assumes zero. It applies documented UK median benchmarks (EPC D, Moderate insulation, Standard condensing boiler, Older double glazing, 180 kWh/m² intensity), reports the exact imputed fields, marks the score as **Provisional**, and displays data completeness:

$$\text{Completeness} = \frac{\text{Provided Dimensions}}{7} \times 100\%$$

---

## 6. Energy Physics & Sequential Interaction Mechanics

Multi-retrofit packages are modeled sequentially rather than summed naively:

1. **Fabric First:** Loft insulation (15%) and Double glazing (10%) compound multiplicatively on baseline space-heating gas demand ($Q_{\text{space,base}} = 0.95 \times E_{\text{gas}}$):
   $$Q_{\text{space,post}} = Q_{\text{space,base}} \times (1 - 0.15) \times (1 - 0.10)$$
2. **Smart Controls:** Smart thermostat reduces remaining space-heating demand by 7.5%:
   $$Q_{\text{space,post}} = Q_{\text{space,post}} \times (1 - 0.075)$$
3. **Heating Electrification:** If an Air Source Heat Pump is selected, remaining space/water heating load is electrified at $\text{SCOP} = 3.0$ and 85% boiler efficiency:
   $$E_{\text{elec,HP}} = \frac{Q_{\text{space,post}} \times 0.85}{3.0}$$
   Gas consumption drops to cooking base ($5\%$), while imported electricity increases by $E_{\text{elec,HP}}$ (negative electricity saving).
4. **Renewables Displacement:** Solar PV generation offsets up to 28% of net imported electricity demand:
   $$E_{\text{elec,final}} = E_{\text{elec,net}} \times (1 - 0.28)$$

---

## 7. Deterministic Carbon Accounting (DESNZ / Defra 2023)

$$\Delta C = (\Delta E_{\text{elec}} \times EF_{\text{elec}}) + (\Delta E_{\text{gas}} \times EF_{\text{gas}})$$

- **Grid Electricity:** $EF_{\text{elec}} = 0.20707 \text{ kg CO}_2\text{e/kWh}$
- **Natural Gas:** $EF_{\text{gas}} = 0.18254 \text{ kg CO}_2\text{e/kWh}$
- Reported separately by fuel and in total, providing both $\text{kg CO}_2\text{e/yr}$ and $\text{tonnes CO}_2\text{e/yr}$.

---

## 8. Hedonic Property Valuation ML Model (Model 3)

The property valuation engine implements regularised **Ridge Regression ($\alpha = 0.1$)** trained on customer-isolated splits.

### Held-Out Evaluation Results (Test Split $N=35$):
- **Trained Ridge Model:** $\text{MAE} = \text{£39,750.54}$, $\text{RMSE} = \text{£53,431.50}$, $R^2 = 0.9072$
- **Simple Regional/Type Baseline:** $\text{MAE} = \text{£57,874.25}$, $\text{RMSE} = \text{£77,166.37}$, $R^2 = 0.8065$
- **Outperformance:** **+31.3% lower MAE** (+£18,123 lower absolute error), **+30.8% lower RMSE**, +0.1007 higher explained variance.

### 90% Empirical Prediction Range & Non-Causal Legal Disclaimer
Outputs an empirical interval: $[\text{Low}, \text{Median}, \text{High}] = [\text{Uplift} \times 0.70, \text{Uplift}, \text{Uplift} \times 1.30]$.
The platform explicitly disclaims that observed statistical associations do not prove causal price appreciation.

---

## 9. Administrator Privacy & De-Identification Architecture

To prevent privacy leakage across mortgage portfolios:
- The `/api/admin/portfolio/properties` endpoint strips borrower names, customer IDs, emails, telephone numbers, and street addresses at the backend controller level.
- Administrators can view only de-identified physical and performance characteristics (`property_id`, archetype, region, floor area, score, tier, carbon, improvement potential).

---

## 10. Automated Verification & Testing Report

All 18 automated unit tests pass with 100% success rate:

```
test_01_fixed_scoring_weights_sum_to_100_percent ...... PASSED (sum == 1.0)
test_02_score_calculation_applies_specified_weights ... PASSED (exact w_k * s_k)
test_03_every_subscore_lies_in_0_to_100 ............... PASSED (subscores in [0, 100])
test_04_monotonic_energy_rating_subscores ............. PASSED (A > B > C > D > E > F > G)
test_05_monotonic_fabric_glazing_and_intensity ........ PASSED (physical monotonicity)
test_06_exact_classification_boundaries .............. PASSED (100, 80, 79, 65, 64, 50, 49, 30, 29, 0)
test_07_missing_energy_data_not_converted_to_zero ..... PASSED (<4 months flagged)
test_08_zero_baseline_avoids_division_by_zero ......... PASSED (non-positive returns unavailable)
test_09_improvement_potential_formula_accuracy ........ PASSED (100 * (E_base - E_after) / E_base)
test_10_independent_electricity_and_gas_accounting .... PASSED (solar=elec only, roof=gas only)
test_11_heat_pump_electricity_increase_as_negative_sav. PASSED (E_base - E_post < 0)
test_12_sequential_package_interaction_accounting ..... PASSED (package != naive sum)
test_13_carbon_factors_and_unit_consistency ........... PASSED (DESNZ kg and tonnes)
test_14_property_value_output_is_a_range .............. PASSED (Low <= Median <= High)
test_15_what_if_engine_recalculates_changed_scenarios .. PASSED (fresh reactive calculations)
test_16_llm_cannot_alter_numerical_calculations ....... PASSED (audit flags ungrounded text)
test_17_synthetic_data_generation_is_reproducible ..... PASSED (bit-for-bit identical seed=42)
test_18_train_test_splitting_avoids_property_leakage .. PASSED (disjoint train/val/test)
```

---

## 11. Directory Structure

```
lloyds-green-home-engine/
├── .env.example                     # Environment configuration template
├── LICENSE                          # MIT open source license
├── README.md                        # Complete project manual & specifications
├── run_app.py                       # Single-command Uvicorn entrypoint (port 8000)
├── run_tests.py                     # 18-suite automated test verification runner
├── backend/
│   ├── main.py                      # FastAPI application & router mounting
│   ├── auth.py                      # PBKDF2 hashing, Bearer tokens & RBAC
│   ├── database.py                  # SQLite schema & CSV seeding
│   ├── templates/
│   │   └── index.html               # Embedded responsive web dashboard
│   └── routes/
│       ├── auth_routes.py           # Login, registration, user profile
│       ├── property_routes.py       # Property CRUD, energy annualisation
│       ├── simulation_routes.py     # What-if scenario execution
│       ├── admin_routes.py          # Privacy-enforced portfolio analytics
│       └── llm_routes.py            # Grounded AI explanation endpoint
├── src/
│   ├── config.py                    # Weights, tiers, DESNZ emissions factors
│   ├── data_generator.py            # Synthetic UK housing generator (seed 42)
│   ├── data_pipeline.py             # Seasonal energy annualisation & splits
│   ├── scoring_engine.py            # Fixed-weight SAP 10.2 scoring engine
│   ├── classification.py            # Boundary tiers & physical diagnostics
│   ├── retrofit_catalogue.py        # 5 core interventions & feasibility
│   ├── energy_engine.py             # Fuel separation & package compounding
│   ├── carbon_engine.py             # DESNZ 2023 greenhouse gas accounting
│   ├── property_value_model.py      # Hedonic Ridge regressor & 90% ranges
│   ├── what_if_engine.py            # Reactive simulation orchestrator
│   ├── llm_explainer.py             # Gemini integration & audit fallback
│   ├── train_model.py               # Model training & baseline benchmark
│   └── web_app.py                   # ASGI export wrapper
├── data/
│   ├── raw/                         # 6 synthetic CSV entities (properties, energy, etc.)
│   └── database.sqlite              # Populated relational SQLite database
├── models/
│   ├── valuation_ridge_model.json   # Serialised Ridge regression weights
│   └── valuation_metadata.json      # Outperformance metrics & benchmarks
├── scripts/
│   └── generate_synthetic_data.py   # CLI script for regenerating CSV data
├── tests/
│   ├── test_scoring.py              # Tests 1 to 6
│   ├── test_energy_carbon.py        # Tests 7 to 13
│   ├── test_property_value.py       # Tests 14 & 18
│   ├── test_what_if_and_llm.py      # Tests 15 & 16
│   └── test_reproducibility.py      # Test 17
└── frontend/                        # Full React 18 + Vite + TypeScript application
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts
    ├── tailwind.config.js
    ├── postcss.config.js
    ├── index.html
    └── src/
        ├── App.tsx
        ├── main.tsx
        ├── index.css
        ├── types/index.ts
        ├── services/api.ts
        └── components/
            ├── Navbar.tsx
            ├── ScoreCard.tsx
            ├── WhatIfSimulator.tsx
            ├── AdminDashboard.tsx
            └── MethodologyView.tsx
```
