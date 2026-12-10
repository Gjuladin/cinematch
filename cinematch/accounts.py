"""Local SQLite accounts and saved movie profiles."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from pathlib import Path

import pandas as pd

PROFILE_COLUMNS = ["title", "year", "rating", "watched", "watchlist", "watched_date"]
ITERATIONS = 310_000


def _connect(path: str | Path) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE COLLATE NOCASE, salt BLOB NOT NULL, password_hash BLOB NOT NULL, profile_json TEXT NOT NULL DEFAULT '[]')")
    return db


def register(path: str | Path, username: str, password: str) -> int:
    username = username.strip()
    if len(username) < 3 or len(username) > 32 or not username.replace("_", "").isalnum():
        raise ValueError("Use 3–32 letters, numbers or underscores for your username.")
    if len(password) < 8:
        raise ValueError("Choose a password with at least 8 characters.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    try:
        with _connect(path) as db:
            cursor = db.execute("INSERT INTO users(username,salt,password_hash) VALUES(?,?,?)", (username, salt, digest))
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise ValueError("That username is already registered.") from exc


def login(path: str | Path, username: str, password: str) -> int | None:
    with _connect(path) as db:
        row = db.execute("SELECT id,salt,password_hash FROM users WHERE username=?", (username.strip(),)).fetchone()
    if row is None:
        return None
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), row[1], ITERATIONS)
    return int(row[0]) if hmac.compare_digest(candidate, row[2]) else None


def load_profile(path: str | Path, user_id: int) -> pd.DataFrame:
    with _connect(path) as db:
        row = db.execute("SELECT profile_json FROM users WHERE id=?", (user_id,)).fetchone()
    if not row:
        return pd.DataFrame(columns=PROFILE_COLUMNS)
    return pd.DataFrame(json.loads(row[0]), columns=PROFILE_COLUMNS)


def save_profile(path: str | Path, user_id: int, profile: pd.DataFrame) -> None:
    payload = profile[PROFILE_COLUMNS].astype(object).where(pd.notna(profile[PROFILE_COLUMNS]), None).to_dict(orient="records")
    with _connect(path) as db:
        db.execute("UPDATE users SET profile_json=? WHERE id=?", (json.dumps(payload), user_id))


def default_db_path() -> Path:
    configured = os.getenv("CINEMATCH_DB_PATH")
    return Path(configured) if configured else Path(__file__).resolve().parents[1] / "data" / "cinematch.sqlite3"
