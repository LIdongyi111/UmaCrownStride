"""商量次数记账（不走 OCR，先按用户选定的「记账法」）。

规则（用户确认）：**每半年 3 次，用完不会自动恢复**，所以要把剩余次数当资源记账，
半年（第N年M月前半/后半）一换就把已用次数清零。

账本：`runtime/consult.json = {"label": "第1年2月前半", "used": 0}`
`uaf_xiangtanRemain = max(0, 3 - used)`，写进 runtime/state.json 给 UmaAi 用。

角标读不出来没关系（见 uaf.find_consult_badge 里的说明）；我们只在**自己执行相谈**时记账，
你手动用掉的话可以 `python tools/consult.py --use 1` 手动补一笔。
"""

from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(r"F:\UmaAuto")
LEDGER = ROOT / "runtime" / "consult.json"
STATE = ROOT / "runtime" / "state.json"
PER_HALF_YEAR = 3


def load() -> dict:
    if LEDGER.exists():
        try:
            return json.loads(LEDGER.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {"label": None, "used": 0}


def save(ledger: dict) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    ledger["at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")


def remaining(ledger: dict | None = None) -> int:
    lg = ledger or load()
    return max(0, PER_HALF_YEAR - int(lg.get("used", 0)))


def use(n: int = 1) -> dict:
    """记一笔「用掉 N 次相谈」。"""
    lg = load()
    lg["used"] = int(lg.get("used", 0)) + n
    save(lg)
    return lg


def reset() -> dict:
    lg = load()
    lg["used"] = 0
    save(lg)
    return lg


def update_label(label: str | None) -> dict:
    """UmaAi 面板给出日期（如「第1年2月前半」）；换半年就清零。"""
    lg = load()
    if not label or label == lg.get("label"):
        return lg
    lg["label"] = label
    lg["used"] = 0
    save(lg)
    return lg


def adopt(observed: int) -> dict:
    """把「角标上读到的剩余次数」反写成账本（读到了就以它为准）。"""
    lg = load()
    lg["used"] = max(0, PER_HALF_YEAR - int(observed))
    save(lg)
    return lg


def sync_state() -> int:
    """把剩余次数写进 runtime/state.json，返回写进去的值。"""
    left = remaining()
    if STATE.exists():
        state = json.loads(STATE.read_text(encoding="utf-8"))
        state["uaf_xiangtanRemain"] = left
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return left
