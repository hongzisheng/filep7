import base64
import json
import os
import sqlite3
import time
from datetime import datetime, timedelta

import pytest

from app import create_app
from db import CN_TZ


@pytest.fixture
def app(tmp_path):
    application = create_app(db_path=str(tmp_path / "test.db"), static_dir=str(tmp_path / "dist"))
    application.config.update(TESTING=True)
    return application


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, nickname, pin="1234"):
    resp = client.post("/api/auth/login", json={"nickname": nickname, "pin": pin})
    return resp


def headers(token):
    return {"Authorization": f"Bearer {token}"}


def json_data(resp, status=200):
    assert resp.status_code == status, resp.get_data(as_text=True)
    return resp.get_json()


def advance_ai(client, h, gid, data, limit=400):
    """推进自动步骤，并替人类玩家处理行动卡目标选择；停在人类回合或轮次/终局界面。"""
    for _ in range(limit):
        st = data["state"]
        if st["phase"] in ("round_over", "game_over"):
            return data
        aw = st.get("awaiting")
        if st["can_auto"]:
            data = json_data(client.post(f"/api/games/{gid}/advance", headers=h))
            continue
        if aw and aw["type"] == "action_target" and aw["owner_idx"] == data["viewer"]["player_idx"]:
            target = aw["eligible"][0]
            data = json_data(client.post(f"/api/games/{gid}/target", headers=h, json={"target_idx": target}))
            continue
        return data
    raise AssertionError("advance loop exceeded limit")


def test_login_daily_beans_stats_and_leaderboard(app, client):
    # 新用户首次登录：自动注册并领取 200 豆子
    r = login(client, "Alice", "1234")
    d = json_data(r)
    assert d["is_new"] is True and d["daily_claimed"] is True and d["daily_amount"] == 200
    assert d["user"]["beans"] == 200 and d["user"]["claimed_today"] is True
    token = d["token"]

    # 大小写不敏感复用账号；当天再次登录不重复发豆
    d2 = json_data(login(client, "alice", "1234"))
    assert d2["is_new"] is False and d2["daily_claimed"] is False and d2["user"]["beans"] == 200
    assert d2["token"] != token

    # 口令错误
    r = login(client, "Alice", "0000")
    assert r.status_code == 401 and "口令不正确" in r.get_json()["error"]

    # 参数校验
    assert login(client, "A", "1234").status_code == 400
    assert login(client, "ValidName", "12").status_code == 400

    h = headers(token)
    me = json_data(client.get("/api/auth/me", headers=h))
    assert me["user"]["nickname"] == "Alice" and me["user"]["claimed_today"] is True

    # 当天手动领取：不再发放
    d3 = json_data(client.post("/api/auth/daily-claim", headers=h))
    assert d3["claimed"] is False and d3["amount"] == 0 and d3["user"]["beans"] == 200

    # 模拟跨天：把上次领取日改为过去，再领取应 +200
    conn = sqlite3.connect(app.config["DB_PATH"])
    with conn:
        conn.execute("UPDATE users SET last_claim_date = '2000-01-01' WHERE nickname = 'Alice'")
    conn.close()
    d4 = json_data(client.post("/api/auth/daily-claim", headers=h))
    assert d4["claimed"] is True and d4["amount"] == 200 and d4["user"]["beans"] == 400

    board = json_data(client.get("/api/leaderboard"))
    assert board["type"] == "beans"
    assert board["leaders"][0]["nickname"] == "Alice" and board["leaders"][0]["beans"] == 400
    assert board["leaders"][0]["position"] == 1
    assert board["leaders"][0]["rank"]["label"] == "黑铁 IV"
    assert client.get("/api/leaderboard?type=unknown").status_code == 400

    # 退出后令牌失效
    json_data(client.post("/api/auth/logout", headers=h))
    r = client.get("/api/auth/me", headers=h)
    assert r.status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_ai_game_full_flow_settlement_and_beans(app, client):
    d = json_data(login(client, "挑战者", "2468"))
    token, user = d["token"], d["user"]
    h = headers(token)

    # 非法 AI 人数
    assert client.post("/api/games/ai", headers=h, json={"ai_count": 0}).status_code == 400
    assert client.post("/api/games/ai", headers=h, json={"ai_count": 4}).status_code == 400
    assert client.post("/api/games/ai", headers=h, json={"ai_count": True}).status_code == 400
    assert client.post("/api/games/ai", json={"ai_count": 1}).status_code == 401

    r = client.post("/api/games/ai", headers=h, json={"ai_count": 2})
    data = json_data(r, 201)
    gid = data["game_id"]
    st = data["state"]
    assert st["mode"] == "ai" and st["phase"] == "opening" and st["round_no"] == 1
    assert "deck" not in st and "opening_queue" not in st and "action_queue" not in st
    assert len(st["players"]) == 3 and st["players"][0]["is_ai"] is False
    assert {p["avatar"] for p in st["players"][1:]} == {"🦊", "🦉"}
    assert st["viewer_idx"] == 0 and data["viewer"]["player_idx"] == 0
    assert st["deck_count"] == 94 and st["can_auto"] is True
    assert any(e["type"] == "round_start" for e in st["events"])
    # 开局时不能直接抽牌或停牌
    assert client.post(f"/api/games/{gid}/hit", headers=h).status_code == 409

    guard = 0
    while data["state"]["phase"] != "game_over":
        guard += 1
        assert guard < 300
        data = advance_ai(client, h, gid, data)
        st = data["state"]
        if st["phase"] == "game_over":
            break
        if st["phase"] == "round_over":
            # 每轮结束时：牌堆 + 弃牌区 = 94，且尚未抽完
            assert st["deck_count"] > 0
            assert st["deck_count"] + st["discard_counts"]["total"] == 94
            # 新一轮开始前不能抽牌
            assert client.post(f"/api/games/{gid}/hit", headers=h).status_code == 409
            data = json_data(client.post(f"/api/games/{gid}/next-round", headers=h))
            assert data["state"]["phase"] == "opening" and data["state"]["round_no"] >= 2
            continue
        aw = st["awaiting"]
        assert aw and aw["type"] == "turn" and aw["player_idx"] == 0, (st["phase"], aw)
        # 人类玩家统一选择停牌，让 AI 打完剩余对局
        data = json_data(client.post(f"/api/games/{gid}/stay", headers=h))

    st = data["state"]
    assert st["phase"] == "game_over" and st["deck_count"] == 0
    assert st["discard_counts"]["total"] == 94
    assert len(st["discard_rounds"]) == st["round_no"]
    for rd in st["discard_rounds"]:
        assert rd["total"] == len(rd["numbers"]) + len(rd["modifiers"]) + len(rd["actions"])
    assert len(st["events"]) <= 120

    settle = st["settlement"]
    assert settle["settled"] is True
    # 含 AI：不发豆子、不计段位
    assert settle["has_ai"] is True and settle["ranked"] is False and settle["prize_pool"] == 0
    assert settle["winners"] and all(w["total"] == settle["winning_score"] for w in settle["winners"])
    assert settle["awarded"] == [{"player_idx": 0, "user_id": user["id"], "name": "挑战者", "amount": 0}]
    assert data["viewer"]["beans"] == 200
    # 每个玩家总分 = 各轮得分之和
    for i, p in enumerate(st["players"]):
        assert p["total"] == sum(r["scores"][i]["round_score"] for r in st["history"])
        assert p["status"] != "active"
    # AI 没有豆子账户
    assert all(w["user_id"] is None for w in settle["winners"] if w["is_ai"])

    # 终局后不能继续操作，也不能重复结算
    assert client.post(f"/api/games/{gid}/next-round", headers=h).status_code == 409
    assert client.post(f"/api/games/{gid}/advance", headers=h).status_code == 200
    again = json_data(client.get(f"/api/games/{gid}", headers=h))
    assert again["state"]["settled"] is True
    assert again["viewer"]["beans"] == data["viewer"]["beans"]
    human_won = any(w["player_idx"] == 0 for w in settle["winners"])
    me = json_data(client.get("/api/auth/me", headers=h))
    assert me["user"]["beans"] == data["viewer"]["beans"]
    assert me["user"]["games"] == 1
    assert me["user"]["wins"] == (1 if human_won else 0)
    # 完成一局后，为当前出战角色增加好感度
    assert len(settle["affinity_gained"]) == 1
    aff = settle["affinity_gained"][0]
    assert aff["user_id"] == user["id"] and aff["character_id"] == "cat"
    assert aff["amount"] == (50 if human_won else 30)
    conn = sqlite3.connect(app.config["DB_PATH"])
    try:
        row = conn.execute("SELECT affinity FROM user_characters WHERE user_id=? AND character_id='cat'",
                           (user["id"],)).fetchone()
        assert row and row[0] == aff["amount"]
    finally:
        conn.close()


def test_online_room_full_game_two_humans(client):
    host = json_data(login(client, "房主阿七", "1111"))
    guest = json_data(login(client, "客人小八", "2222"))
    stranger = json_data(login(client, "路人丙", "3333"))
    hh, hg, hs = headers(host["token"]), headers(guest["token"]), headers(stranger["token"])
    host_uid, guest_uid = host["user"]["id"], guest["user"]["id"]

    # 建房
    assert client.post("/api/rooms", headers=hh, json={"max_players": 5}).status_code == 400
    room = json_data(client.post("/api/rooms", headers=hh, json={"max_players": 2}), 201)
    gid, code = room["game_id"], room["state"]["join_code"]
    assert len(code) == 6 and room["state"]["phase"] == "waiting"
    assert room["viewer"]["is_host"] is True and room["viewer"]["player_idx"] == 0
    assert room["state"]["host_name"] == "房主阿七" and room["state"]["max_players"] == 2
    # 房间号唯一
    room2 = json_data(client.post("/api/rooms", headers=hh, json={"max_players": 4}), 201)
    assert room2["state"]["join_code"] != code

    # 只有一人时不能开局
    assert client.post(f"/api/games/{gid}/start", headers=hh).status_code == 409

    # 房主看等待房间
    w = json_data(client.get(f"/api/games/{gid}", headers=hh))
    assert w["state"]["phase"] == "waiting" and w["state"]["awaiting"]["type"] == "waiting"

    # 输入错误 / 不存在的房间码
    assert client.post("/api/rooms/join", headers=hg, json={"code": "ZZZZZZ"}).status_code == 404

    # 客人加入（大小写不敏感）
    joined = json_data(client.post("/api/rooms/join", headers=hg, json={"code": code.lower()}))
    assert joined["viewer"]["player_idx"] == 1 and len(joined["state"]["players"]) == 2
    # 重复加入不会占新座位
    joined_again = json_data(client.post("/api/rooms/join", headers=hg, json={"code": code}))
    assert len(joined_again["state"]["players"]) == 2

    # 满员后第三人无法加入，非成员无法查看
    r = client.post("/api/rooms/join", headers=hs, json={"code": code})
    assert r.status_code == 409 and "坐满" in r.get_json()["error"]
    assert client.get(f"/api/games/{gid}", headers=hs).status_code == 403

    # 非房主不能开局
    r = client.post(f"/api/games/{gid}/start", headers=hg)
    assert r.status_code == 403

    data = json_data(client.post(f"/api/games/{gid}/start", headers=hh))
    st = data["state"]
    assert st["phase"] == "opening" and st["mode"] == "online" and len(st["players"]) == 2
    assert st["join_code"] == code and "deck" not in st
    host_idx = data["viewer"]["player_idx"]
    assert host_idx in (0, 1)

    # 通过一手“全停牌”把整局打完，两名真人客户端轮流操作
    actor_headers = {0: hh if host_idx == 0 else hg, 1: hg if host_idx == 0 else hh}
    guard = 0
    while data["state"]["phase"] != "game_over":
        guard += 1
        assert guard < 400, data["state"]["phase"]
        st = data["state"]
        if st["can_auto"]:
            data = json_data(client.post(f"/api/games/{gid}/advance", headers=hh))
            continue
        aw = st["awaiting"]
        if st["phase"] == "round_over":
            assert st["deck_count"] + st["discard_counts"]["total"] == 94
            data = json_data(client.post(f"/api/games/{gid}/next-round", headers=hh))
            continue
        if aw["type"] == "turn":
            actor = aw["player_idx"]
            data = json_data(client.post(f"/api/games/{gid}/stay", headers=actor_headers[actor]))
            continue
        if aw["type"] == "action_target":
            actor = aw["owner_idx"]
            data = json_data(client.post(f"/api/games/{gid}/target", headers=actor_headers[actor],
                                         json={"target_idx": aw["eligible"][0]}))
            continue
        raise AssertionError(f"unexpected state {st['phase']} {aw}")

    st = data["state"]
    settle = st["settlement"]
    assert settle["settled"] is True and settle["has_ai"] is False and settle["prize_pool"] == 100
    assert st["discard_counts"]["total"] == 94 and st["deck_count"] == 0
    assert len(settle["winners"]) >= 1
    # 纯真人 2 人：胜者 +100，败者 -100，严格零和
    host_view = json_data(client.get(f"/api/games/{gid}", headers=hh))
    guest_view = json_data(client.get(f"/api/games/{gid}", headers=hg))
    host_won = any(w["user_id"] == host_uid for w in settle["winners"])
    assert host_view["viewer"]["beans"] == 200 + (100 if host_won else -100)
    assert guest_view["viewer"]["beans"] == 200 + (-100 if host_won else 100)
    assert len(settle["awarded"]) == 2
    assert sum(a["amount"] for a in settle["awarded"]) == 0
    # 房主身份在开局后仍保留，成员可读取终局
    assert {a["user_id"] for a in settle["awarded"]} == {host_uid, guest_uid}
    guest_won = any(w["user_id"] == guest_uid for w in settle["winners"])
    me_host = json_data(client.get("/api/auth/me", headers=hh))["user"]
    me_guest = json_data(client.get("/api/auth/me", headers=hg))["user"]
    assert me_host["games"] == 1 and me_guest["games"] == 1
    assert me_host["wins"] == (1 if host_won else 0)
    assert me_guest["wins"] == (1 if guest_won else 0)


def test_api_errors_and_spa_fallback(app, client):
    r = client.get("/api/not-exist")
    assert r.status_code == 404 and r.is_json and "error" in r.get_json()
    r = client.get("/api/games/doesnotexist")
    assert r.status_code == 401  # 未登录优先返回 401
    d = json_data(login(client, "错误测试", "1234"))
    assert client.get("/api/games/doesnotexist", headers=headers(d["token"])).status_code == 404
    assert client.post("/api/games/doesnotexist/hit", headers=headers(d["token"])).status_code == 404
    # 没有构建前端时，根路径给出可读提示
    r = client.get("/")
    assert r.status_code == 200 and "前端尚未构建" in r.get_data(as_text=True)
    assert client.get("/play").status_code == 200
    health = json_data(client.get("/api/health"))
    assert health["ok"] is True and health["deck"] == 94


# 1x1 透明 PNG，用于验证上传头像
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)
TINY_JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQEAYABgAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwcJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/wAALCAABAAEBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAACf/EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AKp//2Q=="
)


def test_profile_read_update_validation_and_persistence(app, client):
    # 未登录访问一律 401
    assert client.get("/api/profile").status_code == 401
    assert client.patch("/api/profile", json={"gender": "male"}).status_code == 401
    assert client.post("/api/profile/avatar", json={"image": "x"}).status_code == 401

    a = json_data(login(client, "Alice", "1234"))
    b = json_data(login(client, "Bob", "5678"))
    h = headers(a["token"])
    hb = headers(b["token"])
    assert a["user"]["avatar"] == "" and a["user"]["gender"] == ""

    prof = json_data(client.get("/api/profile", headers=h))
    assert prof["user"]["nickname"] == "Alice"
    assert prof["stats"]["rank"] == 1 and prof["stats"]["total_players"] == 2 and prof["stats"]["win_rate"] == 0
    assert "🦊" in prof["avatar_presets"] and "" in prof["genders"]

    # 参数校验
    assert client.patch("/api/profile", headers=h, json={}).status_code == 400
    assert client.patch("/api/profile", headers=h, json={"nickname": "A"}).status_code == 400
    assert client.patch("/api/profile", headers=h, json={"nickname": "有 空格"}).status_code == 400
    assert client.patch("/api/profile", headers=h, json={"gender": "unknown"}).status_code == 400
    assert client.patch("/api/profile", headers=h, json={"avatar": "随便写"}).status_code == 400
    assert client.patch("/api/profile", headers=h, json={"avatar": "https://evil.example/x.png"}).status_code == 400

    # 同时修改昵称、性别、预设头像
    upd = json_data(client.patch("/api/profile", headers=h,
                                 json={"nickname": "爱丽丝", "gender": "female", "avatar": "🦊"}))
    assert upd["user"]["nickname"] == "爱丽丝" and upd["user"]["gender"] == "female" and upd["user"]["avatar"] == "🦊"
    me = json_data(client.get("/api/auth/me", headers=h))["user"]
    assert me["nickname"] == "爱丽丝" and me["gender"] == "female" and me["avatar"] == "🦊"

    # 昵称是登录账号：新昵称可正常登录且是同一个账号，旧令牌继续有效
    again = json_data(login(client, "爱丽丝", "1234"))
    assert again["is_new"] is False and again["user"]["id"] == a["user"]["id"]
    assert again["daily_claimed"] is False and again["user"]["beans"] == 200
    # 大小写不同的自身昵称不算冲突
    same = json_data(client.patch("/api/profile", headers=hb, json={"nickname": "bob"}))
    assert same["user"]["nickname"] == "bob"
    # 与别人重名被拒绝
    r = client.patch("/api/profile", headers=hb, json={"nickname": "爱丽丝"})
    assert r.status_code == 409 and "占用" in r.get_json()["error"]
    # 清空头像回到首字母、性别可设保密
    back = json_data(client.patch("/api/profile", headers=h, json={"avatar": "", "gender": "secret"}))
    assert back["user"]["avatar"] == "" and back["user"]["gender"] == "secret"

    # 排行榜带出头像与 id
    json_data(client.patch("/api/profile", headers=h, json={"avatar": "🐼"}))
    board = json_data(client.get("/api/leaderboard"))
    alice_row = next(x for x in board["leaders"] if x["nickname"] == "爱丽丝")
    assert alice_row["avatar"] == "🐼" and alice_row["id"] == a["user"]["id"]

    # AI 对局里的真人头像使用资料头像
    game = json_data(client.post("/api/games/ai", headers=h, json={"ai_count": 1}), 201)
    assert game["state"]["players"][0]["avatar"] == "🐼"
    assert game["state"]["players"][1]["avatar"] == "🦊"

    # 重启服务（重新创建 app）后资料仍在数据库里
    app2 = create_app(db_path=app.config["DB_PATH"], static_dir=app.config["STATIC_DIR"])
    client2 = app2.test_client()
    d2 = json_data(login(client2, "爱丽丝", "1234"))
    assert d2["is_new"] is False
    assert d2["user"]["avatar"] == "🐼" and d2["user"]["gender"] == "secret"
    assert d2["user"]["beans"] == 200 and d2["user"]["id"] == a["user"]["id"]


def test_profile_avatar_upload_cleanup_and_rooms(app, client):
    a = json_data(login(client, "上传测试", "1234"))
    h = headers(a["token"])

    # 非法输入
    assert client.post("/api/profile/avatar", headers=h, json={"image": "not-an-image"}).status_code == 400
    assert client.post("/api/profile/avatar", headers=h,
                       json={"image": "data:image/gif;base64,R0lGODlhAQABAAAAACw="}).status_code == 400
    assert client.post("/api/profile/avatar", headers=h,
                       json={"image": "data:image/png;base64,@@@@"}).status_code == 400
    assert client.post("/api/profile/avatar", headers=h,
                       json={"image": "data:image/png;base64," + base64.b64encode(b"plain text not image").decode()}).status_code == 400
    huge = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * (1024 * 1024 + 10)).decode()
    r = client.post("/api/profile/avatar", headers=h, json={"image": "data:image/png;base64," + huge})
    assert r.status_code == 400 and "太大" in r.get_json()["error"]

    # 上传 PNG
    r = json_data(client.post("/api/profile/avatar", headers=h,
                              json={"image": "data:image/png;base64," + base64.b64encode(TINY_PNG).decode()}))
    url1 = r["user"]["avatar"]
    assert url1.startswith("/api/avatars/u") and url1.endswith(".png")
    name1 = url1.rsplit("/", 1)[-1]
    f1 = os.path.join(app.config["AVATAR_DIR"], name1)
    assert os.path.isfile(f1)
    img = client.get(url1)
    assert img.status_code == 200 and img.data == TINY_PNG and img.mimetype == "image/png"
    assert "max-age" in img.headers.get("Cache-Control", "")
    img.close()  # Windows 下释放文件句柄，避免影响后续清理校验
    # 头像地址可公开访问，无需登录；非法文件名与不存在的文件返回 404
    assert client.get("/api/avatars/evil.png").status_code == 404
    assert client.get("/api/avatars/..%2Ftest.db").status_code == 404
    assert client.get("/api/avatars/u1-aaaaaaaaaaaa.png").status_code == 404

    # 再上传 JPEG：旧文件被清理，新头像生效
    r = json_data(client.post("/api/profile/avatar", headers=h,
                              json={"image": "data:image/jpeg;base64," + base64.b64encode(TINY_JPEG).decode()}))
    url2 = r["user"]["avatar"]
    assert url2 != url1 and url2.endswith(".jpg")
    assert not os.path.exists(f1)
    assert client.get(url1).status_code == 404
    assert client.get(url2).status_code == 200
    f2 = os.path.join(app.config["AVATAR_DIR"], url2.rsplit("/", 1)[-1])
    assert os.path.isfile(f2)

    # AI 对局带入上传的头像地址
    game = json_data(client.post("/api/games/ai", headers=h, json={"ai_count": 1}), 201)
    assert game["state"]["players"][0]["avatar"] == url2

    # 真人房：房主用上传头像，客人用预设头像；客人修改资料后重进房间会同步
    room = json_data(client.post("/api/rooms", headers=h, json={"max_players": 2}), 201)
    assert room["state"]["players"][0]["avatar"] == url2
    gid, code = room["game_id"], room["state"]["join_code"]
    b = json_data(login(client, "房间客人", "4321"))
    hb = headers(b["token"])
    json_data(client.patch("/api/profile", headers=hb, json={"avatar": "🦉"}))
    joined = json_data(client.post("/api/rooms/join", headers=hb, json={"code": code}))
    assert [p["avatar"] for p in joined["state"]["players"]] == [url2, "🦉"]
    json_data(client.patch("/api/profile", headers=hb, json={"avatar": "🐯", "nickname": "新名字客人"}))
    rejoined = json_data(client.post("/api/rooms/join", headers=hb, json={"code": code}))
    assert rejoined["state"]["players"][1]["avatar"] == "🐯"
    assert rejoined["state"]["players"][1]["name"] == "新名字客人"
    started = json_data(client.post(f"/api/games/{gid}/start", headers=h))
    assert [p["avatar"] for p in started["state"]["players"]] == [url2, "🐯"]

    # 换成预设头像：上传文件被清理
    r = json_data(client.patch("/api/profile", headers=h, json={"avatar": "🐸"}))
    assert r["user"]["avatar"] == "🐸"
    assert not os.path.exists(f2)
    assert client.get(url2).status_code == 404


def test_legacy_database_migrates_profile_columns(tmp_path):
    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_path)
    with conn:
        conn.execute(
            "CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, nickname TEXT NOT NULL COLLATE NOCASE UNIQUE, "
            "pin_hash TEXT NOT NULL, beans INTEGER NOT NULL DEFAULT 0, last_claim_date TEXT, "
            "wins INTEGER NOT NULL DEFAULT 0, games INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)"
        )
    cols_before = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
    conn.close()
    assert "avatar" not in cols_before and "gender" not in cols_before

    application = create_app(db_path=str(db_path), static_dir=str(tmp_path / "dist"))
    c = application.test_client()
    d = json_data(login(c, "老用户", "1234"))
    assert d["user"]["avatar"] == "" and d["user"]["gender"] == ""
    h = headers(d["token"])
    upd = json_data(c.patch("/api/profile", headers=h, json={"avatar": "🦊", "gender": "male"}))
    assert upd["user"]["avatar"] == "🦊" and upd["user"]["gender"] == "male"

    conn = sqlite3.connect(db_path)
    cols_after = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
    conn.close()
    assert {"avatar", "gender"} <= cols_after


def test_room_dismiss_by_host(client):
    host = headers(json_data(login(client, "房主小七"))["token"])
    guest = headers(json_data(login(client, "朋友小八"))["token"])
    room = json_data(client.post("/api/rooms", headers=host, json={"max_players": 2}), 201)
    gid, code = room["game_id"], room["state"]["join_code"]
    json_data(client.post("/api/rooms/join", headers=guest, json={"code": code}))

    # 非房主不能解散
    assert client.post(f"/api/rooms/{gid}/dismiss", headers=guest).status_code == 403
    # 房主解散成功
    dismissed = json_data(client.post(f"/api/rooms/{gid}/dismiss", headers=host))
    assert dismissed["ok"] is True and dismissed["dismissed"] is True
    # 重复解散 / 轮询 / 加入均返回明确失败
    assert client.post(f"/api/rooms/{gid}/dismiss", headers=host).status_code == 410
    poll = client.get(f"/api/games/{gid}", headers=guest)
    assert poll.status_code == 410 and "解散" in poll.get_json()["error"]
    assert client.post("/api/rooms/join", headers=guest, json={"code": code}).status_code == 404
    assert client.post(f"/api/games/{gid}/start", headers=host).status_code == 409


def test_online_room_default_four_seats_and_ai_fill(client):
    host = headers(json_data(login(client, "AI房主"))["token"])
    guest = headers(json_data(login(client, "AI朋友"))["token"])
    room = json_data(client.post("/api/rooms", headers=host, json={}), 201)
    gid, code = room["game_id"], room["state"]["join_code"]
    assert room["state"]["max_players"] == 4
    assert len(room["state"]["players"]) == 1
    assert room["state"]["ai_count"] == 0

    # 非房主不能调整 AI 席位
    assert client.post(f"/api/rooms/{gid}/ai-seats", headers=guest, json={"ai_count": 2}).status_code == 403
    assert client.post(f"/api/rooms/{gid}/ai-seats", headers=host, json={"ai_count": 9}).status_code == 400

    # 房主把剩下三个空位设为 AI
    filled = json_data(client.post(f"/api/rooms/{gid}/ai-seats", headers=host, json={"ai_count": 3}))
    assert filled["state"]["ai_count"] == 3
    assert len(filled["state"]["players"]) == 4
    assert [p["is_ai"] for p in filled["state"]["players"]] == [False, True, True, True]
    assert [p["seat"] for p in filled["state"]["players"]] == [0, 1, 2, 3]

    # 真人入座时 AI 自动让位，总席位仍为 4
    joined = json_data(client.post("/api/rooms/join", headers=guest, json={"code": code}))
    assert len(joined["state"]["players"]) == 4
    assert [p["is_ai"] for p in joined["state"]["players"]] == [False, False, True, True]
    assert joined["state"]["ai_count"] == 2

    # 房主可清空 AI 席位
    cleared = json_data(client.post(f"/api/rooms/{gid}/ai-seats", headers=host, json={"ai_count": 0}))
    assert [p["is_ai"] for p in cleared["state"]["players"]] == [False, False]

    # 补回 2 个 AI 后可以直接开局，引擎识别 AI 并计算奖池
    json_data(client.post(f"/api/rooms/{gid}/ai-seats", headers=host, json={"ai_count": 2}))
    started = json_data(client.post(f"/api/games/{gid}/start", headers=host, json={}))
    assert started["state"]["mode"] == "online"
    assert len(started["state"]["players"]) == 4
    assert sum(1 for p in started["state"]["players"] if p["is_ai"]) == 2
    assert client.post(f"/api/rooms/{gid}/ai-seats", headers=host, json={"ai_count": 1}).status_code == 409


def test_gacha_diamonds_characters_and_tasks(app, client):
    from unittest.mock import patch

    d = json_data(login(client, "祈愿玩家"))
    h = headers(d["token"])
    assert d["user"]["diamonds"] == 1620  # 注册赠送 1600 + 今日登录任务 20
    assert d["user"]["owned_characters"] == ["cat", "fox", "owl", "robot"]
    assert d["diamond_claimed"] is True and d["diamond_amount"] == 20

    # 免费角色可装备，未解锁角色不可装备
    assert json_data(client.patch("/api/profile", headers=h, json={"character_id": "fox"}))["user"]["character_id"] == "fox"
    assert client.patch("/api/profile", headers=h, json={"character_id": "sakura"}).status_code == 403

    # 祈愿信息
    info = json_data(client.get("/api/gacha", headers=h))
    assert info["cost"] == 160 and info["until_up_pity"] == 70
    assert info["banner"]["featured"] == "sakura"
    assert [b["featured"] for b in info["banners"]] == ["sakura", "frost", "joker"]
    assert "desc" not in info["banner"]
    assert info["affinity_levels"] == [0, 60, 160, 320, 560]
    assert info["exclusive_skin_label"] == "满好感度专属皮肤"

    # 单抽扣 160，每抽至少 1 蓝色礼物（固定随机值，确保前 60 抽不出角色）
    with patch("random.random", return_value=0.99):
        one = json_data(client.post("/api/gacha/pull", headers=h, json={"count": 1}))
        assert len(one["results"]) == 1 and one["cost"] == 160
        assert any(g["tier"] == "blue" for g in one["results"][0]["gifts"])
        assert one["gacha"]["diamonds"] == d["user"]["diamonds"] - 160

    assert client.post("/api/gacha/pull", headers=h, json={"count": 10}).status_code == 409
    assert client.post("/api/gacha/pull", headers=h, json={"count": 2}).status_code == 400

    # 补足钻石：十连至少 1 个紫色礼物，且每抽都有蓝色礼物；角色出货极低
    conn = sqlite3.connect(app.config["DB_PATH"])
    with conn:
        conn.execute("UPDATE users SET diamonds = 20000 WHERE nickname = '祈愿玩家'")
    conn.close()
    with patch("random.random", return_value=0.99):
        ten = json_data(client.post("/api/gacha/pull", headers=h, json={"count": 10}))
    assert len(ten["results"]) == 10
    assert all(any(g["tier"] == "blue" for g in r["gifts"]) for r in ten["results"])
    # 十连必出紫阶：紫阶礼物或紫阶外观（音乐/牌面/气泡）均可
    assert any(r["purple"] for r in ten["results"])
    assert any(any(g["tier"] == "purple" for g in r["gifts"]) or r["cosmetic"] for r in ten["results"])
    assert all(r["character"] is None for r in ten["results"])
    after = json_data(client.get("/api/gacha", headers=h))
    assert after["until_up_pity"] == 59 and after["total_pulls"] == 11
    assert sum(g["qty"] for g in after["gifts"]) >= 10

    # 第 70 抽必得 UP 角色；所有角色不分星级，重复统一返还 80 钻
    conn = sqlite3.connect(app.config["DB_PATH"])
    with conn:
        conn.execute("UPDATE user_gacha SET up_pity = 69 WHERE user_id = ?", (d["user"]["id"],))
    conn.close()
    assert client.post("/api/gacha/pull", headers=h, json={"count": 1, "banner": "cat"}).status_code == 400
    guarantee = json_data(client.post("/api/gacha/pull", headers=h, json={"count": 1, "banner": "frost"}))
    assert guarantee["results"][0]["is_up"] is True
    char = guarantee["results"][0]["character"]
    assert char["id"] == "frost" and char["is_featured"] is True
    assert "rarity" not in char and "rarity" not in guarantee["gacha"]["characters"][0]
    assert guarantee["gacha"]["until_up_pity"] == 70
    conn = sqlite3.connect(app.config["DB_PATH"])
    with conn:
        for cid in ("sakura", "frost", "joker"):
            conn.execute("INSERT OR IGNORE INTO user_characters(user_id, character_id, obtained_at) "
                         "VALUES(?,?, datetime('now'))", (d["user"]["id"], cid))
        conn.execute("UPDATE user_gacha SET up_pity = 69 WHERE user_id = ?", (d["user"]["id"],))
    conn.close()
    dup = json_data(client.post("/api/gacha/pull", headers=h, json={"count": 1}))
    assert dup["results"][0]["character"]["bonus_diamonds"] == 80

    # 礼物赠送 → 好感度升级 → 解锁姿势与满好感专属皮肤
    cards = json_data(client.get("/api/characters", headers=h))
    cat = next(c for c in cards["owned"] if c["id"] == "cat")
    assert cat["level"] == 1 and cat["skin_unlocked"] is False
    assert client.post("/api/characters/gift", headers=h,
                       json={"character_id": "bunny", "gift_id": "blue_macaron"}).status_code == 403
    assert client.post("/api/characters/pose", headers=h,
                       json={"character_id": "cat", "pose": "wave"}).status_code == 403
    assert client.post("/api/characters/skin", headers=h,
                       json={"character_id": "cat", "skin": "exclusive"}).status_code == 403

    purple = next(g for g in cards["gifts"] if g["tier"] == "purple")
    conn = sqlite3.connect(app.config["DB_PATH"])
    with conn:
        conn.execute(
            "INSERT INTO user_gifts(user_id, gift_id, qty) VALUES(?,?,6) "
            "ON CONFLICT(user_id, gift_id) DO UPDATE SET qty = qty + 6",
            (d["user"]["id"], purple["id"]),
        )
    conn.close()
    for _ in range(6):
        res = json_data(client.post("/api/characters/gift", headers=h,
                                    json={"character_id": "cat", "gift_id": purple["id"]}))
    assert res["character"]["level"] == 5 and res["character"]["skin_unlocked"] is True
    assert json_data(client.post("/api/characters/pose", headers=h,
                                 json={"character_id": "cat", "pose": "wave"}))["character"]["pose"] == "wave"
    skin = json_data(client.post("/api/characters/skin", headers=h,
                                 json={"character_id": "cat", "skin": "exclusive"}))
    assert skin["character"]["skin"] == "exclusive"

    # 每日任务：登录已自动领取，对局计数 + 领取
    tasks = json_data(client.get("/api/tasks", headers=h))
    assert tasks["max_diamonds"] == 60
    login_task = next(t for t in tasks["tasks"] if t["key"] == "login")
    assert login_task["claimed"] is True and login_task["diamonds"] == 20
    play1 = next(t for t in tasks["tasks"] if t["key"] == "play1")
    assert play1["claimable"] is False
    assert client.post("/api/tasks/claim", headers=h, json={"task_key": "play1"}).status_code == 409

    conn = sqlite3.connect(app.config["DB_PATH"])
    with conn:
        conn.execute("UPDATE user_daily SET games = 2 WHERE user_id = ?", (d["user"]["id"],))
    conn.close()
    before = json_data(client.get("/api/tasks", headers=h))["diamonds"]
    c1 = json_data(client.post("/api/tasks/claim", headers=h, json={"task_key": "play1"}))
    assert c1["amount"] == 20 and c1["tasks"]["diamonds"] == before + 20
    c2 = json_data(client.post("/api/tasks/claim", headers=h, json={"task_key": "play2"}))
    assert c2["amount"] == 20 and c2["tasks"]["claimed_total"] == 60
    assert client.post("/api/tasks/claim", headers=h, json={"task_key": "play2"}).status_code == 409


def test_friends_signature_online_status_and_room_invite(app, client):
    a = json_data(login(client, "好友甲", "1234"))
    b = json_data(login(client, "好友乙", "1234"))
    c = json_data(login(client, "陌生人丙", "1234"))
    ha, hb, hc = headers(a["token"]), headers(b["token"]), headers(c["token"])
    aid, bid = a["user"]["id"], b["user"]["id"]

    # 个性签名
    assert json_data(client.post("/api/profile", headers=ha, json={"signature": " 今晚手气一定旺 "}))["user"]["signature"] == "今晚手气一定旺"
    assert client.post("/api/profile", headers=ha, json={"signature": "x" * 80}).status_code == 400
    assert json_data(client.patch("/api/profile", headers=ha, json={"signature": "另一句签名"}))["user"]["signature"] == "另一句签名"
    assert json_data(client.post("/api/profile", headers=ha, json={"signature": " 今晚手气一定旺 "}))["user"]["signature"] == "今晚手气一定旺"

    # 在线状态（心跳）
    assert client.post("/api/heartbeat", headers=hb).status_code == 200
    searched = json_data(client.post("/api/friends/search", headers=ha, json={"query": str(bid)}))["results"]
    assert len(searched) == 1 and searched[0]["id"] == bid and searched[0]["online"] is True
    assert searched[0]["relation"] == "none"
    assert json_data(client.post("/api/friends/search", headers=ha, json={"query": "好友乙"}))["results"][0]["id"] == bid
    assert json_data(client.post("/api/friends/search", headers=ha, json={"query": "不存在的人"}))["results"] == []

    # 搜索不能添加自己；发送申请 → 接受 → 双向好友
    assert client.post("/api/friends/request", headers=ha, json={"user_id": aid}).status_code == 400
    assert client.post("/api/friends/request", headers=ha, json={"user_id": 999999}).status_code == 404
    assert client.post("/api/friends/request", headers=ha, json={"user_id": bid}).status_code == 200
    assert client.post("/api/friends/request", headers=ha, json={"user_id": bid}).status_code == 409
    inc = json_data(client.get("/api/friends", headers=hb))["incoming"]
    assert len(inc) == 1 and inc[0]["id"] == aid
    assert client.post("/api/friends/accept", headers=hb, json={"user_id": aid}).status_code == 200
    fl = json_data(client.get("/api/friends", headers=ha))
    assert [f["id"] for f in fl["friends"]] == [bid]
    assert fl["friends"][0]["signature"] == "" and fl["friends"][0]["online"] is True
    assert fl["online_count"] == 1
    assert json_data(client.get("/api/friends", headers=hb))["friends"][0]["signature"] == "今晚手气一定旺"

    # 离线检测：退出登录后会话删除
    assert client.post("/api/auth/logout", headers=hb).status_code == 200
    assert json_data(client.get("/api/friends", headers=ha))["friends"][0]["online"] is False
    b = json_data(login(client, "好友乙", "1234"))
    hb = headers(b["token"])

    # 创建真人房 → 房主邀请在线好友 → 好友接受入座
    room = json_data(client.post("/api/rooms", headers=ha, json={}), 201)
    gid = room["game_id"]
    assert client.post(f"/api/rooms/{gid}/invite", headers=hc, json={"friend_id": bid}).status_code == 403
    assert client.post(f"/api/rooms/{gid}/invite", headers=ha,
                       json={"friend_id": c["user"]["id"]}).status_code == 403
    inv = json_data(client.post(f"/api/rooms/{gid}/invite", headers=ha, json={"friend_id": bid}), 201)
    assert client.post(f"/api/rooms/{gid}/invite", headers=ha, json={"friend_id": bid}).status_code == 409
    my_invites = json_data(client.get("/api/rooms/invites", headers=hb))["invites"]
    assert len(my_invites) == 1 and my_invites[0]["game_id"] == gid
    assert client.post(f"/api/rooms/invites/{inv['invite_id']}/respond", headers=hc,
                       json={"accept": True}).status_code == 403
    joined = json_data(client.post(f"/api/rooms/invites/{inv['invite_id']}/respond", headers=hb,
                                   json={"accept": True}))
    assert len(joined["state"]["players"]) == 2
    assert any(p["user_id"] == bid for p in joined["state"]["players"])
    assert json_data(client.get("/api/rooms/invites", headers=hb))["invites"] == []

    # 删除好友
    assert client.post("/api/friends/remove", headers=ha, json={"user_id": bid}).status_code == 200
    assert json_data(client.get("/api/friends", headers=ha))["friends"] == []
    assert json_data(client.get("/api/friends", headers=hb))["friends"] == []


def _play_online_to_end(client, gid, actor_headers):
    data = json_data(client.get(f"/api/games/{gid}", headers=actor_headers[0]))
    # 首次开局由调用方完成，这里驱动到终局
    guard = 0
    while data["state"]["phase"] != "game_over":
        guard += 1
        assert guard < 400, data["state"]
        st = data["state"]
        if st["can_auto"]:
            data = json_data(client.post(f"/api/games/{gid}/advance", headers=actor_headers[0]))
            continue
        aw = st["awaiting"]
        if st["phase"] == "round_over":
            data = json_data(client.post(f"/api/games/{gid}/next-round", headers=actor_headers[0]))
            continue
        if aw["type"] == "turn":
            data = json_data(client.post(f"/api/games/{gid}/stay", headers=actor_headers[aw["player_idx"]]))
            continue
        if aw["type"] == "action_target":
            data = json_data(client.post(f"/api/games/{gid}/target", headers=actor_headers[aw["owner_idx"]],
                                         json={"target_idx": aw["eligible"][0]}))
            continue
        raise AssertionError(f"unexpected state {st['phase']} {aw}")
    return data


def test_ranked_lp_win_streak_and_ai_game_exclusion(app, client):
    a = json_data(login(client, "排位甲", "1234"))
    b = json_data(login(client, "排位乙", "1234"))
    ha, hb = headers(a["token"]), headers(b["token"])
    aid, bid = a["user"]["id"], b["user"]["id"]
    assert a["user"]["rank"]["label"] == "黑铁 IV" and a["user"]["rank"]["lp"] == 0

    # 真人房 2 人：胜者 +25 胜点，败者 -25 胜点，严格零和
    room = json_data(client.post("/api/rooms", headers=ha, json={}), 201)
    gid, code = room["game_id"], room["state"]["join_code"]
    json_data(client.post("/api/rooms/join", headers=hb, json={"code": code}))
    data = json_data(client.post(f"/api/games/{gid}/start", headers=ha))
    actor_headers = {0: ha, 1: hb}
    final = _play_online_to_end(client, gid, actor_headers)
    settle = final["state"]["settlement"]
    assert settle["ranked"] is True and len(settle["rank_changes"]) == 2
    changes = {c["user_id"]: c for c in settle["rank_changes"]}
    winner_uid = next(c["user_id"] for c in settle["rank_changes"] if c["won"])
    assert changes[winner_uid]["gain"] == 25 and changes[winner_uid]["streak_bonus"] == 0
    assert changes[winner_uid]["streak"] == 1
    loser_uid = bid if winner_uid == aid else aid
    assert changes[loser_uid]["gain"] == -25 and changes[loser_uid]["streak"] == 0
    assert sum(c["gain"] for c in changes.values()) == 0

    # 人机对战不改豆子与段位
    before_ai = json_data(client.get("/api/auth/me", headers=ha))["user"]
    beans_ai, lp_ai = before_ai["beans"], before_ai["rank_points"]
    ai_game = json_data(client.post("/api/games/ai", headers=ha, json={"ai_count": 1}), 201)
    ai_final = _play_online_to_end(client, ai_game["game_id"], {0: ha})
    assert ai_final["state"]["settlement"]["ranked"] is False
    after_ai = json_data(client.get("/api/auth/me", headers=ha))["user"]
    assert after_ai["beans"] == beans_ai and after_ai["rank_points"] == lp_ai

    # 真人房带 AI 补位也不改豆子与段位
    room3 = json_data(client.post("/api/rooms", headers=ha, json={}), 201)
    gid3, code3 = room3["game_id"], room3["state"]["join_code"]
    json_data(client.post("/api/rooms/join", headers=hb, json={"code": code3}))
    json_data(client.post(f"/api/rooms/{gid3}/ai-seats", headers=ha, json={"ai_count": 1}))
    json_data(client.post(f"/api/games/{gid3}/start", headers=ha))
    final3 = _play_online_to_end(client, gid3, actor_headers)
    assert final3["state"]["settlement"]["has_ai"] is True
    assert final3["state"]["settlement"]["ranked"] is False
    assert all(a["amount"] == 0 for a in final3["state"]["settlement"]["awarded"])
    after_mix = json_data(client.get("/api/auth/me", headers=ha))["user"]
    assert after_mix["beans"] == beans_ai and after_mix["rank_points"] == lp_ai


def test_leaderboard_rank_tab_ordering(app, client):
    a = json_data(login(client, "段位榜甲", "1234"))
    b = json_data(login(client, "段位榜乙", "1234"))
    c = json_data(login(client, "段位榜丙", "1234"))
    aid, bid, cid = a["user"]["id"], b["user"]["id"], c["user"]["id"]
    conn = sqlite3.connect(app.config["DB_PATH"])
    with conn:
        conn.execute("UPDATE users SET beans = 9999, rank_points = 0 WHERE id = ?", (cid,))
        conn.execute("UPDATE users SET beans = 200, rank_points = 260 WHERE id = ?", (aid,))
        conn.execute("UPDATE users SET beans = 200, rank_points = 120 WHERE id = ?", (bid,))
    conn.close()

    beans = json_data(client.get("/api/leaderboard?type=beans"))["leaders"]
    assert [x["id"] for x in beans][:3] == [cid, aid, bid]
    assert [x["position"] for x in beans] == list(range(1, len(beans) + 1))
    assert all(isinstance(x["rank"], dict) and "label" in x["rank"] for x in beans)

    ranks = json_data(client.get("/api/leaderboard?type=rank"))["leaders"]
    assert [x["id"] for x in ranks][:3] == [aid, bid, cid]
    assert ranks[0]["rank"]["label"] == "黑铁 II" and ranks[0]["rank"]["points"] == 260
    assert ranks[1]["rank"]["label"] == "黑铁 III" and ranks[1]["rank"]["points"] == 120
    assert [x["position"] for x in ranks] == list(range(1, len(ranks) + 1))


def test_cosmetic_purple_guarantee_and_equip(app, client):
    u = json_data(login(client, "外观收藏家", "1234"))
    h = headers(u["token"])
    assert u["user"]["equipped"] == {"music": "default", "card": "default", "table": "default", "bubble": "default"}

    bag = json_data(client.get("/api/bag", headers=h))
    cats = {c["id"] for c in bag["categories"]}
    assert cats == {"music", "card", "table", "bubble"}
    assert bag["owned_items"] == []
    assert len([i for i in bag["items"] if i["category"] == "music"]) >= 5
    assert len([i for i in bag["items"] if i["category"] == "card"]) >= 4
    assert len([i for i in bag["items"] if i["category"] == "table"]) >= 6
    assert len([i for i in bag["items"] if i["category"] == "bubble"]) >= 5

    # 未拥有的道具不能装备；默认样式随时可用
    assert client.post("/api/bag/equip", headers=h,
                       json={"category": "music", "item_id": "music_starlight"}).status_code == 403
    assert client.post("/api/bag/equip", headers=h,
                       json={"category": "music", "item_id": "default"}).status_code == 200
    assert client.post("/api/bag/equip", headers=h,
                       json={"category": "music", "item_id": "card_spider"}).status_code == 400

    # 给足钻石，十连必出紫阶（紫阶礼物或紫阶外观）
    conn = sqlite3.connect(app.config["DB_PATH"])
    with conn:
        conn.execute("UPDATE users SET diamonds = 100000 WHERE id = ?", (u["user"]["id"],))
    conn.close()
    # 十连必紫，但紫阶可能是礼物而非外观；多次十连直到抽到新外观
    pulled = []
    saw_purple = False
    for _ in range(20):
        results = json_data(client.post("/api/gacha/pull", headers=h, json={"count": 10}))["results"]
        saw_purple = saw_purple or any(r["purple"] for r in results)
        pulled = [r["cosmetic"] for r in results if r["cosmetic"]]
        if pulled:
            break
    assert saw_purple and pulled
    item = pulled[0]
    assert item["category"] in cats and item["is_new"] is True

    # 装备刚抽到的外观，并在 auth/me 与 bag 中回读
    eq = json_data(client.post("/api/bag/equip", headers=h,
                               json={"category": item["category"], "item_id": item["id"]}))
    assert eq["equipped"][item["category"]] == item["id"]
    assert eq["user"]["equipped"][item["category"]] == item["id"]
    assert item["id"] in json_data(client.get("/api/bag", headers=h))["owned_items"]
    assert json_data(client.get("/api/auth/me", headers=h))["user"]["equipped"][item["category"]] == item["id"]

    # 重复抽取返还钻石
    conn = sqlite3.connect(app.config["DB_PATH"])
    with conn:
        conn.execute("UPDATE users SET diamonds = 100000 WHERE id = ?", (u["user"]["id"],))
    conn.close()
    found_dup = False
    for _ in range(20):
        batch = json_data(client.post("/api/gacha/pull", headers=h, json={"count": 10}))["results"]
        dup = [r["cosmetic"] for r in batch if r["cosmetic"] and not r["cosmetic"]["is_new"]]
        if dup:
            assert dup[0]["bonus_diamonds"] == 40
            found_dup = True
            break
    assert found_dup


def test_friend_and_game_chat(app, client):
    a = json_data(login(client, "聊天气甲", "1234"))
    b = json_data(login(client, "聊天气乙", "1234"))
    c = json_data(login(client, "聊天气丙", "1234"))
    ha, hb, hc = headers(a["token"]), headers(b["token"]), headers(c["token"])
    aid, bid = a["user"]["id"], b["user"]["id"]

    assert client.post("/api/chat/send", headers=ha,
                       json={"scope": "friend", "target_id": bid, "text": "在吗"}).status_code == 403
    assert client.post("/api/friends/request", headers=ha, json={"user_id": bid}).status_code == 200
    assert client.post("/api/friends/accept", headers=hb, json={"user_id": aid}).status_code == 200

    # 好友私聊发送与拉取，未读计数与已读mark
    sent = json_data(client.post("/api/chat/send", headers=ha,
                                 json={"scope": "friend", "target_id": bid, "text": "今晚来一局？"}), 201)["message"]
    assert sent["sender_id"] == aid and sent["sender_bubble"] == "default"
    assert client.post("/api/chat/send", headers=ha,
                       json={"scope": "friend", "target_id": bid, "text": " "}).status_code == 400
    assert client.post("/api/chat/send", headers=ha,
                       json={"scope": "friend", "target_id": bid, "text": "x" * 121}).status_code == 400
    assert client.get(f"/api/chat/friend/{aid}", headers=hc).status_code == 403
    unread = json_data(client.get("/api/chat/unread", headers=hb))
    assert unread["friends"][str(aid)] == 1 and unread["total"] == 1
    convo = json_data(client.get(f"/api/chat/friend/{aid}", headers=hb))["messages"]
    assert len(convo) == 1 and convo[0]["text"] == "今晚来一局？"
    assert json_data(client.get("/api/chat/unread", headers=hb))["total"] == 0

    # 真人房聊天：仅房间参与者可发可读，等待房也能聊
    room = json_data(client.post("/api/rooms", headers=ha, json={}), 201)
    gid, code = room["game_id"], room["state"]["join_code"]
    assert client.post("/api/chat/send", headers=hb,
                       json={"scope": "game", "game_id": gid, "text": "抢座"}).status_code == 403
    json_data(client.post("/api/rooms/join", headers=hb, json={"code": code}))
    msg = json_data(client.post("/api/chat/send", headers=hb,
                                json={"scope": "game", "game_id": gid, "text": "我来了"}), 201)["message"]
    assert msg["sender_id"] == bid
    assert client.get(f"/api/chat/game/{gid}", headers=hc).status_code == 403
    assert json_data(client.get(f"/api/chat/unread", headers=ha))["games"][gid] == 1
    assert json_data(client.get(f"/api/chat/game/{gid}", headers=ha))["messages"][0]["text"] == "我来了"
    assert json_data(client.get(f"/api/chat/unread", headers=ha))["games"] == {}


def test_online_turn_timer_takeover_and_resume(app, client):
    """两名真人房开启 15 秒倒计时，超时后机器人接管并持续托管，用户点击后解除。"""
    host = json_data(login(client, "计时房主", "1111"))
    guest = json_data(login(client, "计时客人", "2222"))
    hh, hg = headers(host["token"]), headers(guest["token"])
    huid, guid = host["user"]["id"], guest["user"]["id"]

    # 纯人机局不启用倒计时
    solo = json_data(client.post("/api/games/ai", headers=hh, json={"ai_count": 1}), 201)
    assert not solo["state"].get("timer_enabled")

    room = json_data(client.post("/api/rooms", headers=hh, json={"max_players": 2}), 201)
    gid, code = room["game_id"], room["state"]["join_code"]
    json_data(client.post("/api/rooms/join", headers=hg, json={"code": code}))
    data = json_data(client.post(f"/api/games/{gid}/start", headers=hh))
    # 推进到某位真人需要操作的时刻
    for _ in range(40):
        st = data["state"]
        if st["phase"] in ("round_over", "game_over"):
            break
        if st["awaiting"] and st["awaiting"]["type"] in ("turn", "action_target"):
            break
        data = json_data(client.post(f"/api/games/{gid}/advance", headers=hh))
    st = data["state"]
    assert st["awaiting"] and st["awaiting"]["type"] in ("turn", "action_target")
    assert st["timer_enabled"] is True
    assert isinstance(st["turn_deadline"], (int, float))
    assert 13 <= st["turn_deadline"] - time.time() <= 16
    owner_idx = st["awaiting"].get("player_idx", st["awaiting"].get("owner_idx"))
    owner_uid = huid if owner_idx == 0 else guid

    # 把服务端截止时间改为过去，模拟 15 秒未操作
    conn = sqlite3.connect(app.config["DB_PATH"])
    try:
        row = conn.execute("SELECT state_json FROM games WHERE id = ?", (gid,)).fetchone()
        state = json.loads(row[0])
        state["turn_deadline"] = time.time() - 1
        conn.execute("UPDATE games SET state_json = ? WHERE id = ?",
                     (json.dumps(state, ensure_ascii=False), gid))
        conn.commit()
    finally:
        conn.close()

    # 轮询触发超时托管：当前操作由机器人完成，该用户加入托管名单
    polled = json_data(client.get(f"/api/games/{gid}", headers=hh))
    assert owner_uid in polled["state"]["auto_players"]
    assert any(e["type"] == "auto_takeover" for e in polled["state"]["events"])
    assert polled["state"]["awaiting"] is None or polled["state"]["awaiting"]["type"] != "turn" \
        or polled["state"]["players"][polled["state"]["awaiting"]["player_idx"]]["user_id"] != owner_uid

    # 托管期间该用户不能手动操作，点击牌桌 /resume 后解除托管
    oh = hh if owner_uid == huid else hg
    resumed = json_data(client.post(f"/api/games/{gid}/resume", headers=oh))
    assert owner_uid not in resumed["state"]["auto_players"]
    assert any(e["type"] == "auto_resume" for e in resumed["state"]["events"])


def test_human_bean_deltas_zero_sum_and_caps():
    from app import human_bean_deltas

    # 2 人：胜者 +100，败者 -100
    assert human_bean_deltas([80, 20]) == [100, -100]
    # 3 人：第二名分数占比越低，扣得越多；严格零和，第三名最多 -200
    a = human_bean_deltas([200, 100, 0])
    b = human_bean_deltas([200, 30, 0])
    assert sum(a) == 0 and sum(b) == 0
    assert a[0] > 0 and b[0] > a[0]
    assert a[1] == 0 and b[1] < a[1] and b[1] > -200
    assert a[2] == -200 and b[2] == -200
    assert all(-200 <= d <= 400 for d in human_bean_deltas([200, 0, 0]))
    assert human_bean_deltas([100, 99, 98])[0] >= human_bean_deltas([100, 99, 98])[1]
    # 4 人：一二名加分，三四名扣分，第一≈第四、第二≈第三，严格零和
    for scores in ([200, 100, 30, 0], [300, 150, 20, 0], [120, 110, 90, 80]):
        d = human_bean_deltas(scores)
        assert len(d) == 4 and sum(d) == 0
        assert d[0] >= d[1] > 0 > d[2] >= d[3]
        assert d[0] == -d[3] and d[1] == -d[2]
        assert min(d) >= -200 and max(d) <= 400
    # 平分不产生豆子变化
    assert human_bean_deltas([50, 50, 50]) == [0, 0, 0]


def test_calculator_items_gacha_bag_use(client):
    d = json_data(login(client, "概率道具玩家", "1234"))
    h = headers(d["token"])
    uid = d["user"]["id"]
    assert d["user"]["calc_active"] is False

    bag0 = json_data(client.get("/api/bag", headers=h))
    assert bag0["calc_active"] is False and bag0["calc_items"] == []
    assert len(bag0["calculators"]) == 5
    assert {i["tier"] for i in bag0["calculators"] if i["days"] != 30} == {"blue"}
    assert next(i["tier"] for i in bag0["calculators"] if i["days"] == 30) == "purple"

    # 尚未获得时不能使用
    assert client.post("/api/bag/use", headers=h, json={"item_id": "calc_1d"}).status_code == 403
    assert client.post("/api/bag/use", headers=h, json={"item_id": "unknown"}).status_code == 400

    # 连续单抽直到拿到计算器道具（蓝阶 35% 概率，30 次几乎必中）
    got = None
    conn = sqlite3.connect(client.application.config["DB_PATH"])
    with conn:
        conn.execute("UPDATE users SET diamonds = 10000 WHERE id = ?", (uid,))
    conn.close()
    for _ in range(30):
        res = json_data(client.post("/api/gacha/pull", headers=h, json={"count": 1}))
        calcs = [r["calculator"] for r in res["results"] if r.get("calculator")]
        if calcs:
            got = calcs[0]
            break
    assert got is not None and got["id"].startswith("calc_")

    bag1 = json_data(client.get("/api/bag", headers=h))
    assert any(i["id"] == got["id"] for i in bag1["calc_items"])
    used = json_data(client.post("/api/bag/use", headers=h, json={"item_id": got["id"]}))
    assert used["ok"] is True and used["used"]["id"] == got["id"]
    assert used["user"]["calc_active"] is True and used["bag"]["calc_active"] is True
    assert not any(i["id"] == got["id"] for i in used["bag"]["calc_items"])
    # 有效期按天数顺延
    days = next(i["days"] for i in bag0["calculators"] if i["id"] == got["id"])
    exp = datetime.fromisoformat(used["expires_at"])
    assert exp > datetime.now(CN_TZ) + timedelta(days=days - 1)


def test_ai_game_pause_quit_and_resume(client):
    d = json_data(login(client, "暂离玩家", "1234"))
    h = headers(d["token"])
    assert json_data(client.get("/api/games/resumable", headers=h))["game"] is None

    created = json_data(client.post("/api/games/ai", headers=h, json={"ai_count": 1}), 201)
    gid = created["game_id"]
    advance_ai(client, h, gid, created)

    # 暂离：保留牌局，可在首页/开始游戏页找回
    paused = json_data(client.post(f"/api/games/{gid}/pause", headers=h))
    assert paused["ok"] is True and paused["paused"] is True
    res = json_data(client.get("/api/games/resumable", headers=h))
    assert res["game"] and res["game"]["id"] == gid and "暂离" in res["game"]["label"]
    g = json_data(client.get(f"/api/games/{gid}", headers=h))
    assert g["paused"] is True and g["state"]["phase"] != "game_over"

    # 重新进入后解除暂离标记
    resumed = json_data(client.post(f"/api/games/{gid}/resume", headers=h))
    assert resumed["paused"] is False
    assert json_data(client.get("/api/games/resumable", headers=h))["game"] is None

    # 再次暂离后直接退出游戏：牌局结束且无法再进入
    json_data(client.post(f"/api/games/{gid}/pause", headers=h))
    quitted = json_data(client.post(f"/api/games/{gid}/quit", headers=h))
    assert quitted["ok"] is True
    failed = client.get(f"/api/games/{gid}", headers=h)
    assert failed.status_code == 410 and "退出" in failed.get_json()["error"]
    assert client.post(f"/api/games/{gid}/hit", headers=h).status_code == 410
    assert json_data(client.get("/api/games/resumable", headers=h))["game"] is None
    assert json_data(client.post(f"/api/games/{gid}/quit", headers=h))["ok"] is True

    # 真人房不支持这两个人机专用接口
    room = json_data(client.post("/api/rooms", headers=h, json={"max_players": 4, "ai_count": 0}), 201)
    rid = room["game_id"]
    assert client.post(f"/api/games/{rid}/pause", headers=h).status_code == 409
    assert client.post(f"/api/games/{rid}/quit", headers=h).status_code == 409


def test_ai_difficulty_settings(client):
    """AI 难度：人机局与真人房 AI 席位都支持 入门级/熟练级/大师级，非法值拒绝。"""
    d = json_data(login(client, "难度测试员", "1234"))
    h = headers(d["token"])
    assert client.post("/api/games/ai", headers=h, json={"ai_count": 1, "difficulty": "god"}).status_code == 400

    # 不传难度时默认熟练级
    g0 = json_data(client.post("/api/games/ai", headers=h, json={"ai_count": 2}), 201)
    assert g0["state"]["ai_difficulty"] == "skilled"
    assert [p["difficulty"] for p in g0["state"]["players"]] == [None, "skilled", "skilled"]

    # 指定大师级
    g1 = json_data(client.post("/api/games/ai", headers=h, json={"ai_count": 1, "difficulty": "master"}), 201)
    assert g1["state"]["ai_difficulty"] == "master"
    assert g1["state"]["players"][0]["difficulty"] is None
    assert g1["state"]["players"][1]["difficulty"] == "master"

    # 真人房空位补 AI 也带难度
    room = json_data(client.post("/api/rooms", headers=h, json={"max_players": 3, "ai_count": 1, "difficulty": "beginner"}), 201)
    rid = room["game_id"]
    assert room["state"]["ai_difficulty"] == "beginner"
    assert [p["difficulty"] for p in room["state"]["players"] if p["is_ai"]] == ["beginner"]

    upd = json_data(client.post(f"/api/rooms/{rid}/ai-seats", headers=h, json={"ai_count": 2, "difficulty": "master"}))
    assert upd["state"]["ai_difficulty"] == "master"
    assert [p["difficulty"] for p in upd["state"]["players"] if p["is_ai"]] == ["master", "master"]
    assert client.post(f"/api/rooms/{rid}/ai-seats", headers=h, json={"ai_count": 2, "difficulty": "bad"}).status_code == 400

    # 只调整人数时保留原难度
    upd2 = json_data(client.post(f"/api/rooms/{rid}/ai-seats", headers=h, json={"ai_count": 1}))
    assert upd2["state"]["ai_difficulty"] == "master"
    assert [p["difficulty"] for p in upd2["state"]["players"] if p["is_ai"]] == ["master"]

    # 开局后沿用房主设置的难度
    json_data(client.post(f"/api/rooms/{rid}/ai-seats", headers=h, json={"ai_count": 2, "difficulty": "beginner"}))
    started = json_data(client.post(f"/api/games/{rid}/start", headers=h))
    assert started["state"]["ai_difficulty"] == "beginner"
    assert [p["difficulty"] for p in started["state"]["players"] if p["is_ai"]] == ["beginner", "beginner"]


def _force_turn_deadline(app, gid, uid):
    conn = sqlite3.connect(app.config["DB_PATH"])
    try:
        row = conn.execute("SELECT state_json FROM games WHERE id = ?", (gid,)).fetchone()
        state = json.loads(row[0])
        state["turn_owner"] = uid
        state["turn_deadline"] = time.time() - 1
        conn.execute("UPDATE games SET state_json = ? WHERE id = ?",
                     (json.dumps(state, ensure_ascii=False), gid))
        conn.commit()
    finally:
        conn.close()


def test_online_auto_play_stays_and_forfeits_rewards(app, client):
    """托管后每轮发牌直接停牌；连续托管超过 3 次操作则本局无任何奖励（恰好 3 次不判罚）。"""
    host = json_data(login(client, "托管房主", "1111"))
    guest = json_data(login(client, "托管客人", "2222"))
    third = json_data(login(client, "托管路人", "3333"))
    hh, hg, ht = headers(host["token"]), headers(guest["token"]), headers(third["token"])
    huid, guid, tuid = host["user"]["id"], guest["user"]["id"], third["user"]["id"]
    room = json_data(client.post("/api/rooms", headers=hh, json={"max_players": 3}), 201)
    gid, code = room["game_id"], room["state"]["join_code"]
    json_data(client.post("/api/rooms/join", headers=hg, json={"code": code}))
    json_data(client.post("/api/rooms/join", headers=ht, json={"code": code}))
    data = json_data(client.post(f"/api/games/{gid}/start", headers=hh))
    data = json_data(client.get(f"/api/games/{gid}", headers=hh))
    assert data["state"]["timer_enabled"] is True

    host_idx, guest_idx, third_idx = 0, 1, 2
    headers_by_idx = {host_idx: hh, guest_idx: hg, third_idx: ht}
    seen_three = False
    seen_four = False
    checked_auto_stay = False
    for _ in range(5000):
        st = data["state"]
        if st["phase"] == "game_over":
            break
        if st["phase"] == "round_over":
            ops_now = int((st.get("auto_ops") or {}).get(str(huid), 0))
            if ops_now == 3:
                seen_three = True
                assert huid not in (st.get("auto_forfeit") or [])
            if ops_now >= 4:
                seen_four = True
                assert huid in (st.get("auto_forfeit") or [])
            data = json_data(client.post(f"/api/games/{gid}/next-round", headers=hg))
            continue
        aw = st.get("awaiting")
        if aw:
            if aw["type"] == "turn":
                idx = aw["player_idx"]
                if idx == host_idx:
                    if huid not in (st.get("auto_players") or []):
                        _force_turn_deadline(app, gid, huid)
                    data = json_data(client.get(f"/api/games/{gid}", headers=hh))
                    if not checked_auto_stay and huid in (data["state"].get("auto_players") or []):
                        # 托管后不贪心翻牌：轮到行动时直接停牌
                        p = data["state"]["players"][host_idx]
                        assert p["status"] in ("stayed", "busted") or data["state"]["phase"] != "turns"
                        assert any(e["type"] == "stay" and e.get("player_idx") == host_idx
                                   for e in data["state"]["events"])
                        checked_auto_stay = True
                else:
                    data = json_data(client.post(f"/api/games/{gid}/stay", headers=headers_by_idx[idx]))
            else:
                owner = aw["owner_idx"]
                if owner == host_idx:
                    if huid not in (st.get("auto_players") or []):
                        _force_turn_deadline(app, gid, huid)
                    data = json_data(client.get(f"/api/games/{gid}", headers=hg))
                else:
                    data = json_data(client.post(f"/api/games/{gid}/target",
                                                 headers=headers_by_idx[owner],
                                                 json={"target_idx": aw["eligible"][0]}))
        elif st["can_auto"]:
            data = json_data(client.post(f"/api/games/{gid}/advance", headers=hh))
        else:
            data = json_data(client.get(f"/api/games/{gid}", headers=hg))
    else:
        raise AssertionError("game did not finish")

    st = data["state"]
    assert st["phase"] == "game_over"
    assert checked_auto_stay and seen_three and seen_four
    # 全程托管只会停牌，不会主动翻牌（source == "hit"）
    assert not any(e["type"] == "draw" and e.get("source") == "hit" and e.get("player_idx") == host_idx
                   for e in st["events"])
    assert any(e["type"] == "stay" and e.get("player_idx") == host_idx for e in st["events"])
    assert int((st.get("auto_ops") or {}).get(str(huid), 0)) > 3
    assert huid in (st.get("auto_forfeit") or [])
    assert guid not in (st.get("auto_forfeit") or []) and tuid not in (st.get("auto_forfeit") or [])

    settle = st["settlement"]
    assert settle["settled"] is True
    assert settle["auto_forfeit"] == [huid]
    awards = {a["user_id"]: a for a in settle["awarded"]}
    assert awards[huid]["forfeited"] is True and awards[huid]["amount"] == 0
    assert "forfeited" not in awards[guid] and "forfeited" not in awards[tuid]
    assert awards[guid]["amount"] + awards[tuid]["amount"] == 0
    assert settle["prize_pool"] > 0 and settle["ranked"] is True
    assert all(c["user_id"] != huid for c in settle["rank_changes"])

    conn = sqlite3.connect(app.config["DB_PATH"])
    try:
        hrow = conn.execute("SELECT beans, wins, games FROM users WHERE id = ?", (huid,)).fetchone()
        assert tuple(hrow) == (200, 0, 0)
        assert conn.execute("SELECT games FROM user_daily WHERE user_id = ?", (huid,)).fetchone()[0] == 0
        aff = conn.execute("SELECT COALESCE(SUM(affinity), 0) FROM user_characters WHERE user_id = ?", (huid,)).fetchone()[0]
        assert aff == 0
        grows = conn.execute("SELECT beans, games FROM users WHERE id = ?", (guid,)).fetchone()
        assert tuple(grows) == (200 + awards[guid]["amount"], 1)
    finally:
        conn.close()
