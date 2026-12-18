"""UAF 商量次数记账（每半年 3 次，不累积）。"""

from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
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
    lg = load()
    if not label or label == lg.get("label"):
        return lg
    lg["label"] = label
    lg["used"] = 0
    save(lg)
    return lg


def adopt(observed: int) -> dict:
    lg = load()
    lg["used"] = max(0, PER_HALF_YEAR - int(observed))
    save(lg)
    return lg


def sync_state() -> int:
    left = remaining()
    if STATE.exists():
        state = json.loads(STATE.read_text(encoding="utf-8"))
        state["uaf_xiangtanRemain"] = left
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return left
