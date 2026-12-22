"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Single-Command Startup Entrypoint
Launches the FastAPI ASGI web server on http://localhost:8000
"""

import sys
import os
import uvicorn

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

# Auto-load .env file if present
_env_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), ".env")
if os.path.exists(_env_path):
    with open(_env_path, "r", encoding="utf-8") as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _k, _v = _line.split("=", 1)
                _k = _k.strip()
                _v = _v.strip().strip('"').strip("'")
                if _k and _k not in os.environ:
                    os.environ[_k] = _v

if __name__ == "__main__":
    print("=" * 70)
    print(" LLOYDS GREEN HOME SCORE & RETROFIT RECOMMENDATION ENGINE (TEAM 236)")
    print(" Standards: UK SAP 10.2 & DESNZ / Defra 2023 GHG Reporting")
    print("=" * 70)
    port = int(os.environ.get("PORT", sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].isdigit() else 8000))
    print(f" -> Server starting on: http://localhost:{port}")
    print(f" -> OpenAPI Docs at:    http://localhost:{port}/docs")
    print(" -> Demo Credentials:")
    print("    - Homeowner: username 'homeowner_demo', password 'Password123!'")
    print("    - Admin:     username 'admin_demo',     password 'AdminPassword123!'")
    print("=" * 70)

    uvicorn.run("backend.main:app", host="0.0.0.0", port=port, reload=False, access_log=True)
