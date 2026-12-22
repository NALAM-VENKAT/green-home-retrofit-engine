"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Authentication & Role-Based Access Control (RBAC) Module
Implements secure PBKDF2-HMAC-SHA256 password hashing and signed bearer token authentication.
"""

import os
import hmac
import hashlib
import time
import base64
import json
from typing import Dict, Any, Optional, Tuple
from fastapi import HTTPException, Security, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from backend.database import get_connection

SECRET_KEY = os.getenv("JWT_SECRET_KEY", "lloyds-hackathon-2026-singularity-team236-secret-token")
security_bearer = HTTPBearer(auto_error=False)


def hash_password(password: str, salt: Optional[str] = None) -> Tuple[str, str]:
    """Generates PBKDF2-HMAC-SHA256 hash with 100,000 iterations."""
    if salt is None:
        salt = base64.b64encode(os.urandom(16)).decode("utf-8")
    pwd_bytes = password.encode("utf-8")
    salt_bytes = salt.encode("utf-8")
    hashed = hashlib.pbkdf2_hmac("sha256", pwd_bytes, salt_bytes, 100000)
    hash_str = base64.b64encode(hashed).decode("utf-8")
    return hash_str, salt


def verify_password(password: str, hashed: str, salt: str) -> bool:
    """Verifies candidate password against stored salt and hash."""
    new_hash, _ = hash_password(password, salt)
    return hmac.compare_digest(new_hash, hashed)


def create_access_token(user_id: int, username: str, role: str, customer_id: Optional[str]) -> str:
    """Creates signed tamper-proof Bearer token with expiration."""
    payload = {
        "uid": user_id,
        "sub": username,
        "role": role,
        "cid": customer_id,
        "exp": int(time.time()) + 86400 * 7  # 7 days validity
    }
    payload_b64 = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("utf-8").rstrip("=")
    sig = hmac.new(SECRET_KEY.encode("utf-8"), payload_b64.encode("utf-8"), hashlib.sha256).digest()
    sig_b64 = base64.urlsafe_b64encode(sig).decode("utf-8").rstrip("=")
    return f"{payload_b64}.{sig_b64}"


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Validates signature and expiration of bearer token."""
    try:
        parts = token.split(".")
        if len(parts) != 2:
            return None
        payload_b64, sig_b64 = parts
        
        # Verify HMAC signature
        expected_sig = hmac.new(SECRET_KEY.encode("utf-8"), payload_b64.encode("utf-8"), hashlib.sha256).digest()
        expected_sig_b64 = base64.urlsafe_b64encode(expected_sig).decode("utf-8").rstrip("=")
        if not hmac.compare_digest(sig_b64, expected_sig_b64):
            return None

        # Add base64 padding
        padded_b64 = payload_b64 + "=" * (-len(payload_b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded_b64.encode("utf-8")).decode("utf-8"))

        if payload.get("exp", 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def seed_default_users():
    """Seeds default demo accounts for Homeowner and Administrator."""
    conn = get_connection()
    cursor = conn.cursor()

    demo_users = [
        {
            "username": "homeowner_demo",
            "email": "sarah.jenkins@example.co.uk",
            "password": "Password123!",
            "full_name": "Sarah Jenkins",
            "role": "homeowner",
            "customer_id": "CUST-0001"
        },
        {
            "username": "admin_demo",
            "email": "portfolio.risk@lloydsbanking.com",
            "password": "AdminPassword123!",
            "full_name": "Lloyds Portfolio Risk Officer",
            "role": "admin",
            "customer_id": None
        }
    ]

    for u in demo_users:
        cursor.execute("SELECT id FROM users WHERE username = ?;", (u["username"],))
        existing = cursor.fetchone()
        if not existing:
            h, s = hash_password(u["password"])
            cursor.execute("""
            INSERT INTO users (username, email, password_hash, salt, full_name, role, customer_id)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """, (u["username"], u["email"], h, s, u["full_name"], u["role"], u["customer_id"]))

    conn.commit()
    conn.close()


def get_current_user(credentials: Optional[HTTPAuthorizationCredentials] = Security(security_bearer)) -> Dict[str, Any]:
    """Dependency to retrieve and authenticate user from Bearer header."""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer authentication token."
        )
    token = credentials.credentials
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token."
        )

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, email, full_name, role, customer_id FROM users WHERE id = ?;", (payload["uid"],))
    user = cursor.fetchone()
    conn.close()

    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found.")

    return dict(user)


def require_admin(current_user: Dict[str, Any] = Security(get_current_user)) -> Dict[str, Any]:
    """RBAC Guard: Restricts endpoint strictly to users with 'admin' role."""
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Administrative privileges required."
        )
    return current_user


def require_homeowner(current_user: Dict[str, Any] = Security(get_current_user)) -> Dict[str, Any]:
    """RBAC guard for personal-property and homeowner decisioning endpoints."""
    if current_user.get("role") != "homeowner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Homeowner privileges required."
        )
    return current_user
