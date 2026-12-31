import random
from collections import Counter

import pytest

from engine import Flip7Game, GameError, build_deck


def make_game(deck=None, n=2, dealer=0, ai_flags=None, names=None, mode="ai", filler=60):
    ai_flags = ai_flags or [False] * n
    names = names or [f"P{i}" for i in range(n)]
    players = [
        {"name": names[i], "is_ai": ai_flags[i], "user_id": None if ai_flags[i] else 100 + i,
         "avatar": "🤖" if ai_flags[i] else "human"}
        for i in range(n)
    ]
    g = Flip7Game(players, mode=mode, rng=random.Random(7), dealer_idx=dealer)
    g.s["deck"] = list(deck or []) + ["+2"] * filler
    g.s["discard_rounds"] = []
    g.s["used_round"] = {"numbers": [], "modifiers": [], "actions": []}
    g.s["history"] = []
    g.s["events"] = []
    g.s["event_seq"] = 0
    g.s["round_summary"] = None
    g.s["settlement"] = None
    g.s["settled"] = False
    g.s["action_queue"] = []
    g.s["forced"] = None
    g.s["advance_from"] = None
    g.s["phase"] = "opening"
    g.s["opening_queue"] = [(dealer + k) % n for k in range(n)]
    g.s["current_idx"] = dealer
    for p in g.s["players"]:
        p.update({"total": 0, "numbers": [], "modifiers": [], "second_chance": False,
                  "skip_turns": 0, "status": "active", "status_reason": None, "last_gain": 0})
    g._normalize()
    return g


def auto_resolve(g, target_chooser=None, max_steps=50):
    """推进所有自动步骤；遇到需要选目标时交给 target_chooser 或默认第一个合法目标。"""
    for _ in range(max_steps):
        aw = g._get_awaiting()
        if aw is None:
            if not g.step():
                break
        elif aw["type"] == "action_target":
            target = target_chooser(aw) if target_chooser else aw["eligible"][0]
            g.choose_target(aw["owner_idx"], target)
        elif aw["type"] == "turn":
            return aw
        else:
            return aw
    return g._get_awaiting()


def drive_to_turn(g, max_steps=100):
    """自动推进直到轮到当前人类玩家（返回 awaiting）。"""
    for _ in range(max_steps):
        aw = g._get_awaiting()
        if aw is None:
            assert g.step(), f"no auto step at phase={g.s['phase']}"
            continue
        if aw["type"] == "action_target":
            g.choose_target(aw["owner_idx"], aw["eligible"][0])
            continue
        return aw
    raise AssertionError("too many steps")


def test_deck_composition():
    deck = build_deck()
    assert len(deck) == 94
    c = Counter(deck)
    assert c["N0"] == 1
    for v in range(1, 13):
        assert c[f"N{v}"] == v
    for a in ("FREEZE", "FLIP_THREE", "SECOND_CHANCE"):
        assert c[a] == 3
    for m in ("+2", "+4", "+6", "+8", "+10", "X2"):
        assert c[m] == 1
    assert sum(c[f"N{v}"] for v in range(13)) == 79


def test_opening_deals_one_card_each_then_dealer_turn():
    g = make_game(["N3", "N9", "N5"], n=2, dealer=0)
    assert g.s["phase"] == "opening"
    assert g.step() is True  # P0 起始牌
    assert g._p(0)["numbers"] == [3]
    assert g._p(1)["numbers"] == []
    assert g._get_awaiting() is None
    assert g.step() is True  # P1 起始牌
    assert g._p(1)["numbers"] == [9]
    assert g.s["phase"] == "turns"
    aw = g._get_awaiting()
    assert aw == {"type": "turn", "player_idx": 0}
    g.human_stay(0)
    assert g._get_awaiting() == {"type": "turn", "player_idx": 1}


def test_each_turn_allows_only_one_draw_then_rotates():
    """严格轮流制：每人每次只翻 1 张（或停牌），随后立刻轮到下一位活跃玩家。"""
    deck = ["N1", "N2", "N3", "N4", "N5", "N6", "N7"]
    g = make_game(deck, n=3, dealer=0)
    assert drive_to_turn(g) == {"type": "turn", "player_idx": 0}
    assert g._p(0)["numbers"] == [1] and g._p(1)["numbers"] == [2] and g._p(2)["numbers"] == [3]
    # P0 翻一张后立刻轮到 P1，不能连续再翻
    g.human_hit(0)
    assert g._p(0)["numbers"] == [1, 4]
    assert g._get_awaiting() == {"type": "turn", "player_idx": 1}
    with pytest.raises(GameError):
        g.human_hit(0)
    g.human_hit(1)
    assert g._p(1)["numbers"] == [2, 5]
    assert g._get_awaiting() == {"type": "turn", "player_idx": 2}
    g.human_stay(2)
    assert g._get_awaiting() == {"type": "turn", "player_idx": 0}
    g.human_hit(0)
    assert g._p(0)["numbers"] == [1, 4, 6]
    assert g._get_awaiting() == {"type": "turn", "player_idx": 1}
    # 只剩 P0 一位活跃玩家时，才由 P0 继续轮到自己
    g.human_stay(1)
    assert g._get_awaiting() == {"type": "turn", "player_idx": 0}
    g.human_hit(0)
    assert g._p(0)["numbers"] == [1, 4, 6, 7]
    assert g._get_awaiting() == {"type": "turn", "player_idx": 0}
    g.human_stay(0)
    assert g.s["phase"] == "round_over"


def test_duplicate_busts_and_discards_round_cards():
    g = make_game(["N5", "N7", "N5", "N8"], n=2, dealer=0)
    drive_to_turn(g)
    g.human_hit(0)
    p0, p1 = g._p(0), g._p(1)
    assert p0["status"] == "busted" and p0["numbers"] == [] and p0["modifiers"] == []
    assert g.round_score(0) == 0
    assert g._get_awaiting() == {"type": "turn", "player_idx": 1}
    assert any(e["type"] == "bust" for e in g.s["events"])
    # P1 停牌后本轮结束，P0 拿 0 分，P1 拿 7 分
    g.human_stay(1)
    assert g.s["phase"] == "round_over"
    sc = {s["player_idx"]: s for s in g.s["round_summary"]["scores"]}
    assert sc[0]["round_score"] == 0 and sc[0]["status"] == "busted"
    assert sc[1]["round_score"] == 7 and sc[1]["status"] == "stayed"
    assert g._p(0)["total"] == 0 and g._p(1)["total"] == 7
    # 用过的 3 张牌进入弃牌区，未洗回
    assert g.s["discard_rounds"][-1]["total"] == 3
    assert g.s["discard_rounds"][-1]["numbers"] == ["N5", "N7", "N5"]
    assert len(g.s["deck"]) == 60 + 1


def test_second_chance_blocks_bust_and_ends_player_round():
    g = make_game(["N4", "N4", "SECOND_CHANCE", "N4", "N6"], n=2, dealer=0)
    assert drive_to_turn(g) == {"type": "turn", "player_idx": 0}
    g.human_hit(0)  # 翻到第二次机会，需要选择给谁
    aw = g._get_awaiting()
    assert aw["type"] == "action_target" and aw["card"] == "SECOND_CHANCE"
    assert set(aw["eligible"]) == {0, 1}
    g.choose_target(0, 0)
    assert g._p(0)["second_chance"] is True
    # 轮流制：给完护盾立刻轮到 P1
    assert g._get_awaiting() == {"type": "turn", "player_idx": 1}
    g.human_stay(1)
    assert g._get_awaiting() == {"type": "turn", "player_idx": 0}
    g.human_hit(0)  # 翻到与面前 N4 重复的 4 → 消耗第二次机会，锁定本轮
    p0 = g._p(0)
    assert p0["status"] == "stayed" and p0["status_reason"] == "second_chance"
    assert p0["second_chance"] is False
    assert p0["numbers"] == [4] and g.round_score(0) == 4
    # P1 已停牌，P0 被护盾锁定后所有玩家都已出局 → 本轮结束
    assert g.s["phase"] == "round_over"
    assert g._p(0)["total"] == 4 and g._p(1)["total"] == 4
    assert g.s["discard_rounds"][-1]["total"] == 4  # 两张起始 N4 + SC + SC 挡下的重复 N4
    types = [e["type"] for e in g.s["events"]]
    assert "second_chance_used" in types and "bust" not in types


def test_freeze_makes_target_skip_next_turn_but_stays_in_round():
    """冻结只跳过目标的下一次行动（本次不能抽牌），不出局、保留已抽到的牌。"""
    g = make_game(["FREEZE", "N6", "N10", "N8"], n=2, dealer=0)
    assert g.step()  # P0 起始牌 FREEZE
    aw = g._get_awaiting()
    assert aw["type"] == "action_target" and aw["card"] == "FREEZE"
    g.choose_target(0, 1)
    p1 = g._p(1)
    assert p1["status"] == "active" and p1["skip_turns"] == 1
    # 冻结不会把人踢出本轮：P1 仍正常拿到起始牌，阶段照常进入 turns
    assert g.step()  # P1 起始牌 N6
    assert p1["numbers"] == [6] and g.s["phase"] == "turns"
    assert g._get_awaiting() == {"type": "turn", "player_idx": 0}
    g.human_stay(0)
    # 轮到被冻结的 P1：本次行动自动跳过，不需要（也不允许）人类做选择
    assert g._get_awaiting() is None
    assert g.can_auto() is True
    with pytest.raises(GameError):
        g.human_hit(1)
    with pytest.raises(GameError):
        g.human_stay(1)
    assert g.step() is True
    skip_events = [e for e in g.s["events"] if e["type"] == "freeze_skip"]
    assert len(skip_events) == 1
    assert skip_events[0]["player_idx"] == 1 and skip_events[0]["remaining"] == 0
    assert p1["status"] == "active" and p1["skip_turns"] == 0 and p1["numbers"] == [6]
    # 只跳过一次：随后恢复正常，P1 可以继续抽牌，本轮不因冻结而结束
    assert g._get_awaiting() == {"type": "turn", "player_idx": 1}
    assert g.s["phase"] == "turns" and g._p(0)["status"] == "stayed"
    g.human_hit(1)  # 牌堆下一张 N10
    assert p1["numbers"] == [6, 10] and p1["status"] == "active"
    g.human_stay(1)
    assert g.s["phase"] == "round_over"
    assert g._p(0)["total"] == 0 and g._p(1)["total"] == 16
    assert g.s["discard_rounds"][-1]["total"] == 3  # FREEZE + N6 + N10
    assert g.s["round_summary"]["scores"][1]["status"] == "stayed"
    assert g.s["round_summary"]["reason"] == "all_done"


def test_flip_three_actions_resolve_after_three_cards():
    deck = ["N1", "N2", "FLIP_THREE", "N3", "FREEZE", "N5", "N6", "N7"]
    g = make_game(deck, n=2, dealer=0)
    assert drive_to_turn(g) == {"type": "turn", "player_idx": 0}
    g.human_hit(0)  # FLIP_THREE
    aw = g._get_awaiting()
    assert aw["type"] == "action_target" and aw["card"] == "FLIP_THREE"
    g.choose_target(0, 1)  # 对 P1 使用
    assert g.s["forced"] == {"target_idx": 1, "remaining": 3, "queued_actions": [], "pending_sc": None}
    assert g.step()  # 强制翻第 1 张 N3
    assert g._get_awaiting() is None
    assert g.step()  # 第 2 张 FREEZE：排队，暂不结算
    assert g._p(1)["numbers"] == [2, 3]
    assert g.s["action_queue"] == []
    aw = g._get_awaiting()
    assert aw is None, "冻结必须等三张全部翻完才结算"
    assert g.step()  # 第 3 张 N5 → 三张完成，FREEZE 进入队列
    aw = g._get_awaiting()
    assert aw["type"] == "action_target" and aw["card"] == "FREEZE" and aw["owner_idx"] == 1
    assert g._p(1)["numbers"] == [2, 3, 5]
    # 冻结此时才等待 P1 选择目标，尚未结算
    types = [e["type"] for e in g.s["events"]]
    assert "freeze" not in types
    g.choose_target(1, 0)  # P1 选择冻结 P0
    types = [e["type"] for e in g.s["events"]]
    assert types.index("freeze") > len(types) - 1 - types[::-1].index("draw")
    # 冻结只跳过下一次行动：P0 仍活跃、仍在局中
    assert g._p(0)["status"] == "active" and g._p(0)["skip_turns"] == 1
    # 翻三张结束轮到 P0，但 P0 被冻结 → 自动跳过本次行动
    assert g._get_awaiting() is None
    assert g.step() is True
    assert any(e["type"] == "freeze_skip" and e["player_idx"] == 0 for e in g.s["events"])
    assert g._p(0)["skip_turns"] == 0
    assert g._get_awaiting() == {"type": "turn", "player_idx": 1}
    g.human_stay(1)
    # P0 只是被跳过一次，本轮继续，必须由 P0 停牌/爆牌才结束
    assert g._get_awaiting() == {"type": "turn", "player_idx": 0}
    g.human_stay(0)
    assert g.s["phase"] == "round_over"
    totals = [p["total"] for p in g.s["players"]]
    assert totals == [1, 10]
    assert g.s["round_summary"]["scores"][0]["status"] == "stayed"
    assert g.s["round_summary"]["scores"][0]["round_score"] == 1
    assert g.s["round_summary"]["scores"][1]["round_score"] == 10


def test_flip_three_bust_stops_immediately_and_discards_queued_actions():
    deck = ["N1", "N5", "FLIP_THREE", "FREEZE", "N5", "N9", "N8"]
    g = make_game(deck, n=2, dealer=0)
    assert drive_to_turn(g) == {"type": "turn", "player_idx": 0}
    g.human_hit(0)
    g.choose_target(g._get_awaiting()["owner_idx"], 1)
    assert g.step()  # 第 1 张 FREEZE，排队
    assert g.step()  # 第 2 张 N5，重复爆牌 → 停止，排队的 FREEZE 作废
    assert g._p(1)["status"] == "busted" and g._p(1)["numbers"] == []
    assert g.s["forced"] is None and g.s["action_queue"] == []
    types = [e["type"] for e in g.s["events"]]
    assert "bust" in types and "freeze" not in types
    # 强制翻牌没有继续到第 3 张，仍轮到 P0
    assert g._get_awaiting() == {"type": "turn", "player_idx": 0}
    assert g.s["deck"][0] == "N9"


def test_second_chance_drawn_during_flip_three_can_choose_target():
    deck = ["N1", "N2", "FLIP_THREE", "SECOND_CHANCE", "N3", "N4", "N5", "N6", "N7"]
    g = make_game(deck, n=2, dealer=0)
    assert drive_to_turn(g) == {"type": "turn", "player_idx": 0}
    g.human_hit(0)  # FLIP_THREE
    g.choose_target(0, 1)
    assert g.step()  # P1 强制翻到 SECOND_CHANCE（第 1 张）
    aw = g._get_awaiting()
    assert aw["type"] == "action_target" and aw["card"] == "SECOND_CHANCE" and aw["owner_idx"] == 1
    g.choose_target(1, 1)  # 给自己
    assert g._p(1)["second_chance"] is True
    assert g.step()  # N3
    assert g.step()  # N4
    assert g._p(1)["numbers"] == [2, 3, 4]
    # forced 完成，回到 P0
    aw = g._get_awaiting()
    assert aw == {"type": "turn", "player_idx": 0}


def test_flip_seven_bonus_and_round_end_for_everyone():
    # 严格轮流：P0 拿数字凑七张，P1 拿修正牌与 9、10，始终留在局中
    deck = ["N1", "N2", "N3", "+2", "N4", "+4", "N5", "+6", "N6", "N9", "N7", "N10", "N8"]
    g = make_game(deck, n=2, dealer=0)
    assert drive_to_turn(g) == {"type": "turn", "player_idx": 0}
    for _ in range(12):
        if g.s["phase"] == "round_over":
            break
        aw = g._get_awaiting()
        assert aw["type"] == "turn"
        g.human_hit(aw["player_idx"])
    p0 = g._p(0)
    assert p0["numbers"] == [1, 3, 4, 5, 6, 7, 8]
    assert g.s["phase"] == "round_over"
    assert g.s["round_summary"]["reason"] == "seven"
    assert g.s["round_summary"]["seven_idx"] == 0
    scores = g.s["round_summary"]["scores"]
    assert scores[0]["status_reason"] == "seven"
    assert scores[0]["breakdown"] == {"base": 34, "x2": False, "flat": 0, "bonus": 15, "total": 49}
    assert scores[0]["round_score"] == 49 and scores[0]["total_after"] == 49
    # 另一位仍在局中的玩家也被锁定当前分数（数字 2+9+10，修正 +2+4+6）
    assert scores[1]["status"] == "stayed" and scores[1]["status_reason"] == "round_end"
    assert scores[1]["round_score"] == 33 and scores[1]["total_after"] == 33
    assert any(e["type"] == "seven" for e in g.s["events"])
    assert g.s["discard_rounds"][-1]["total"] == 13
    assert len(g.s["deck"]) == 60


def test_scoring_order_x2_only_numbers_then_plus_then_bonus():
    g = make_game(["N1"], n=2)
    p = g._p(0)
    p["numbers"] = [3, 5, 7]
    p["modifiers"] = ["X2", "+4", "+6"]
    assert g.breakdown(p) == {"base": 15, "x2": True, "flat": 10, "bonus": 0, "total": 40}
    p["numbers"] = [1, 2, 3, 4, 5, 6, 7]
    p["modifiers"] = ["X2", "+2", "+4"]
    assert g.breakdown(p) == {"base": 28, "x2": True, "flat": 6, "bonus": 15, "total": 77}
    p["numbers"] = [12]
    p["modifiers"] = ["+10"]
    assert g.breakdown(p)["total"] == 22
    p["numbers"] = []
    p["modifiers"] = ["X2"]
    assert g.breakdown(p)["total"] == 0


def test_modifier_cards_never_bust_and_score_even_without_numbers():
    deck = ["+4", "X2", "N5", "+10", "N8", "X2"]
    g = make_game(deck, n=2, dealer=0)
    assert g.step()  # P0 起始牌 +4
    # 起始牌发完后 P0 还可以选择停牌，仅靠 +4 得 4 分
    aw = drive_to_turn(g)
    assert aw == {"type": "turn", "player_idx": 0}
    assert g._p(0)["numbers"] == [] and g._p(0)["modifiers"] == ["+4"]
    g.human_stay(0)
    g.human_stay(1)
    assert g.s["phase"] == "round_over"
    assert g._p(0)["total"] == 4 and g._p(1)["total"] == 0


def test_next_round_rotates_dealer_and_resets_hands_without_reshuffle():
    deck = ["N10", "N2", "N4", "N5", "N6", "N7", "N8", "N9"]
    g = make_game(deck, n=2, dealer=0)
    assert drive_to_turn(g) == {"type": "turn", "player_idx": 0}
    g.human_stay(0)
    g.human_stay(1)
    assert g.s["phase"] == "round_over"
    assert g._p(0)["total"] == 10 and g._p(1)["total"] == 2
    g.next_round()
    assert g.s["round_no"] == 2 and g.s["dealer_idx"] == 1
    assert g.s["phase"] == "opening"
    for p in g.s["players"]:
        assert p["numbers"] == [] and p["modifiers"] == [] and p["status"] == "active"
        assert p["total"] == (10 if p["seat"] == 0 else 2)
    # 新发牌员先拿牌，牌堆延续上一轮剩余的牌
    assert g.step()
    assert g._p(1)["numbers"] == [4]
    assert g.step()
    assert g._p(0)["numbers"] == [5]
    assert g._get_awaiting() == {"type": "turn", "player_idx": 1}


def test_deck_exhaustion_ends_round_and_game_with_settlement():
    deck = ["N5", "N8"]  # 正好两张起始牌
    g = make_game(deck, n=2, dealer=0, filler=0)
    assert g.step()
    assert g.step()
    assert g.s["phase"] == "game_over"
    assert g.s["round_summary"]["reason"] == "deck_empty"
    assert g.s["settlement"]["winners"][0]["name"] == "P1"
    assert g.s["settlement"]["prize_pool"] == 100 and g.s["settlement"]["prize_per_winner"] == 100
    assert g._p(0)["total"] == 5 and g._p(1)["total"] == 8


def test_full_ai_simulations_keep_card_conservation_and_settlement():
    for n in (2, 3, 4):
        for seed in range(3):
            players = [{"name": f"AI{i}", "is_ai": True, "user_id": None, "avatar": "🤖"} for i in range(n)]
            g = Flip7Game(players, mode="ai", rng=random.Random(seed))
            guard = 0
            while g.s["phase"] != "game_over" and guard < 5000:
                guard += 1
                if g.s["phase"] == "round_over":
                    g.next_round()
                    continue
                assert g.step() is True
            assert g.s["phase"] == "game_over"
            assert g.s["deck"] == []
            assert g.s["settlement"]["prize_pool"] == 100 * (n - 1)
            all_cards = []
            for r in g.s["discard_rounds"]:
                all_cards += r["numbers"] + r["modifiers"] + r["actions"]
            assert len(all_cards) == 94
            c = Counter(all_cards)
            assert c["N0"] == 1 and c["N12"] == 12 and c["SECOND_CHANCE"] == 3 and c["X2"] == 1
            for i, p in enumerate(g.s["players"]):
                assert sum(r["scores"][i]["round_score"] for r in g.s["history"]) == p["total"]


def test_illegal_actions_raise_game_error():
    g = make_game(["N1", "N2", "N3"], n=2, dealer=0)
    with pytest.raises(GameError):
        g.human_hit(0)  # 还在起始发牌
    drive_to_turn(g)
    with pytest.raises(GameError):
        g.human_hit(1)  # 不是 P1 的回合
    with pytest.raises(GameError):
        g.human_stay(1)
    with pytest.raises(GameError):
        g.choose_target(0, 1)  # 当前没有待选目标


def test_freeze_stacks_on_same_target():
    """翻三张里连翻两张「冻结」都给同一目标：目标要连续跳过两次行动，之后恢复正常。"""
    deck = ["N1", "N2", "N3", "FLIP_THREE", "N4", "FREEZE", "FREEZE", "N5"]
    g = make_game(deck, n=3, dealer=0)
    assert drive_to_turn(g) == {"type": "turn", "player_idx": 0}
    g.human_hit(0)  # P0 翻到 FLIP_THREE
    g.choose_target(0, 1)  # 对 P1 使用
    assert g.step()  # N4 → P1 [2, 4]
    assert g.step()  # 第 1 张 FREEZE 入队
    assert g.step()  # 第 2 张 FREEZE 入队 → 三张翻完，开始结算
    aw = g._get_awaiting()
    assert aw["type"] == "action_target" and aw["card"] == "FREEZE" and aw["owner_idx"] == 1
    g.choose_target(1, 2)  # 两张冻结都指定 P2
    g.choose_target(1, 2)
    p2 = g._p(2)
    assert p2["status"] == "active" and p2["skip_turns"] == 2
    # 轮到 P2，但背着两次冻结 → 第一次跳过，然后回到 P0
    assert g._get_awaiting() is None
    assert g.step() is True
    skips = [e for e in g.s["events"] if e["type"] == "freeze_skip"]
    assert [(e["player_idx"], e["remaining"]) for e in skips] == [(2, 1)]
    assert p2["skip_turns"] == 1 and g._get_awaiting() == {"type": "turn", "player_idx": 0}
    g.human_stay(0)
    assert g._get_awaiting() == {"type": "turn", "player_idx": 1}
    g.human_stay(1)
    # 又轮到 P2：第二次冻结生效，再跳过；只剩 P2 活跃，跳过后仍轮回自己
    assert g._get_awaiting() is None
    assert g.step() is True
    skips = [e for e in g.s["events"] if e["type"] == "freeze_skip"]
    assert [(e["player_idx"], e["remaining"]) for e in skips] == [(2, 1), (2, 0)]
    assert p2["skip_turns"] == 0 and p2["status"] == "active"
    assert g._get_awaiting() == {"type": "turn", "player_idx": 2}
    g.human_hit(2)  # 两次跳过用完，恢复正常抽到 N5
    assert p2["numbers"] == [3, 5]
    g.human_stay(2)
    assert g.s["phase"] == "round_over"
    assert [p["total"] for p in g.s["players"]] == [1, 6, 8]


def test_ai_difficulty_changes_decisions():
    """三种难度在同一局面下应给出一致的强弱梯度：入门保守、熟练均衡、大师精算。"""
    g = make_game(["N1", "N2", "N3"], n=2, ai_flags=[True, False], filler=0)
    g.s["players"][1]["is_ai"] = True
    p = g._p(0)
    # 局面 A：3 张低风险小牌（1+2+3=6），入门级直接停牌，熟练/大师继续翻
    p["numbers"] = [1, 2, 3]
    g.s["deck"] = ["N1", "N2", "N3"] + ["+2"] * 47
    p["difficulty"] = "beginner"
    assert g._ai_should_hit(0) is False
    p["difficulty"] = "skilled"
    assert g._ai_should_hit(0) is True
    p["difficulty"] = "master"
    assert g._ai_should_hit(0) is True
    # 未标注难度的旧局回退到引擎 extra / 默认熟练级
    del p["difficulty"]
    g.extra["ai_difficulty"] = "beginner"
    assert g._ai_should_hit(0) is False
    g.extra.pop("ai_difficulty")
    assert g._ai_should_hit(0) is True

    # 局面 B：4 张牌已有 32 分，真实爆牌概率 0.24 → 熟练级贪心继续，大师级见好就收
    p["numbers"] = [10, 11, 5, 6]
    p["modifiers"] = []
    g.s["deck"] = ["N10"] * 10 + ["N11"] * 2 + ["+2"] * 38  # 12/50 = 0.24
    p["difficulty"] = "skilled"
    assert g._ai_should_hit(0) is True
    p["difficulty"] = "master"
    assert g._ai_should_hit(0) is False
    p["difficulty"] = "beginner"
    assert g._ai_should_hit(0) is False

    # 局面 C：有第二次机会且 3 张牌时，入门级仍会保守停牌，熟练/大师继续利用护盾
    p["second_chance"] = True
    p["numbers"] = [1, 2, 3]
    g.s["deck"] = ["N1", "N2", "N3"] + ["+2"] * 47
    p["difficulty"] = "beginner"
    assert g._ai_should_hit(0) is False
    p["difficulty"] = "skilled"
    assert g._ai_should_hit(0) is True
    p["difficulty"] = "master"
    assert g._ai_should_hit(0) is True

    # 局面 D：目标选择——控制牌优先甩给领先者，入门级只会乱丢给分最低的对手
    g2 = make_game(["+2"] * 10, n=3, ai_flags=[True, True, True])
    g2._p(1).update({"numbers": [12], "modifiers": ["+10", "+10"]})
    g2._p(2).update({"numbers": [1], "modifiers": []})
    g2._p(0)["difficulty"] = "beginner"
    assert g2._ai_choose_target("FREEZE", 0, [1, 2]) == 2
    g2._p(0)["difficulty"] = "skilled"
    assert g2._ai_choose_target("FREEZE", 0, [1, 2]) == 1
    g2._p(0)["difficulty"] = "master"
    assert g2._ai_choose_target("FREEZE", 0, [1, 2]) == 1
