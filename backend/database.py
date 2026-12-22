"""
Lloyds Green Home Score & Retrofit Recommendation Engine
SQLite Database Layer
Standard SQLite storage with foreign key constraints, robust lock detection, and demo seed data loading.
"""

import os
import sqlite3
import json
from typing import Dict, Any, List, Optional
import pandas as pd

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "database.sqlite")
_ACTIVE_DB_PATH = None


def get_connection() -> sqlite3.Connection:
    """
    Returns an active SQLite connection.
    Attempts DEFAULT_DB_PATH first; if the underlying filesystem is a network/FUSE mount
    that prohibits SQLite write locks, automatically falls back to /tmp/lloyds_database.sqlite.
    """
    global _ACTIVE_DB_PATH

    if _ACTIVE_DB_PATH is not None:
        conn = sqlite3.connect(_ACTIVE_DB_PATH)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    target_path = os.getenv("SQLITE_DB_PATH") or DEFAULT_DB_PATH
    os.makedirs(os.path.dirname(target_path), exist_ok=True)

    try:
        conn = sqlite3.connect(target_path)
        conn.execute("CREATE TABLE IF NOT EXISTS _test_lock (id INT);")
        conn.execute("DROP TABLE _test_lock;")
        _ACTIVE_DB_PATH = target_path
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn
    except sqlite3.OperationalError:
        # Fallback to local /tmp directory for network/container environments
        fallback_path = "/tmp/lloyds_database.sqlite"
        conn = sqlite3.connect(fallback_path)
        _ACTIVE_DB_PATH = fallback_path
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn


def init_database():
    """Initialises all relational schemas for properties, users, and readings."""
    conn = get_connection()
    cursor = conn.cursor()

    # Users Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        salt TEXT NOT NULL,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('homeowner', 'admin')),
        customer_id TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Properties Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS properties (
        property_id TEXT PRIMARY KEY,
        customer_id TEXT NOT NULL,
        address TEXT NOT NULL,
        property_type TEXT NOT NULL,
        age TEXT NOT NULL,
        floor_area REAL NOT NULL,
        bedrooms INTEGER NOT NULL,
        energy_rating TEXT NOT NULL,
        heating TEXT NOT NULL,
        insulation TEXT NOT NULL,
        glazing TEXT NOT NULL,
        solar TEXT NOT NULL,
        smart_controls TEXT NOT NULL,
        region TEXT NOT NULL,
        current_property_value REAL NOT NULL,
        baseline_electricity_kwh REAL NOT NULL,
        baseline_gas_kwh REAL NOT NULL,
        energy_intensity_kwh_m2 REAL NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Energy Readings Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS energy_readings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        property_id TEXT NOT NULL,
        month INTEGER NOT NULL,
        electricity_kwh REAL NOT NULL,
        gas_kwh REAL NOT NULL,
        FOREIGN KEY (property_id) REFERENCES properties (property_id) ON DELETE CASCADE
    );
    """)

    # What-If Saved Scenarios Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS saved_scenarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        property_id TEXT NOT NULL,
        customer_id TEXT NOT NULL,
        selected_retrofits TEXT NOT NULL,
        simulation_json TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    conn.commit()
    conn.close()


def seed_database_from_csv(raw_data_dir: str):
    """Populates SQLite tables from generated synthetic CSV files."""
    init_database()
    conn = get_connection()
    cursor = conn.cursor()

    prop_csv = os.path.join(raw_data_dir, "properties.csv")
    if os.path.exists(prop_csv):
        df_prop = pd.read_csv(prop_csv, keep_default_na=False)
        for _, row in df_prop.iterrows():
            prop_id = row["property_id"]
            cursor.execute("""
            INSERT OR REPLACE INTO properties (
                property_id, customer_id, address, property_type, age,
                floor_area, bedrooms, energy_rating, heating, insulation,
                glazing, solar, smart_controls, region, current_property_value,
                baseline_electricity_kwh, baseline_gas_kwh, energy_intensity_kwh_m2
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, (
                prop_id,
                row["customer_id"],
                f"{int(prop_id.split('-')[1])} Meadow View Lane, {row['region']}",
                row["property_type"],
                row["age"],
                float(row["floor_area"]),
                int(row["bedrooms"]),
                row["energy_rating"],
                row["heating"],
                row["insulation"],
                row["glazing"],
                row["solar"],
                row["smart_controls"],
                row["region"],
                float(row["current_property_value"]),
                float(row["baseline_electricity_kwh"]),
                float(row["baseline_gas_kwh"]),
                float(row["energy_intensity_kwh_m2"])
            ))

    energy_csv = os.path.join(raw_data_dir, "energy_usage.csv")
    if os.path.exists(energy_csv):
        df_energy = pd.read_csv(energy_csv)
        cursor.execute("DELETE FROM energy_readings;")
        for _, row in df_energy.iterrows():
            cursor.execute("""
            INSERT INTO energy_readings (property_id, month, electricity_kwh, gas_kwh)
            VALUES (?, ?, ?, ?);
            """, (
                row["property_id"],
                int(row["month"]),
                float(row["electricity_kwh"]),
                float(row["gas_kwh"])
            ))

    conn.commit()
    conn.close()
