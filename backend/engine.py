"""《Flip 7 / 七连翻》规则引擎（纯 Python，不依赖 Flask）。

设计要点
--------
* 一局游戏只使用一副 94 张的牌，用过的牌进入弃牌区，不洗回。
* 每轮由发牌员从自己开始，按顺时针给每位仍活跃的玩家发一张起始牌；
  起始牌若是行动卡会立刻结算。发完起始牌后，从发牌员开始**轮流行动**：
  每人每次只能选择「翻一张牌」或「停牌」，行动结束立刻轮到下一位仍活跃
  的玩家——不能由同一位玩家连续翻牌。
* 「翻三张」是唯一例外：目标连续翻三张（期间翻到的行动卡等三张全部翻完
  再结算），结束后轮到该目标的下一位活跃玩家。
* 「冻结」只让目标跳过下一次行动（本次不能抽牌），不会出局；跳过一次后
  恢复正常轮流，已抽到的数字与分数都保留。
* 「翻三张」的强制翻牌与后续排队行动，都由 step() 逐步推进，方便前端
  逐张播放动画与音效。
"""

from __future__ import annotations

import copy
import random
from collections import Counter

ACTIONS = ("FREEZE", "FLIP_THREE", "SECOND_CHANCE")
MODIFIERS = ("+2", "+4", "+6", "+8", "+10", "X2")
MODIFIER_VALUES = {"+2": 2, "+4": 4, "+6": 6, "+8": 8, "+10": 10, "X2": 0}

# AI 难度：入门级（保守易犯傻）/ 熟练级（默认启发式）/ 大师级（更精细的风险与目标判断）
AI_DIFFICULTY_IDS = ("beginner", "skilled", "master")
DEFAULT_AI_DIFFICULTY = "skilled"

CARD_TYPE = {}
for _v in range(13):
    CARD_TYPE[f"N{_v}"] = "number"
for _c in ACTIONS:
    CARD_TYPE[_c] = "action"
for _c in MODIFIERS:
    CARD_TYPE[_c] = "modifier"

# 不进入公开状态的内部字段
_HIDDEN_KEYS = {"deck", "opening_queue", "action_queue", "forced"}
_CORE_KEYS = {
    "version", "mode", "phase", "round_no", "dealer_idx", "current_idx", "players",
    "deck", "discard_rounds", "used_round", "opening_queue", "action_queue", "forced",
    "round_summary", "settlement", "events", "event_seq", "history", "settled",
    "advance_from",
}


class GameError(Exception):
    """非法的游戏操作。"""


def build_deck() -> list[str]:
    """79 张数字牌 + 9 张行动牌 + 6 张修正牌 = 94 张。"""
    deck: list[str] = []
    deck.append("N0")  # 0 只有一张
    for value in range(1, 13):
        deck.extend([f"N{value}"] * value)  # 1 有一张，…，12 有十二张
    for card in ACTIONS:
        deck.extend([card] * 3)
    deck.extend(MODIFIERS)
    assert len(deck) == 94
    return deck


def card_type(code: str) -> str:
    return CARD_TYPE[code]


def card_name(code: str) -> str:
    if code.startswith("N"):
        return code[1:]
    return {
        "FREEZE": "冻结",
        "FLIP_THREE": "翻三张",
        "SECOND_CHANCE": "第二次机会",
        "+2": "+2",
        "+4": "+4",
        "+6": "+6",
        "+8": "+8",
        "+10": "+10",
        "X2": "×2",
    }[code]


def _empty_piles() -> dict:
    return {"numbers": [], "modifiers": [], "actions": []}


class Flip7Game:
    def __init__(self, players: list[dict], mode: str = "ai", rng: random.Random | None = None,
                 dealer_idx: int | None = None, extras: dict | None = None):
        if not (2 <= len(players) <= 4):
            raise GameError("游戏人数必须在 2 到 4 人之间")
        rng = rng or random.Random()
        default_difficulty = (extras or {}).get("ai_difficulty") or DEFAULT_AI_DIFFICULTY
        if default_difficulty not in AI_DIFFICULTY_IDS:
            default_difficulty = DEFAULT_AI_DIFFICULTY
        normalized = []
        for i, p in enumerate(players):
            is_ai = bool(p.get("is_ai", False))
            diff = p.get("difficulty") if is_ai else None
            if is_ai and diff not in AI_DIFFICULTY_IDS:
                diff = default_difficulty
            normalized.append({
                "id": p.get("id") or f"p{i}",
                "seat": i,
                "name": p["name"],
                "is_ai": is_ai,
                "difficulty": diff,
                "user_id": p.get("user_id"),
                "avatar": p.get("avatar") or ("🤖" if p.get("is_ai") else "🙂"),
                "total": 0,
                "numbers": [],
                "modifiers": [],
                "second_chance": False,
                "skip_turns": 0,
                "status": "active",
                "status_reason": None,
                "last_gain": 0,
            })
        dealer = rng.randrange(len(normalized)) if dealer_idx is None else dealer_idx % len(normalized)
        deck = build_deck()
        rng.shuffle(deck)
        self.extra = copy.deepcopy(extras or {})
        self.s = {
            "version": 1,
            "mode": mode,
            "phase": "opening",
            "round_no": 1,
            "dealer_idx": dealer,
            "current_idx": dealer,
            "players": normalized,
            "deck": deck,
            "discard_rounds": [],
            "used_round": _empty_piles(),
            "opening_queue": [(dealer + k) % len(normalized) for k in range(len(normalized))],
            "action_queue": [],
            "forced": None,
            # 本次行动全部结算完后，应从哪位玩家的下一位继续（严格轮流制）
            "advance_from": None,
            "round_summary": None,
            "settlement": None,
            "events": [],
            "event_seq": 0,
            "history": [],
            "settled": False,
        }
        self._emit("round_start", message=f"第 1 轮开始 · {self._p(dealer)['name']} 坐庄发牌")
        self._normalize()

    # ------------------------------------------------------------------ 序列化
    @classmethod
    def from_dict(cls, data: dict) -> "Flip7Game":
        obj = cls.__new__(cls)
        obj.s = copy.deepcopy({k: v for k, v in data.items() if k in _CORE_KEYS})
        obj.extra = copy.deepcopy({k: v for k, v in data.items() if k not in _CORE_KEYS})
        return obj

    def to_dict(self) -> dict:
        out = copy.deepcopy(self.s)
        out.update(copy.deepcopy(self.extra))
        return out

    # ------------------------------------------------------------------ 查询辅助
    def _p(self, idx: int) -> dict:
        return self.s["players"][idx]

    def _active_indices(self) -> list[int]:
        return [i for i, p in enumerate(self.s["players"]) if p["status"] == "active"]

    def _emit(self, kind: str, message: str | None = None, **fields) -> None:
        self.s["event_seq"] += 1
        event = {"id": self.s["event_seq"], "type": kind}
        if message:
            event["message"] = message
        event.update(fields)
        self.s["events"].append(event)
        if len(self.s["events"]) > 120:
            self.s["events"] = self.s["events"][-120:]

    def breakdown(self, p: dict) -> dict:
        """计分：数字和 × (X2 ? 2 : 1) + 所有 +N 修正 + 七连翻 15。

        按需求：X2 只作用于基础数字总和，+N 卡在翻倍之后另加。
        """
        base = sum(p["numbers"])
        flat = sum(MODIFIER_VALUES[m] for m in p["modifiers"] if m in MODIFIER_VALUES)
        has_x2 = "X2" in p["modifiers"]
        bonus = 15 if len(p["numbers"]) >= 7 else 0
        total = base * (2 if has_x2 else 1) + flat + bonus
        return {"base": base, "x2": has_x2, "flat": flat, "bonus": bonus, "total": total}

    def round_score(self, idx: int) -> int:
        p = self._p(idx)
        if p["status"] == "busted":
            return 0
        return self.breakdown(p)["total"]

    def _bust_risk(self, idx: int, counts: Counter | None = None) -> float:
        p = self._p(idx)
        if p["status"] != "active" or not p["numbers"] or not self.s["deck"]:
            return 0.0
        counts = counts or Counter(self.s["deck"])
        dangerous = sum(counts.get(f"N{n}", 0) for n in p["numbers"])
        return round(dangerous / len(self.s["deck"]), 4)

    def _eligible_targets(self, card: str) -> list[int]:
        if card == "SECOND_CHANCE":
            return [i for i, p in enumerate(self.s["players"])
                    if p["status"] == "active" and not p["second_chance"]]
        return self._active_indices()

    # ------------------------------------------------------------------ 回合流程
    def _advance_current(self) -> None:
        """把当前行动者顺时针移到下一位仍活跃的玩家；没有则置空。"""
        n = len(self.s["players"])
        base = self.s["current_idx"]
        if base is None:
            base = self.s["dealer_idx"] - 1
        for k in range(1, n + 1):
            j = (base + k) % n
            if self.s["players"][j]["status"] == "active":
                self.s["current_idx"] = j
                return
        self.s["current_idx"] = None

    def _start_new_round(self) -> None:
        s = self.s
        s["round_no"] += 1
        s["dealer_idx"] = (s["dealer_idx"] + 1) % len(s["players"])
        s["current_idx"] = s["dealer_idx"]
        for p in s["players"]:
            p.update({
                "numbers": [], "modifiers": [], "second_chance": False,
                "skip_turns": 0,
                "status": "active", "status_reason": None, "last_gain": 0,
            })
        s["phase"] = "opening"
        s["opening_queue"] = [(s["dealer_idx"] + k) % len(s["players"]) for k in range(len(s["players"]))]
        s["used_round"] = _empty_piles()
        s["action_queue"] = []
        s["forced"] = None
        s["advance_from"] = None
        s["round_summary"] = None
        self._emit("round_start", message=f"第 {s['round_no']} 轮开始 · {self._p(s['dealer_idx'])['name']} 坐庄发牌")
        self._normalize()

    # ------------------------------------------------------------------ 自动阶段判定
    def _get_awaiting(self) -> dict | None:
        """当前是否需要某位人类玩家做出选择；None 表示可以自动推进。"""
        s = self.s
        phase = s["phase"]
        if phase == "round_over":
            return {"type": "round_over"}
        if phase == "game_over":
            return {"type": "game_over"}
        f = s["forced"]
        if f is not None and f.get("pending_sc"):
            owner = f["pending_sc"]["owner_idx"]
            eligible = self._eligible_targets("SECOND_CHANCE")
            if len(eligible) > 1 and not self._p(owner)["is_ai"]:
                return {"type": "action_target", "card": "SECOND_CHANCE", "owner_idx": owner,
                        "eligible": eligible, "source": "forced"}
            return None
        if f is not None:
            return None
        if s["action_queue"]:
            action = s["action_queue"][0]
            owner = action["owner_idx"]
            eligible = self._eligible_targets(action["card"])
            if len(eligible) > 1 and not self._p(owner)["is_ai"]:
                return {"type": "action_target", "card": action["card"], "owner_idx": owner,
                        "eligible": eligible, "source": "queued"}
            return None
        if phase == "opening":
            return None
        if phase == "turns":
            cur = s["current_idx"]
            if cur is None or self._p(cur)["status"] != "active":
                return None
            # 被冻结的玩家本次行动自动跳过，不需要人类选择，由 step() 自动推进
            if self._p(cur)["skip_turns"] > 0:
                return None
            if self._p(cur)["is_ai"]:
                return None
            return {"type": "turn", "player_idx": cur}
        return None

    def can_auto(self) -> bool:
        return self.s["phase"] in ("opening", "turns") and self._get_awaiting() is None

    # ------------------------------------------------------------------ 规范化
    def _normalize(self) -> None:
        """处理不产生独立动画的收尾：结束强制翻牌、切换阶段、轮转行动者等。"""
        s = self.s
        if s["phase"] in ("round_over", "game_over"):
            return
        if not self._active_indices():
            self._end_round("all_done")
            return

        # 翻三张完成 / 目标出局 / 无牌可翻：结算排队行动（目标爆牌则作废）
        f = s["forced"]
        if f is not None and not f.get("pending_sc"):
            target = self._p(f["target_idx"])
            if f["remaining"] <= 0 or target["status"] != "active" or not s["deck"]:
                if target["status"] != "busted" and f["queued_actions"]:
                    s["action_queue"] = f["queued_actions"] + s["action_queue"]
                s["forced"] = None

        # 起始发牌阶段
        if s["phase"] == "opening" and s["forced"] is None and not s["action_queue"]:
            while s["opening_queue"] and self._p(s["opening_queue"][0])["status"] != "active":
                s["opening_queue"].pop(0)
            if not s["opening_queue"]:
                s["phase"] = "turns"
                # 起始牌期间触发的翻三张不参与顺序轮转：进入正常回合后仍从庄家开始
                s["advance_from"] = None
                if s["current_idx"] is None or self._p(s["current_idx"])["status"] != "active":
                    self._advance_current()
            elif not s["deck"]:
                self._end_round("deck_empty")
                return

        # 正常回合（严格轮流制）：一次行动结算完后，轮到行动者的下一位活跃玩家；
        # 若当前玩家已出局（停牌/爆牌），同样顺移到下一位（被冻结者仍活跃，由 step() 跳过其行动）
        if s["phase"] == "turns" and s["forced"] is None and not s["action_queue"]:
            if not self._active_indices():
                self._end_round("all_done")
                return
            from_idx = s.get("advance_from")
            if from_idx is not None:
                s["advance_from"] = None
                s["current_idx"] = from_idx
                self._advance_current()
            else:
                cur = s["current_idx"]
                if cur is None or self._p(cur)["status"] != "active":
                    self._advance_current()
            if s["current_idx"] is None or self._p(s["current_idx"])["status"] != "active":
                self._end_round("all_done")
                return

        # 牌抽光且没有待结算内容 → 本轮结束
        if s["phase"] in ("opening", "turns") and not s["deck"] and s["forced"] is None and not s["action_queue"]:
            self._end_round("deck_empty")

    # ------------------------------------------------------------------ 抽牌
    def _draw_and_handle(self, target_idx: int, source: str) -> str | None:
        """从牌堆顶翻一张牌并立即执行数字 / 修正效果；行动卡按来源入队。"""
        s = self.s
        if not s["deck"]:
            return None
        code = s["deck"].pop(0)
        p = self._p(target_idx)
        ctype = card_type(code)
        if ctype == "number":
            s["used_round"]["numbers"].append(code)
        elif ctype == "modifier":
            s["used_round"]["modifiers"].append(code)
        else:
            s["used_round"]["actions"].append(code)

        self._emit("draw", message=f"{p['name']} 翻到 {card_name(code)}",
                   player_idx=target_idx, code=code, source=source)

        if ctype == "number":
            value = int(code[1:])
            if value in p["numbers"]:
                if p["second_chance"]:
                    p["second_chance"] = False
                    p["status"] = "stayed"
                    p["status_reason"] = "second_chance"
                    self._emit(
                        "second_chance_used",
                        message=f"🛡 {p['name']} 用「第二次机会」挡下重复的 {value}，锁定 {self.breakdown(p)['total']} 分",
                        player_idx=target_idx, value=value,
                    )
                else:
                    p["numbers"] = []
                    p["modifiers"] = []
                    p["second_chance"] = False
                    p["status"] = "busted"
                    p["status_reason"] = "bust"
                    self._emit("bust", message=f"💥 {p['name']} 翻到重复的 {value}，爆牌出局！",
                               player_idx=target_idx, value=value)
            else:
                p["numbers"].append(value)
                if len(p["numbers"]) >= 7:
                    self._emit("seven", message=f"✨ {p['name']} 集齐七张不同数字，七连翻！+15 分",
                               player_idx=target_idx)
                    self._end_round("seven", seven_idx=target_idx)
        elif ctype == "modifier":
            p["modifiers"].append(code)
        else:
            if source == "forced":
                f = s["forced"]
                if f is not None:
                    if code == "SECOND_CHANCE":
                        f["pending_sc"] = {"card": code, "owner_idx": target_idx}
                    else:
                        f["queued_actions"].append({"card": code, "owner_idx": target_idx})
            else:
                s["action_queue"].append({"card": code, "owner_idx": target_idx})
        return code

    def _assign_sc_from_forced(self, target_idx: int) -> None:
        f = self.s["forced"]
        f["pending_sc"] = None
        p = self._p(target_idx)
        p["second_chance"] = True
        self._emit("second_chance_given", message=f"🛡 {p['name']} 获得「第二次机会」",
                   player_idx=target_idx)

    def _auto_resolve_sc_from_forced(self) -> None:
        f = self.s["forced"]
        owner = f["pending_sc"]["owner_idx"]
        eligible = self._eligible_targets("SECOND_CHANCE")
        if not eligible:
            f["pending_sc"] = None
            self._emit("action_discarded", message="「第二次机会」无人可给，已弃置", card="SECOND_CHANCE")
            return
        if len(eligible) == 1:
            target = eligible[0]
        else:
            target = self._ai_choose_target("SECOND_CHANCE", owner, eligible)
        self._assign_sc_from_forced(target)

    def _resolve_action(self, action: dict, target_idx: int) -> None:
        """执行队首行动卡并将其弹出队列。"""
        s = self.s
        if not s["action_queue"] or s["action_queue"][0] is not action:
            raise GameError("行动队列状态异常")
        s["action_queue"].pop(0)
        card = action["card"]
        owner = self._p(action["owner_idx"])
        target = self._p(target_idx)
        if card == "FREEZE":
            if target["status"] != "active":
                self._emit("action_discarded", message="「冻结」目标已不在局中，效果作废", card=card)
                return
            # 冻结只跳过一次行动：目标仍在局中、保留分数，下一次轮到他时不能抽牌
            target["skip_turns"] += 1
            extra = f"（累计 {target['skip_turns']} 次）" if target["skip_turns"] > 1 else ""
            self._emit(
                "freeze",
                message=f"❄ {owner['name']} 冻结了 {target['name']}，{target['name']} 下一次行动将被跳过{extra}",
                owner_idx=action["owner_idx"], target_idx=target_idx,
                skip_turns=target["skip_turns"],
            )
        elif card == "FLIP_THREE":
            if target["status"] != "active" or not s["deck"]:
                self._emit("action_discarded", message="「翻三张」已无牌可翻，效果作废", card=card)
                return
            s["forced"] = {"target_idx": target_idx, "remaining": 3,
                           "queued_actions": [], "pending_sc": None}
            # 翻三张全部结算完后，从目标的下一位活跃玩家继续轮流
            s["advance_from"] = target_idx
            self._emit(
                "flip_three",
                message=f"⚡ {owner['name']} 对 {target['name']} 使用「翻三张」",
                owner_idx=action["owner_idx"], target_idx=target_idx,
            )
        elif card == "SECOND_CHANCE":
            if target["status"] != "active" or target["second_chance"]:
                self._emit("action_discarded", message="「第二次机会」目标已有护盾，已弃置", card=card)
                return
            target["second_chance"] = True
            self._emit("second_chance_given", message=f"🛡 {target['name']} 获得「第二次机会」",
                       player_idx=target_idx)
        else:
            raise GameError(f"未知行动卡：{card}")

    def _auto_resolve_next_action(self) -> None:
        s = self.s
        action = s["action_queue"][0]
        eligible = self._eligible_targets(action["card"])
        if not eligible:
            s["action_queue"].pop(0)
            owner = self._p(action["owner_idx"])
            self._emit("action_discarded",
                       message=f"{owner['name']} 的「{card_name(action['card'])}」无人可指定，已弃置",
                       card=action["card"])
            return
        if len(eligible) == 1:
            target = eligible[0]
        else:
            target = self._ai_choose_target(action["card"], action["owner_idx"], eligible)
        self._resolve_action(action, target)

    # ------------------------------------------------------------------ 本轮结束与结算
    def _end_round(self, reason: str, seven_idx: int | None = None) -> None:
        s = self.s
        if s["phase"] in ("round_over", "game_over"):
            return
        s["forced"] = None
        s["action_queue"] = []
        s["advance_from"] = None
        # 仍在局中的玩家在本轮结束时锁定当前分数
        for i, p in enumerate(s["players"]):
            if p["status"] == "active":
                p["status"] = "stayed"
                if reason == "seven" and i == seven_idx:
                    p["status_reason"] = "seven"
                elif reason == "seven":
                    p["status_reason"] = "round_end"
                elif reason == "deck_empty":
                    p["status_reason"] = "deck_empty"
                else:
                    p["status_reason"] = "ended"

        scores = []
        for i, p in enumerate(s["players"]):
            bd = self.breakdown(p)
            score = 0 if p["status"] == "busted" else bd["total"]
            p["total"] += score
            p["last_gain"] = score
            scores.append({
                "player_idx": i, "id": p["id"], "name": p["name"], "avatar": p["avatar"],
                "is_ai": p["is_ai"], "user_id": p["user_id"], "status": p["status"],
                "status_reason": p["status_reason"], "numbers": list(p["numbers"]),
                "modifiers": list(p["modifiers"]), "breakdown": bd, "round_score": score,
                "total_after": p["total"], "last_gain": score,
            })

        # 本轮用过的牌进入弃牌区（不洗回）
        used = s["used_round"]
        discard_entry = {
            "round_no": s["round_no"],
            "numbers": list(used["numbers"]),
            "modifiers": list(used["modifiers"]),
            "actions": list(used["actions"]),
            "total": sum(len(v) for v in used.values()),
        }
        s["discard_rounds"].append(discard_entry)
        s["used_round"] = _empty_piles()

        reason_text = {
            "all_done": "所有玩家均已停牌或爆牌",
            "seven": f"{self._p(seven_idx)['name']} 完成七连翻，本轮立即结束！" if seven_idx is not None else "七连翻！",
            "deck_empty": "牌堆已抽空",
        }[reason]
        summary = {
            "round_no": s["round_no"], "reason": reason, "reason_text": reason_text,
            "seven_idx": seven_idx, "dealer_idx": s["dealer_idx"], "scores": scores,
            "deck_remaining": len(s["deck"]), "discard_counts": {
                "numbers": len(discard_entry["numbers"]),
                "modifiers": len(discard_entry["modifiers"]),
                "actions": len(discard_entry["actions"]),
                "total": discard_entry["total"],
            },
        }
        s["round_summary"] = summary
        s["history"].append(summary)
        self._emit("round_end", message=f"第 {s['round_no']} 轮结束：{reason_text}", reason=reason)
        if not s["deck"]:
            s["phase"] = "game_over"
            s["settled"] = False
            s["settlement"] = self._compute_settlement()
            win_names = "、".join(w["name"] for w in s["settlement"]["winners"])
            self._emit("game_over", message=f"牌堆抽空，终局结算！冠军：{win_names}", winners=s["settlement"]["winners"])
        else:
            s["phase"] = "round_over"

    def _compute_settlement(self) -> dict:
        s = self.s
        best = max(p["total"] for p in s["players"])
        winners = []
        for i, p in enumerate(s["players"]):
            if p["total"] == best:
                winners.append({
                    "player_idx": i, "id": p["id"], "name": p["name"], "avatar": p["avatar"],
                    "is_ai": p["is_ai"], "user_id": p["user_id"], "total": p["total"],
                })
        # 奖池 = 100 × 对手数，平局由并列冠军平分（向下取整）
        prize_pool = 100 * (len(s["players"]) - 1)
        per = prize_pool // len(winners)
        return {
            "winners": winners, "prize_pool": prize_pool, "prize_per_winner": per,
            "awarded": [], "settled": False, "winning_score": best,
        }

    # ------------------------------------------------------------------ 公开操作
    def _stay_core(self, idx: int) -> None:
        p = self._p(idx)
        if p["status"] != "active":
            raise GameError("该玩家已不在局中")
        p["status"] = "stayed"
        p["status_reason"] = "stay"
        self._emit("stay", message=f"{p['name']} 停牌，锁定本轮 {self.breakdown(p)['total']} 分",
                   player_idx=idx)

    def human_hit(self, player_idx: int) -> None:
        self._normalize()
        if self.s["phase"] != "turns" or self.s["forced"] is not None or self.s["action_queue"]:
            raise GameError("现在不能抽牌")
        if self.s["current_idx"] != player_idx or self._p(player_idx)["status"] != "active":
            raise GameError("还没轮到你行动")
        if self._p(player_idx)["skip_turns"] > 0:
            raise GameError("你被冻结了，本次行动将被跳过")
        if not self.s["deck"]:
            raise GameError("牌堆已经空了")
        # 只翻这一张；抽牌触发的行动卡/翻三张结算完后，轮到下一位
        self.s["advance_from"] = player_idx
        self._draw_and_handle(player_idx, "hit")
        self._normalize()

    def human_stay(self, player_idx: int) -> None:
        self._normalize()
        if self.s["phase"] != "turns" or self.s["forced"] is not None or self.s["action_queue"]:
            raise GameError("现在不能停牌")
        if self.s["current_idx"] != player_idx or self._p(player_idx)["status"] != "active":
            raise GameError("还没轮到你行动")
        if self._p(player_idx)["skip_turns"] > 0:
            raise GameError("你被冻结了，本次行动将被跳过")
        self._stay_core(player_idx)
        self._normalize()

    def choose_target(self, owner_idx: int, target_idx: int) -> None:
        self._normalize()
        awaiting = self._get_awaiting()
        if not awaiting or awaiting["type"] != "action_target":
            raise GameError("当前不需要选择目标")
        if awaiting["owner_idx"] != owner_idx:
            raise GameError("现在不是你选择目标")
        if target_idx not in awaiting["eligible"]:
            raise GameError("该玩家不是合法目标")
        f = self.s["forced"]
        if f is not None and f.get("pending_sc"):
            self._assign_sc_from_forced(target_idx)
        else:
            self._resolve_action(self.s["action_queue"][0], target_idx)
        self._normalize()

    def next_round(self) -> None:
        self._normalize()
        if self.s["phase"] != "round_over":
            raise GameError("当前不能开始下一轮")
        self._start_new_round()

    def step(self) -> bool:
        """自动推进一步：发一张起始牌、强制翻一张、结算一个 AI 决策或行动。"""
        self._normalize()
        s = self.s
        if s["phase"] not in ("opening", "turns"):
            return False
        if self._get_awaiting() is not None:
            return False
        acted = False
        f = s["forced"]
        if f is not None and f.get("pending_sc"):
            self._auto_resolve_sc_from_forced()
            acted = True
        elif f is not None:
            f["remaining"] -= 1
            self._draw_and_handle(f["target_idx"], "forced")
            acted = True
        elif s["action_queue"]:
            self._auto_resolve_next_action()
            acted = True
        elif s["phase"] == "opening":
            idx = s["opening_queue"].pop(0)
            self._draw_and_handle(idx, "opening")
            acted = True
        elif s["phase"] == "turns":
            cur = s["current_idx"]
            if cur is None or self._p(cur)["status"] != "active":
                return False
            p = self._p(cur)
            if p["skip_turns"] > 0:
                # 冻结生效：本次行动跳过（不能抽牌也不能停牌），消耗一次冻结后轮到下一位
                p["skip_turns"] -= 1
                self._emit("freeze_skip", message=f"❄ {p['name']} 被冻结，跳过本次行动",
                           player_idx=cur, remaining=p["skip_turns"])
                s["advance_from"] = cur
                acted = True
            elif p["is_ai"]:
                if self._ai_should_hit(cur):
                    s["advance_from"] = cur  # 轮流制：AI 也只翻一张就换人
                    self._draw_and_handle(cur, "hit")
                else:
                    self._stay_core(cur)
                acted = True
        if acted:
            self._normalize()
        return acted

    # ------------------------------------------------------------------ AI
    def _ai_difficulty(self, p: dict) -> str:
        diff = p.get("difficulty") or self.extra.get("ai_difficulty") or DEFAULT_AI_DIFFICULTY
        return diff if diff in AI_DIFFICULTY_IDS else DEFAULT_AI_DIFFICULTY

    def _ai_should_hit(self, idx: int) -> bool:
        p = self._p(idx)
        if not self.s["deck"]:
            return False
        k = len(p["numbers"])
        if k == 0:
            return True  # 只有修正卡，不会爆牌
        risk = self._bust_risk(idx)
        score = self.breakdown(p)["total"]
        diff = self._ai_difficulty(p)

        if diff == "beginner":
            # 入门级：拿到两三张就急着停牌，也不懂得利用第二次机会
            if p["second_chance"]:
                return k < 3
            if k <= 1:
                return True
            if k == 2:
                return score < 8 and risk < 0.18
            return False

        if diff == "master":
            # 大师级：按剩余牌堆的真实爆牌概率与当前分数做更精细的期望判断，
            # 分数越高越珍惜已有筹码，分数偏低时更愿意搏一手
            if p["second_chance"]:
                return k < 7
            if k <= 2:
                return risk < 0.24 or score < 20
            if k == 3:
                return risk < 0.26 or (score < 16 and risk < 0.38)
            if k == 4:
                return risk < 0.22 or (score < 22 and risk < 0.32)
            if k == 5:
                return risk < 0.18 or (score < 20 and risk < 0.26)
            # k >= 6：只差一张七连翻，+15 奖励使风险收益比更高
            return risk < 20.0 / (score + 20.0)

        # 熟练级（默认）：原有启发式
        if p["second_chance"]:
            # 有护盾：重复只会锁定当前分数，不会损失，继续翻总是更优
            return k < 7
        if k <= 2:
            return True
        if k >= 6:
            # 只差一张达成七连翻：风险低于 22/(分数+22) 时值得一搏
            return risk < 22.0 / (score + 22.0)
        if k == 5:
            return risk < 0.20 or (score < 20 and risk < 0.30)
        if k == 4:
            return risk < 0.26 or (score < 26 and risk < 0.34)
        # k == 3
        return risk < 0.32 or (score < 15 and risk < 0.42)

    def _ai_choose_target(self, card: str, owner_idx: int, eligible: list[int]) -> int:
        diff = self._ai_difficulty(self._p(owner_idx))
        if card == "SECOND_CHANCE":
            if owner_idx in eligible:
                return owner_idx
            return min(eligible, key=lambda i: (len(self._p(i)["numbers"]), self.round_score(i), i))
        opponents = [i for i in eligible if i != owner_idx]
        pool = opponents or eligible
        if diff == "beginner":
            # 入门级：只会挑分数最低的对手，常常把控制牌浪费在无关紧要的人身上
            return min(pool, key=lambda i: (self.round_score(i), len(self._p(i)["numbers"]), i))
        if card == "FREEZE":
            return max(pool, key=lambda i: (self.round_score(i), len(self._p(i)["numbers"]), -i))
        if card == "FLIP_THREE":
            if diff == "master":
                # 大师级：优先让高分且爆牌概率高的对手去翻三张（护盾会大幅降低其爆牌收益）
                def threat(i: int) -> float:
                    p = self._p(i)
                    shield = 0.35 if p["second_chance"] else 1.0
                    return round(self._bust_risk(i) * (self.round_score(i) + 12.0) * shield
                                 + (1.0 if p["second_chance"] else 2.0) * len(p["numbers"]), 2)
                return max(pool, key=lambda i: (threat(i), self.round_score(i), -i))
            return max(pool, key=lambda i: (
                round(self._bust_risk(i) * 120, 2) + self.round_score(i) + 4 * len(self._p(i)["numbers"]), -i))
        return pool[0]

    # ------------------------------------------------------------------ 公开状态
    def public_state(self, viewer_idx: int | None = None) -> dict:
        s = self.s
        counts = Counter(s["deck"])
        players = []
        for i, p in enumerate(s["players"]):
            pub = copy.deepcopy(p)
            bd = self.breakdown(p)
            pub["has_sc"] = p["second_chance"]
            pub["active"] = p["status"] == "active"
            pub["frozen"] = p["skip_turns"] > 0
            pub["breakdown"] = bd
            pub["round_score"] = 0 if p["status"] == "busted" else bd["total"]
            pub["bust_risk"] = self._bust_risk(i, counts)
            pub["is_dealer"] = i == s["dealer_idx"]
            pub["is_current"] = i == s["current_idx"] and p["status"] == "active"
            players.append(pub)

        f = s["forced"]
        forced_public = None
        if f is not None:
            forced_public = {
                "target_idx": f["target_idx"], "remaining": f["remaining"],
                "waiting_second_chance": bool(f.get("pending_sc")),
            }

        discard_counts = {"numbers": 0, "modifiers": 0, "actions": 0}
        for r in s["discard_rounds"]:
            for k in discard_counts:
                discard_counts[k] += len(r[k])
        discard_counts["total"] = sum(discard_counts.values())

        awaiting = self._get_awaiting()
        deck_count = len(s["deck"])
        out = {
            "version": s["version"],
            "mode": s["mode"],
            "phase": s["phase"],
            "round_no": s["round_no"],
            "dealer_idx": s["dealer_idx"],
            "current_idx": s["current_idx"],
            "players": players,
            "deck_count": deck_count,
            "deck_total": 94,
            "discard_rounds": copy.deepcopy(s["discard_rounds"]),
            "discard_counts": discard_counts,
            "used_round": copy.deepcopy(s["used_round"]),
            "forced": forced_public,
            "round_summary": copy.deepcopy(s["round_summary"]),
            "settlement": copy.deepcopy(s["settlement"]),
            "history": copy.deepcopy(s["history"]),
            "events": copy.deepcopy(s["events"]),
            "event_seq": s["event_seq"],
            "awaiting": awaiting,
            "can_auto": self.can_auto(),
            "settled": s["settled"],
            "viewer_idx": viewer_idx,
        }
        out.update(copy.deepcopy(self.extra))
        return out
