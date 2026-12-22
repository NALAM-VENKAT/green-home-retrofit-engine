import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from backend.routes.auth_routes import RegisterRequest, register_homeowner
from backend.routes.property_routes import list_my_properties


class TestHomeownerRegistration(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(self.temp_dir.name, "registration.sqlite")
        conn = sqlite3.connect(self.database_path)
        try:
            conn.executescript("""
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    role TEXT NOT NULL,
                    customer_id TEXT
                );
                CREATE TABLE properties (
                    property_id TEXT PRIMARY KEY,
                    customer_id TEXT NOT NULL
                );
                INSERT INTO users (username, email, password_hash, salt, full_name, role, customer_id)
                VALUES ('demo', 'demo@example.test', 'hash', 'salt', 'Demo User', 'homeowner', 'CUST-0001');
                INSERT INTO users (username, email, password_hash, salt, full_name, role, customer_id)
                VALUES ('admin', 'admin@example.test', 'hash', 'salt', 'Admin User', 'admin', NULL);
                INSERT INTO properties (property_id, customer_id)
                VALUES ('PROP-0001', 'CUST-0001'), ('PROP-0002', 'CUST-0003');
            """)
        finally:
            conn.close()

    def tearDown(self):
        self.temp_dir.cleanup()

    def _connect(self):
        conn = sqlite3.connect(self.database_path)
        conn.row_factory = sqlite3.Row
        return conn

    def test_new_account_starts_with_no_seeded_properties(self):
        with (
            patch("backend.routes.auth_routes.get_connection", self._connect),
            patch("backend.routes.property_routes.get_connection", self._connect),
            patch("backend.routes.property_routes.enrich_property_payload", lambda prop: prop),
        ):
            account = register_homeowner(RegisterRequest(
                    "username": "new_homeowner",
                    "email": "new@example.test",
                    "password": "secure-password",
                    "full_name": "New Homeowner",
            ))
            properties = list_my_properties(account["user"])

        self.assertEqual(properties["properties"], [])


if __name__ == "__main__":
    unittest.main()
