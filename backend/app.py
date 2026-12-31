"""Flask API：账户与每日豆子、AI 对局、在线房间、静态前端托管。"""

from __future__ import annotations

import base64
import binascii
import copy
from datetime import datetime, timedelta
import json
import os
import random
import re
import secrets
import sqlite3
import threading
import time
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
    {"name": "狐狸老师", "avatar": "🦊", "character": "fox"},
    {"name": "猫头鹰博士", "avatar": "🦉", "character": "owl"},
    {"name": "铁皮机器人", "avatar": "🤖", "character": "robot"},
]
AI_DIFFICULTIES = [
    {"id": "beginner", "name": "入门级", "icon": "🌱", "desc": "保守易紧张，新手也能轻松取胜"},
    {"id": "skilled", "name": "熟练级", "icon": "🎯", "desc": "会根据爆牌概率判断进退"},
    {"id": "master", "name": "大师级", "icon": "👑", "desc": "精算风险与分数，招式老练"},
]
AI_DIFFICULTY_IDS = {d["id"] for d in AI_DIFFICULTIES}
DEFAULT_AI_DIFFICULTY = "skilled"
# 连续托管操作上限：超过该次数后本局不再发放任何奖励
AUTO_STREAK_LIMIT = 3
# 角色图鉴：所有角色不分星级、机会均等（雀魂式）；免费常驻随注册赠送，其余通过钻石祈愿抽取
# skin_name 为满 5 星好感度解锁的专属皮肤名称
CHARACTERS = [
    {"id": "cat", "name": "猫咪侍者", "title": "免费常驻", "free": True, "up": False, "color": "#ffb86c", "skin_name": "星夜管家礼服"},
    {"id": "fox", "name": "狐狸老师", "title": "免费常驻", "free": True, "up": False, "color": "#ff8a4c", "skin_name": "绯樱祭典和服"},
    {"id": "owl", "name": "猫头鹰博士", "title": "免费常驻", "free": True, "up": False, "color": "#8ab6ff", "skin_name": "星象学院长袍"},
    {"id": "robot", "name": "铁皮机器人", "title": "免费常驻", "free": True, "up": False, "color": "#9fe3e8", "skin_name": "镀金典藏机身"},
    {"id": "bunny", "name": "月兔发牌官", "title": "常驻", "free": False, "up": False, "color": "#ffd9ec", "skin_name": "月光圆舞礼裙"},
    {"id": "panda", "name": "熊猫拳师", "title": "常驻", "free": False, "up": False, "color": "#e9f2ff", "skin_name": "锦绣武道战袍"},
    {"id": "dragon", "name": "赤龙炼金师", "title": "常驻", "free": False, "up": False, "color": "#ff6b6b", "skin_name": "赤金龙鳞长袍"},
    {"id": "knight", "name": "银月骑士", "title": "常驻", "free": False, "up": False, "color": "#b7d7ff", "skin_name": "月辉圣骑士铠"},
    {"id": "mage", "name": "星辉魔女", "title": "常驻", "free": False, "up": False, "color": "#c3a0ff", "skin_name": "银河占星长裙"},
    {"id": "sakura", "name": "樱狐·绯月", "title": "限定 UP", "free": False, "up": True, "color": "#ff9ec4", "skin_name": "绯月花嫁振袖"},
    {"id": "frost", "name": "冰晶公主·雪音", "title": "限定 UP", "free": False, "up": True, "color": "#9de9ff", "skin_name": "极光冰雪礼冠"},
    {"id": "joker", "name": "诡牌小丑·杰克", "title": "限定 UP", "free": False, "up": True, "color": "#ffd166", "skin_name": "黄金王牌礼装"},
]
CHARACTER_MAP = {c["id"]: c for c in CHARACTERS}
FREE_CHARACTERS = tuple(c["id"] for c in CHARACTERS if c["free"])
UP_CHARACTERS = [c["id"] for c in CHARACTERS if c["up"]]
WISH_POOL = [c["id"] for c in CHARACTERS if not c["free"]]

# 礼物：蓝色品阶每抽保底 1 个，紫色品阶十连保底 1 个；用于提升角色好感度
GIFTS = [
    {"id": "blue_macaron", "tier": "blue", "name": "星辉马卡龙", "icon": "🍬", "affinity": 25, "color": "#6fb6ff"},
    {"id": "blue_tea", "tier": "blue", "name": "午后红茶", "icon": "🍵", "affinity": 25, "color": "#6fb6ff"},
    {"id": "blue_ticket", "tier": "blue", "name": "游园票根", "icon": "🎟️", "affinity": 25, "color": "#6fb6ff"},
    {"id": "blue_charm", "tier": "blue", "name": "祈愿护符", "icon": "🔮", "affinity": 25, "color": "#6fb6ff"},
    {"id": "purple_cake", "tier": "purple", "name": "绯月蛋糕", "icon": "🎂", "affinity": 100, "color": "#c08bff"},
    {"id": "purple_bouquet", "tier": "purple", "name": "月光花束", "icon": "💐", "affinity": 100, "color": "#c08bff"},
    {"id": "purple_crystal", "tier": "purple", "name": "紫晶胸针", "icon": "💎", "affinity": 100, "color": "#c08bff"},
]
GIFT_MAP = {g["id"]: g for g in GIFTS}
BLUE_GIFTS = [g["id"] for g in GIFTS if g["tier"] == "blue"]
PURPLE_GIFTS = [g["id"] for g in GIFTS if g["tier"] == "purple"]

# 紫阶外观道具：与紫阶礼物同属紫色品阶，十连必出其一；默认样式无需抽取即可使用
COSMETIC_CATEGORIES = [
    {"id": "music", "name": "背景音乐", "default": "default", "default_name": "经典牌桌配乐", "icon": "🎵"},
    {"id": "card", "name": "牌面样式", "default": "default", "default_name": "经典牌面", "icon": "🃏"},
    {"id": "table", "name": "牌桌背景", "default": "default", "default_name": "经典牌桌", "icon": "🖼️"},
    {"id": "bubble", "name": "聊天气泡", "default": "default", "default_name": "经典气泡", "icon": "💬"},
]
COSMETIC_CATEGORY_MAP = {c["id"]: c for c in COSMETIC_CATEGORIES}
COSMETIC_ITEMS = [
    # 背景音乐
    {"id": "music_starlight", "category": "music", "name": "星夜圆舞曲", "icon": "🌙", "desc": "温柔的三拍子星光旋律"},
    {"id": "music_sakura", "category": "music", "name": "樱花小町", "icon": "🌸", "desc": "和风五声音阶，落樱纷纷"},
    {"id": "music_cyber", "category": "music", "name": "霓虹电波", "icon": "⚡", "desc": "合成器脉冲，夜色霓虹"},
    {"id": "music_castle", "category": "music", "name": "古堡夜宴", "icon": "🕯️", "desc": "低沉管风琴与神秘钟摆"},
    {"id": "music_ocean", "category": "music", "name": "深海回响", "icon": "🌊", "desc": "空灵舒缓的潮汐泛音"},
    {"id": "music_carnival", "category": "music", "name": "糖果嘉年华", "icon": "🍭", "desc": "跳跃欢快的游园小调"},
    # 牌面样式
    {"id": "card_spider", "category": "card", "name": "蜘蛛纸牌", "icon": "🕷️", "desc": "墨绿绒布与蛛网暗纹"},
    {"id": "card_dark", "category": "card", "name": "暗夜哥特", "icon": "🌑", "desc": "黑金蕾丝与蝙蝠纹章"},
    {"id": "card_sakura", "category": "card", "name": "樱吹雪", "icon": "🌸", "desc": "粉白和纸与飘落花瓣"},
    {"id": "card_cyber", "category": "card", "name": "霓虹电路", "icon": "⚡", "desc": "赛博蓝紫与发光线路"},
    {"id": "card_luxury", "category": "card", "name": "鎏金典藏", "icon": "👑", "desc": "象牙白金与王冠浮雕"},
    # 牌桌背景
    {"id": "table_sakura", "category": "table", "name": "浪漫樱花", "icon": "🌸", "desc": "落樱纷飞，绯色庭院的温柔牌局"},
    {"id": "table_jungle", "category": "table", "name": "原始丛林", "icon": "🌿", "desc": "藤蔓萤火交织的远古密林"},
    {"id": "table_beasts", "category": "table", "name": "四神兽", "icon": "🐉", "desc": "青龙白虎朱雀玄武，四方神兽镇守牌桌"},
    {"id": "table_ocean", "category": "table", "name": "深海秘境", "icon": "🌊", "desc": "珊瑚微光与上升气泡的海底宫殿"},
    {"id": "table_cyber", "category": "table", "name": "霓虹幻境", "icon": "⚡", "desc": "赛博霓虹与全息电路铺就的牌桌"},
    {"id": "table_starry", "category": "table", "name": "星穹神殿", "icon": "✨", "desc": "星河流转、符文法阵托起的圣殿"},
    # 聊天气泡
    {"id": "bubble_line_dog", "category": "bubble", "name": "线条小狗", "icon": "🐶", "desc": "手绘黑白线条与小狗耳朵"},
    {"id": "bubble_cat", "category": "bubble", "name": "软萌猫猫", "icon": "🐱", "desc": "奶油猫耳与胡须小气泡"},
    {"id": "bubble_vampire", "category": "bubble", "name": "暗夜吸血鬼", "icon": "🧛", "desc": "猩红披风与尖牙暗纹"},
    {"id": "bubble_bat", "category": "bubble", "name": "蝙蝠伯爵", "icon": "🦇", "desc": "紫黑哥特与蝙蝠剪影"},
    {"id": "bubble_ghost", "category": "bubble", "name": "幽灵夜话", "icon": "👻", "desc": "半透明幽蓝与幽灵尾巴"},
    {"id": "bubble_star", "category": "bubble", "name": "星愿信笺", "icon": "✨", "desc": "星尘渐变与流光描边"},
]
COSMETIC_MAP = {c["id"]: c for c in COSMETIC_ITEMS}
EQUIP_COLUMNS = {c["id"]: f"equipped_{c['id']}" for c in COSMETIC_CATEGORIES}

# 爆牌概率计算器道具：1/2/3/7 天为蓝色，30 天为紫色；祈愿产出，背包点击使用后生效
CALCULATOR_ITEMS = [
    {"id": "calc_1d", "name": "概率计算器 · 1 天", "days": 1, "tier": "blue", "icon": "📐", "desc": "1 天内对局显示下一张爆牌概率"},
    {"id": "calc_2d", "name": "概率计算器 · 2 天", "days": 2, "tier": "blue", "icon": "📐", "desc": "2 天内对局显示下一张爆牌概率"},
    {"id": "calc_3d", "name": "概率计算器 · 3 天", "days": 3, "tier": "blue", "icon": "📐", "desc": "3 天内对局显示下一张爆牌概率"},
    {"id": "calc_7d", "name": "概率计算器 · 7 天", "days": 7, "tier": "blue", "icon": "📊", "desc": "7 天内对局显示下一张爆牌概率"},
    {"id": "calc_30d", "name": "概率计算器 · 30 天", "days": 30, "tier": "purple", "icon": "🧮", "desc": "30 天内对局显示下一张爆牌概率"},
]
CALCULATOR_MAP = {c["id"]: c for c in CALCULATOR_ITEMS}
BLUE_CALCULATORS = [c["id"] for c in CALCULATOR_ITEMS if c["tier"] == "blue"]
PURPLE_CALCULATORS = [c["id"] for c in CALCULATOR_ITEMS if c["tier"] == "purple"]
CALC_BLUE_CHANCE = 0.35

# 好感度 1~5 星阈值；2/3/4 星解锁姿势与语音，5 星解锁专属皮肤
AFFINITY_LEVELS = (0, 60, 160, 320, 560)
MAX_AFFINITY_LEVEL = len(AFFINITY_LEVELS)
POSES = [
    {"id": "idle", "name": "待机", "unlock_level": 1},
    {"id": "wave", "name": "挥手", "unlock_level": 2},
    {"id": "cheer", "name": "欢呼", "unlock_level": 3},
    {"id": "proud", "name": "得意", "unlock_level": 4},
]
POSE_MAP = {p["id"]: p for p in POSES}
EXCLUSIVE_SKIN = "exclusive"
EXCLUSIVE_SKIN_LABEL = "满好感度专属皮肤"

PIN_RE = re.compile(r"^\d{4}$")
JOIN_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
DAILY_BEANS = 200
BEAN_PER_OPPONENT = 100
PULL_COST = 160
UP_HARD_PITY = 70
BLUE_BONUS_CHANCE = 0.18
PURPLE_SINGLE_CHANCE = 0.06
DAILY_DIAMOND_TASKS = [
    {"key": "login", "label": "今日登录", "target": 1, "diamonds": 20, "column": "login_claimed"},
    {"key": "play1", "label": "完成 1 局", "target": 1, "diamonds": 20, "column": "play1_claimed"},
    {"key": "play2", "label": "完成 2 局", "target": 2, "diamonds": 20, "column": "play2_claimed"},
]
DAILY_DIAMOND_MAX = sum(t["diamonds"] for t in DAILY_DIAMOND_TASKS)
DUPLICATE_DIAMONDS = 80
DUPLICATE_COSMETIC_DIAMONDS = 40
MATCH_AFFINITY = 30
WIN_AFFINITY_BONUS = 20

# 排位：参考英雄联盟 9 大段位（黑铁→王者），黑铁~钻石各 IV~I 四个小段，大师以上按胜点排序
RANK_TIERS = [
    {"id": "iron", "name": "黑铁", "en": "IRON", "divisions": 4, "color": "#9b9aa8", "glow": "#5c5b68"},
    {"id": "bronze", "name": "青铜", "en": "BRONZE", "divisions": 4, "color": "#d69563", "glow": "#8c542d"},
    {"id": "silver", "name": "白银", "en": "SILVER", "divisions": 4, "color": "#d8e2f0", "glow": "#8293ac"},
    {"id": "gold", "name": "黄金", "en": "GOLD", "divisions": 4, "color": "#ffd447", "glow": "#c8891a"},
    {"id": "platinum", "name": "铂金", "en": "PLATINUM", "divisions": 4, "color": "#66f0d8", "glow": "#1fa39a"},
    {"id": "diamond", "name": "钻石", "en": "DIAMOND", "divisions": 4, "color": "#8fd0ff", "glow": "#2e7ad8"},
    {"id": "master", "name": "大师", "en": "MASTER", "divisions": 1, "color": "#c38aff", "glow": "#7a3fe4"},
    {"id": "grandmaster", "name": "宗师", "en": "GRANDMASTER", "divisions": 1, "color": "#ff7697", "glow": "#d32f58"},
    {"id": "challenger", "name": "王者", "en": "CHALLENGER", "divisions": 1, "color": "#ffe384", "glow": "#ff9d2e"},
]
RANK_DIVISIONS = ("IV", "III", "II", "I")
LP_PER_STEP = 100
RANK_WIN_LP = 25
RANK_STREAK_BONUS_STEP = 5  # 第2连胜+5，第3连胜+10，第4连胜+15，第5连胜及以上+20
RANK_STREAK_BONUS_MAX = 20
ONLINE_WINDOW_SEC = 180
MAX_SIGNATURE_LEN = 60
# 真人房（≥2 名真人）操作倒计时：超时由机器人接管本步及后续操作，直到用户回到牌桌
TURN_SECONDS = 15
TIMER_MIN_HUMANS = 2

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


def human_bean_deltas(scores: list[int]) -> list[int]:
    """纯真人局按名次与分数占比零和分配豆子（入参按分数从高到低排序）。

    * 2 人：±100
    * 3 人：第一名加分、第三名扣分（上限 200），第二名按占第一名的分数比例浮动
    * 4 人：一二名加分、三四名扣分，第一 ≈ 第四、第二 ≈ 第三，严格零和
    """
    n = len(scores)
    if n < 2:
        return [0] * n
    ordered = sorted(scores, reverse=True)
    top = max(ordered[0], 1)
    if len(set(ordered)) == 1:
        return [0] * n
    if n == 2:
        return [100, -100]
    if n == 3:
        s2, s3 = ordered[1], ordered[2]
        d2 = max(-100, min(100, round(100 * (2 * (s2 / top) - 1))))
        d3 = -min(200, max(0, round(200 * (1 - s3 / top))))
        d2 = min(d2, -d3 // 2)
        d1 = min(400, -(d2 + d3))
        return [d1, d2, d3]
    if n == 4:
        s2, s3, s4 = ordered[1], ordered[2], ordered[3]
        big = min(200, max(100, round(100 + 100 * (1 - s4 / top))))
        small = min(big - 20, max(10, round(10 + 50 * max(0, s2 - s3) / top)))
        return [big, small, -small, -big]
    return [0] * n


def create_app(db_path: str | None = None, static_dir: str | None = None) -> Flask:
    app = Flask(__name__, static_folder=None)
    app.json.ensure_ascii = False
    app.config["DB_PATH"] = db_path or db.default_db_path()
    app.config["STATIC_DIR"] = str(static_dir or (Path(__file__).resolve().parent.parent / "frontend" / "dist"))
    app.config["AVATAR_DIR"] = os.environ.get("FLIP7_AVATAR_DIR") or os.path.join(
        os.path.dirname(os.path.abspath(app.config["DB_PATH"])), "avatars"
    )
    db.init_db(app.config["DB_PATH"], FREE_CHARACTERS)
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

    def _player_character(user) -> str:
        cid = (user.get("character_id") or "cat") if isinstance(user, dict) else "cat"
        return cid if cid in CHARACTER_MAP else "cat"

    def _ensure_daily(conn, user_id: int) -> sqlite3.Row:
        conn.execute("INSERT OR IGNORE INTO user_daily(user_id, day) VALUES(?,?)", (user_id, db.today_str()))
        return conn.execute(
            "SELECT * FROM user_daily WHERE user_id = ? AND day = ?", (user_id, db.today_str())
        ).fetchone()

    def _owned_characters(conn, user_id: int) -> list[str]:
        return [r["character_id"] for r in conn.execute(
            "SELECT character_id FROM user_characters WHERE user_id = ? ORDER BY obtained_at, character_id", (user_id,)
        ).fetchall()]

    def _affinity_level(affinity: int) -> int:
        return sum(1 for th in AFFINITY_LEVELS if affinity >= th)

    def _gifts_payload(conn, user_id: int) -> list[dict]:
        rows = {r["gift_id"]: r["qty"] for r in conn.execute(
            "SELECT gift_id, qty FROM user_gifts WHERE user_id = ?", (user_id,)
        ).fetchall()}
        return [{**g, "qty": rows.get(g["id"], 0)} for g in GIFTS]

    def _add_gift(conn, user_id: int, gift_id: str, qty: int = 1) -> None:
        conn.execute(
            "INSERT INTO user_gifts(user_id, gift_id, qty) VALUES(?,?,?) "
            "ON CONFLICT(user_id, gift_id) DO UPDATE SET qty = qty + excluded.qty",
            (user_id, gift_id, qty),
        )

    def _owned_items(conn, user_id: int) -> list[str]:
        return [r["item_id"] for r in conn.execute(
            "SELECT item_id FROM user_items WHERE user_id = ? ORDER BY obtained_at, item_id", (user_id,)
        ).fetchall()]

    def _calc_active(row) -> bool:
        if row is None or not row["calc_expires_at"]:
            return False
        return str(row["calc_expires_at"]) > db.now_iso()

    def _equipped_payload(row) -> dict:
        out = {}
        for cat in COSMETIC_CATEGORIES:
            cid = cat["id"]
            val = row[EQUIP_COLUMNS[cid]] if row is not None else "default"
            meta = COSMETIC_MAP.get(val)
            out[cid] = val if meta and meta["category"] == cid else "default"
        return out

    def _bag_payload(conn, user_id: int) -> dict:
        row = conn.execute(
            "SELECT equipped_music, equipped_card, equipped_bubble, equipped_table, calc_expires_at FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        calc_rows = conn.execute(
            "SELECT id, item_id, obtained_at FROM user_calc_items WHERE user_id = ? AND used_at IS NULL ORDER BY id",
            (user_id,),
        ).fetchall()
        calc_items = [{**CALCULATOR_MAP[r["item_id"]], "stack_id": r["id"], "obtained_at": r["obtained_at"]}
                      for r in calc_rows if r["item_id"] in CALCULATOR_MAP]
        return {
            "categories": COSMETIC_CATEGORIES,
            "items": COSMETIC_ITEMS,
            "owned_items": _owned_items(conn, user_id),
            "equipped": _equipped_payload(row),
            "calculators": CALCULATOR_ITEMS,
            "calc_items": calc_items,
            "calc_expires_at": row["calc_expires_at"] if row else None,
            "calc_active": _calc_active(row),
        }

    def _character_detail(conn, user_id: int, cid: str) -> dict:
        meta = CHARACTER_MAP[cid]
        row = conn.execute(
            "SELECT affinity, skin, pose FROM user_characters WHERE user_id = ? AND character_id = ?",
            (user_id, cid),
        ).fetchone()
        affinity = row["affinity"] if row else 0
        level = _affinity_level(affinity)
        next_th = AFFINITY_LEVELS[level] if level < MAX_AFFINITY_LEVEL else None
        return {
            "id": cid, "name": meta["name"], "title": meta["title"], "color": meta["color"],
            "affinity": affinity, "level": level, "max_level": MAX_AFFINITY_LEVEL,
            "next_affinity": next_th,
            "skin": row["skin"] if row and row["skin"] == EXCLUSIVE_SKIN and level >= MAX_AFFINITY_LEVEL else "default",
            "skin_name": meta["skin_name"], "skin_label": EXCLUSIVE_SKIN_LABEL,
            "skin_unlocked": level >= MAX_AFFINITY_LEVEL,
            "pose": row["pose"] if row and row["pose"] in POSE_MAP
                    and POSE_MAP[row["pose"]]["unlock_level"] <= level else "idle",
            "unlocked_poses": [p for p in POSES if p["unlock_level"] <= level],
        }

    def _player_style(conn, user: dict) -> tuple[str, str, str]:
        """返回玩家在牌桌上的 (角色, 皮肤, 姿势)。"""
        cid = _player_character(user)
        uid = (user.get("id") or user.get("user_id")) if isinstance(user, dict) else None
        if uid is None:
            return cid, "default", "idle"
        row = conn.execute(
            "SELECT affinity, skin, pose FROM user_characters WHERE user_id = ? AND character_id = ?",
            (uid, cid),
        ).fetchone()
        if row is None:
            return cid, "default", "idle"
        level = _affinity_level(row["affinity"])
        skin = row["skin"] if row["skin"] == EXCLUSIVE_SKIN and level >= MAX_AFFINITY_LEVEL else "default"
        pose = row["pose"] if row["pose"] in POSE_MAP and POSE_MAP[row["pose"]]["unlock_level"] <= level else "idle"
        return cid, skin, pose

    def _style_fields(conn, user: dict) -> dict:
        cid, skin, pose = _player_style(conn, user)
        return {"character": cid, "character_skin": skin, "character_pose": pose}

    def _gacha_row(conn, user_id: int) -> dict:
        conn.execute("INSERT OR IGNORE INTO user_gacha(user_id) VALUES(?)", (user_id,))
        row = conn.execute("SELECT * FROM user_gacha WHERE user_id = ?", (user_id,)).fetchone()
        return dict(row)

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

    def _rank_info(points) -> dict:
        pts = max(0, int(points or 0))
        step = 0
        for tier in RANK_TIERS:
            for i in range(tier["divisions"]):
                if pts < (step + 1) * LP_PER_STEP or tier["id"] == "challenger":
                    division = RANK_DIVISIONS[i] if tier["divisions"] > 1 else None
                    lp = pts - step * LP_PER_STEP
                    label = f'{tier["name"]} {division}' if division else tier["name"]
                    return {
                        "tier": tier["id"], "tier_name": tier["name"], "tier_en": tier["en"],
                        "division": division, "label": label, "lp": lp, "points": pts,
                        "next_points": None if tier["id"] == "challenger" else (step + 1) * LP_PER_STEP,
                        "color": tier["color"], "glow": tier["glow"],
                    }
                step += 1
        raise RuntimeError("段位配置异常")

    def _online_user_ids(conn) -> set[int]:
        """有有效会话且最近 3 分钟有心跳/活动的用户视为在线。"""
        ids = {r["user_id"] for r in conn.execute("SELECT DISTINCT user_id FROM sessions").fetchall()}
        if not ids:
            return set()
        now = datetime.now(db.CN_TZ)
        online = set()
        placeholders = ",".join("?" * len(ids))
        for row in conn.execute(
            f"SELECT id, last_seen FROM users WHERE id IN ({placeholders})", list(ids)
        ).fetchall():
            if not row["last_seen"]:
                continue
            try:
                seen = datetime.fromisoformat(row["last_seen"])
            except (TypeError, ValueError):
                continue
            if (now - seen).total_seconds() <= ONLINE_WINDOW_SEC:
                online.add(row["id"])
        return online

    def _friend_card(row, online_set: set[int], relation: str | None = None) -> dict:
        return {
            "id": row["id"],
            "nickname": row["nickname"],
            "avatar": row["avatar"] or "",
            "signature": row["signature"] or "",
            "online": row["id"] in online_set,
            "last_seen": row["last_seen"] or "",
            "rank": _rank_info(row["rank_points"]),
            "rank_points": row["rank_points"],
            "rank_streak": row["rank_streak"],
            "wins": row["wins"],
            "games": row["games"],
            "relation": relation,
        }

    def _user_json(row, conn=None) -> dict:
        owned = _owned_characters(conn, row["id"]) if conn is not None else list(FREE_CHARACTERS)
        return {
            "id": row["id"],
            "nickname": row["nickname"],
            "avatar": row["avatar"] or "",
            "gender": row["gender"] or "",
            "signature": row["signature"] or "",
            "beans": row["beans"],
            "diamonds": row["diamonds"],
            "character_id": row["character_id"] if row["character_id"] in CHARACTER_MAP else "cat",
            "owned_characters": owned,
            "owned_items": _owned_items(conn, row["id"]) if conn is not None else [],
            "equipped": _equipped_payload(row),
            "calc_expires_at": row["calc_expires_at"] if "calc_expires_at" in row.keys() else None,
            "calc_active": _calc_active(row),
            "wins": row["wins"],
            "games": row["games"],
            "rank": _rank_info(row["rank_points"]),
            "rank_points": row["rank_points"],
            "rank_streak": row["rank_streak"],
            "ranked_wins": row["ranked_wins"],
            "ranked_games": row["ranked_games"],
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
                    db.ensure_starter_characters(conn, uid, FREE_CHARACTERS)
                    daily = _ensure_daily(conn, uid)
                    diamond_claimed = False
                    if not daily["login_claimed"]:
                        conn.execute(
                            "UPDATE user_daily SET login_claimed = 1 WHERE user_id = ? AND day = ?",
                            (uid, today),
                        )
                        conn.execute("UPDATE users SET diamonds = diamonds + 20 WHERE id = ?", (uid,))
                        diamond_claimed = True
                    token = secrets.token_urlsafe(32)
                    conn.execute(
                        "INSERT INTO sessions(token, user_id, created_at) VALUES(?,?,?)",
                        (token, uid, db.now_iso()),
                    )
                    conn.execute("UPDATE users SET last_seen = ? WHERE id = ?", (db.now_iso(), uid))
                    row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
                return jsonify({
                    "token": token,
                    "user": _user_json(row, conn),
                    "daily_claimed": claimed,
                    "daily_amount": DAILY_BEANS if claimed else 0,
                    "diamond_claimed": diamond_claimed,
                    "diamond_amount": 20 if diamond_claimed else 0,
                    "is_new": is_new,
                })
            finally:
                conn.close()

    @app.post("/api/heartbeat")
    def heartbeat():
        user, _ = _auth()
        now = db.now_iso()
        # Windows 下 WAL 文件偶尔被防病毒/其他进程短暂占用，导致瞬时 readonly/locked；
        # 心跳只需更新在线时间，短重试即可避免偶发 500。
        for attempt in range(3):
            conn = get_db()
            try:
                with conn:
                    conn.execute("UPDATE users SET last_seen = ? WHERE id = ?", (now, user["id"]))
                return jsonify({"ok": True, "online": True, "last_seen": now})
            except sqlite3.OperationalError as exc:
                msg = str(exc).lower()
                if attempt == 2 or ("readonly" not in msg and "locked" not in msg and "busy" not in msg):
                    raise
                time.sleep(0.05 * (attempt + 1))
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
            return jsonify({"user": _user_json(row, conn)})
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
                return jsonify({"user": _user_json(row, conn), "claimed": claimed,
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
                "user": _user_json(row, conn),
                "bag": _bag_payload(conn, user["id"]),
                "stats": {
                    "rank": _rank_for(conn, row),
                    "total_players": total_players,
                    "win_rate": round(row["wins"] / row["games"] * 100, 1) if row["games"] else 0,
                },
                "avatar_presets": AVATAR_PRESETS,
                "genders": list(GENDERS),
                "characters": CHARACTERS,
                "daily_diamond_tasks": DAILY_DIAMOND_TASKS,
                "daily_diamond_max": DAILY_DIAMOND_MAX,
                "rank_tiers": RANK_TIERS,
                "rank_win_lp": RANK_WIN_LP,
                "rank_streak_bonus_step": RANK_STREAK_BONUS_STEP,
                "rank_streak_bonus_max": RANK_STREAK_BONUS_MAX,
                "max_signature_len": MAX_SIGNATURE_LEN,
            })
        finally:
            conn.close()

    @app.route("/api/profile", methods=["PATCH", "POST"])
    def update_profile():
        user, _ = _auth()
        data = req_json()
        allowed_keys = {"nickname", "gender", "avatar", "character_id", "signature"}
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
                    if "character_id" in data:
                        cid = data.get("character_id")
                        if not isinstance(cid, str) or cid not in CHARACTER_MAP:
                            raise ApiError("角色不存在")
                        owned = _owned_characters(conn, row["id"])
                        if cid not in owned:
                            raise ApiError("还没有解锁这个角色，去祈愿抽取吧", 403)
                        updates["character_id"] = cid
                    if "signature" in data:
                        raw_sig = data.get("signature")
                        if raw_sig is None:
                            raw_sig = ""
                        if not isinstance(raw_sig, str):
                            raise ApiError("个性签名格式不合法")
                        signature = raw_sig.strip()
                        if len(signature) > MAX_SIGNATURE_LEN:
                            raise ApiError(f"个性签名最多 {MAX_SIGNATURE_LEN} 个字")
                        if any(ord(ch) < 32 for ch in signature):
                            raise ApiError("个性签名不能包含控制字符")
                        updates["signature"] = signature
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
                return jsonify({"user": _user_json(updated, conn)})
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
                return jsonify({"user": _user_json(updated, conn)})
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
        board_type = (request.args.get("type") or "beans").strip().lower()
        if board_type not in ("beans", "rank"):
            raise ApiError("榜单类型不合法")
        order_by = (
            "rank_points DESC, ranked_wins DESC, wins DESC, created_at ASC"
            if board_type == "rank"
            else "beans DESC, wins DESC, created_at ASC"
        )
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT id, nickname, avatar, signature, beans, wins, games, "
                "rank_points, rank_streak, ranked_wins, ranked_games "
                f"FROM users ORDER BY {order_by} LIMIT 10"
            ).fetchall()
            leaders = [
                {"position": i + 1, "id": r["id"], "nickname": r["nickname"], "avatar": r["avatar"] or "",
                 "signature": r["signature"] or "", "beans": r["beans"], "wins": r["wins"], "games": r["games"],
                 "rank_points": r["rank_points"], "rank_streak": r["rank_streak"],
                 "ranked_wins": r["ranked_wins"], "ranked_games": r["ranked_games"],
                 "rank": _rank_info(r["rank_points"])}
                for i, r in enumerate(rows)
            ]
            return jsonify({"type": board_type, "leaders": leaders})
        finally:
            conn.close()

    # ------------------------------------------------------------------ 好友系统
    def _friend_ids(conn, user_id: int) -> set[int]:
        return {r["friend_id"] for r in conn.execute(
            "SELECT friend_id FROM friendships WHERE user_id = ?", (user_id,)
        ).fetchall()}

    def _relation(conn, me_id: int, other_id: int) -> str:
        if me_id == other_id:
            return "self"
        if conn.execute("SELECT 1 FROM friendships WHERE user_id = ? AND friend_id = ?",
                        (me_id, other_id)).fetchone():
            return "friend"
        if conn.execute("SELECT 1 FROM friend_requests WHERE from_user_id = ? AND to_user_id = ?",
                        (me_id, other_id)).fetchone():
            return "outgoing"
        if conn.execute("SELECT 1 FROM friend_requests WHERE from_user_id = ? AND to_user_id = ?",
                        (other_id, me_id)).fetchone():
            return "incoming"
        return "none"

    def _parse_user_id(raw) -> int:
        if isinstance(raw, bool):
            raise ApiError("用户 ID 不合法")
        try:
            uid = int(raw)
        except (TypeError, ValueError):
            raise ApiError("用户 ID 不合法")
        if uid <= 0:
            raise ApiError("用户 ID 不合法")
        return uid

    @app.get("/api/friends")
    def list_friends():
        user, _ = _auth()
        conn = get_db()
        try:
            online = _online_user_ids(conn)
            fids = _friend_ids(conn, user["id"])
            friends = []
            if fids:
                placeholders = ",".join("?" * len(fids))
                rows = conn.execute(
                    f"SELECT * FROM users WHERE id IN ({placeholders}) ORDER BY last_seen DESC, id", list(fids)
                ).fetchall()
                friends = [_friend_card(r, online, "friend") for r in rows]
            incoming_rows = conn.execute(
                "SELECT u.*, r.created_at AS requested_at FROM friend_requests r "
                "JOIN users u ON u.id = r.from_user_id WHERE r.to_user_id = ? ORDER BY r.created_at DESC",
                (user["id"],)
            ).fetchall()
            outgoing_rows = conn.execute(
                "SELECT u.*, r.created_at AS requested_at FROM friend_requests r "
                "JOIN users u ON u.id = r.to_user_id WHERE r.from_user_id = ? ORDER BY r.created_at DESC",
                (user["id"],)
            ).fetchall()
            incoming = [{**_friend_card(r, online, "incoming"), "requested_at": r["requested_at"]}
                        for r in incoming_rows]
            outgoing = [{**_friend_card(r, online, "outgoing"), "requested_at": r["requested_at"]}
                        for r in outgoing_rows]
            me = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
            return jsonify({
                "me": _friend_card(me, online, "self"),
                "friends": friends,
                "incoming": incoming,
                "outgoing": outgoing,
                "online_count": sum(1 for f in friends if f["online"]),
                "online_window_sec": ONLINE_WINDOW_SEC,
            })
        finally:
            conn.close()

    @app.post("/api/friends/search")
    def search_friends():
        user, _ = _auth()
        query = str(req_json().get("query", "")).strip()
        if not query:
            raise ApiError("请输入玩家 ID 或昵称")
        conn = get_db()
        try:
            online = _online_user_ids(conn)
            results = []
            if query.isdigit():
                row = conn.execute("SELECT * FROM users WHERE id = ?", (int(query),)).fetchone()
                if row is not None:
                    results.append(_friend_card(row, online, _relation(conn, user["id"], row["id"])))
            else:
                rows = conn.execute(
                    "SELECT * FROM users WHERE instr(lower(nickname), lower(?)) > 0 AND id != ? ORDER BY id LIMIT 8",
                    (query, user["id"]),
                ).fetchall()
                results = [_friend_card(r, online, _relation(conn, user["id"], r["id"])) for r in rows]
            return jsonify({"query": query, "results": results})
        finally:
            conn.close()

    @app.post("/api/friends/request")
    def send_friend_request():
        user, _ = _auth()
        target_id = _parse_user_id(req_json().get("user_id"))
        with auth_lock:
            conn = get_db()
            try:
                if target_id == user["id"]:
                    raise ApiError("不能添加自己为好友")
                target = conn.execute("SELECT id, nickname FROM users WHERE id = ?", (target_id,)).fetchone()
                if target is None:
                    raise ApiError("没有找到这个 ID 对应的玩家", 404)
                rel = _relation(conn, user["id"], target_id)
                if rel == "friend":
                    raise ApiError("你们已经是好友啦", 409)
                if rel == "outgoing":
                    raise ApiError("已经发送过好友申请，等对方确认吧", 409)
                if rel == "incoming":
                    raise ApiError("对方已经向你发送了好友申请，去「好友申请」里接受吧", 409)
                with conn:
                    conn.execute(
                        "INSERT INTO friend_requests(from_user_id, to_user_id, created_at) VALUES(?,?,?)",
                        (user["id"], target_id, db.now_iso()),
                    )
                return jsonify({"ok": True, "target": target["nickname"]})
            finally:
                conn.close()

    @app.post("/api/friends/accept")
    def accept_friend_request():
        user, _ = _auth()
        target_id = _parse_user_id(req_json().get("user_id"))
        with auth_lock:
            conn = get_db()
            try:
                req = conn.execute(
                    "SELECT 1 FROM friend_requests WHERE from_user_id = ? AND to_user_id = ?",
                    (target_id, user["id"]),
                ).fetchone()
                if req is None:
                    raise ApiError("没有找到来自该玩家的好友申请", 404)
                with conn:
                    now = db.now_iso()
                    conn.execute(
                        "INSERT OR IGNORE INTO friendships(user_id, friend_id, created_at) VALUES(?,?,?)",
                        (user["id"], target_id, now),
                    )
                    conn.execute(
                        "INSERT OR IGNORE INTO friendships(user_id, friend_id, created_at) VALUES(?,?,?)",
                        (target_id, user["id"], now),
                    )
                    conn.execute(
                        "DELETE FROM friend_requests "
                        "WHERE (from_user_id = ? AND to_user_id = ?) OR (from_user_id = ? AND to_user_id = ?)",
                        (target_id, user["id"], user["id"], target_id),
                    )
                row = conn.execute("SELECT * FROM users WHERE id = ?", (target_id,)).fetchone()
                return jsonify({"ok": True, "friend": _friend_card(row, _online_user_ids(conn), "friend")})
            finally:
                conn.close()

    @app.post("/api/friends/reject")
    def reject_friend_request():
        user, _ = _auth()
        target_id = _parse_user_id(req_json().get("user_id"))
        with auth_lock:
            conn = get_db()
            try:
                with conn:
                    conn.execute(
                        "DELETE FROM friend_requests WHERE from_user_id = ? AND to_user_id = ?",
                        (target_id, user["id"]),
                    )
                return jsonify({"ok": True})
            finally:
                conn.close()

    @app.post("/api/friends/cancel")
    def cancel_friend_request():
        user, _ = _auth()
        target_id = _parse_user_id(req_json().get("user_id"))
        with auth_lock:
            conn = get_db()
            try:
                with conn:
                    conn.execute(
                        "DELETE FROM friend_requests WHERE from_user_id = ? AND to_user_id = ?",
                        (user["id"], target_id),
                    )
                return jsonify({"ok": True})
            finally:
                conn.close()

    @app.post("/api/friends/remove")
    def remove_friend():
        user, _ = _auth()
        target_id = _parse_user_id(req_json().get("user_id"))
        with auth_lock:
            conn = get_db()
            try:
                with conn:
                    conn.execute("DELETE FROM friendships WHERE user_id = ? AND friend_id = ?",
                                 (user["id"], target_id))
                    conn.execute("DELETE FROM friendships WHERE user_id = ? AND friend_id = ?",
                                 (target_id, user["id"]))
                    conn.execute(
                        "DELETE FROM friend_requests "
                        "WHERE (from_user_id = ? AND to_user_id = ?) OR (from_user_id = ? AND to_user_id = ?)",
                        (target_id, user["id"], user["id"], target_id),
                    )
                return jsonify({"ok": True})
            finally:
                conn.close()

    # ------------------------------------------------------------------ 聊天：好友私聊与对局聊天
    MAX_CHAT_LEN = 120

    def _friend_key(a: int, b: int) -> str:
        return f"{min(a, b)}:{max(a, b)}"

    def _is_friend(conn, a: int, b: int) -> bool:
        return conn.execute(
            "SELECT 1 FROM friendships WHERE user_id = ? AND friend_id = ?", (a, b)
        ).fetchone() is not None

    def _chat_message_json(conn, row) -> dict:
        sender = conn.execute(
            "SELECT nickname, avatar, equipped_bubble FROM users WHERE id = ?", (row["sender_id"],)
        ).fetchone()
        return {
            "id": row["id"], "scope": row["scope"], "room_key": row["room_key"],
            "sender_id": row["sender_id"], "sender_name": sender["nickname"] if sender else "玩家",
            "sender_avatar": (sender["avatar"] or "") if sender else "",
            "sender_bubble": (sender["equipped_bubble"] or "default") if sender else "default",
            "text": row["text"], "created_at": row["created_at"],
        }

    def _chat_messages(conn, scope: str, room_key: str, after: int = 0, limit: int = 100) -> list[dict]:
        rows = conn.execute(
            "SELECT * FROM chat_messages WHERE scope = ? AND room_key = ? AND id > ? ORDER BY id ASC LIMIT ?",
            (scope, room_key, after, limit),
        ).fetchall()
        return [_chat_message_json(conn, r) for r in rows]

    def _mark_chat_read(conn, user_id: int, scope: str, room_key: str) -> None:
        row = conn.execute(
            "SELECT MAX(id) AS mid FROM chat_messages WHERE scope = ? AND room_key = ? AND sender_id != ?",
            (scope, room_key, user_id),
        ).fetchone()
        latest = row["mid"] if row and row["mid"] else 0
        conn.execute(
            "INSERT INTO chat_reads(user_id, scope, room_key, last_read_id) VALUES(?,?,?,?) "
            "ON CONFLICT(user_id, scope, room_key) DO UPDATE SET last_read_id = MAX(last_read_id, excluded.last_read_id)",
            (user_id, scope, room_key, latest),
        )

    def _unread_count(conn, user_id: int, scope: str, room_key: str) -> int:
        row = conn.execute(
            "SELECT last_read_id FROM chat_reads WHERE user_id = ? AND scope = ? AND room_key = ?",
            (user_id, scope, room_key),
        ).fetchone()
        after = row["last_read_id"] if row else 0
        return conn.execute(
            "SELECT COUNT(*) AS c FROM chat_messages WHERE scope = ? AND room_key = ? "
            "AND sender_id != ? AND id > ?",
            (scope, room_key, user_id, after),
        ).fetchone()["c"]

    def _game_user_ids(state_json: str) -> set[int]:
        try:
            st = json.loads(state_json)
        except (TypeError, ValueError):
            return set()
        return {p["user_id"] for p in st.get("players", []) if p.get("user_id")}

    @app.post("/api/chat/send")
    def chat_send():
        user, _ = _auth()
        data = req_json()
        scope = str(data.get("scope", ""))
        text = str(data.get("text", "")).strip()
        if scope not in ("friend", "game"):
            raise ApiError("聊天范围不合法", 400)
        if not text or len(text) > MAX_CHAT_LEN:
            raise ApiError(f"消息内容需在 1–{MAX_CHAT_LEN} 个字之间", 400)
        with auth_lock:
            conn = get_db()
            try:
                if scope == "friend":
                    target_id = _parse_user_id(data.get("target_id"))
                    if target_id == user["id"]:
                        raise ApiError("不能给自己发消息", 400)
                    if not _is_friend(conn, user["id"], target_id):
                        raise ApiError("只能和好友私聊", 403)
                    room_key = _friend_key(user["id"], target_id)
                else:
                    game_id = str(data.get("game_id", "")).strip()
                    row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
                    if row is None:
                        raise ApiError("牌局不存在", 404)
                    if row["status"] == "dissolved":
                        raise ApiError("房间已被解散", 410)
                    if user["id"] not in _game_user_ids(row["state_json"]):
                        raise ApiError("你不在这个牌局中", 403)
                    room_key = game_id
                now = db.now_iso()
                with conn:
                    cur = conn.execute(
                        "INSERT INTO chat_messages(scope, room_key, sender_id, text, created_at) VALUES(?,?,?,?,?)",
                        (scope, room_key, user["id"], text, now),
                    )
                    msg_id = cur.lastrowid
                    _mark_chat_read(conn, user["id"], scope, room_key)
                msg = conn.execute("SELECT * FROM chat_messages WHERE id = ?", (msg_id,)).fetchone()
                return jsonify({"message": _chat_message_json(conn, msg)}), 201
            finally:
                conn.close()

    def _chat_conversation(scope: str, room_key: str, user: dict):
        conn = get_db()
        try:
            raw_after = request.args.get("after", "0")
            try:
                after = max(0, int(raw_after))
            except (TypeError, ValueError):
                after = 0
            if scope == "friend":
                parts = room_key.split(":")
                if len(parts) != 2 or user["id"] not in [int(x) for x in parts]:
                    raise ApiError("无法查看这段私聊", 403)
                friend_id = int(parts[0]) if int(parts[1]) == user["id"] else int(parts[1])
                if not _is_friend(conn, user["id"], friend_id):
                    raise ApiError("只能和好友私聊", 403)
            else:
                row = conn.execute("SELECT * FROM games WHERE id = ?", (room_key,)).fetchone()
                if row is None:
                    raise ApiError("牌局不存在", 404)
                if user["id"] not in _game_user_ids(row["state_json"]):
                    raise ApiError("你不在这个牌局中", 403)
            with conn:
                _mark_chat_read(conn, user["id"], scope, room_key)
            return jsonify({"messages": _chat_messages(conn, scope, room_key, after)})
        finally:
            conn.close()

    @app.get("/api/chat/friend/<int:friend_id>")
    def chat_friend(friend_id: int):
        user, _ = _auth()
        return _chat_conversation("friend", _friend_key(user["id"], friend_id), user)

    @app.get("/api/chat/game/<game_id>")
    def chat_game(game_id: str):
        user, _ = _auth()
        return _chat_conversation("game", game_id, user)

    @app.get("/api/chat/unread")
    def chat_unread():
        user, _ = _auth()
        conn = get_db()
        try:
            friends = {}
            total = 0
            for r in conn.execute(
                "SELECT friend_id FROM friendships WHERE user_id = ?", (user["id"],)
            ).fetchall():
                cnt = _unread_count(conn, user["id"], "friend", _friend_key(user["id"], r["friend_id"]))
                if cnt:
                    friends[str(r["friend_id"])] = cnt
                    total += cnt
            games = {}
            for r in conn.execute(
                "SELECT id, state_json FROM games WHERE status != 'dissolved' ORDER BY updated_at DESC LIMIT 20"
            ).fetchall():
                if user["id"] not in _game_user_ids(r["state_json"]):
                    continue
                cnt = _unread_count(conn, user["id"], "game", r["id"])
                if cnt:
                    games[r["id"]] = cnt
                    total += cnt
            return jsonify({"friends": friends, "games": games, "total": total})
        finally:
            conn.close()

    @app.post("/api/chat/read")
    def chat_read():
        user, _ = _auth()
        data = req_json()
        scope = str(data.get("scope", ""))
        room_key = str(data.get("room_key", ""))
        if scope not in ("friend", "game") or not room_key:
            raise ApiError("参数不合法", 400)
        with auth_lock:
            conn = get_db()
            try:
                with conn:
                    _mark_chat_read(conn, user["id"], scope, room_key)
                return jsonify({"ok": True})
            finally:
                conn.close()

    # ------------------------------------------------------------------ 角色祈愿与每日任务
    def _character_chance(next_up: int) -> float:
        """参考雀魂的角色出货曲线：前 60 抽极低概率，61~69 抽快速上升，70 抽必出。"""
        if next_up >= UP_HARD_PITY:
            return 1.0
        if next_up <= 55:
            return 0.001
        if next_up <= 60:
            return 0.005 + (next_up - 56) * 0.005
        return 0.08 + (next_up - 61) * 0.035

    def _gacha_payload(conn, user_id: int) -> dict:
        g = _gacha_row(conn, user_id)
        row = conn.execute("SELECT diamonds, character_id FROM users WHERE id = ?", (user_id,)).fetchone()
        return {
            "cost": PULL_COST,
            "up_hard_pity": UP_HARD_PITY,
            "up_pity": g["up_pity"],
            "until_up_pity": max(0, UP_HARD_PITY - g["up_pity"]),
            "total_pulls": g["total_pulls"],
            "diamonds": row["diamonds"],
            "character_id": row["character_id"],
            "owned": _owned_characters(conn, user_id),
            "characters": CHARACTERS,
            "gifts": _gifts_payload(conn, user_id),
            "bag": _bag_payload(conn, user_id),
            "affinity_levels": list(AFFINITY_LEVELS),
            "max_affinity_level": MAX_AFFINITY_LEVEL,
            "poses": POSES,
            "exclusive_skin_label": EXCLUSIVE_SKIN_LABEL,
            "banner": {
                "name": "星辉祈愿 · 限定 UP",
                "up": UP_CHARACTERS,
                "featured": UP_CHARACTERS[0],
            },
            "banners": [
                {
                    "id": cid,
                    "featured": cid,
                    "name": f"{CHARACTER_MAP[cid]['name']} · 限定祈愿",
                    "color": CHARACTER_MAP[cid]["color"],
                }
                for cid in UP_CHARACTERS
            ],
            "match_affinity": MATCH_AFFINITY,
            "win_affinity_bonus": WIN_AFFINITY_BONUS,
        }

    def _roll_one(conn, uid: int, g: dict, owned: set[str], banner: str, force_purple: bool = False) -> dict:
        next_up = g["up_pity"] + 1
        g["total_pulls"] += 1
        gift_ids = [random.choice(BLUE_GIFTS)]
        if random.random() < BLUE_BONUS_CHANCE:
            gift_ids.append(random.choice(BLUE_GIFTS))
        cosmetic = None
        calculator = None
        purple = False
        # 蓝阶概率计算器（1/2/3/7 天）随每抽产出，重复可堆叠
        if random.random() < CALC_BLUE_CHANCE:
            cid = random.choice(BLUE_CALCULATORS)
            conn.execute(
                "INSERT INTO user_calc_items(user_id, item_id, obtained_at) VALUES(?,?,?)",
                (uid, cid, db.now_iso()),
            )
            calculator = CALCULATOR_MAP[cid]
        if force_purple or random.random() < PURPLE_SINGLE_CHANCE:
            purple = True
            # 紫阶礼物、紫阶外观（音乐/牌面/气泡）与 30 天计算器共享紫色品阶概率
            purple_pool = (
                [("gift", gid) for gid in PURPLE_GIFTS]
                + [("item", iid) for iid in COSMETIC_MAP]
                + [("calc", cid) for cid in PURPLE_CALCULATORS]
            )
            kind, pid = random.choice(purple_pool)
            if kind == "gift":
                gift_ids.append(pid)
            elif kind == "calc":
                conn.execute(
                    "INSERT INTO user_calc_items(user_id, item_id, obtained_at) VALUES(?,?,?)",
                    (uid, pid, db.now_iso()),
                )
                calculator = CALCULATOR_MAP[pid]
            else:
                meta = COSMETIC_MAP[pid]
                is_new = conn.execute(
                    "SELECT 1 FROM user_items WHERE user_id = ? AND item_id = ?", (uid, pid)
                ).fetchone() is None
                if is_new:
                    conn.execute(
                        "INSERT INTO user_items(user_id, item_id, obtained_at) VALUES(?,?,?)",
                        (uid, pid, db.now_iso()),
                    )
                    bonus = 0
                else:
                    bonus = DUPLICATE_COSMETIC_DIAMONDS
                    conn.execute("UPDATE users SET diamonds = diamonds + ? WHERE id = ?", (bonus, uid))
                cosmetic = {**meta, "is_new": is_new, "bonus_diamonds": bonus}
        for gid in gift_ids:
            _add_gift(conn, uid, gid)

        character = None
        if random.random() < _character_chance(next_up):
            # 每个 UP 是独立卡池；所有卡池共享保底计数，触发保底时出当前所选卡池的 UP
            if next_up >= UP_HARD_PITY:
                cid = banner
            else:
                is_up = random.random() < 0.5
                cid = banner if is_up else random.choice([c for c in WISH_POOL if c not in UP_CHARACTERS])
            meta = CHARACTER_MAP[cid]
            is_new = cid not in owned
            bonus = 0 if is_new else DUPLICATE_DIAMONDS
            if is_new:
                conn.execute(
                    "INSERT INTO user_characters(user_id, character_id, obtained_at) VALUES(?,?,?)",
                    (uid, cid, db.now_iso()),
                )
                owned.add(cid)
            if bonus:
                conn.execute("UPDATE users SET diamonds = diamonds + ? WHERE id = ?", (bonus, uid))
            character = {
                "id": cid, "name": meta["name"], "title": meta["title"], "color": meta["color"],
                "skin_name": meta["skin_name"], "is_new": is_new, "is_up": cid in UP_CHARACTERS,
                "is_featured": cid == banner, "bonus_diamonds": bonus,
            }
            g["up_pity"] = 0
        else:
            g["up_pity"] = next_up

        return {
            "gifts": [GIFT_MAP[gid] for gid in gift_ids],
            "cosmetic": cosmetic,
            "calculator": calculator,
            "purple": purple,
            "character": character,
            "is_up": bool(character and character["is_up"]),
            "is_featured": bool(character and character["is_featured"]),
            "is_new": bool(character and character["is_new"]),
        }

    @app.get("/api/gacha")
    def get_gacha():
        user, _ = _auth()
        conn = get_db()
        try:
            return jsonify(_gacha_payload(conn, user["id"]))
        finally:
            conn.close()

    @app.post("/api/gacha/pull")
    def gacha_pull():
        user, _ = _auth()
        data = req_json()
        raw = data.get("count", 1)
        if isinstance(raw, bool):
            raise ApiError("抽卡次数不合法")
        try:
            count = int(raw)
        except (TypeError, ValueError):
            raise ApiError("抽卡次数不合法")
        if count not in (1, 10):
            raise ApiError("每次只能单抽或十连")
        banner = data.get("banner") or UP_CHARACTERS[0]
        if banner not in UP_CHARACTERS:
            raise ApiError("祈愿卡池不存在")
        cost = PULL_COST * count
        with auth_lock:
            conn = get_db()
            try:
                with conn:
                    row = conn.execute("SELECT diamonds FROM users WHERE id = ?", (user["id"],)).fetchone()
                    if row is None:
                        raise ApiError("账户不存在", 401)
                    if row["diamonds"] < cost:
                        raise ApiError("钻石不足，完成每日任务或祈愿返还可以获得钻石", 409)
                    conn.execute("UPDATE users SET diamonds = diamonds - ? WHERE id = ?", (cost, user["id"]))
                    g = _gacha_row(conn, user["id"])
                    owned = set(_owned_characters(conn, user["id"]))
                    purple_slot = random.randrange(count) if count == 10 else -1
                    results = [
                        _roll_one(conn, user["id"], g, owned, banner, force_purple=(i == purple_slot))
                        for i in range(count)
                    ]
                    conn.execute(
                        "UPDATE user_gacha SET up_pity=?, total_pulls=? WHERE user_id=?",
                        (g["up_pity"], g["total_pulls"], user["id"]),
                    )
                return jsonify({"results": results, "cost": cost, "gacha": _gacha_payload(conn, user["id"])})
            finally:
                conn.close()

    # ------------------------------------------------------------------ 角色好感度、礼物与专属皮肤
    @app.get("/api/characters")
    def get_characters():
        user, _ = _auth()
        conn = get_db()
        try:
            owned = _owned_characters(conn, user["id"])
            return jsonify({
                "owned": [_character_detail(conn, user["id"], cid) for cid in owned],
                "gifts": _gifts_payload(conn, user["id"]),
                "affinity_levels": list(AFFINITY_LEVELS),
                "max_affinity_level": MAX_AFFINITY_LEVEL,
                "poses": POSES,
                "exclusive_skin_label": EXCLUSIVE_SKIN_LABEL,
                "characters": CHARACTERS,
                "diamonds": conn.execute("SELECT diamonds FROM users WHERE id = ?", (user["id"],)).fetchone()["diamonds"],
            })
        finally:
            conn.close()

    @app.post("/api/characters/gift")
    def give_gift():
        user, _ = _auth()
        data = req_json()
        cid = str(data.get("character_id", ""))
        gift_id = str(data.get("gift_id", ""))
        if cid not in CHARACTER_MAP or gift_id not in GIFT_MAP:
            raise ApiError("角色或礼物不存在", 400)
        gift = GIFT_MAP[gift_id]
        with auth_lock:
            conn = get_db()
            try:
                with conn:
                    own = conn.execute(
                        "SELECT 1 FROM user_characters WHERE user_id = ? AND character_id = ?",
                        (user["id"], cid),
                    ).fetchone()
                    if not own:
                        raise ApiError("尚未获得该角色，无法赠送礼物", 403)
                    row = conn.execute(
                        "SELECT qty FROM user_gifts WHERE user_id = ? AND gift_id = ?",
                        (user["id"], gift_id),
                    ).fetchone()
                    if row is None or row["qty"] <= 0:
                        raise ApiError("该礼物数量不足，去星辉祈愿获取吧", 409)
                    conn.execute(
                        "UPDATE user_gifts SET qty = qty - 1 WHERE user_id = ? AND gift_id = ?",
                        (user["id"], gift_id),
                    )
                    conn.execute(
                        "UPDATE user_characters SET affinity = affinity + ? WHERE user_id = ? AND character_id = ?",
                        (gift["affinity"], user["id"], cid),
                    )
                return jsonify({
                    "character": _character_detail(conn, user["id"], cid),
                    "gifts": _gifts_payload(conn, user["id"]),
                    "gift": gift,
                })
            finally:
                conn.close()

    @app.post("/api/characters/pose")
    def set_pose():
        user, _ = _auth()
        data = req_json()
        cid = str(data.get("character_id", ""))
        pose = str(data.get("pose", ""))
        if cid not in CHARACTER_MAP or pose not in POSE_MAP:
            raise ApiError("角色或姿势不存在", 400)
        with auth_lock:
            conn = get_db()
            try:
                with conn:
                    row = conn.execute(
                        "SELECT affinity FROM user_characters WHERE user_id = ? AND character_id = ?",
                        (user["id"], cid),
                    ).fetchone()
                    if not row:
                        raise ApiError("尚未获得该角色", 403)
                    if _affinity_level(row["affinity"]) < POSE_MAP[pose]["unlock_level"]:
                        raise ApiError("好感度不足，暂未解锁该姿势", 403)
                    conn.execute(
                        "UPDATE user_characters SET pose = ? WHERE user_id = ? AND character_id = ?",
                        (pose, user["id"], cid),
                    )
                return jsonify({"character": _character_detail(conn, user["id"], cid)})
            finally:
                conn.close()

    @app.post("/api/characters/skin")
    def set_skin():
        user, _ = _auth()
        data = req_json()
        cid = str(data.get("character_id", ""))
        skin = str(data.get("skin", "default"))
        if cid not in CHARACTER_MAP or skin not in ("default", EXCLUSIVE_SKIN):
            raise ApiError("角色或皮肤不存在", 400)
        with auth_lock:
            conn = get_db()
            try:
                with conn:
                    row = conn.execute(
                        "SELECT affinity FROM user_characters WHERE user_id = ? AND character_id = ?",
                        (user["id"], cid),
                    ).fetchone()
                    if not row:
                        raise ApiError("尚未获得该角色", 403)
                    if skin == EXCLUSIVE_SKIN and _affinity_level(row["affinity"]) < MAX_AFFINITY_LEVEL:
                        raise ApiError("需要 5 星好感度才能解锁专属皮肤", 403)
                    conn.execute(
                        "UPDATE user_characters SET skin = ? WHERE user_id = ? AND character_id = ?",
                        (skin, user["id"], cid),
                    )
                return jsonify({"character": _character_detail(conn, user["id"], cid)})
            finally:
                conn.close()

    # ------------------------------------------------------------------ 紫阶外观背包与装备
    @app.get("/api/bag")
    def get_bag():
        user, _ = _auth()
        conn = get_db()
        try:
            return jsonify(_bag_payload(conn, user["id"]))
        finally:
            conn.close()

    @app.post("/api/bag/equip")
    def equip_item():
        user, _ = _auth()
        data = req_json()
        category = str(data.get("category", ""))
        item_id = str(data.get("item_id", ""))
        if category not in COSMETIC_CATEGORY_MAP:
            raise ApiError("道具分类不存在", 400)
        if item_id != "default" and (item_id not in COSMETIC_MAP or COSMETIC_MAP[item_id]["category"] != category):
            raise ApiError("道具不存在或不属于该分类", 400)
        with auth_lock:
            conn = get_db()
            try:
                with conn:
                    if item_id != "default":
                        own = conn.execute(
                            "SELECT 1 FROM user_items WHERE user_id = ? AND item_id = ?",
                            (user["id"], item_id),
                        ).fetchone()
                        if not own:
                            raise ApiError("还没有获得这个道具，去星辉祈愿抽取吧", 403)
                    col = EQUIP_COLUMNS[category]
                    conn.execute(f"UPDATE users SET {col} = ? WHERE id = ?", (item_id, user["id"]))
                    updated = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
                return jsonify({
                    "equipped": _equipped_payload(updated),
                    "user": _user_json(updated, conn),
                    "bag": _bag_payload(conn, user["id"]),
                })
            finally:
                conn.close()

    @app.post("/api/bag/use")
    def use_calculator():
        """使用一枚概率计算器道具，延长对局内爆牌概率显示的有效期。"""
        user, _ = _auth()
        data = req_json()
        item_id = str(data.get("item_id", ""))
        if item_id not in CALCULATOR_MAP:
            raise ApiError("道具不存在", 400)
        meta = CALCULATOR_MAP[item_id]
        with auth_lock:
            conn = get_db()
            try:
                with conn:
                    row = conn.execute(
                        "SELECT id FROM user_calc_items WHERE user_id = ? AND item_id = ? AND used_at IS NULL ORDER BY id LIMIT 1",
                        (user["id"], item_id),
                    ).fetchone()
                    if row is None:
                        raise ApiError("还没有这个道具，去星辉祈愿抽取吧", 403)
                    base = datetime.now(db.CN_TZ)
                    cur = conn.execute("SELECT calc_expires_at FROM users WHERE id = ?", (user["id"],)).fetchone()
                    if cur and cur["calc_expires_at"]:
                        try:
                            exp = datetime.fromisoformat(cur["calc_expires_at"])
                            if exp > base:
                                base = exp
                        except ValueError:
                            pass
                    expires = base + timedelta(days=meta["days"])
                    conn.execute("UPDATE user_calc_items SET used_at = ? WHERE id = ?", (db.now_iso(), row["id"]))
                    conn.execute(
                        "UPDATE users SET calc_expires_at = ? WHERE id = ?",
                        (expires.isoformat(timespec="seconds"), user["id"]),
                    )
                    updated = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
                return jsonify({
                    "ok": True,
                    "used": meta,
                    "expires_at": updated["calc_expires_at"],
                    "user": _user_json(updated, conn),
                    "bag": _bag_payload(conn, user["id"]),
                })
            finally:
                conn.close()

    def _tasks_payload(conn, user_id: int) -> dict:
        daily = _ensure_daily(conn, user_id)
        tasks = []
        for t in DAILY_DIAMOND_TASKS:
            progress = min(t["target"], daily["games"] if t["key"] != "login" else 1)
            claimed = bool(daily[t["column"]])
            tasks.append({
                "key": t["key"], "label": t["label"], "target": t["target"],
                "progress": progress, "claimed": claimed,
                "claimable": progress >= t["target"] and not claimed,
                "diamonds": t["diamonds"],
            })
        row = conn.execute("SELECT diamonds FROM users WHERE id = ?", (user_id,)).fetchone()
        return {
            "day": daily["day"], "games": daily["games"], "tasks": tasks,
            "max_diamonds": DAILY_DIAMOND_MAX,
            "claimed_total": sum(t["diamonds"] for t in tasks if t["claimed"]),
            "diamonds": row["diamonds"],
        }

    @app.get("/api/tasks")
    def get_tasks():
        user, _ = _auth()
        conn = get_db()
        try:
            return jsonify(_tasks_payload(conn, user["id"]))
        finally:
            conn.close()

    @app.post("/api/tasks/claim")
    def claim_task():
        user, _ = _auth()
        key = str(req_json().get("task_key", ""))
        task = next((t for t in DAILY_DIAMOND_TASKS if t["key"] == key), None)
        if task is None:
            raise ApiError("任务不存在")
        with auth_lock:
            conn = get_db()
            try:
                with conn:
                    daily = _ensure_daily(conn, user["id"])
                    progress = daily["games"] if task["key"] != "login" else 1
                    if daily[task["column"]]:
                        raise ApiError("这个任务今天已经领取过了", 409)
                    if progress < task["target"]:
                        raise ApiError("还没有完成这个任务", 409)
                    conn.execute(
                        f"UPDATE user_daily SET {task['column']} = 1 WHERE user_id = ? AND day = ?",
                        (user["id"], daily["day"]),
                    )
                    conn.execute("UPDATE users SET diamonds = diamonds + ? WHERE id = ?",
                                 (task["diamonds"], user["id"]))
                return jsonify({
                    "claimed": True, "amount": task["diamonds"], "task_key": key,
                    "tasks": _tasks_payload(conn, user["id"]),
                })
            finally:
                conn.close()

    # ------------------------------------------------------------------ 对局公共
    def _parse_ai_difficulty(raw, default: str = DEFAULT_AI_DIFFICULTY) -> str:
        if raw is None or raw == "":
            return default
        value = str(raw).strip().lower()
        if value not in AI_DIFFICULTY_IDS:
            raise ApiError("AI 难度不合法")
        return value

    def _sync_room_ai(ws: dict, ai_count: int, difficulty: str | None = None) -> None:
        """按期望 AI 数量把真人房剩余席位补成 AI；真人入座时 AI 自动让位。"""
        if difficulty is not None:
            ws["ai_difficulty"] = difficulty
        diff = ws.get("ai_difficulty") or DEFAULT_AI_DIFFICULTY
        if diff not in AI_DIFFICULTY_IDS:
            diff = DEFAULT_AI_DIFFICULTY
        ws["ai_difficulty"] = diff
        humans = [p for p in ws["players"] if not p.get("is_ai")]
        max_players = int(ws.get("max_players", 4))
        count = max(0, min(int(ai_count), max_players - len(humans), len(AI_PROFILES)))
        players = []
        for seat, p in enumerate(humans):
            p["seat"] = seat
            p["id"] = f"p{seat}"
            players.append(p)
        for seat in range(len(humans), len(humans) + count):
            prof = AI_PROFILES[seat - len(humans)]
            players.append({
                "id": f"p{seat}", "seat": seat, "name": prof["name"], "is_ai": True,
                "difficulty": diff,
                "user_id": None, "avatar": prof["avatar"], "character": prof["character"],
                "character_skin": "default", "character_pose": "idle",
            })
        ws["players"] = players
        ws["ai_count"] = count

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
        row = conn.execute("SELECT beans, diamonds, character_id, calc_expires_at FROM users WHERE id = ?", (user["id"],)).fetchone()
        viewer = {"player_idx": idx, "is_host": ws["host_user_id"] == user["id"],
                  "beans": row["beans"] if row else 0, "diamonds": row["diamonds"] if row else 0,
                  "character_id": row["character_id"] if row else "cat",
                  "calc_active": _calc_active(row),
                  "calc_expires_at": row["calc_expires_at"] if row else None}
        return {"game_id": game_id, "state": state, "viewer": viewer}

    def _engine_response(conn, game_id: str, engine: Flip7Game, host_user_id, user: dict) -> dict:
        idx = _viewer_index(engine.s["players"], user["id"])
        if idx is None:
            raise ApiError("你不在这个牌局中", 403)
        state = engine.public_state(viewer_idx=idx)
        row = conn.execute("SELECT beans, diamonds, character_id, calc_expires_at FROM users WHERE id = ?", (user["id"],)).fetchone()
        viewer = {"player_idx": idx, "is_host": host_user_id == user["id"],
                  "beans": row["beans"] if row else 0, "diamonds": row["diamonds"] if row else 0,
                  "character_id": row["character_id"] if row else "cat",
                  "calc_active": _calc_active(row),
                  "calc_expires_at": row["calc_expires_at"] if row else None}
        return {
            "game_id": game_id,
            "state": state,
            "viewer": viewer,
            "paused": bool(engine.extra.get("paused_by")),
        }

    def _finish_game(conn, engine: Flip7Game) -> None:
        s = engine.s
        if s["phase"] != "game_over" or s.get("settled"):
            return
        settle = s["settlement"]
        awarded = []
        winner_ids = {w.get("user_id") for w in settle["winners"] if not w["is_ai"] and w.get("user_id")}
        all_players = s["players"]
        has_ai = any(p.get("is_ai") for p in all_players)
        humans = [p for p in all_players if not p.get("is_ai") and p.get("user_id")]
        # 连续托管操作超过 3 次的玩家：本局不发放任何奖励（豆子、胜点、胜场、好感度等均不结算）
        forfeit_uids = set()
        for raw_uid in engine.extra.get("auto_forfeit") or []:
            try:
                forfeit_uids.add(int(raw_uid))
            except (TypeError, ValueError):
                continue
        eligible = [p for p in humans if p["user_id"] not in forfeit_uids]
        # 只要有任何 AI 参与，豆子和段位均不变化；仅纯真人 ≥2 人局结算豆子与胜点
        is_ranked = (not has_ai) and len(eligible) >= 2
        rank_changes = []
        bean_by_player = {p["id"]: 0 for p in all_players}
        rank_by_player = {}
        if is_ranked:
            ordered = sorted(eligible, key=lambda p: (-p["total"], p["seat"]))
            bean_deltas = human_bean_deltas([p["total"] for p in ordered])
            lp_deltas = [round(d / 4) for d in bean_deltas]
            lp_deltas[-1] = -sum(lp_deltas[:-1])  # 严格零和
            for p, bd, ld in zip(ordered, bean_deltas, lp_deltas):
                bean_by_player[p["id"]] = bd
                rank_by_player[p["id"]] = ld
        settle["has_ai"] = has_ai
        settle["prize_pool"] = sum(max(0, d) for d in bean_by_player.values())
        settle["prize_per_winner"] = settle["prize_pool"]
        settle["auto_forfeit"] = sorted(forfeit_uids)

        affinity_gained = []
        for seat, p in enumerate(all_players):
            if not p["is_ai"] and p.get("user_id"):
                uid = p["user_id"]
                if uid in forfeit_uids:
                    # 托管超时惩罚：本局奖励全部作废，仅保留排名展示
                    awarded.append({"player_idx": p.get("player_idx", seat), "user_id": uid,
                                    "name": p["name"], "amount": 0, "forfeited": True})
                    continue
                won = uid in winner_ids
                bean_delta = bean_by_player.get(p["id"], 0)
                if bean_delta:
                    conn.execute("UPDATE users SET beans = MAX(0, beans + ?), wins = wins + ? WHERE id = ?",
                                 (bean_delta, 1 if won else 0, uid))
                elif won:
                    conn.execute("UPDATE users SET wins = wins + 1 WHERE id = ?", (uid,))
                awarded.append({"player_idx": p.get("player_idx", seat), "user_id": uid,
                                "name": p["name"], "amount": bean_delta})
                conn.execute("UPDATE users SET games = games + 1 WHERE id = ?", (uid,))
                conn.execute(
                    "INSERT INTO user_daily(user_id, day, games) VALUES(?, ?, 1) "
                    "ON CONFLICT(user_id, day) DO UPDATE SET games = games + 1",
                    (uid, db.today_str()),
                )
                # 每完成一局，为当前使用的角色增加好感度（获胜额外加成）
                urow = conn.execute("SELECT character_id FROM users WHERE id = ?", (uid,)).fetchone()
                cid = (urow["character_id"] if urow else "") or p.get("character") or "cat"
                amount = MATCH_AFFINITY + (WIN_AFFINITY_BONUS if won else 0)
                conn.execute(
                    "INSERT INTO user_characters(user_id, character_id, affinity, obtained_at) VALUES(?,?,?,?) "
                    "ON CONFLICT(user_id, character_id) DO UPDATE SET affinity = affinity + excluded.affinity",
                    (uid, cid, amount, db.now_iso()),
                )
                affinity_gained.append({"player_idx": p.get("player_idx", seat), "user_id": uid,
                                        "character_id": cid, "amount": amount})
                if is_ranked:
                    rrow = conn.execute(
                        "SELECT rank_points, rank_streak FROM users WHERE id = ?", (uid,)
                    ).fetchone()
                    before = rrow["rank_points"] if rrow else 0
                    gain = rank_by_player.get(p["id"], 0)
                    new_points = before + gain
                    new_streak = (rrow["rank_streak"] if rrow else 0) + 1 if won else 0
                    conn.execute(
                        "UPDATE users SET rank_points = ?, rank_streak = ?, "
                        "ranked_games = ranked_games + 1, ranked_wins = ranked_wins + ? WHERE id = ?",
                        (new_points, new_streak, 1 if won else 0, uid),
                    )
                    binfo, ainfo = _rank_info(before), _rank_info(new_points)
                    rank_changes.append({
                        "player_idx": p.get("player_idx", seat), "user_id": uid, "name": p["name"],
                        "won": won, "gain": gain, "streak_bonus": 0, "streak": new_streak,
                        "points": new_points, "before": binfo["label"], "after": ainfo["label"],
                        "after_rank": ainfo,
                        "promoted": ainfo["tier"] != binfo["tier"] or ainfo["division"] != binfo["division"],
                        "demoted": (binfo["tier"] != ainfo["tier"] or binfo["division"] != ainfo["division"]) and gain < 0,
                    })
        settle["awarded"] = awarded
        settle["affinity_gained"] = affinity_gained
        settle["ranked"] = is_ranked
        settle["rank_changes"] = rank_changes
        settle["settled"] = True
        s["settled"] = True

    def _persist_engine(conn, game_id: str, engine: Flip7Game) -> None:
        status = "finished" if engine.s["phase"] == "game_over" else "playing"
        conn.execute(
            "UPDATE games SET state_json = ?, status = ?, updated_at = ? WHERE id = ?",
            (json.dumps(engine.to_dict(), ensure_ascii=False), status, db.now_iso(), game_id),
        )

    def _timer_eligible(engine: Flip7Game) -> bool:
        """仅真人房（至少两名真人）启用操作倒计时。"""
        if engine.s["mode"] != "online":
            return False
        return sum(1 for p in engine.s["players"] if not p["is_ai"] and p.get("user_id")) >= TIMER_MIN_HUMANS

    def _awaiting_owner(engine: Flip7Game):
        aw = engine._get_awaiting()
        if not aw or aw["type"] not in ("turn", "action_target"):
            return None
        idx = aw["player_idx"] if aw["type"] == "turn" else aw["owner_idx"]
        p = engine.s["players"][idx]
        return idx, p.get("user_id"), aw

    def _record_auto_op(engine: Flip7Game, idx: int, uid: int) -> None:
        """累计连续托管操作次数；超过 AUTO_STREAK_LIMIT 次后标记该玩家本局无奖励。"""
        ops = engine.extra.get("auto_ops")
        if not isinstance(ops, dict):
            ops = {}
        key = str(uid)
        count = int(ops.get(key) or 0) + 1
        ops[key] = count
        engine.extra["auto_ops"] = ops
        forfeited = set(engine.extra.get("auto_forfeit") or [])
        if count > AUTO_STREAK_LIMIT and uid not in forfeited:
            forfeited.add(uid)
            engine.extra["auto_forfeit"] = sorted(forfeited)
            engine._emit(
                "auto_forfeit",
                message=f"⚠️ {engine.s['players'][idx]['name']} 连续托管超过 {AUTO_STREAK_LIMIT} 次，本局将无法获得奖励",
                player_idx=idx, user_id=uid, ops=count,
            )

    def _auto_drive(engine: Flip7Game, auto_players: set, limit: int = 80) -> bool:
        """托管真人：每轮发牌后轮到其行动时直接选择停牌，锁定当前分数；
        只有行动卡目标仍由 AI 代选。每次代操作都计入连续托管次数。"""
        acted = False
        for _ in range(limit):
            owner = _awaiting_owner(engine)
            if owner is None:
                break
            idx, uid, aw = owner
            if uid is None or uid not in auto_players:
                break
            p = engine.s["players"][idx]
            if aw["type"] == "turn":
                # 托管后不再贪心翻牌：每轮发牌后直接停牌
                try:
                    engine.human_stay(idx)
                except GameError:
                    break
                acted = True
            else:
                p["is_ai"] = True
                try:
                    if not engine.step():
                        break
                    acted = True
                finally:
                    p["is_ai"] = False
            _record_auto_op(engine, idx, uid)
        return acted

    def _apply_turn_timer(engine: Flip7Game) -> bool:
        """根据当前时间与托管状态更新倒计时；超时则接管并持续托管。返回是否有状态变更。"""
        changed = False
        if not _timer_eligible(engine):
            for key in ("turn_deadline", "turn_owner", "auto_players", "timer_enabled"):
                if key in engine.extra:
                    del engine.extra[key]
                    changed = True
            return changed

        if engine.extra.get("timer_enabled") is not True:
            engine.extra["timer_enabled"] = True
            changed = True
        auto_players = set(engine.extra.get("auto_players") or [])
        if engine.extra.get("auto_players") != sorted(auto_players):
            engine.extra["auto_players"] = sorted(auto_players)
            changed = True

        if _auto_drive(engine, auto_players):
            changed = True

        owner = _awaiting_owner(engine)
        if owner is None:
            if engine.extra.get("turn_deadline") is not None or engine.extra.get("turn_owner") is not None:
                engine.extra["turn_deadline"] = None
                engine.extra["turn_owner"] = None
                changed = True
            return changed

        idx, uid, _ = owner
        if uid is None or uid in auto_players:
            if engine.extra.get("turn_deadline") is not None or engine.extra.get("turn_owner") is not None:
                engine.extra["turn_deadline"] = None
                engine.extra["turn_owner"] = None
                changed = True
            return changed

        now = time.time()
        deadline = engine.extra.get("turn_deadline")
        if engine.extra.get("turn_owner") != uid or not isinstance(deadline, (int, float)):
            engine.extra["turn_owner"] = uid
            engine.extra["turn_deadline"] = now + TURN_SECONDS
            changed = True
        elif now >= deadline:
            auto_players.add(uid)
            engine.extra["auto_players"] = sorted(auto_players)
            engine.extra["turn_deadline"] = None
            engine.extra["turn_owner"] = None
            engine._emit(
                "auto_takeover",
                message=f"⏱ {engine.s['players'][idx]['name']} 超时未操作，已由机器人托管",
                player_idx=idx, user_id=uid,
            )
            changed = True
            if _auto_drive(engine, auto_players):
                changed = True
        return changed

    def _apply_timer_and_save(conn, game_id: str, engine: Flip7Game) -> None:
        if _apply_turn_timer(engine):
            with conn:
                _finish_game(conn, engine)
                _persist_engine(conn, game_id, engine)

    def _mutate_engine(game_id: str, user: dict, action_fn, include_advanced: bool = False,
                       allow_auto: bool = False):
        with game_lock:
            conn = get_db()
            try:
                row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
                if row is None:
                    raise ApiError("牌局不存在", 404)
                if row["status"] == "abandoned":
                    raise ApiError("本场对局已退出结束", 410)
                if row["status"] == "waiting":
                    raise ApiError("牌局尚未开始", 409)
                engine = Flip7Game.from_dict(json.loads(row["state_json"]))
                idx = _viewer_index(engine.s["players"], user["id"])
                if idx is None:
                    raise ApiError("你不在这个牌局中", 403)
                _apply_timer_and_save(conn, game_id, engine)
                if not allow_auto and user["id"] in (engine.extra.get("auto_players") or []):
                    raise ApiError("机器人托管中，点击牌桌任意处即可接管", 409)
                try:
                    result = action_fn(engine, idx)
                except GameError as exc:
                    raise ApiError(str(exc), 409)
                with conn:
                    _apply_turn_timer(engine)
                    _finish_game(conn, engine)
                    _persist_engine(conn, game_id, engine)
                resp = _engine_response(conn, game_id, engine, row["host_user_id"], user)
                resp["server_now"] = time.time()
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
        difficulty = _parse_ai_difficulty(data.get("difficulty", data.get("ai_difficulty")))
        conn = get_db()
        try:
            players = [{"id": "p0", "name": user["nickname"], "is_ai": False, "user_id": user["id"],
                        "avatar": _player_avatar(user), **_style_fields(conn, user)}]
            for i in range(ai_count):
                prof = AI_PROFILES[i]
                players.append({"id": f"p{i + 1}", "name": prof["name"], "is_ai": True,
                                "difficulty": difficulty,
                                "user_id": None, "avatar": prof["avatar"], "character": prof["character"],
                                "character_skin": "default", "character_pose": "idle"})
            game_id = uuid.uuid4().hex[:12]
            engine = Flip7Game(players, mode="ai", rng=random.Random(),
                               extras={"ai_count": ai_count, "ai_difficulty": difficulty})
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

    @app.get("/api/games/resumable")
    def get_resumable_game():
        """返回该用户最近一局暂离中的人机牌局，供首页/开始游戏页恢复。"""
        user, _ = _auth()
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT id, state_json, updated_at FROM games "
                "WHERE mode = 'ai' AND host_user_id = ? AND status = 'playing' "
                "ORDER BY updated_at DESC LIMIT 12",
                (user["id"],),
            ).fetchall()
            for row in rows:
                try:
                    st = json.loads(row["state_json"])
                except (TypeError, ValueError):
                    continue
                extra = st.get("extra") or {}
                paused_by = st.get("paused_by") if "paused_by" in st else extra.get("paused_by")
                if paused_by == user["id"] and st.get("phase") != "game_over":
                    return {"game": {
                        "id": row["id"],
                        "mode": "ai",
                        "label": f"人机 · 暂离中 · 第 {st.get('round_no', 1)} 轮",
                        "round_no": st.get("round_no", 1),
                        "updated_at": row["updated_at"],
                    }}
            return {"game": None}
        finally:
            conn.close()

    @app.post("/api/games/<game_id>/pause")
    def game_pause(game_id: str):
        """人机对战暂离：保留牌局状态，稍后可从首页继续进入。"""
        user, _ = _auth()
        with game_lock:
            conn, row = _load_row_for_read(game_id, user)
            try:
                if row["status"] == "dissolved":
                    raise ApiError("房间已被房主解散", 410)
                if row["status"] == "abandoned":
                    raise ApiError("本场对局已退出结束", 410)
                if row["status"] == "waiting":
                    raise ApiError("牌局尚未开始", 409)
                engine = Flip7Game.from_dict(json.loads(row["state_json"]))
                if engine.s["mode"] != "ai":
                    raise ApiError("仅人机对战支持暂离，真人房请直接离开房间", 409)
                if _viewer_index(engine.s["players"], user["id"]) is None:
                    raise ApiError("你不在这个牌局中", 403)
                if engine.s["phase"] == "game_over":
                    raise ApiError("本场对局已经结束", 409)
                engine.extra["paused_by"] = user["id"]
                engine.extra["paused_at"] = time.time()
                with conn:
                    _persist_engine(conn, game_id, engine)
                return jsonify({"ok": True, "paused": True, "game_id": game_id})
            finally:
                conn.close()

    @app.post("/api/games/<game_id>/quit")
    def game_quit(game_id: str):
        """人机对战退出游戏：直接结束本场对局，不再保留进度。"""
        user, _ = _auth()
        with game_lock:
            conn, row = _load_row_for_read(game_id, user)
            try:
                if row["status"] == "dissolved":
                    raise ApiError("房间已被房主解散", 410)
                if row["status"] == "abandoned":
                    return jsonify({"ok": True, "game_id": game_id})
                if row["status"] == "waiting":
                    raise ApiError("牌局尚未开始", 409)
                engine = Flip7Game.from_dict(json.loads(row["state_json"]))
                if engine.s["mode"] != "ai":
                    raise ApiError("仅人机对战支持直接退出，真人房请使用解散房间", 409)
                if _viewer_index(engine.s["players"], user["id"]) is None:
                    raise ApiError("你不在这个牌局中", 403)
                engine.extra.pop("paused_by", None)
                engine.extra["quit_by"] = user["id"]
                engine.extra["quit_at"] = time.time()
                with conn:
                    conn.execute(
                        "UPDATE games SET status = 'abandoned', state_json = ?, updated_at = ? WHERE id = ?",
                        (json.dumps(engine.to_dict(), ensure_ascii=False), db.now_iso(), game_id),
                    )
                return jsonify({"ok": True, "game_id": game_id})
            finally:
                conn.close()

    @app.get("/api/games/<game_id>")
    def get_game(game_id: str):
        user, _ = _auth()
        with game_lock:
            conn, row = _load_row_for_read(game_id, user)
            try:
                if row["status"] == "dissolved":
                    raise ApiError("房间已被房主解散", 410)
                if row["status"] == "abandoned":
                    raise ApiError("本场对局已退出结束", 410)
                if row["status"] == "waiting":
                    ws = json.loads(row["state_json"])
                    return jsonify(_waiting_response(conn, game_id, ws, user))
                engine = Flip7Game.from_dict(json.loads(row["state_json"]))
                _apply_timer_and_save(conn, game_id, engine)
                resp = _engine_response(conn, game_id, engine, row["host_user_id"], user)
                resp["server_now"] = time.time()
                return jsonify(resp)
            finally:
                conn.close()

    @app.post("/api/games/<game_id>/resume")
    def game_resume(game_id: str):
        """用户回到牌桌（任意点击/操作），解除机器人托管并重置自己的倒计时。"""
        user, _ = _auth()
        with game_lock:
            conn, row = _load_row_for_read(game_id, user)
            try:
                if row["status"] == "dissolved":
                    raise ApiError("房间已被房主解散", 410)
                if row["status"] == "abandoned":
                    raise ApiError("本场对局已退出结束", 410)
                if row["status"] == "waiting":
                    raise ApiError("牌局尚未开始", 409)
                engine = Flip7Game.from_dict(json.loads(row["state_json"]))
                idx = _viewer_index(engine.s["players"], user["id"])
                if idx is None:
                    raise ApiError("你不在这个牌局中", 403)
                if engine.extra.get("paused_by") == user["id"]:
                    engine.extra.pop("paused_by", None)
                    engine.extra.pop("paused_at", None)
                    with conn:
                        _persist_engine(conn, game_id, engine)
                auto_players = set(engine.extra.get("auto_players") or [])
                if user["id"] in auto_players:
                    auto_players.discard(user["id"])
                    engine.extra["auto_players"] = sorted(auto_players)
                    # 玩家回到牌桌：打断连续托管，重新累计操作次数（已触发的本局无奖励不会恢复）
                    ops = engine.extra.get("auto_ops")
                    if isinstance(ops, dict):
                        ops.pop(str(user["id"]), None)
                        engine.extra["auto_ops"] = ops
                    engine.extra["turn_deadline"] = None
                    engine.extra["turn_owner"] = None
                    engine._emit(
                        "auto_resume",
                        message=f"🎮 {engine.s['players'][idx]['name']} 已回来，解除机器人托管",
                        player_idx=idx, user_id=user["id"],
                    )
                    _apply_timer_and_save(conn, game_id, engine)
                else:
                    _apply_timer_and_save(conn, game_id, engine)
                resp = _engine_response(conn, game_id, engine, row["host_user_id"], user)
                resp["server_now"] = time.time()
                return jsonify(resp)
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
        return _mutate_engine(game_id, user, lambda engine, idx: engine.step(),
                              include_advanced=True, allow_auto=True)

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
        raw_ai = data.get("ai_count", 0)
        if isinstance(raw_ai, bool):
            raise ApiError("AI 人数不合法")
        try:
            ai_count = int(raw_ai)
        except (TypeError, ValueError):
            raise ApiError("AI 人数不合法")
        if not (0 <= ai_count <= 3):
            raise ApiError("AI 人数需在 0 到 3 之间")
        difficulty = _parse_ai_difficulty(data.get("difficulty", data.get("ai_difficulty")))
        with game_lock:
            conn = get_db()
            try:
                with conn:
                    code = _new_join_code(conn)
                    game_id = uuid.uuid4().hex[:12]
                    ws = {
                        "phase": "waiting", "mode": "online", "join_code": code,
                        "host_user_id": user["id"], "max_players": max_players, "round_no": 0,
                        "ai_difficulty": difficulty,
                        "players": [{"id": "p0", "seat": 0, "name": user["nickname"], "is_ai": False,
                                     "user_id": user["id"], "avatar": _player_avatar(user),
                                     **_style_fields(conn, user)}],
                        "created_at": db.now_iso(),
                    }
                    _sync_room_ai(ws, ai_count, difficulty)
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
                        raise ApiError("房间不存在、已解散或牌局已经开始", 404)
                    ws = json.loads(row["state_json"])
                    existing = _viewer_index(ws["players"], user["id"])
                    changed = False
                    if existing is None:
                        humans = [p for p in ws["players"] if not p.get("is_ai")]
                        if len(humans) >= ws["max_players"]:
                            raise ApiError("房间已坐满啦", 409)
                        seat = len(humans)
                        ws["players"].append({"id": f"p{seat}", "seat": seat, "name": user["nickname"],
                                              "is_ai": False, "user_id": user["id"], "avatar": _player_avatar(user),
                                              **_style_fields(conn, user)})
                        changed = True
                    else:
                        # 回到等待中的房间时同步最新昵称、头像、角色与皮肤姿势
                        p = ws["players"][existing]
                        style = _style_fields(conn, user)
                        if (p.get("name") != user["nickname"] or p.get("avatar") != _player_avatar(user)
                                or any(p.get(k) != v for k, v in style.items())):
                            p["name"] = user["nickname"]
                            p["avatar"] = _player_avatar(user)
                            p.update(style)
                            changed = True
                    # 真人入座后重新排布席位，AI 自动给真人让位
                    _sync_room_ai(ws, ws.get("ai_count", 0))
                    changed = True
                    if changed:
                        conn.execute("UPDATE games SET state_json = ?, updated_at = ? WHERE id = ?",
                                     (json.dumps(ws, ensure_ascii=False), db.now_iso(), row["id"]))
                return jsonify(_waiting_response(conn, row["id"], ws, user))
            finally:
                conn.close()

    @app.post("/api/rooms/<game_id>/ai-seats")
    def set_room_ai_seats(game_id: str):
        """房主设置真人房空余席位的 AI 数量（0–3）。"""
        user, _ = _auth()
        data = req_json()
        raw = data.get("ai_count", data.get("count", 0))
        if isinstance(raw, bool):
            raise ApiError("AI 人数不合法")
        try:
            ai_count = int(raw)
        except (TypeError, ValueError):
            raise ApiError("AI 人数不合法")
        if not (0 <= ai_count <= 3):
            raise ApiError("AI 人数需在 0 到 3 之间")
        raw_diff = data.get("difficulty", data.get("ai_difficulty"))
        difficulty = _parse_ai_difficulty(raw_diff) if raw_diff not in (None, "") else None
        with game_lock:
            conn = get_db()
            try:
                row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
                if row is None:
                    raise ApiError("房间不存在", 404)
                if row["status"] != "waiting":
                    raise ApiError("牌局已经开始，无法调整 AI 席位", 409)
                ws = json.loads(row["state_json"])
                if ws.get("host_user_id") != user["id"]:
                    raise ApiError("只有房主可以设置 AI 席位", 403)
                _sync_room_ai(ws, ai_count, difficulty)
                with conn:
                    conn.execute("UPDATE games SET state_json = ?, updated_at = ? WHERE id = ?",
                                 (json.dumps(ws, ensure_ascii=False), db.now_iso(), game_id))
                return jsonify(_waiting_response(conn, game_id, ws, user))
            finally:
                conn.close()

    # ------------------------------------------------------------------ 好友邀请入座
    @app.post("/api/rooms/<game_id>/invite")
    def invite_friend_to_room(game_id: str):
        user, _ = _auth()
        friend_id = _parse_user_id(req_json().get("friend_id"))
        with game_lock:
            conn = get_db()
            try:
                row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
                if row is None:
                    raise ApiError("房间不存在", 404)
                if row["status"] != "waiting":
                    raise ApiError("牌局已经开始，无法邀请", 409)
                ws = json.loads(row["state_json"])
                if ws.get("host_user_id") != user["id"]:
                    raise ApiError("只有房主可以邀请好友", 403)
                humans = [p for p in ws["players"] if not p.get("is_ai")]
                if len(humans) >= ws["max_players"]:
                    raise ApiError("房间真人席位已满", 409)
                if any(p.get("user_id") == friend_id for p in ws["players"]):
                    raise ApiError("这位好友已经在房间里啦", 409)
                if friend_id not in _friend_ids(conn, user["id"]):
                    raise ApiError("只能邀请好友入座", 403)
                if friend_id not in _online_user_ids(conn):
                    raise ApiError("好友当前不在线，暂时无法邀请", 409)
                pending = conn.execute(
                    "SELECT id FROM room_invites WHERE game_id = ? AND to_user_id = ? AND status = 'pending'",
                    (game_id, friend_id),
                ).fetchone()
                if pending is not None:
                    raise ApiError("已经邀请过这位好友啦，等对方回应吧", 409)
                with conn:
                    cur = conn.execute(
                        "INSERT INTO room_invites(game_id, host_user_id, to_user_id, status, created_at) "
                        "VALUES(?,?,?,?,?)",
                        (game_id, user["id"], friend_id, "pending", db.now_iso()),
                    )
                frow = conn.execute("SELECT nickname FROM users WHERE id = ?", (friend_id,)).fetchone()
                return jsonify({"ok": True, "invite_id": cur.lastrowid,
                                "friend_name": frow["nickname"] if frow else ""}), 201
            finally:
                conn.close()

    @app.get("/api/rooms/invites")
    def list_room_invites():
        user, _ = _auth()
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT i.id, i.game_id, i.host_user_id, i.created_at, g.join_code, g.status, "
                "u.nickname AS host_name FROM room_invites i "
                "JOIN games g ON g.id = i.game_id JOIN users u ON u.id = i.host_user_id "
                "WHERE i.to_user_id = ? AND i.status = 'pending' ORDER BY i.created_at DESC LIMIT 10",
                (user["id"],),
            ).fetchall()
            invites = [
                {"id": r["id"], "game_id": r["game_id"], "join_code": r["join_code"],
                 "host_name": r["host_name"], "created_at": r["created_at"]}
                for r in rows if r["status"] == "waiting"
            ]
            return jsonify({"invites": invites})
        finally:
            conn.close()

    @app.post("/api/rooms/invites/<int:invite_id>/respond")
    def respond_room_invite(invite_id: int):
        user, _ = _auth()
        accept = bool(req_json().get("accept", False))
        with game_lock:
            conn = get_db()
            try:
                inv = conn.execute("SELECT * FROM room_invites WHERE id = ?", (invite_id,)).fetchone()
                if inv is None:
                    raise ApiError("邀请不存在或已过期", 404)
                if inv["to_user_id"] != user["id"]:
                    raise ApiError("这不是发给你的邀请", 403)
                row = conn.execute("SELECT * FROM games WHERE id = ?", (inv["game_id"],)).fetchone()
                if row is None or row["status"] != "waiting":
                    with conn:
                        conn.execute("UPDATE room_invites SET status = 'expired' WHERE id = ?", (invite_id,))
                    raise ApiError("房间已经开局或解散啦", 410)
                ws = json.loads(row["state_json"])
                if not accept:
                    with conn:
                        conn.execute("UPDATE room_invites SET status = 'dismissed' WHERE id = ?", (invite_id,))
                    return jsonify({"ok": True, "accepted": False})
                humans = [p for p in ws["players"] if not p.get("is_ai")]
                if _viewer_index(ws["players"], user["id"]) is None and len(humans) >= ws["max_players"]:
                    raise ApiError("房间真人席位已满", 409)
                if _viewer_index(ws["players"], user["id"]) is None:
                    seat = len(humans)
                    ws["players"].append({
                        "id": f"p{seat}", "seat": seat, "name": user["nickname"],
                        "is_ai": False, "user_id": user["id"], "avatar": _player_avatar(user),
                        **_style_fields(conn, user),
                    })
                _sync_room_ai(ws, ws.get("ai_count", 0))
                with conn:
                    conn.execute("UPDATE games SET state_json = ?, updated_at = ? WHERE id = ?",
                                 (json.dumps(ws, ensure_ascii=False), db.now_iso(), row["id"]))
                    conn.execute(
                        "UPDATE room_invites SET status = 'accepted' "
                        "WHERE game_id = ? AND to_user_id = ? AND status = 'pending'",
                        (row["id"], user["id"]),
                    )
                    conn.execute("UPDATE users SET last_seen = ? WHERE id = ?", (db.now_iso(), user["id"]))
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
                ai_count = sum(1 for p in ws["players"] if p.get("is_ai"))
                difficulty = ws.get("ai_difficulty") or DEFAULT_AI_DIFFICULTY
                if difficulty not in AI_DIFFICULTY_IDS:
                    difficulty = DEFAULT_AI_DIFFICULTY
                engine = Flip7Game(
                    ws["players"], mode="online", rng=random.Random(),
                    extras={"join_code": ws["join_code"], "max_players": ws["max_players"],
                            "ai_count": ai_count, "ai_difficulty": difficulty},
                )
                with conn:
                    conn.execute("UPDATE games SET state_json = ?, status = 'playing', updated_at = ? WHERE id = ?",
                                 (json.dumps(engine.to_dict(), ensure_ascii=False), db.now_iso(), game_id))
                return jsonify(_engine_response(conn, game_id, engine, row["host_user_id"], user))
            finally:
                conn.close()

    @app.post("/api/rooms/<game_id>/dismiss")
    def dismiss_room(game_id: str):
        """房主解散尚未开局的真人房，其他入座玩家下次轮询会得到 410 提示。"""
        user, _ = _auth()
        with game_lock:
            conn = get_db()
            try:
                row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
                if row is None:
                    raise ApiError("房间不存在", 404)
                if row["status"] == "dissolved":
                    raise ApiError("房间已解散", 410)
                if row["status"] != "waiting":
                    raise ApiError("牌局已经开始，无法解散房间", 409)
                ws = json.loads(row["state_json"])
                if ws.get("host_user_id") != user["id"]:
                    raise ApiError("只有房主可以解散房间", 403)
                with conn:
                    conn.execute("UPDATE games SET status = 'dissolved', updated_at = ? WHERE id = ?",
                                 (db.now_iso(), game_id))
                return jsonify({"ok": True, "dismissed": True})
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
