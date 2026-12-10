"""主循环：把已有工具串起来跑一回合（默认只跑 1 回合，用 --max 放开）。

一回合的动作：
  1. 保证在训练界面（在主界面就点「訓練」进去；判定不过就**停手**，不乱点）
  2. read_placement：遍历 5 格读站位/颜色/羁绊/hint（只选中，不点確定）
  3. execute_turn --confirm：问 UmaAi → 点推荐的那格 → 点「確定」
  4. 训练后会刷新界面；若弹出事件，按用户定的**默认选第一个选项**
  5. state.turn += 1
任何一步不符合预期就停手并打印原因（宁可停，不可乱点）。

用法：
    python tools/auto_loop.py --max 1          # 跑一回合看看
    python tools/auto_loop.py --max 30         # 连跑
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import events, uaf, vision
from app.core.adb import Adb, AdbConfig

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
STATE = ROOT / "runtime" / "state.json"
TRAIN_BTN = (360, 1002)
SETTLE = 2.0


def run(cmd: list[str]) -> int:
    return subprocess.run(cmd, cwd=str(ROOT), check=False).returncode


def shot(adb: Adb, name: str) -> Path:
    p = IMG / name
    adb.screenshot(p)
    return p


def ensure_training(adb: Adb) -> bool:
    p = shot(adb, "loop_screen.png")
    ev = uaf.training_screen_evidence(p)
    if ev["is_training"]:
        return True
    # home 判定别用 vision.classify（它靠 vital_bar 那个脆模板，主界面常掉到 0.67 → unknown）。
    # 主界面的硬证据：类別面板模板分高 + 5 个属性数字读得全，且不是训练界面。
    sc = vision.scores(vision.load(p))
    is_home = sc["class_panel"] >= 0.85 and ev["stats"]
    if not is_home:
        print(f"[stop] 既不在训练界面也不在主界面：{ev} class_panel={sc['class_panel']}")
        return False
    adb.tap(*TRAIN_BTN, settle=SETTLE)
    # 切场景有动画，一次没认出来不算失败：最多再等 3 次（每次 1.5s）
    for attempt in range(3):
        ev = uaf.training_screen_evidence(shot(adb, "loop_screen.png"))
        if ev["is_training"]:
            return True
        print(f"[wait] 点「訓練」后第 {attempt + 1} 次仍不是训练界面，再等 1.5s… {ev}")
        time.sleep(1.5)
    return False


def handle_event(adb: Adb) -> None:
    """训练后可能弹事件；用户定的策略：默认选第一个选项。"""
    time.sleep(2.5)
    p = shot(adb, "loop_after.png")
    info = events.parse_event(p)
    if not info.get("is_event"):
        return
    opts = info.get("options") or []
    if not opts:
        print("[event] 识别成事件但没解析出选项，停手等你")
        return
    x, y = opts[0]["center"]
    print(f"[event] {info.get('title')!r} → 默认选第一个：{opts[0].get('text')!r} @ ({x},{y})")
    adb.tap(x, y, settle=2.5)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=1, help="最多跑几回合（默认 1）")
    ap.add_argument("--turn", type=int, help="起始回合（不给就用 state 里的）")
    args = ap.parse_args(argv)

    py = sys.executable
    adb = Adb(AdbConfig())
    state = json.loads(STATE.read_text(encoding="utf-8"))
    if args.turn is not None:
        state["turn"] = args.turn

    for i in range(args.max):
        turn = int(state["turn"])
        print(f"\n===== 回合 {turn}（第 {i + 1}/{args.max} 次）=====")
        if not ensure_training(adb):
            return 1
        if run([py, "tools/read_placement.py"]) != 0:
            print("[stop] 站位采集失败（可能不在训练界面）")
            return 1
        if run([py, "tools/execute_turn.py", "--turn", str(turn), "--confirm"]) != 0:
            print("[stop] 执行失败（UmaAi 没给建议 / 推荐不是训练）")
            return 1
        handle_event(adb)
        state["turn"] = turn + 1
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[ok] 回合 {turn} 完成 → 下一回合记 {turn + 1}")
        time.sleep(1.5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
