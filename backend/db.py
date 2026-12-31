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
    diamonds INTEGER NOT NULL DEFAULT 1600,
    character_id TEXT NOT NULL DEFAULT 'cat',
    signature TEXT NOT NULL DEFAULT '',
    last_seen TEXT,
    rank_points INTEGER NOT NULL DEFAULT 0,
    rank_streak INTEGER NOT NULL DEFAULT 0,
    ranked_wins INTEGER NOT NULL DEFAULT 0,
    ranked_games INTEGER NOT NULL DEFAULT 0,
    equipped_music TEXT NOT NULL DEFAULT 'default',
    equipped_card TEXT NOT NULL DEFAULT 'default',
    equipped_bubble TEXT NOT NULL DEFAULT 'default',
    equipped_table TEXT NOT NULL DEFAULT 'default',
    calc_expires_at TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS user_characters (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    character_id TEXT NOT NULL,
    obtained_at TEXT NOT NULL,
    affinity INTEGER NOT NULL DEFAULT 0,
    skin TEXT NOT NULL DEFAULT 'default',
    pose TEXT NOT NULL DEFAULT 'idle',
    PRIMARY KEY (user_id, character_id)
);
CREATE TABLE IF NOT EXISTS user_gifts (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    gift_id TEXT NOT NULL,
    qty INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, gift_id)
);
CREATE TABLE IF NOT EXISTS user_gacha (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    pity INTEGER NOT NULL DEFAULT 0,
    pity4 INTEGER NOT NULL DEFAULT 0,
    up_pity INTEGER NOT NULL DEFAULT 0,
    guaranteed_up INTEGER NOT NULL DEFAULT 0,
    total_pulls INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS user_daily (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    day TEXT NOT NULL,
    games INTEGER NOT NULL DEFAULT 0,
    login_claimed INTEGER NOT NULL DEFAULT 0,
    play1_claimed INTEGER NOT NULL DEFAULT 0,
    play2_claimed INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, day)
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
CREATE TABLE IF NOT EXISTS friendships (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    friend_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    PRIMARY KEY (user_id, friend_id)
);
CREATE TABLE IF NOT EXISTS friend_requests (
    from_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    to_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    PRIMARY KEY (from_user_id, to_user_id)
);
CREATE TABLE IF NOT EXISTS room_invites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id TEXT NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    host_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    to_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS user_items (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    item_id TEXT NOT NULL,
    obtained_at TEXT NOT NULL,
    PRIMARY KEY (user_id, item_id)
);
CREATE TABLE IF NOT EXISTS user_calc_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    item_id TEXT NOT NULL,
    obtained_at TEXT NOT NULL,
    used_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_user_calc_items_user ON user_calc_items(user_id, used_at);
CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scope TEXT NOT NULL,
    room_key TEXT NOT NULL,
    sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    text TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chat_reads (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    scope TEXT NOT NULL,
    room_key TEXT NOT NULL,
    last_read_id INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, scope, room_key)
);
CREATE INDEX IF NOT EXISTS idx_games_status_code ON games(status, join_code);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_room_invites_to ON room_invites(to_user_id, status);
CREATE INDEX IF NOT EXISTS idx_chat_messages_room ON chat_messages(scope, room_key, id);
"""


def _migrate_users(conn: sqlite3.Connection) -> None:
    """兼容旧库：补齐个人资料、钻石与角色相关列，并赠送免费常驻角色。"""
    existing = {row["name"] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
    if "avatar" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN avatar TEXT NOT NULL DEFAULT ''")
    if "gender" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN gender TEXT NOT NULL DEFAULT ''")
    if "diamonds" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN diamonds INTEGER NOT NULL DEFAULT 1600")
    if "character_id" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN character_id TEXT NOT NULL DEFAULT 'cat'")
    if "signature" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN signature TEXT NOT NULL DEFAULT ''")
    if "last_seen" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN last_seen TEXT")
    if "rank_points" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN rank_points INTEGER NOT NULL DEFAULT 0")
    if "rank_streak" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN rank_streak INTEGER NOT NULL DEFAULT 0")
    if "ranked_wins" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN ranked_wins INTEGER NOT NULL DEFAULT 0")
    if "ranked_games" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN ranked_games INTEGER NOT NULL DEFAULT 0")
    if "equipped_music" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN equipped_music TEXT NOT NULL DEFAULT 'default'")
    if "equipped_card" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN equipped_card TEXT NOT NULL DEFAULT 'default'")
    if "equipped_bubble" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN equipped_bubble TEXT NOT NULL DEFAULT 'default'")
    if "equipped_table" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN equipped_table TEXT NOT NULL DEFAULT 'default'")
    if "calc_expires_at" not in existing:
        conn.execute("ALTER TABLE users ADD COLUMN calc_expires_at TEXT")


def ensure_starter_characters(conn: sqlite3.Connection, user_id: int, free_ids: tuple[str, ...]) -> None:
    """注册或旧库迁移时补发免费角色，并初始化抽卡保底记录。"""
    now = now_iso()
    for cid in free_ids:
        conn.execute(
            "INSERT OR IGNORE INTO user_characters(user_id, character_id, obtained_at) VALUES(?,?,?)",
            (user_id, cid, now),
        )
    conn.execute("INSERT OR IGNORE INTO user_gacha(user_id) VALUES(?)", (user_id,))


def _migrate_character_cols(conn: sqlite3.Connection) -> None:
    """兼容旧库：补齐角色好感度、皮肤、姿势字段。"""
    existing = {row["name"] for row in conn.execute("PRAGMA table_info(user_characters)").fetchall()}
    if "affinity" not in existing:
        conn.execute("ALTER TABLE user_characters ADD COLUMN affinity INTEGER NOT NULL DEFAULT 0")
    if "skin" not in existing:
        conn.execute("ALTER TABLE user_characters ADD COLUMN skin TEXT NOT NULL DEFAULT 'default'")
    if "pose" not in existing:
        conn.execute("ALTER TABLE user_characters ADD COLUMN pose TEXT NOT NULL DEFAULT 'idle'")


def init_db(db_path: str, free_character_ids: tuple[str, ...] = ("cat", "fox", "owl", "robot")) -> None:
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
        _migrate_users(conn)
        _migrate_character_cols(conn)
        for row in conn.execute("SELECT id FROM users").fetchall():
            ensure_starter_characters(conn, row["id"], free_character_ids)
        conn.commit()
    finally:
        conn.close()
