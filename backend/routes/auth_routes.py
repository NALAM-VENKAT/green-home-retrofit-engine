"""
Lloyds Green Home Score & Retrofit Recommendation Engine
Authentication API Routes
"""

from typing import Dict, Any, Optional
from uuid import uuid4
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel, Field
from backend.database import get_connection
from backend.auth import hash_password, verify_password, create_access_token, get_current_user

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=100)


class LoginRequest(BaseModel):
    username: str
    password: str


@router.post("/register")
def register_homeowner(req: RegisterRequest):
    username = req.username.strip()
    email = req.email.strip().lower()
    full_name = req.full_name.strip()
    if not username or not email or not full_name:
        raise HTTPException(status_code=400, detail="Name, username, and email are required.")

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE username = ? OR email = ?;", (username, email))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="Username or email already exists.")

    new_cust_id = f"CUST-{uuid4().hex.upper()}"

    pwd_hash, salt = hash_password(req.password)
    cursor.execute("""
    INSERT INTO users (username, email, password_hash, salt, full_name, role, customer_id)
    VALUES (?, ?, ?, ?, ?, 'homeowner', ?);
    """, (username, email, pwd_hash, salt, full_name, new_cust_id))
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()

    token = create_access_token(new_id, username, "homeowner", new_cust_id)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": new_id,
            "username": username,
            "email": email,
            "full_name": full_name,
            "role": "homeowner",
            "customer_id": new_cust_id
        }
    }


@router.post("/login")
def login(req: LoginRequest):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?;", (req.username,))
    user = cursor.fetchone()
    conn.close()

    if not user or not verify_password(req.password, user["password_hash"], user["salt"]):
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    token = create_access_token(user["id"], user["username"], user["role"], user["customer_id"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "full_name": user["full_name"],
            "role": user["role"],
            "customer_id": user["customer_id"]
        }
    }


@router.get("/me")
def get_me(current_user: Dict[str, Any] = Depends(get_current_user)):
    return {"user": current_user}
