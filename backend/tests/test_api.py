import base64
import os
import sqlite3

import pytest

from app import create_app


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
    assert board["leaders"][0]["nickname"] == "Alice" and board["leaders"][0]["beans"] == 400

    # 退出后令牌失效
    json_data(client.post("/api/auth/logout", headers=h))
    r = client.get("/api/auth/me", headers=h)
    assert r.status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_ai_game_full_flow_settlement_and_beans(client):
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
    assert settle["prize_pool"] == 200  # 100 × 2 个对手
    assert settle["winners"] and all(w["total"] == settle["winning_score"] for w in settle["winners"])
    assert settle["prize_per_winner"] == 200 // len(settle["winners"])
    human_won = any(w["player_idx"] == 0 for w in settle["winners"])
    if human_won:
        assert settle["awarded"] == [{"player_idx": 0, "user_id": user["id"], "name": "挑战者",
                                      "amount": settle["prize_per_winner"]}]
        assert data["viewer"]["beans"] == 200 + settle["prize_per_winner"]
    else:
        assert settle["awarded"] == [] and data["viewer"]["beans"] == 200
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
    me = json_data(client.get("/api/auth/me", headers=h))
    assert me["user"]["beans"] == data["viewer"]["beans"]
    assert me["user"]["games"] == 1
    assert me["user"]["wins"] == (1 if human_won else 0)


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
    assert settle["settled"] is True and settle["prize_pool"] == 100
    assert st["discard_counts"]["total"] == 94 and st["deck_count"] == 0
    assert len(settle["winners"]) >= 1
    share = settle["prize_per_winner"]
    # 双方各自查看终局与豆子
    host_view = json_data(client.get(f"/api/games/{gid}", headers=hh))
    guest_view = json_data(client.get(f"/api/games/{gid}", headers=hg))
    host_won = any(w["user_id"] == host_uid for w in settle["winners"])
    guest_won = any(w["user_id"] == guest_uid for w in settle["winners"])
    assert host_view["viewer"]["beans"] == 200 + (share if host_won else 0)
    assert guest_view["viewer"]["beans"] == 200 + (share if guest_won else 0)
    assert len(settle["awarded"]) == int(host_won) + int(guest_won)
    # 房主身份在开局后仍保留，成员可读取终局
    assert {a["user_id"] for a in settle["awarded"]} <= {host_uid, guest_uid}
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
