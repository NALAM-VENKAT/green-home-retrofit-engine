"""
Lloyds Green Home Score & Retrofit Recommendation Engine
FastAPI Main Application Entrypoint (Fusion Model)
Mounts authentication, property, simulation, and admin routes, with SPA fallback routing.
"""

import os
import sys

# Ensure project root is always in Python module resolution path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# Auto-load .env file if present
_env_file = os.path.join(PROJECT_ROOT, ".env")
if os.path.exists(_env_file):
    with open(_env_file, "r", encoding="utf-8") as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _k, _v = _line.split("=", 1)
                _k = _k.strip()
                _v = _v.strip().strip('"').strip("'")
                if _k and _k not in os.environ:
                    os.environ[_k] = _v

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from backend.database import init_database, seed_database_from_csv
from backend.auth import seed_default_users
from backend.routes.auth_routes import router as auth_router
from backend.routes.property_routes import router as property_router
from backend.routes.simulation_routes import router as simulation_router
from backend.routes.admin_routes import router as admin_router
from backend.routes.llm_routes import router as llm_router
from src.train_model import train_and_evaluate_valuation_model

app = FastAPI(
    title="Lloyds Green Home Score & Retrofit Recommendation Engine",
    description="Production-ready ESG analytics platform developed for Lloyds Problem Statement 2 (Team 236).",
    version="1.0.0"
)

# Enable CORS for local Vite development server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API Routers
app.include_router(auth_router)
app.include_router(property_router)
app.include_router(simulation_router)
app.include_router(admin_router)
app.include_router(llm_router)


@app.on_event("startup")
def on_startup():
    """Initialises SQLite tables, generates models if missing, and seeds synthetic records."""
    init_database()
    seed_default_users()

    raw_dir = os.path.join(PROJECT_ROOT, "data", "raw")
    prop_csv = os.path.join(raw_dir, "properties.csv")
    if not os.path.exists(prop_csv):
        from src.data_generator import save_portfolio_to_csv
        save_portfolio_to_csv(raw_dir, seed=42)

    seed_database_from_csv(raw_dir)

    models_dir = os.path.join(PROJECT_ROOT, "models")
    weights_path = os.path.join(models_dir, "valuation_ridge_model.json")
    if not os.path.exists(weights_path):
        train_and_evaluate_valuation_model(output_dir=models_dir, seed=42)


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "system": "Lloyds Green Home Engine (Fusion Model)",
        "team": 236,
        "standards": "SAP 10.2 & DESNZ 2023",
        "models": {
            "model_1_energy": "Electricity & Gas Regression Estimators",
            "model_2_retrofits": "Ranked Feasibility Recommendation Engine",
            "model_3_valuation": "Hedonic Ridge Regression (alpha=0.1, 90% prediction range)"
        },
        "llm_provider": f"LLM Advisory ({os.getenv('LLM_MODEL', 'gpt-4o-mini')} via {os.getenv('LLM_API_URL', 'https://api.openai.com/v1/chat/completions')}) with deterministic fallback"
    }


def _get_index_html() -> str:
    dashboard_path = os.path.join(os.path.dirname(__file__), "templates", "index.html")
    if os.path.exists(dashboard_path):
        with open(dashboard_path, "r", encoding="utf-8") as f:
            return f.read()
    return "<h1>Lloyds Green Home Engine API is running. Visit /docs for OpenAPI documentation.</h1>"


# Direct SPA route handlers for deep linking and browser history
@app.get("/", response_class=HTMLResponse)
@app.get("/dashboard", response_class=HTMLResponse)
@app.get("/admin", response_class=HTMLResponse)
@app.get("/property/new", response_class=HTMLResponse)
@app.get("/property/{property_id}", response_class=HTMLResponse)
@app.get("/property/{property_id}/edit", response_class=HTMLResponse)
@app.get("/methodology", response_class=HTMLResponse)
@app.get("/login", response_class=HTMLResponse)
@app.get("/register", response_class=HTMLResponse)
def serve_spa_routes(request: Request, property_id: str = ""):
    return _get_index_html()
