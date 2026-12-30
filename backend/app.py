"""Flask API：账户与每日豆子、AI 对局、在线房间、静态前端托管。"""

from __future__ import annotations

import base64
import binascii
import copy
import json
import os
import random
import re
import secrets
import threading
import uuid
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

try:  # 既支持 `python backend/app.py`，也支持作为包导入
    from . import db
    from .engine import Flip7Game, GameError
except ImportError:  # pragma: no cover
    import db
    from engine import Flip7Game, GameError

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    """加载项目根目录的 .env（若存在）；已存在的系统环境变量优先，不会被覆盖。"""
    env_file = PROJECT_ROOT / ".env"
    try:
        content = env_file.read_text(encoding="utf-8")
    except OSError:
        return
    for raw in content.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        # 路径类变量若为相对路径，统一按项目根目录解析，避免受启动目录影响
        if key in ("FLIP7_DB", "FLIP7_AVATAR_DIR") and value and not os.path.isabs(value):
            value = str(PROJECT_ROOT / value)
        os.environ.setdefault(key, value)


_load_dotenv()

AI_PROFILES = [
    {"name": "狐狸老师", "avatar": "🦊"},
    {"name": "猫头鹰博士", "avatar": "🦉"},
    {"name": "铁皮机器人", "avatar": "🤖"},
]
PIN_RE = re.compile(r"^\d{4}$")
JOIN_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
DAILY_BEANS = 200
BEAN_PER_OPPONENT = 100

# 个人资料
GENDERS = ("", "male", "female", "secret")
AVATAR_PRESETS = [
    "🦊", "🐱", "🐼", "🐸", "🐯", "🦁", "🐵", "🐰", "🐻", "🐨", "🐧", "🐲",
    "🦄", "🐙", "🦉", "🐳", "🤖", "😎", "🤠", "🧙", "🦸", "👑", "🍀", "🎲",
]
AVATAR_DATA_RE = re.compile(r"^data:image/(jpeg|jpg|png|webp);base64,(.+)$", re.S)
AVATAR_FILE_RE = re.compile(r"^u\d+-[a-f0-9]{12}\.(jpg|png|webp)$")
AVATAR_URL_PREFIX = "/api/avatars/"
MAX_AVATAR_BYTES = 1024 * 1024


def _image_ext(raw: bytes) -> str | None:
    """根据文件头识别头像格式，不依赖第三方图像库。"""
    if raw[:3] == b"\xff\xd8\xff":
        return "jpg"
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    return None


class ApiError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


def create_app(db_path: str | None = None, static_dir: str | None = None) -> Flask:
    app = Flask(__name__, static_folder=None)
    app.json.ensure_ascii = False
    app.config["DB_PATH"] = db_path or db.default_db_path()
    app.config["STATIC_DIR"] = str(static_dir or (Path(__file__).resolve().parent.parent / "frontend" / "dist"))
    app.config["AVATAR_DIR"] = os.environ.get("FLIP7_AVATAR_DIR") or os.path.join(
        os.path.dirname(os.path.abspath(app.config["DB_PATH"])), "avatars"
    )
    db.init_db(app.config["DB_PATH"])
    game_lock = threading.RLock()
    auth_lock = threading.RLock()

    # ------------------------------------------------------------------ 基础工具
    def get_db():
        return db.connect(app.config["DB_PATH"])

    def req_json() -> dict:
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    def _validate_nickname(raw) -> str:
        nickname = str(raw if raw is not None else "").strip()
        if not (2 <= len(nickname) <= 12) or any(ch.isspace() or ord(ch) < 32 for ch in nickname):
            raise ApiError("昵称需为 2–12 个字符，且不能包含空格")
        return nickname

    def _player_avatar(user) -> str:
        value = (user.get("avatar") or "").strip() if isinstance(user, dict) else ""
        if value:
            return value
        return "human"

    def _avatar_dir() -> str:
        path = app.config["AVATAR_DIR"]
        os.makedirs(path, exist_ok=True)
        return path

    def _remove_uploaded_avatar(value) -> None:
        """删除被替换掉的上传头像文件（预设 emoji 与空头像忽略）。"""
        if not isinstance(value, str) or not value.startswith(AVATAR_URL_PREFIX):
            return
        filename = value[len(AVATAR_URL_PREFIX):]
        if not AVATAR_FILE_RE.match(filename):
            return
        try:
            os.remove(os.path.join(app.config["AVATAR_DIR"], filename))
        except OSError:
            pass

    def _user_json(row) -> dict:
        return {
            "id": row["id"],
            "nickname": row["nickname"],
            "avatar": row["avatar"] or "",
            "gender": row["gender"] or "",
            "beans": row["beans"],
            "wins": row["wins"],
            "games": row["games"],
            "claimed_today": row["last_claim_date"] == db.today_str(),
            "created_at": row["created_at"],
        }

    def _auth(required: bool = True):
        header = request.headers.get("Authorization", "")
        token = header[7:].strip() if header.lower().startswith("bearer ") else ""
        if not token:
            if required:
                raise ApiError("请先登录后再继续", 401)
            return None, None
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = ?", (token,)
            ).fetchone()
        finally:
            conn.close()
        if row is None:
            if required:
                raise ApiError("登录已失效，请重新登录", 401)
            return None, None
        return dict(row), token

    def _beans(conn, user_id: int) -> int:
        row = conn.execute("SELECT beans FROM users WHERE id = ?", (user_id,)).fetchone()
        return row["beans"] if row else 0

    def _viewer_index(players: list[dict], user_id: int):
        for i, p in enumerate(players):
            if not p.get("is_ai") and p.get("user_id") == user_id:
                return i
        return None

    # ------------------------------------------------------------------ 账户
    @app.post("/api/auth/login")
    def login():
        data = req_json()
        nickname = _validate_nickname(data.get("nickname"))
        pin = str(data.get("pin", "")).strip()
        if not PIN_RE.match(pin):
            raise ApiError("口令需为 4 位数字")
        with auth_lock:
            conn = get_db()
            try:
                with conn:
                    row = conn.execute("SELECT * FROM users WHERE nickname = ? COLLATE NOCASE", (nickname,)).fetchone()
                    is_new = False
                    if row is None:
                        cur = conn.execute(
                            "INSERT INTO users(nickname, pin_hash, beans, last_claim_date, created_at) VALUES(?,?,?,?,?)",
                            (nickname, generate_password_hash(pin), 0, None, db.now_iso()),
                        )
                        uid = cur.lastrowid
                        is_new = True
                    else:
                        uid = row["id"]
                        if not check_password_hash(row["pin_hash"], pin):
                            raise ApiError("口令不正确，再想想？", 401)
                    today = db.today_str()
                    row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
                    claimed = False
                    if row["last_claim_date"] != today:
                        conn.execute(
                            "UPDATE users SET beans = beans + ?, last_claim_date = ? WHERE id = ?",
                            (DAILY_BEANS, today, uid),
                        )
                        claimed = True
                    token = secrets.token_urlsafe(32)
                    conn.execute(
                        "INSERT INTO sessions(token, user_id, created_at) VALUES(?,?,?)",
                        (token, uid, db.now_iso()),
                    )
                    row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
                return jsonify({
                    "token": token,
                    "user": _user_json(row),
                    "daily_claimed": claimed,
                    "daily_amount": DAILY_BEANS if claimed else 0,
                    "is_new": is_new,
                })
            finally:
                conn.close()

    @app.get("/api/auth/me")
    def auth_me():
        user, _ = _auth()
        conn = get_db()
        try:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
            if row is None:
                raise ApiError("账户不存在", 401)
            return jsonify({"user": _user_json(row)})
        finally:
            conn.close()

    @app.post("/api/auth/daily-claim")
    def daily_claim():
        user, _ = _auth()
        with auth_lock:
            conn = get_db()
            try:
                with conn:
                    row = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
                    if row is None:
                        raise ApiError("账户不存在", 401)
                    today = db.today_str()
                    claimed = False
                    if row["last_claim_date"] != today:
                        conn.execute(
                            "UPDATE users SET beans = beans + ?, last_claim_date = ? WHERE id = ?",
                            (DAILY_BEANS, today, user["id"]),
                        )
                        claimed = True
                    row = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
                return jsonify({"user": _user_json(row), "claimed": claimed,
                                "amount": DAILY_BEANS if claimed else 0})
            finally:
                conn.close()

    @app.post("/api/auth/logout")
    def logout():
        header = request.headers.get("Authorization", "")
        token = header[7:].strip() if header.lower().startswith("bearer ") else ""
        if token:
            conn = get_db()
            try:
                with conn:
                    conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            finally:
                conn.close()
        return jsonify({"ok": True})

    # ------------------------------------------------------------------ 个人中心
    def _rank_for(conn, row) -> int:
        higher = conn.execute(
            "SELECT COUNT(*) AS c FROM users WHERE beans > ? OR (beans = ? AND (wins > ? OR (wins = ? AND created_at < ?)))",
            (row["beans"], row["beans"], row["wins"], row["wins"], row["created_at"]),
        ).fetchone()["c"]
        return higher + 1

    @app.get("/api/profile")
    def get_profile():
        user, _ = _auth()
        conn = get_db()
        try:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
            if row is None:
                raise ApiError("账户不存在", 401)
            total_players = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
            return jsonify({
                "user": _user_json(row),
                "stats": {
                    "rank": _rank_for(conn, row),
                    "total_players": total_players,
                    "win_rate": round(row["wins"] / row["games"] * 100, 1) if row["games"] else 0,
                },
                "avatar_presets": AVATAR_PRESETS,
                "genders": list(GENDERS),
            })
        finally:
            conn.close()

    @app.patch("/api/profile")
    def update_profile():
        user, _ = _auth()
        data = req_json()
        allowed_keys = {"nickname", "gender", "avatar"}
        if not any(k in data for k in allowed_keys):
            raise ApiError("没有需要更新的资料")
        with auth_lock:
            conn = get_db()
            try:
                with conn:
                    row = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
                    if row is None:
                        raise ApiError("账户不存在", 401)
                    updates: dict = {}
                    if "nickname" in data:
                        nickname = _validate_nickname(data.get("nickname"))
                        if nickname != row["nickname"]:
                            dup = conn.execute(
                                "SELECT id FROM users WHERE nickname = ? COLLATE NOCASE AND id != ?",
                                (nickname, row["id"]),
                            ).fetchone()
                            if dup is not None:
                                raise ApiError("这个昵称已经被占用啦，换一个试试", 409)
                            updates["nickname"] = nickname
                    if "gender" in data:
                        gender = data.get("gender")
                        if not isinstance(gender, str) or gender not in GENDERS:
                            raise ApiError("性别选项不合法")
                        if gender != (row["gender"] or ""):
                            updates["gender"] = gender
                    new_avatar = None
                    if "avatar" in data:
                        avatar = data.get("avatar")
                        if not isinstance(avatar, str) or (avatar != "" and avatar not in AVATAR_PRESETS):
                            raise ApiError("头像只能从预设列表中选择，或上传自己的图片")
                        if avatar != (row["avatar"] or ""):
                            updates["avatar"] = avatar
                            new_avatar = avatar
                    old_avatar = row["avatar"] or ""
                    if updates:
                        cols = ", ".join(f"{k} = ?" for k in updates)
                        conn.execute(
                            f"UPDATE users SET {cols} WHERE id = ?",
                            [*updates.values(), row["id"]],
                        )
                    updated = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
                if new_avatar is not None and old_avatar and old_avatar != new_avatar:
                    _remove_uploaded_avatar(old_avatar)
                return jsonify({"user": _user_json(updated)})
            finally:
                conn.close()

    @app.post("/api/profile/avatar")
    def upload_profile_avatar():
        user, _ = _auth()
        data = req_json()
        raw_uri = data.get("image")
        if not isinstance(raw_uri, str):
            raise ApiError("请选择一张图片")
        match = AVATAR_DATA_RE.match(raw_uri.strip())
        if not match:
            raise ApiError("请选择 JPG、PNG 或 WebP 格式的图片")
        encoded = match.group(2)
        if len(encoded) > int(MAX_AVATAR_BYTES * 1.4):
            raise ApiError("头像图片太大，请换一张小一点的图片")
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError):
            raise ApiError("图片数据无法识别，请重新选择")
        if not raw:
            raise ApiError("图片内容为空，请重新选择")
        if len(raw) > MAX_AVATAR_BYTES:
            raise ApiError("头像图片太大（上限 1MB），请换一张小一点的图片")
        ext = _image_ext(raw)
        if ext is None:
            raise ApiError("图片文件格式不受支持，请选择 JPG、PNG 或 WebP")
        with auth_lock:
            conn = get_db()
            try:
                row = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
                if row is None:
                    raise ApiError("账户不存在", 401)
                old_avatar = row["avatar"] or ""
                filename = f"u{row['id']}-{secrets.token_hex(6)}.{ext}"
                target = os.path.join(_avatar_dir(), filename)
                with open(target, "wb") as fh:
                    fh.write(raw)
                url = f"{AVATAR_URL_PREFIX}{filename}"
                try:
                    with conn:
                        conn.execute("UPDATE users SET avatar = ? WHERE id = ?", (url, row["id"]))
                except Exception:
                    try:
                        os.remove(target)
                    except OSError:
                        pass
                    raise
                updated = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
                if old_avatar and old_avatar != url:
                    _remove_uploaded_avatar(old_avatar)
                return jsonify({"user": _user_json(updated)})
            finally:
                conn.close()

    @app.get("/api/avatars/<path:filename>")
    def serve_avatar(filename: str):
        if not AVATAR_FILE_RE.match(filename):
            raise ApiError("头像不存在", 404)
        avatar_dir = app.config["AVATAR_DIR"]
        if not os.path.isfile(os.path.join(avatar_dir, filename)):
            raise ApiError("头像不存在", 404)
        resp = send_from_directory(avatar_dir, filename, max_age=3600)
        resp.headers["Cache-Control"] = "public, max-age=3600"
        return resp

    @app.get("/api/leaderboard")
    def leaderboard():
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT id, nickname, avatar, beans, wins, games FROM users ORDER BY beans DESC, wins DESC, created_at ASC LIMIT 10"
            ).fetchall()
            leaders = [
                {"rank": i + 1, "id": r["id"], "nickname": r["nickname"], "avatar": r["avatar"] or "",
                 "beans": r["beans"], "wins": r["wins"], "games": r["games"]}
                for i, r in enumerate(rows)
            ]
            return jsonify({"leaders": leaders})
        finally:
            conn.close()

    # ------------------------------------------------------------------ 对局公共
    def _waiting_response(conn, game_id: str, ws: dict, user: dict) -> dict:
        idx = _viewer_index(ws["players"], user["id"])
        if idx is None:
            raise ApiError("你不在这个房间里", 403)
        state = copy.deepcopy(ws)
        state["viewer_idx"] = idx
        state["awaiting"] = {"type": "waiting"}
        state["can_auto"] = False
        state.setdefault("events", [])
        state.setdefault("event_seq", 0)
        host = next((p for p in state["players"] if p.get("user_id") == state.get("host_user_id")), None)
        state["host_name"] = host["name"] if host else ""
        viewer = {"player_idx": idx, "is_host": ws["host_user_id"] == user["id"],
                  "beans": _beans(conn, user["id"])}
        return {"game_id": game_id, "state": state, "viewer": viewer}

    def _engine_response(conn, game_id: str, engine: Flip7Game, host_user_id, user: dict) -> dict:
        idx = _viewer_index(engine.s["players"], user["id"])
        if idx is None:
            raise ApiError("你不在这个牌局中", 403)
        state = engine.public_state(viewer_idx=idx)
        viewer = {"player_idx": idx, "is_host": host_user_id == user["id"], "beans": _beans(conn, user["id"])}
        return {"game_id": game_id, "state": state, "viewer": viewer}

    def _finish_game(conn, engine: Flip7Game) -> None:
        s = engine.s
        if s["phase"] != "game_over" or s.get("settled"):
            return
        settle = s["settlement"]
        share = settle["prize_per_winner"]
        awarded = []
        for w in settle["winners"]:
            if not w["is_ai"] and w.get("user_id") and share > 0:
                conn.execute("UPDATE users SET beans = beans + ?, wins = wins + 1 WHERE id = ?", (share, w["user_id"]))
                awarded.append({"player_idx": w["player_idx"], "user_id": w["user_id"],
                                "name": w["name"], "amount": share})
        for p in s["players"]:
            if not p["is_ai"] and p.get("user_id"):
                conn.execute("UPDATE users SET games = games + 1 WHERE id = ?", (p["user_id"],))
        settle["awarded"] = awarded
        settle["settled"] = True
        s["settled"] = True

    def _persist_engine(conn, game_id: str, engine: Flip7Game) -> None:
        status = "finished" if engine.s["phase"] == "game_over" else "playing"
        conn.execute(
            "UPDATE games SET state_json = ?, status = ?, updated_at = ? WHERE id = ?",
            (json.dumps(engine.to_dict(), ensure_ascii=False), status, db.now_iso(), game_id),
        )

    def _mutate_engine(game_id: str, user: dict, action_fn, include_advanced: bool = False):
        with game_lock:
            conn = get_db()
            try:
                row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
                if row is None:
                    raise ApiError("牌局不存在", 404)
                if row["status"] == "waiting":
                    raise ApiError("牌局尚未开始", 409)
                engine = Flip7Game.from_dict(json.loads(row["state_json"]))
                idx = _viewer_index(engine.s["players"], user["id"])
                if idx is None:
                    raise ApiError("你不在这个牌局中", 403)
                try:
                    result = action_fn(engine, idx)
                except GameError as exc:
                    raise ApiError(str(exc), 409)
                with conn:
                    _finish_game(conn, engine)
                    _persist_engine(conn, game_id, engine)
                resp = _engine_response(conn, game_id, engine, row["host_user_id"], user)
                if include_advanced:
                    resp["advanced"] = bool(result)
                return jsonify(resp)
            finally:
                conn.close()

    def _load_row_for_read(game_id: str, user: dict):
        conn = get_db()
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        if row is None:
            conn.close()
            raise ApiError("牌局不存在", 404)
        return conn, row

    # ------------------------------------------------------------------ 对局接口
    @app.post("/api/games/ai")
    def create_ai_game():
        user, _ = _auth()
        data = req_json()
        raw = data.get("ai_count", 1)
        if isinstance(raw, bool):
            raise ApiError("AI 人数不合法")
        try:
            ai_count = int(raw)
        except (TypeError, ValueError):
            raise ApiError("AI 人数不合法")
        if not (1 <= ai_count <= 3):
            raise ApiError("AI 人数需在 1 到 3 之间")
        players = [{"id": "p0", "name": user["nickname"], "is_ai": False, "user_id": user["id"],
                    "avatar": _player_avatar(user)}]
        for i in range(ai_count):
            prof = AI_PROFILES[i]
            players.append({"id": f"p{i + 1}", "name": prof["name"], "is_ai": True,
                            "user_id": None, "avatar": prof["avatar"]})
        game_id = uuid.uuid4().hex[:12]
        engine = Flip7Game(players, mode="ai", rng=random.Random(), extras={"ai_count": ai_count})
        conn = get_db()
        try:
            with conn:
                conn.execute(
                    "INSERT INTO games(id, mode, join_code, host_user_id, state_json, status, created_at, updated_at) "
                    "VALUES(?,?,?,?,?,?,?,?)",
                    (game_id, "ai", None, user["id"], json.dumps(engine.to_dict(), ensure_ascii=False),
                     "playing", db.now_iso(), db.now_iso()),
                )
            return jsonify(_engine_response(conn, game_id, engine, user["id"], user)), 201
        finally:
            conn.close()

    @app.get("/api/games/<game_id>")
    def get_game(game_id: str):
        user, _ = _auth()
        conn, row = _load_row_for_read(game_id, user)
        try:
            if row["status"] == "waiting":
                ws = json.loads(row["state_json"])
                return jsonify(_waiting_response(conn, game_id, ws, user))
            engine = Flip7Game.from_dict(json.loads(row["state_json"]))
            return jsonify(_engine_response(conn, game_id, engine, row["host_user_id"], user))
        finally:
            conn.close()

    @app.post("/api/games/<game_id>/hit")
    def game_hit(game_id: str):
        user, _ = _auth()
        return _mutate_engine(game_id, user, lambda engine, idx: engine.human_hit(idx))

    @app.post("/api/games/<game_id>/stay")
    def game_stay(game_id: str):
        user, _ = _auth()
        return _mutate_engine(game_id, user, lambda engine, idx: engine.human_stay(idx))

    @app.post("/api/games/<game_id>/target")
    def game_target(game_id: str):
        user, _ = _auth()
        data = req_json()
        raw = data.get("target_idx")
        if isinstance(raw, bool) or not isinstance(raw, int):
            raise ApiError("目标玩家不合法")
        return _mutate_engine(game_id, user, lambda engine, idx: engine.choose_target(idx, raw))

    @app.post("/api/games/<game_id>/advance")
    def game_advance(game_id: str):
        user, _ = _auth()
        return _mutate_engine(game_id, user, lambda engine, idx: engine.step(), include_advanced=True)

    @app.post("/api/games/<game_id>/next-round")
    def game_next_round(game_id: str):
        user, _ = _auth()
        return _mutate_engine(game_id, user, lambda engine, idx: engine.next_round())

    # ------------------------------------------------------------------ 在线房间
    def _new_join_code(conn) -> str:
        for _ in range(50):
            code = "".join(secrets.choice(JOIN_ALPHABET) for _ in range(6))
            if conn.execute("SELECT 1 FROM games WHERE join_code = ?", (code,)).fetchone() is None:
                return code
        raise ApiError("房间码生成失败，请重试", 500)

    @app.post("/api/rooms")
    def create_room():
        user, _ = _auth()
        data = req_json()
        raw = data.get("max_players", 4)
        if isinstance(raw, bool):
            raise ApiError("房间人数不合法")
        try:
            max_players = int(raw)
        except (TypeError, ValueError):
            raise ApiError("房间人数不合法")
        if not (2 <= max_players <= 4):
            raise ApiError("房间人数需在 2 到 4 人之间")
        with game_lock:
            conn = get_db()
            try:
                with conn:
                    code = _new_join_code(conn)
                    game_id = uuid.uuid4().hex[:12]
                    ws = {
                        "phase": "waiting", "mode": "online", "join_code": code,
                        "host_user_id": user["id"], "max_players": max_players, "round_no": 0,
                        "players": [{"id": "p0", "seat": 0, "name": user["nickname"], "is_ai": False,
                                     "user_id": user["id"], "avatar": _player_avatar(user)}],
                        "created_at": db.now_iso(),
                    }
                    conn.execute(
                        "INSERT INTO games(id, mode, join_code, host_user_id, state_json, status, created_at, updated_at) "
                        "VALUES(?,?,?,?,?,?,?,?)",
                        (game_id, "online", code, user["id"], json.dumps(ws, ensure_ascii=False),
                         "waiting", db.now_iso(), db.now_iso()),
                    )
                return jsonify(_waiting_response(conn, game_id, ws, user)), 201
            finally:
                conn.close()

    @app.post("/api/rooms/join")
    def join_room():
        user, _ = _auth()
        data = req_json()
        code = str(data.get("code", "")).strip().upper()
        if not code:
            raise ApiError("请输入房间码")
        with game_lock:
            conn = get_db()
            try:
                with conn:
                    row = conn.execute("SELECT * FROM games WHERE join_code = ? AND status = 'waiting'", (code,)).fetchone()
                    if row is None:
                        raise ApiError("房间不存在，或牌局已经开始", 404)
                    ws = json.loads(row["state_json"])
                    existing = _viewer_index(ws["players"], user["id"])
                    changed = False
                    if existing is None:
                        if len(ws["players"]) >= ws["max_players"]:
                            raise ApiError("房间已坐满啦", 409)
                        seat = len(ws["players"])
                        ws["players"].append({"id": f"p{seat}", "seat": seat, "name": user["nickname"],
                                              "is_ai": False, "user_id": user["id"], "avatar": _player_avatar(user)})
                        changed = True
                    else:
                        # 回到等待中的房间时同步最新昵称与头像
                        p = ws["players"][existing]
                        if p.get("name") != user["nickname"] or p.get("avatar") != _player_avatar(user):
                            p["name"] = user["nickname"]
                            p["avatar"] = _player_avatar(user)
                            changed = True
                    if changed:
                        conn.execute("UPDATE games SET state_json = ?, updated_at = ? WHERE id = ?",
                                     (json.dumps(ws, ensure_ascii=False), db.now_iso(), row["id"]))
                return jsonify(_waiting_response(conn, row["id"], ws, user))
            finally:
                conn.close()

    @app.post("/api/games/<game_id>/start")
    def start_room_game(game_id: str):
        user, _ = _auth()
        with game_lock:
            conn = get_db()
            try:
                row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
                if row is None:
                    raise ApiError("房间不存在", 404)
                if row["status"] != "waiting":
                    raise ApiError("牌局已经开始", 409)
                ws = json.loads(row["state_json"])
                if ws["host_user_id"] != user["id"]:
                    raise ApiError("只有房主可以开始游戏", 403)
                if len(ws["players"]) < 2:
                    raise ApiError("至少需要 2 名玩家才能开局", 409)
                engine = Flip7Game(
                    ws["players"], mode="online", rng=random.Random(),
                    extras={"join_code": ws["join_code"], "max_players": ws["max_players"], "ai_count": 0},
                )
                with conn:
                    conn.execute("UPDATE games SET state_json = ?, status = 'playing', updated_at = ? WHERE id = ?",
                                 (json.dumps(engine.to_dict(), ensure_ascii=False), db.now_iso(), game_id))
                return jsonify(_engine_response(conn, game_id, engine, row["host_user_id"], user))
            finally:
                conn.close()

    # ------------------------------------------------------------------ 健康检查与 SPA 托管
    @app.get("/api/health")
    def health():
        return jsonify({"ok": True, "service": "flip-seven", "deck": 94})

    @app.after_request
    def no_cache_api(response):
        if request.path.startswith("/api/") and not request.path.startswith(AVATAR_URL_PREFIX):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(ApiError)
    def handle_api_error(exc: ApiError):
        return jsonify({"error": exc.message}), exc.status

    @app.errorhandler(HTTPException)
    def handle_http_error(exc: HTTPException):
        if request.path.startswith("/api/"):
            messages = {404: "接口不存在", 405: "请求方法不允许"}
            return jsonify({"error": messages.get(exc.code, exc.description or "请求错误")}), exc.code or 500
        return exc

    @app.errorhandler(Exception)
    def handle_unexpected(exc: Exception):
        app.logger.exception("Unhandled error on %s", request.path)
        if request.path.startswith("/api/"):
            return jsonify({"error": "服务器开小差了，请稍后再试"}), 500
        return "Internal Server Error", 500

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def serve_frontend(path: str):
        if path.startswith("api/"):
            return jsonify({"error": "接口不存在"}), 404
        static_root = Path(app.config["STATIC_DIR"])
        if path:
            candidate = (static_root / path).resolve()
            try:
                candidate.relative_to(static_root.resolve())
            except ValueError:
                return jsonify({"error": "Not found"}), 404
            if candidate.is_file():
                return send_from_directory(str(static_root), path)
        index_file = static_root / "index.html"
        if index_file.is_file():
            response = send_from_directory(str(static_root), "index.html")
            response.headers["Cache-Control"] = "no-cache"
            return response
        return (
            "<!doctype html><meta charset='utf-8'><title>Flip Seven</title>"
            "<body style='font-family:sans-serif;padding:40px;background:#0b1026;color:#fff6e4'>"
            "<h1>Flip Seven 后端已启动</h1><p>前端尚未构建：请在 frontend 目录运行 "
            "<code>npm install &amp;&amp; npm run build</code>，或使用 <code>npm run dev</code> 开发模式。</p></body>",
            200,
            {"Content-Type": "text/html; charset=utf-8"},
        )

    return app


app = create_app()

if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLIP7_DEBUG") == "1"
    app.run(host=host, port=port, debug=debug, threaded=True)
