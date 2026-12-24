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
LEGACY_LEDGER = ROOT / "runtime" / "friend.json"
STATE = ROOT / "runtime" / "state.json"
# 默认兜底下标；运行时统一优先按卡组实时定位友人卡所在格（支持任意 0..5 槽位含第 6 格借卡）
FRIEND_PERSON_INDEX = 1


def load() -> dict:
    if LEDGER.exists():
        try:
            d = json.loads(LEDGER.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except json.JSONDecodeError:
            pass
    return {"stage": STAGE_NO_CARD, "trained_with_friend": False, "person_index": None}


def save(d: dict) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def reset_new_career(has_friend_card: bool, person_index: int | None = None) -> int:
    """开新局强制清空上一局友人卡状态：绝不把上局的「已解锁外出」带进新局！"""
    stage = STAGE_BEFORE_FIRST_CLICK if has_friend_card else STAGE_NO_CARD
    save({
        "stage": stage,
        "trained_with_friend": False,
        "person_index": int(person_index) if (has_friend_card and person_index is not None) else None,
    })
    if LEGACY_LEDGER.exists():
        try:
            LEGACY_LEDGER.unlink()
        except OSError:
            pass
    return stage


def sync(has_friend_card: bool, person_index: int | None = None, *, force_reset: bool = False) -> int:
    """识别卡组后同步友人卡状态；force_reset=True 或新局时强制归零，避免串局。"""
    if force_reset:
        return reset_new_career(has_friend_card, person_index=person_index)
    d = load()
    if not has_friend_card:
        d.update(stage=STAGE_NO_CARD, trained_with_friend=False, person_index=None)
    else:
        if person_index is not None:
            d["person_index"] = int(person_index)
        if not d.get("trained_with_friend"):
            d["stage"] = STAGE_BEFORE_FIRST_CLICK
    save(d)
    return int(d["stage"])


def get_person_index(state: dict | None = None, friend_card_id: int = FRIEND_CARD_ID) -> int | None:
    """动态定位友人卡在 persons/cardId 中的真实下标（0..5，兼容任意凸数与任意卡位）；没带则返回 None。"""
    st = state
    if st is None and STATE.exists():
        try:
            st = json.loads(STATE.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            st = None
    if isinstance(st, dict):
        cids = st.get("cardId") or []
        for idx, cid in enumerate(cids):
            try:
                if int(cid) // 10 == int(friend_card_id):
                    return idx
            except (TypeError, ValueError):
                continue
        for idx, person in enumerate(st.get("persons") or []):
            try:
                if int(person.get("cardID") or 0) // 10 == int(friend_card_id):
                    return idx
            except (TypeError, ValueError):
                continue
    d = load()
    pidx = d.get("person_index")
    if pidx is not None:
        return int(pidx)
    if int(d.get("stage") or STAGE_NO_CARD) == STAGE_NO_CARD:
        return None
    return FRIEND_PERSON_INDEX


def advance_stage(new_stage: int, *, trained_with_friend: bool | None = None) -> int:
    """铁律：同局内友人卡阶段只增不减（2 → 3 → 4），绝不从大往小回退。"""
    d = load()
    cur = int(d.get("stage") or STAGE_NO_CARD)
    target = max(cur, int(new_stage))
    changed = target != cur
    d["stage"] = target
    if trained_with_friend is True and not d.get("trained_with_friend"):
        d["trained_with_friend"] = True
        changed = True
    if changed:
        save(d)
    return target


def mark_trained_with_friend() -> int:
    """点了一次「凉花站着的那格训练」：仅在阶段 < 3 时单调升到 3；已在阶段 3/4 时不再变动。"""
    d = load()
    cur = int(d.get("stage") or STAGE_NO_CARD)
    if cur >= STAGE_BEFORE_UNLOCK:
        # 已经是阶段 3 或阶段 4：不再触碰阶段
        if not d.get("trained_with_friend"):
            d["trained_with_friend"] = True
            save(d)
        return cur
    return advance_stage(STAGE_BEFORE_UNLOCK, trained_with_friend=True)


def mark_outing_unlocked() -> int:
    """检测到友人出行解锁（红小人或进入友人外出面板）：单调升到阶段 4，此后只计出行次数不再变动阶段。"""
    return advance_stage(STAGE_AFTER_UNLOCK, trained_with_friend=True)


def mark_not_unlocked() -> int:
    """兼容保留接口：遵守「友人阶段只增不减」铁律，绝不把已解锁阶段往回降级。"""
    d = load()
    return int(d.get("stage") or STAGE_NO_CARD)


def apply_to_dict(state: dict, friend_card_id: int = FRIEND_CARD_ID) -> dict:
    """把阶段写进**内存里的 state 字典**（persons + lianghua_*），就地改并返回。

    动态匹配任意凸数（cardID // 10 == friend_card_id）与任意卡位（0..5）。
    """
    d = load()
    stage = int(d.get("stage") or STAGE_NO_CARD)
    pidx = get_person_index(state, friend_card_id=friend_card_id)
    has_card = pidx is not None and stage != STAGE_NO_CARD
    for idx, person in enumerate(state.get("persons", [])):
        cid = int(person.get("cardID") or 0)
        if has_card and (idx == pidx or cid // 10 == int(friend_card_id)):
            person["friendOrGroupCardStage"] = stage
        else:
            person["friendOrGroupCardStage"] = 0
    if has_card:
        state["lianghua_outgoingStage"] = STAGE_TO_LIANGHUA.get(stage, 0)
        state["lianghua_personId"] = int(pidx)
        if not state.get("lianghua_type"):
            state["lianghua_type"] = 1
        state.setdefault("lianghua_outgoingUsed", 0)
    else:
        state["lianghua_outgoingStage"] = 0
        state["lianghua_personId"] = 0
        state["lianghua_type"] = 0
        state["lianghua_outgoingUsed"] = 0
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
