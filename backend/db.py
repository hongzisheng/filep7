"""SQLite 持久化：账户、登录会话与对局记录。"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timedelta, timezone

CN_TZ = timezone(timedelta(hours=8))


def now_iso() -> str:
    return datetime.now(CN_TZ).isoformat(timespec="seconds")


def today_str() -> str:
    """按北京时间计算“今天”，保证每日豆子在中国时区零点刷新。"""
    return datetime.now(CN_TZ).strftime("%Y-%m-%d")


def default_db_path() -> str:
    env = os.environ.get("FLIP7_DB")
    if env:
        return env
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "flip7.db")


def connect(db_path: str) -> sqlite3.Connection:
    parent = os.path.dirname(os.path.abspath(db_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=20)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nickname TEXT NOT NULL COLLATE NOCASE UNIQUE,
    pin_hash TEXT NOT NULL,
    beans INTEGER NOT NULL DEFAULT 0,
    last_claim_date TEXT,
    wins INTEGER NOT NULL DEFAULT 0,
    games INTEGER NOT NULL DEFAULT 0,
    avatar TEXT NOT NULL DEFAULT '',
    gender TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS games (
    id TEXT PRIMARY KEY,
    mode TEXT NOT NULL,
    join_code TEXT UNIQUE,
    host_user_id INTEGER,
    state_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'playing',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_games_status_code ON games(status, join_code);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
"""


def _migrate_users(conn: sqlite3.Connection) -> None:
    """兼容旧库：补齐个人资料相关列（avatar、gender）。"""
    existing = {row["name"] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
    if "avatar" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN avatar TEXT NOT NULL DEFAULT ''")
    if "gender" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN gender TEXT NOT NULL DEFAULT ''")


def init_db(db_path: str) -> None:
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
        _migrate_users(conn)
        conn.commit()
    finally:
        conn.close()
