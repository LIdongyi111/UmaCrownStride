"""友人卡（都留岐凉花）阶段：UmaAi 到底看什么字段、该填几。

**2026-12-11 夜实测推翻了原来的假设**（原来只填 `persons[i].friendOrGroupCardStage`）：

1. `persons[i].friendOrGroupCardStage` 试过 0~5，UmaAi 面板那行「友人卡…」**一个字都不变**
   （`tools/probe_friend_stage.py`），所以那行不看它。
2. 真正决定那行、并且**参与打分**的是顶层 `lianghua_outgoingStage`（0/1/2），实测：

   | lianghua_outgoingStage | 面板那行 | 含义 |
   |---|---|---|
   | 0 | `友人卡未点击` | 有友人卡，还没点过带她的训练 |
   | 1 | `友人出行未解锁` | 点过一次，外出未解锁 |
   | 2 | `友人出行已走N段` | 外出已解锁（N = lianghua_outgoingUsed） |

   同一个状态只改这一个字段，评分从 601 → 566 → 439 一路变，说明它进神经网络。
3. **绝不能塞 3 及以上**：UmaAi 会直接断言崩溃——
   `Assertion failed: lianghua_stage <= 2, file ...NNInput.cpp, line 512`（实测把进程打挂）。

另外 `lianghua_personId` 是凉花在 persons 里的下标（本局 = 1），实测对那行文字没影响，但照实填。

我们的记账仍然用 1~5（`friend_card.json`，和 UmaAiForm 下拉一致），写状态时换算成上面这三档。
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

# 我们的 1~5 → UmaAi 的 lianghua_outgoingStage（只有 0/1/2 三档，见模块说明）
STAGE_TO_LIANGHUA = {
    STAGE_NO_CARD: 0,
    STAGE_BEFORE_FIRST_CLICK: 0,
    STAGE_BEFORE_UNLOCK: 1,
    STAGE_AFTER_UNLOCK: 2,
    STAGE_DONT_REFUSE: 2,
}

ROOT = Path(r"F:\UmaAuto")
LEDGER = ROOT / "runtime" / "friend_card.json"
STATE = ROOT / "runtime" / "state.json"
# persons 里第 2 个（下标 1）就是卡组第 2 张凉花；read_deck 按卡组顺序写 persons
FRIEND_PERSON_INDEX = 1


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


def apply_to_dict(state: dict) -> dict:
    """把阶段写进**内存里的 state 字典**（persons + lianghua_*），就地改并返回。

    为什么要这个版本：`execute_turn` 是「先读 state → 算一算 → 问 UmaAi」，
    而 `apply_to_state()` 只改磁盘文件，内存里那份还是旧的 → 送给 UmaAi 的还是旧阶段
    （这就是「磁盘上明明写了 4、面板还显示未点击」的另一半原因）。
    所以问 UmaAi 之前统一调一次这个。
    """
    d = load()
    stage = int(d.get("stage") or STAGE_NO_CARD)
    for person in state.get("persons", []):
        if int(person.get("cardID") or 0) == FRIEND_CARD_ID * 10 + 4:
            person["friendOrGroupCardStage"] = stage
    state["lianghua_outgoingStage"] = STAGE_TO_LIANGHUA.get(stage, 0)
    state["lianghua_personId"] = FRIEND_PERSON_INDEX
    if not state.get("lianghua_type"):
        state["lianghua_type"] = 1
    state.setdefault("lianghua_outgoingUsed", 0)
    return state


def apply_to_state() -> int | None:
    """把阶段写进 state.json（persons + lianghua_*）。"""
    d = load()
    if not STATE.exists():
        return None
    state = json.loads(STATE.read_text(encoding="utf-8"))
    apply_to_dict(state)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return d["stage"]
