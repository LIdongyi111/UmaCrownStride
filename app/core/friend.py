"""友人卡（都留岐凉花）阶段：UmaAi 的 `friendOrGroupCardStage` 到底填几。

UmaAiForm 那个下拉的五项（用户确认的对应关系）：
    1 = No friend card            没有好友卡
    2 = Before first click        有友人卡，但还没点过带她的训练
    3 = Before unlocking outgoing 点过一次带她的训练（外出还没解锁）
    4 = After unlocking outgoing  外出已解锁
    5 = Don't refuse outgoing!    外出一律不拒绝（特殊策略）

用户给的规则：
    · 开局识别卡组：卡组里有凉花(30188) → 2；没有 → 1
    · 点了一次「有凉花站着的训练」之后 → 3
（外出现在已解锁，所以之后可以升到 4；先按用户给的两条走。）
"""

from __future__ import annotations

import json
from pathlib import Path

FRIEND_CARD_ID = 30188
STAGE_NO_CARD = 1
STAGE_BEFORE_FIRST_CLICK = 2
STAGE_BEFORE_UNLOCK = 3
STAGE_AFTER_UNLOCK = 4
STAGE_DONT_REFUSE = 5

ROOT = Path(r"F:\UmaAuto")
LEDGER = ROOT / "runtime" / "friend_card.json"
STATE = ROOT / "runtime" / "state.json"


def load() -> dict:
    if LEDGER.exists():
        try:
            return json.loads(LEDGER.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {"stage": STAGE_NO_CARD, "trained_with_friend": False}


def save(d: dict) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def sync(has_friend_card: bool) -> int:
    """开局识别卡组后调用：有凉花 → 2，没有 → 1。"""
    d = load()
    if not has_friend_card:
        d.update(stage=STAGE_NO_CARD, trained_with_friend=False)
    elif not d.get("trained_with_friend"):
        d["stage"] = STAGE_BEFORE_FIRST_CLICK
    save(d)
    return d["stage"]


def mark_trained_with_friend() -> int:
    """点了一次「凉花站着的那格训练」之后调用 → 3（并可继续升到 4）。"""
    d = load()
    d["trained_with_friend"] = True
    if d.get("stage") in (STAGE_NO_CARD, STAGE_BEFORE_FIRST_CLICK):
        d["stage"] = STAGE_BEFORE_UNLOCK
    save(d)
    return d["stage"]


def apply_to_state() -> int | None:
    """把阶段写进 state 里那张友人卡 person 的 friendOrGroupCardStage。"""
    d = load()
    if not STATE.exists():
        return None
    state = json.loads(STATE.read_text(encoding="utf-8"))
    person = next((p for p in state.get("persons", [])
                   if p.get("cardID") == FRIEND_CARD_ID * 10 + 4), None)
    if person is None:
        return d["stage"]
    person["friendOrGroupCardStage"] = d["stage"]
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return d["stage"]
